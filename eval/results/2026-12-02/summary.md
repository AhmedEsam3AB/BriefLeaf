# Evaluation results

- Agent model: `nvidia/nemotron-3.5-super-vl:free`
- Judge model: `baidu/ernie-5.5-flash-preview:free`
- Code: commit `30460d9`
- Cases: 10, one run per case per mode

| Mode | Pass rate | Errors | Avg sources | Avg % sources in window | Avg URLs cited | Avg drafts | Avg searches | Avg time (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| with_check | 4/10 (40%) | 0 | 9.6 | 100.0 | 6.8 | 1.5 | 5.1 | 247.6 |
| without_check | 4/10 (40%) | 0 | 11.6 | 100.0 | 6.7 | 1.0 | 5.3 | 75.9 |

## Per case

| Case | Kind | with_check | without_check |
| --- | --- | --- | --- |
| boeing | company | pass | pass |
| tesla | company | fail: grounded | pass |
| nike | company | pass | fail: grounded |
| starbucks | company | fail: grounded | fail: grounded |
| ryanair | company | fail: grounded | fail: grounded |
| openai | company | fail: grounded | fail: grounded |
| nintendo | company | pass | pass |
| eu-ai-act | issue | pass | fail: grounded |
| apple-one-day | narrow_window | fail: grounded | fail: grounded, in_window |
| fictional-recall | no_coverage | fail: grounded | pass |

Pass = the run finished and the judge said yes to all five checks: on_topic, grounded, in_window, covers_main_stories, neutral. Full reports, sources and the judge's reasons are in `runs.jsonl`.
