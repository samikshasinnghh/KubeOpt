# Historical replay (Phase 15)

Replay cuts a trace in two. The recommender sees only the history before the
cut. The recommended numbers are then checked against the future after it.
Several cut points (50%, 65% and 80% of the time span) are used so that one
lucky cut cannot decide the result. Every strategy from Phase 13 is replayed.

Measures (starting choices, not validated):

- cpu_shortfall_share: share of future minutes with CPU above the recommended
  request. CPU shortage slows a workload down.
- memory_shortfall: 1.0 if the future memory peak went above the recommended
  request. That is an out-of-memory risk.
- cpu_change_cores and memory_change_mib: recommended minus current request.
  Negative means a smaller request (a saving).

The recommended numbers are evaluated, not the actions. Actions are "wait"
when coverage is under 50%, so they would hide every result.

Limits:

- The tests use synthetic traces. They show the logic works, not that the
  settings are right in production.
- Real history is too thin to replay (11 to 13% coverage, measured on
  2026-12-25).
- A shortfall share counts minutes, not how far usage went above the request.
  The one-minute sampling still hides short bursts.
- Spiky CPU exceeds the request in about a tenth of minutes even with the peak
  floor, because the floor is 80% of the highest sample and the spikes are higher.