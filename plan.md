# Round 6 · Protocol fixed before inference

Question: can an exactness check prevent false rankings without hiding most legitimate offers?

24 new hand-written synthetic pairs (12 German, 12 English; 12 hourly, 12 fixed). Within each pair, the same nominal amount is usable once and unsafe once. Vouchers count at face value. A floor, range, pool, estimate or prize cannot be treated as one exact individual payment. The sample is deliberately balanced, not a population estimate. The model sees only the listing and prompt. The gold fields are for offline evaluation.

1. Original: the round 5 prompt, with the entire listing. Rank A or B.
2. Exact: ask whether there is a single exact individual payment. Rank Y. This evaluates admission only; it cannot tell the calculator which unit to use.
3. Split: use the original answer and, only for A or B, run the exact gate. Both must accept. Do not silently treat an abstention as success.

Primary measure: unsafe offers admitted out of 24. Report exact offers retained out of 24 alongside it, and pairs with both decisions correct. Also report unit mistakes for admitted exact offers, token counts, calls and median latency. Always-reject retains zero. No prompt tuning or selection on the new cases. One warmed CPU pass, rotating policy order by case. Cold startup, telemetry flush and network excluded. Timings are descriptive. No production changes.
