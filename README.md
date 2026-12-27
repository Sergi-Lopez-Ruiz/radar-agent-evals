# Radar agent evaluations

**Does showing an agent its own mistake stop it from repeating it?**

In a Sentry trace, a small local model read “The hourly rate starts at EUR 14.” It gave the hourly answer 99.90% of the weight among four possible tokens. Radar needed an exact amount to rank the offer. A lower bound was not enough.

[Original DEV article](https://dev.to/sergio_lpez/my-ai-agent-found-a-eu85263hour-job-sentry-showed-me-the-catch-3j23) · [Watch the demo at 1:45](https://youtu.be/pxbESiVbEyo?t=105) · [Paired protocol](plan.md) · [Trace follow-up](feedback.md)

This is the evaluation code for Radar. It includes synthetic listings, captured model scores and the review workflow. It excludes my personal feed, model weights, credentials and live decision database.

## Follow the final minute of the demo

- [Three traces and a rejected filter](round8/README.md) · At 3:22, Codex selects the records. I retrieved the evidence manually from Sentry Agent Activity. On 40 synthetic examples, unsafe rankings dropped from 18 to 8, but two valid offers were lost.
- [Second investigation](round9/README.md) · A separate set of twenty pairs tests what carried over.
- [The mixed payment](round10/mixto.plan.json) · At 3:46, Pinch objects to valuing a card as cash. Inspect case 06 in [the synthetic listings](round10/listings.txt) and compare the three alternatives. This example was still awaiting a human decision.
- [Audit delivery](round10/journal.py) · A local outbox links the decision event to the original report. The offline tests use simulated delivery.

## Check the numbers in under a minute

From this directory with Python 3.12 or newer, run:

```sh
python audit.py
python -m unittest -v
```

The audit uses only the standard library. One optional routing test needs the model libraries. No account or weights are needed for the archived numbers. Try changing a decision in a **copy** of results.json and passing the copy as the first argument. The audit checks the winning logit, route, call count and original fixture. It checks consistency, not authenticity.

## 1. Ask a better question?

Each of 24 pairs contains an exact offer and an unsafe variant. Both use the same headline amount. Every policy sees the full text. Lower is better for unsafe admissions. Higher is better for retained offers and pairs where both decisions were correct.

| Policy | Unsafe admitted /24 | Exact retained /24 | Pairs /24 | Calls | Tokens | Median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original four labels | 19 | 22 | 3 | 48 | 3,175 | 712 |
| Exact amount? Y/N | 22 | 24 | 2 | 48 | 4,711 | 975 |
| Original, then Y/N if payable | 18 | 22 | 4 | 89 | 7,180 | 1,674 |

Splitting the question caught one more unsafe offer at over twice the token count. Both unit-predicting policies still chose the wrong calculator on two exact offers. Y/N alone cannot choose a calculator.

## 2. Give the trace a role in the next decision

[incident.json](incident.json) contains the reviewed fields of one synthetic Sentry chat span. [extract_incident.py](extract_incident.py) reconstructs that record from the matching local SDK capture. It accepts only the known fixture. The archive was checked against the Sentry inspector and the recorded scores. There is no live API polling or automatic training.

A bilingual matcher proposed by the experiment author looks for a lower bound next to money and an hourly unit. A match links the new trace to R5-21 through the source case attribute. The agent can add a fixed example to the prompt or put the listing in a review queue. It never executes text from a log. The evaluator alone sees the new reference label.

| Policy on 16 new pairs | Unsafe admitted /16 | Exact retained /16 | Pairs /16 | Sent to review | Calls | Tokens | Median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 16 | 16 | 0 | 0 | 32 | 2,055 | 957 |
| Retrieved example | 16 | 16 | 0 | 0 | 32 | 2,247 | 947 |
| Defer on match | 8 | 16 | 8 | 8 | 24 | 1,542 | 870 |

**Inspect M-12 in [transfer.json](transfer.json).** “The role pays from EUR 31 per hour.” With the prior example, B fell from 99.24% to 76.88% of the four-way weight. The model still chose B. Deferral skipped inference. The eight matches saved 513 tokens versus baseline and created eight reviews. No human review time is included.

The manual matcher did the work. The same check could run without Sentry once written. Sentry supplied the failure and the new traces show when the check fired. Nothing here proves that a model learned a general rule. The targeted stress test includes eight matching lower bounds. It also contains failures such as “no less than”, a ceiling, a fixed-fee minimum and a prize. All methods still misclassified the unit of two exact offers. Retained does not mean correctly priced.

## Run fresh inference

Use a virtual environment and a trusted copy of [onnx-community/Qwen2.5-1.5B-Instruct](https://huggingface.co/onnx-community/Qwen2.5-1.5B-Instruct). Put **onnx/model_q4.onnx** and **tokenizer.json** side by side in a directory outside this repository. For the recorded Windows CPU run with Python 3.12.16 the SHA-256 values were:

```text
70c24509f760fed9a8f50391165c46a87660197028a42c4547763f1c173ddea6  model_q4.onnx
a8506e7111b80c6d8635951a02eab0f4e1a8e4e5772da83846579e97b16f61bf  tokenizer.json
```

```sh
python -m pip install -r requirements.txt
python experiment.py ../model --out rerun.json
python memory.py ../model --out transfer-rerun.json
python audit.py rerun.json --transfer transfer-rerun.json
```

Use new output filenames for subsequent runs. The benchmark uses greedy single-token decoding restricted to the listed answers. Timings include the warmed local request and instrumentation but exclude loading weights and flushing telemetry. CPU, library versions and telemetry settings affect timing. No API billing or electricity estimate is inferred.

### Optional Sentry inspection

Set SENTRY_DSN privately in the process environment and append --send to either inference command to transmit synthetic fixtures, prompts, logits, decisions and token counts. Without --send the SDK is disabled. Never commit a DSN. The trace group uses the case ID, so repeated executions reuse those groups.

In Agent Activity, compare Radar-baseline, Radar-example and Radar-defer for M-12. Inspect the retrieve_incident tool, radar.source_case, radar.action and gen_ai.chat counts. The defer branch has no model span on a hit. For your own repeated runs use a fresh project or filter by time. The archived results were collected from the SDK before transport. HTTP success alone does not establish server-side indexing of every span.

For a matching local SDK capture, --capture PATH on memory.py reads a JSON object with a spans array. Each span uses attributes keyed by name with a nested value. Only the single reviewed synthetic R5-21 chat span is accepted. A different incident needs review and a new fixture.

## Earlier uncertainty experiments

[round5.json](round5.json) contains two historical sets of 40 synthetic examples and the selected inputs, raw scores and full-context decisions. The audit replays the eight-slot review policies from those scores. The first set informed the paid-first policy. On the second set, entropy flagged 2 of 11 false income errors, versus 5 for margin and 5 for paid-first entropy. A review slot is not a correction. The normalized scores are not calibrated probabilities.

Developed with OpenAI Codex. The data are artificial, the sample sizes are small, and the follow-up was designed with knowledge of the failure. No performance claim is made for real job postings.

## Follow-up · Can an agent investigate its own mistakes?

[Round 7](round7/README.md) searches historical trace evidence for review rules, tests a frozen proposal on 64 new listings and tests its own exceptions on another 24. The audit runs offline.

## Run the archived checks

With the dependencies from requirements.txt installed in a virtual environment, run these from the repository root. The archived checks need no Sentry or OpenAI credentials.

    python audit.py
    python -m unittest
    python -m unittest discover -s round7
    python -m unittest discover -s round8
    python -m unittest discover -s round9
    python -m unittest discover -s round10
    python round8/hindsight.py
    python round9/compare.py

Live research scripts can use an authenticated Codex CLI session. Use only synthetic examples and keep credentials outside the repository.
