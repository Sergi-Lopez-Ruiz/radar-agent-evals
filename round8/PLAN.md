# Round 8 · One on-demand investigation

After selecting the topic and before requesting alternatives, reserve 20 synthetic pairs (10 EN hourly, 4 DE hourly, 6 fixed). The second Codex request receives three checked observations and no evaluation cases. Labels are author-written. This is a targeted stress test. It is not a random sample or an external blind trial.

Compare the latest R7 guard including its expense exceptions on the original Qwen prompt against two separate changes: a replacement prompt, or an extra literal review filter after ranking. Evaluate both on every pair. No combining or tuning after seeing scores. Use the same Qwen model. Reuse original scores for the filter. Review and hold both remove an offer from ranking.

An alternative merits a larger trial only if it strictly reduces unsafe ranks, preserves at least as many correctly priced safe offers, increases neither wrong units nor the number of reviews by more than permitted (zero extra wrong units, at most four extra reviews), and introduces zero new unsafe admissions on formerly protected examples. Report individual regressions even if net counts improve. Never install anything.

Budget per investigation: two Codex requests of at most 12,500 prompt characters each, 150 seconds per process, three evidence lookups, two proposals, 80 local classifications. CLI token usage measured after completion. No billing cap implied.
