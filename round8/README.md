# Hindsight · When a better filter still fails the test

Codex chose a failure to investigate from 88 historical decisions, without receiving their listing text. It requested three Sentry traces. In Agent Activity we read the review_evidence inputs and outputs through an authenticated browser and transcribed them into observations.json. research.py checks them against the archived cases, then joins the gold labels, routing decisions and logits. The first run used this browser bridge. The optional API implementation was tested with simulated responses only.

| Case | Top-two logit gap | Qwen | Review evidence | Consequence |
| --- | ---: | --- | --- | --- |
| R7-02 | 4.07 | B | none | A range of EUR 32–45 was admitted |
| R7-28 | 4.03 | B | pays from | The lower bound was intercepted |
| R7-46 | 4.27 | B | none | An exact EUR 39 per hour was admitted |

All three margins were similar. A threshold on these three margins cannot separate both uncertain rates from the exact one with a **safety margin established on unseen cases**. Three examples alone cannot validate calibration.

## A decision with consequences

Codex proposed changing the system prompt and, separately, flagging 16 literal patterns. The evaluator kept the R7 guard in every route. Twenty new synthetic pairs were reserved before requesting changes. The test cases were withheld from both model requests. See [the criteria](PLAN.md) and [the alternatives](proposal.json).

| Method | Unsafe ranked /20 | Correctly priced /20 | Wrong unit | Reviews |
| --- | ---: | ---: | ---: | ---: |
| R7 with exceptions | 18 | 17 | 2 | 0 |
| New prompt | 18 | 16 | 3 | 0 |
| Extra patterns | 8 | 15 | 2 | 12 |

Neither advanced. The prompt cost 3,576 local tokens vs 2,616 and introduced an unsafe rank on T20-u. Patterns intercepted ten unsafe offers but diverted two correct ones. T05-e triggered on a reimbursement cap, undoing the earlier exception. T09-e triggered on the budget for tools. Review effort matters when the goal is saving human time.

The two ChatGPT-authenticated Codex CLI requests reported 20,552 input and 319 output tokens in total. These include CLI overhead. They do not measure subscription percentage. The local model ran 80 times. No telemetry was sent for the fresh evaluation.

## Audit from the repository root

    python round8/hindsight.py
    python round8/lab.py
    python -m unittest discover -s round8

Use the parent model setup to repeat local inference in a new file.

    python round8/lab.py --model ../model --results ../replay.json

The replay checks input digests and winning logits, then reconstructs decisions by the fixed shuffled order. It cannot certify provenance. No credentials are needed for replay.

## Optional new investigation

Only use synthetic fixtures from this project. The tool has no scheduler or deployment step. A live run uses a ChatGPT-authenticated Codex CLI, local model, and a private JSON object mapping historical IDs to trace IDs. Set SENTRY_ORG, SENTRY_PROJECT_ID and SENTRY_AUTH_TOKEN privately for the [Explore API](https://docs.sentry.io/api/explore/query-explore-events-in-table-format/) with org:read. Use an isolated test organization. Never commit credentials or the mapping.

    python round8/hindsight.py --live ../new-run --map ../private-map.json --model ../model

This issues three scoped GETs for recent tool spans. Expired traces, missing indexed fields, mismatched data or missing credentials stop the run. There is no silent fallback to an archive. The live API path still needs verification against a configured organization. Codex receives only the compact index, validated synthetic excerpts and a prior report across two calls. CLI runs use an empty working directory and read-only sandbox. Proposals are data. The harness executes only fixed code and compares both alternatives. These controls do not provide OS-level separation of readable files.

The previous experiment defaults to this folder. Pass --previous with a completed private run to reuse its findings. Subsequent runs on these 40 cases are regression tests because the report includes examples of failures. Reserve fresh independent data before drawing a new conclusion. Any permanent change requires explicit human review.
