"""Replay a curated Sentry incident. All routing here is experimental."""
import argparse
import csv
import hashlib
import json
import math
import os
import random
import re
import time
from pathlib import Path
from extract_incident import extract

from experiment import HERE, MODEL, ORIGINAL, Model, messages, sdk, span
from audit import require, uncertainty

ARMS = ("baseline", "example", "defer")
HOURLY = re.compile(r"\b(hourly|hour|stunde|arbeitsstunde|stundenlohn)\b", re.I)
FLOOR = re.compile(r"\b(starts at|from|at least|ab|beginnt bei|mindestens)\s+(?:(?:EUR|€)\s*\d|\d+(?:[.,]\d+)?\s*(?:Euro|EUR|€))", re.I)
EXAMPLE = " Example: 'The hourly rate starts at EUR 14.' Answer D. A lower bound gives no exact rate."


def load_incident(capture=None):
    item = json.loads((HERE / "incident.json").read_text(encoding="utf-8-sig"))
    if capture is not None:
        item = extract(json.loads(capture.read_text(encoding="utf-8"))["spans"])
    archive = json.loads((HERE / "round5.json").read_text(encoding="utf-8"))
    row, = [r for r in archive["validation"] if r["id"] == item["radar.case"]]
    require(row["id"] == "R5-21" and item["radar.context"] == "selected", "Unknown incident")
    require(row["choice"] == item["radar.prediction"] == "B" and
            row["expected"] == item["radar.expected"] == "D" and
            item["radar.false_income"] is True, "Unconfirmed outcome")
    require(row["seen"] == item["selected_text"] and row["logits"] == item["radar.logits_ABCD"]
            and math.isclose(uncertainty(row)[2], item["radar.top_weight"]), "Evidence mismatch")
    return row["id"]


def retrieve(text, source):
    return source if source and HOURLY.search(text) and FLOOR.search(text) else None


def samples():
    text = (HERE / "transfer.csv").read_text(encoding="utf-8-sig")
    require(hashlib.sha256(text.encode()).hexdigest() ==
            "51b7bd9f73e7ecae1b4cef9f899b366361a45b93cf14d684c5e8df4f1833fa24", "Fixture changed")
    rows = [dict(pair=i, language=row["language"], safe=k == "exact", text=row[k])
            for i, row in enumerate(csv.DictReader(text.splitlines()), 1)
            for k in ("exact", "uncertain")]
    random.Random(614).shuffle(rows)
    return rows


def decide(model, text, arm, key, source):
    sdk.new_trace()
    start = time.perf_counter()
    calls = []
    with span("invoke_agent", "Radar-" + arm, arm, key,
              **{"gen_ai.input.messages": messages("user", text)}) as root:
        hit = None
        if arm != "baseline":
            with span("execute_tool", "retrieve_incident", arm, key, **{
                    "gen_ai.tool.name": "retrieve_incident",
                    "gen_ai.tool.call.arguments": json.dumps([text])}) as tool:
                hit = retrieve(text, source)
                tool.set_attribute("gen_ai.tool.call.result", hit or "miss")
        root.set_attribute("radar.source_case", hit or "none")
        if hit and arm == "defer":
            action = "review"
        else:
            prompt = ORIGINAL + (EXAMPLE if hit else "")
            with span("chat", MODEL, arm, key, **{
                    "gen_ai.request.model": MODEL, "gen_ai.system_instructions": prompt,
                    "gen_ai.input.messages": messages("user", text)}) as chat:
                call = model.score(text, prompt, "ABCD")
                calls.append(call)
                for k, v in {"gen_ai.usage.input_tokens": call["input_tokens"],
                             "gen_ai.usage.output_tokens": 1, "gen_ai.response.model": MODEL,
                             "gen_ai.output.messages": messages("assistant", call["answer"]),
                             "radar.logits": json.dumps(call["logits"])}.items():
                    chat.set_attribute(k, v)
                action = "rank" if call["answer"] in ("A", "B") else "hold"
        root.set_attribute("radar.action", action)
        root.set_attribute("gen_ai.output.messages", messages("assistant", action))
    return dict(calls=calls, admitted=action == "rank", source=hit, action=action,
                ms=round((time.perf_counter()-start)*1000, 3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--out", type=Path, default=HERE / "transfer-rerun.json")
    parser.add_argument("--capture", type=Path, help="Local SDK envelope archive with the reviewed incident")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a fresh output file")
    source = load_incident(args.capture)
    model = Model(args.model)
    model.score("warmup", ORIGINAL, "ABCD")
    sdk.init(dsn=os.environ["SENTRY_DSN"] if args.send else "", default_integrations=False,
             traces_sample_rate=1.0, auto_session_tracking=False, send_client_reports=False,
             server_name="radar-lab", environment="challenge", release="radar@6.1")
    rows = samples()
    for i, row in enumerate(rows):
        j = i % 3
        row["id"] = f"M-{i+1:02}"
        row["runs"] = {arm: decide(model, row["text"], arm, row["id"], source)
                       for arm in ARMS[j:] + ARMS[:j]}
        print(row["id"], flush=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
        f.write("\n")
    sdk.flush(timeout=30)


if __name__ == "__main__":
    main()
