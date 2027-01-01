## Table 1: the three models (healthy run)

| Model | Contracts | Accuracy | Cache hit rate | Median latency (s) | Slowest (s) | Cost per contract ($) | Cost per 1,000 contracts ($) | Errors |
|---|---|---|---|---|---|---|---|---|
| haiku_4_5 | 20 | 100.0% | 93.3% | 0.867 | 2.239 | 0.00116 | 1.16 | 0 |
| haiku_5_5 | 20 | 99.0% | 93.1% | 0.996 | 1.633 | 0.00019 | 0.19 | 0 |
| sonnet_5_6 | 20 | 100.0% | 93.1% | 1.155 | 1.43 | 0.00283 | 2.83 | 0 |

## Table 2: healthy against each fault

| Run | Model | Contracts | Cache-write tokens per call | Cache-read tokens per call | Cost per call ($) | Cost vs healthy, same model | Accuracy |
|---|---|---|---|---|---|---|---|
| healthy | haiku_4_5 | 20 | 246 | 4677 | 0.00116 | 1.00x | 100.0% |
| healthy | haiku_5_5 | 20 | 322 | 6112 | 0.00019 | 1.00x | 99.0% |
| healthy | sonnet_5_6 | 20 | 324 | 6158 | 0.00283 | 1.00x | 100.0% |
| fault-below_minimum | haiku_4_5 | 5 | 0 | 0 | 0.00261 | 2.25x | 100.0% |
| fault-below_minimum | haiku_5_5 | 5 | 571 | 2286 | 0.00022 | 1.18x | 100.0% |
| fault-no_breakpoint | haiku_4_5 | 5 | 0 | 0 | 0.00534 | 4.62x | 100.0% |
| fault-timestamp_first | haiku_4_5 | 5 | 4940 | 0 | 0.00660 | 5.71x | 100.0% |
