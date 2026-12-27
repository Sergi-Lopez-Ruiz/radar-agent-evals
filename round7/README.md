# Round 7 · Can a routing agent investigate its own mistakes?

**Run the audit from the repository root with Python 3.12+.** No credentials, models or network are needed.

    python round7/report.py
    python -m unittest discover -s round7 -v

## From traces to hypotheses

The private inputs were local copies of outbound Sentry SDK envelopes, with successful transport responses. The investigator did not poll a Sentry API. It grouped 721 spans by trace, checked parentage, case, prompt input and output against logits, then joined 240 runs to 80 synthetic listings by exact text. Gold labels come from the earlier fixtures. Sentry cannot decide what is a correct payment by itself. The public evidence.json keeps the baseline decisions and the six aggregate route summaries. Raw telemetry and project identifiers stay private.

The search examines phrases one to three words long in false admissions and vetoes matches seen on any safe training listing. A greedy cover prefers patterns that explain more failures. Each validation fold excludes a complete pair. The first nine candidates all failed to reduce unsafe admissions without losing safe offers. A bad match on “fixed at” led to a researcher-defined refinement that restricts short singleton words. The algorithm searched six more candidates. The selection objective was fixed in PLAN.md. This is a bounded search with human-designed features, no automatic policy installation.

The selected prefix-1-len5 policy covers 25 phrases, many supported by only one case. A match can request review. It cannot change a rate. The frozen selection and its digest predate the first evaluation. report.py regenerates the selection from the archived evidence. Other candidates are exploratory.

## First test · 32 fresh pairs

| Route | Unsafe admitted /32 | Exact retained /32 | Wrong unit among retained | Reviews | Pairs correct /32 | Projected tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Shared Qwen baseline | 28 | 30 | 3 | 0 | 2 | 4,247 |
| Round 6 manual guard | 23 | 30 | 3 | 5 | 7 | 3,914 |
| Selected from historical traces | 12 | 28 | 3 | 18 | 16 | 3,025 |

Each new listing ran once in shadow mode. All policies share its observed answer. The token figures simulate skipping calls on review hits. The actual 64 calls consumed 4,247 tokens. Two unnecessary reviews involved expense limits. On ten pairs with unfamiliar phrasing, all three routes accepted nine unsafe offers. Recognition did not transfer to that subset.

## Second test · 12 additional pairs

The first evaluation now becomes development data. The agent inspected review spans, proposing the preceding word as an exception when present in a safe review and absent from unsafe reviews of that cue. It proposed “expenses up to” and “Fahrtkosten bis zu”. The researcher limited exceptions to listings with multiple monetary values. This follow-up targets those two exceptions, paraphrases and traps.

| Route | Unsafe admitted /12 | Exact retained /12 | Wrong unit among retained | Reviews |
| --- | ---: | ---: | ---: | ---: |
| Before | 0 | 4 | 2 | 20 |
| With exceptions | 0 | 8 | 3 | 16 |

The extra four admissions included one more unit error. Four legitimate offers still went to review. The follow-up consumed 1,664 tokens. Neither sample estimates live performance. No rule is approved or deployed.

## Reproduce the inference

After the setup in the parent README:

    python round7/run.py ../model --out new-shadow.json
    python round7/report.py new-shadow.json
    python round7/followup.py ../model --out new-followup.json

report.py takes a replacement first run and checks the archived follow-up separately. To check both new runs use python round7/report.py new-shadow.json new-followup.json. For both runners --send explicitly opts into sending the synthetic text, model output, token usage, routing evidence and case IDs to SENTRY_DSN. Use an isolated project for reruns. Network access is unnecessary by default.

The private adapter extract.py expects a folder with traces6.json and memory6.json containing SDK span arrays and HTTP status arrays. refine.py expects a first-run SDK archive with a spans array. Raw inputs are omitted to avoid disclosing private trace identifiers. The published fixtures let readers inspect the hypotheses, source case IDs, decisions, weights and limitations. The local review dashboard cannot deploy rules.
