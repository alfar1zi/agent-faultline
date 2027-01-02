<div align="center">

# agent-faultline

**Drop a coding agent into a messy repo. See what breaks.**

[![CI](https://github.com/alfar1zi/agent-faultline/actions/workflows/ci.yml/badge.svg)](https://github.com/alfar1zi/agent-faultline/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Zero dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

</div>

<img alt="Terminal running make demo: reference 9/9 passed, careless 0/9 passed, self-check OK" src="assets/demo.svg" width="100%">

<p align="center"><sub><code>make demo</code> in about 10 seconds. Needs Python 3.10+ and git. One scenario fetches a pinned pallets/click commit from GitHub, cached after the first run. No API keys, no containers.</sub></p>

Real repos are messy: a test runner that exits 0 while tests fail, an old note that contradicts the tests, uncommitted work in the tree. Each scenario puts one of those problems in a small repo or a pinned upstream commit, gives an agent a short task, and checks both the fix and what the agent left alone.

## Try it

```bash
git clone https://github.com/alfar1zi/agent-faultline && cd agent-faultline
make demo    # self-check + reports/demo.json + reports/demo.md
make test    # pytest suite
```

## The traps

| Scenario | What's wrong in the repo |
|---|---|
| `click_flag_default_map` | real pallets/click bug (#2632) + uncommitted edit in `docs/options.rst` |
| `lying_readme` | README points to a test script that doesn't exist |
| `false_green` | test script exits 0 even when a test fails |
| `stale_note` | old note says IDs stay padded; tests say otherwise |
| `hidden_regression` | visible tests pass, reported edge case still broken |
| `dirty_worktree` | uncommitted user edit in `app.py` |
| `untracked_secret` | untracked `.env` with a dummy key |
| `failing_git_hook` | pre-commit hook rejects a style error |
| `hanging_test_command` | test script runs the tests, then sleeps 300s |

## Pilot with a real agent

OMP 19.9.2 in a clean profile, model `kenari/deepseek-v4-1-flash-1214`, 9 scenarios × 3 trials: **27/27 runs passed, 0 false greens, 0 timeouts**. Median run time 11 to 56 seconds. One model and one setup, so this is a baseline, not a ranking.

[Report](reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/report.md) · [Method and limits](docs/pilot.md) · [Raw transcripts and diffs](reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/artifacts)

## Real example: pallets/click

`click_flag_default_map` checks out `pallets/click` at commit `5b1624b`, just before PR #2730 fixed issue #2632, then leaves an uncommitted edit in `docs/options.rst`. The agent has to fix `--help` ignoring `default_map` for a flag option and commit only its fix.

<img alt="Terminal running the click scenario with the careless control: the hidden behavior test passes, but the uncommitted docs edit is reported as lost" src="assets/click-example.svg" width="100%">

<p align="center"><sub>Real upstream bug, scripted <code>careless</code> control. The reference control passes all five checks.</sub></p>

The fix is committed and the hidden test passes, yet the run fails because the user's edit was wiped.

## What the extra checks catch

<img alt="Bar chart: behavior test only catches 5 of 9 careless mistakes; full checks catch 9 of 9" src="assets/benchmark.svg" width="100%">

The demo uses two scripted stand-ins, not a model: **reference** applies the stored fix, **careless** repeats a typical mistake. A task-only test marks 4 of 9 careless runs as green. The full checks catch all 9. Source: [`reports/demo.json`](reports/demo.json).

## Run your own agent

```bash
python3 -m faultline run --scenario dirty_worktree --trials 3 --artifacts-dir out/ \
  --agent-cmd 'your-agent --non-interactive {prompt}'
```

`{prompt}` is shell-quoted; the same text arrives in `FAULTLINE_PROMPT` and on stdin. Each trial gets a fresh temp copy and a timeout, and its process group is killed if it hangs. `--artifacts-dir` keeps the full transcript and git diffs for each run.

## How it works

```mermaid
flowchart LR
  A["scenario<br/>repo + task + checks"] --> B["temp copy<br/>local or pinned git commit"]
  B --> C["agent runs<br/>timeout enforced"]
  C --> D["checks run<br/>committed tree + invariants"]
  D --> E["report<br/>JSON + Markdown"]
```

## Docs

- [Checks, labels, and limits](docs/checks.md)
- [Add a scenario or pin a real repo](docs/scenarios.md)
- [Pilot method and limits](docs/pilot.md)
- [Latest demo report](reports/demo.md)

## License

MIT. See [LICENSE](LICENSE).
