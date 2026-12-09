# Held-out next-response evaluation

Synthetic BKT-like validation logs. No student pilot observations.

{'train': 72, 'test': 24} learners. Scored 864 predictions before feedback.
Held-out learner intercepts start at zero. The simulator uses a BKT-like learning mechanism.

| Model | Log-loss | Brier | ECE |
|---|---:|---:|---:|
| Concept Base Rate | 0.6734 | 0.2405 | 0.0578 |
| Pooled BKT | 0.5797 | 0.1979 | 0.0200 |
| EM-BKT | 0.5725 | 0.1945 | 0.0334 |
| PFA | 0.5927 | 0.2040 | 0.0282 |

![Held-out calibration by model](learner_calibration.svg)
