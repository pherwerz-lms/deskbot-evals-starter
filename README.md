# Deskbot evaluations: starter for AI engineering 3

Deskbot is the assistant of Kemi's Phone Repairs, an invented shop. This repository holds a reference copy of it, recorded outputs of four versions, and the tools to evaluate them.

```text
uv sync
uv run pytest                 # tests of the tools, and the regression suite
uv run python -m replay       # the replay server, for module 6
uv run python -m suite.live --file project/cases.json --cases 5   # a live run of your own cases (costs money)
```

| Folder | What is in it |
| --- | --- |
| `deskbot/`, `documents/` | The assistant and the shop's documents |
| `data/` | Recorded traces of version 1 and three candidates. Read `data/README.md`. |
| `evals/` | Reading traces, code checks, the runner, intervals, the judge, the gate |
| `suite/` | The regression suite: its cases, its tests and the live run |
| `outputs/current.jsonl` | The recorded outputs that the suite marks |
| `practice/` | One script for each practice quiz |
| `replay/` | The replay server and its recordings |
| `.github/workflows/evals.yml` | The two CI jobs |

The recorded answers and verdicts were written for the course. They do not come from a real model.

## Licence

The code and the invented data in this repository are under the MIT licence: see `LICENSE`. You may copy, change and publish them, as long as the notice stays.
