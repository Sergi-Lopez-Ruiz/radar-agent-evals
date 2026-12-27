# Hindsight · Second investigation

The two Codex requests received the previous report, including both rejected proposals and specific regressions. Codex selected German hourly rates and requested three historical cases. I read review_evidence inputs and outputs in Sentry Agent Activity through the signed-in browser. The API path remains unverified. Only the synthetic observations are archived. The prompt received the observations joined to archived scores and labels. No new traces were uploaded.

R7-06 admitted a range of 20–28 €/h. R7-31 caught a minimum. R7-35 admitted an exact hourly payment next to a shift time. Their top-two logit gaps were 2.68, 2.38 and 2.69.

Twenty new pairs were committed before requesting changes. The sample targets German hourly pay and includes English controls. Both alternatives were frozen before inference. The [original criteria](../round8/PLAN.md) apply unchanged. Each text received one original and one revised Qwen call. The filters reuse original predictions. Both proposed changes were scored separately.

| Method | Unsafe ranked /20 | Correctly priced /20 | Wrong unit | Reviews | Advance to more testing |
| --- | ---: | ---: | ---: | ---: | --- |
| R7 baseline | 15 | 14 | 5 | 3 | Reference |
| R8 filter replay | 6 | 10 | 5 | 16 | No |
| R9 prompt | 14 | 16 | 2 | 3 | Yes |
| R9 filter | 11 | 14 | 5 | 7 | Yes |

The new filter caught four additional unsafe offers relative to baseline. All four extra reviews were useful here. It still admitted a common German formulation in T01-u and missed shared pay in T12-u. Against the broader R8 filter, it recovered four correct listings but admitted five more unsafe ones on net. On the previous sample it resolved both known expense regressions but allowed eight more unsafe listings than the old filter. That replay is development evidence.

The prompt fixed four units, broke one (T04-e) and withheld a correct fixed fee (T16-e). Local tokens increased from 2,753 to 5,753. Codex reported 21,629 input and 394 output tokens across two requests. No controlled comparison isolates the effect of memory. Nothing is approved or installed.

## Run locally from the repository root

    python round9/compare.py
    python -m unittest discover -s round9

For fresh inference with the model from the parent README use a new output file.

    python round8/lab.py --model ../model --sample round9/blind.psv --proposal round9/proposal.json --results ../rerun9.json

The next_trial.py script records how the two requests were made. The archived paths are already occupied. Use compare.py for offline review.
