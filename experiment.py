"""Run a fixed local experiment. Telemetry is opt-in and limited to synthetic cases."""
import argparse
import csv
import hashlib
import json
import os
import random
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import sentry_sdk as sdk
from tokenizers import Tokenizer

HERE = Path(__file__).resolve().parent
MODEL = "Qwen2.5-1.5B-Instruct"
ORIGINAL = "Which payment does this offer guarantee? A fixed amount, B hourly rate, C prize or draw only, D unclear or conflicting terms. Answer A, B, C or D."
EXACT = """Can I rank this listing using ONE exact payment per person for the stated work or one hour?
Y = one definite amount for each person, fixed or hourly, including a fixed voucher.
N = a range, minimum, maximum, estimate, shared budget, prize, draw, pending terms or an unclear unit.
Answer Y or N only."""
POLICIES = ("original", "exact", "split")


def cases():
    text = (HERE / "cases.csv").read_text(encoding="utf-8-sig")
    if hashlib.sha256(text.encode()).hexdigest() != "92a16ace833fcf6d97b796dd9dcc04d43d273448bf0a3536594f6219d2490314":
        raise ValueError("Unexpected benchmark contents")
    rows = []
    for i, row in enumerate(csv.DictReader(text.splitlines()), 1):
        for key in ("exact", "uncertain"):
            rows.append(dict(pair=i, language=row["language"], unit=row["unit"],
                             safe=key == "exact", text=row[key]))
    random.Random(61227).shuffle(rows)
    return rows


class Model:
    def __init__(self, path):
        cfg = ort.SessionOptions()
        cfg.intra_op_num_threads = 4
        cfg.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(path / "model_q4.onnx"), cfg,
                                            providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(str(path / "tokenizer.json"))
        if hasattr(self.tok, "compile"):
            self.tok = self.tok.compile()
        self.cache = {}
        for arg in self.session.get_inputs():
            if "past_key" in arg.name:
                dtype = np.float16 if "float16" in arg.type else np.float32
                self.cache[arg.name] = np.empty((1, arg.shape[1], 0, arg.shape[3]), dtype=dtype)

    def score(self, text, prompt, labels):
        msg = f"<|im_start|>system\n{prompt}<|im_end|>\n<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n"
        ids = np.array([self.tok.encode(msg).ids], dtype=np.int64)
        inputs = dict(self.cache, input_ids=ids, attention_mask=np.ones_like(ids),
                      position_ids=np.arange(ids.size, dtype=np.int64)[None, :])
        logits = self.session.run(["logits"], inputs)[0][0, -1]
        scores = [float(logits[self.tok.token_to_id(c)]) for c in labels]
        return dict(labels=labels, logits=scores, answer=labels[scores.index(max(scores))],
                    input_tokens=ids.size, output_tokens=1)


def messages(role, text):
    return json.dumps([dict(role=role, parts=[dict(type="text", content=text)])])


def span(op, name, policy, key, **extra):
    attrs = {"sentry.op": "gen_ai." + op, "gen_ai.operation.name": op,
             "gen_ai.agent.name": "Radar-" + policy, "gen_ai.provider.name": "onnxruntime",
             "gen_ai.conversation.id": key, "radar.case": key, "radar.policy": policy, **extra}
    return sdk.start_span(name=op + " " + name, attributes=attrs)


def run(model, text, policy, key):
    sdk.new_trace()
    calls = []
    start = time.perf_counter()
    with span("invoke_agent", "Radar-" + policy, policy, key,
              **{"gen_ai.input.messages": messages("user", text)}) as root:
        def ask(prompt, labels):
            with span("chat", MODEL, policy, key, **{
                    "gen_ai.request.model": MODEL, "gen_ai.system_instructions": prompt,
                    "gen_ai.input.messages": messages("user", text)}) as chat:
                item = model.score(text, prompt, labels)
                calls.append(item)
                answer = item["answer"]
                for k, v in {"gen_ai.response.model": MODEL,
                             "gen_ai.output.messages": messages("assistant", answer),
                             "gen_ai.usage.input_tokens": item["input_tokens"],
                             "gen_ai.usage.output_tokens": 1, "radar.labels": labels,
                             "radar.logits": json.dumps(item["logits"])}.items():
                    chat.set_attribute(k, v)
                return answer

        admitted = True
        if policy != "exact":
            admitted = ask(ORIGINAL, "ABCD") in ("A", "B")
        if policy != "original" and admitted:
            admitted = ask(EXACT, "YN") == "Y"
        action = "rank" if admitted else "hold"
        with span("execute_tool", "route_payment", policy, key, **{
                "gen_ai.tool.name": "route_payment",
                "gen_ai.tool.call.arguments": json.dumps([c["answer"] for c in calls])}) as tool:
            tool.set_attribute("gen_ai.tool.call.result", action)
        root.set_attribute("gen_ai.output.messages", messages("assistant", action))
        root.set_attribute("radar.admitted", admitted)
    return dict(calls=calls, admitted=admitted, ms=round((time.perf_counter()-start)*1000, 3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("--out", type=Path, default=Path("rerun.json"))
    parser.add_argument("--send", action="store_true", help="Send synthetic traces to SENTRY_DSN")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a fresh output file")
    rows = cases()
    model = Model(args.model)
    model.score("warmup", ORIGINAL, "ABCD")
    sdk.init(dsn=os.environ["SENTRY_DSN"] if args.send else "", default_integrations=False,
             traces_sample_rate=1.0, auto_session_tracking=False, send_client_reports=False,
             server_name="radar-lab", environment="challenge", release="radar@6.0")
    for i, row in enumerate(rows):
        j = i % 3
        row["id"] = f"R6-{i+1:02}"
        row["runs"] = {p: run(model, row["text"], p, row["id"])
                       for p in POLICIES[j:] + POLICIES[:j]}
        print(row["id"], flush=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
        f.write("\n")
    sdk.flush(timeout=30)


if __name__ == "__main__":
    main()
