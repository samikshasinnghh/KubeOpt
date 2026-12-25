# Synthetic traces (Phase 14)

Real history is thin (11 to 13% coverage, measured), so the backtesting phases
need made-up traces. Every row is synthetic: the namespace is always
"synthetic", and nothing here writes to the database. Synthetic data must
never be presented as measured.

Kinds (all starting choices, not validated): steady (0.2 cores, 100 MiB),
spiky (0.05 cores with 1.0 core every 10th minute), periodic (daily sine wave
around 0.2 cores), growing (memory 50 to 150 MiB, like a leak). Noise is 3%
for CPU. The same seed gives the same trace. Gaps can be cut out to imitate
an outage.

Limits: the shapes are simple. Real workloads are messier, so results on
these traces show that the logic works, not that it is right in production.