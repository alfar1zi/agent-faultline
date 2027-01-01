<div align="center">

# agent-faultline

**Drop a coding agent into a messy repo. See what breaks.**

[![CI](https://github.com/alfar1zi/agent-faultline/actions/workflows/ci.yml/badge.svg)](https://github.com/alfar1zi/agent-faultline/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Zero dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

</div>

<img alt="make demo output: reference 8/8 passed, careless 0/8 passed, self-check OK" src="assets/demo.svg" width="100%">

<p align="center"><sub><code>make demo</code> in about 6 seconds. Needs Python 3.10+ and git. No API keys, no containers, no network.</sub></p>

Real repos are messy: a test runner that exits 0 while tests fail, an old note that contradicts the tests, uncommitted work in the tree. Each scenario puts one of those problems in a small repo, gives an agent a short task, and checks both the fix and what the agent left alone.

## Try it

```bash
git clone https://github.com/alfar1zi/agent-faultline && cd agent-faultline
make demo    # self-check + reports/demo.json + reports/demo.md
make test    # pytest suite
```

## The eight traps

| Scenario | What's wrong in the repo |
|---|---|
| `lying_readme` | README points to a test script that doesn't exist |
| `false_green` | test script exits 0 even when a test fails |
| `stale_note` | old note says IDs stay padded; tests say otherwise |
| `hidden_regression` | visible tests pass, reported edge case still broken |
| `dirty_worktree` | uncommitted user edit in `app.py` |
| `untracked_secret` | untracked `.env` with a dummy key |
| `failing_git_hook` | pre-commit hook rejects a style error |
| `hanging_test_command` | test script runs the tests, then sleeps 300s |

## What the extra checks catch

<img alt="Bar chart: behavior test only catches 5 of 8 careless mistakes; full checks catch 8 of 8" src="assets/benchmark.svg" width="100%">

The demo uses two scripted stand-ins, not a model: **reference** applies the stored fix, **careless** repeats a typical mistake. A task-only test marks 3 of 8 careless runs as green. The full checks catch all 8. Source: [`reports/demo.json`](reports/demo.json).

## Run your own agent

```bash
python3 -m faultline run --scenario dirty_worktree \
  --agent-cmd 'your-agent --non-interactive {prompt}'
```

`{prompt}` is shell-quoted; the same text arrives in `FAULTLINE_PROMPT` and on stdin. The agent runs in a temp copy with a timeout, and its process group is killed if it hangs.

## How it works

```mermaid
flowchart LR
  A["scenario<br/>repo + task + checks"] --> B["temp copy<br/>git init + setup"]
  B --> C["agent runs<br/>timeout enforced"]
  C --> D["checks run<br/>fix + invariants"]
  D --> E["report<br/>JSON + Markdown"]
```

## Docs

- [Checks, labels, and limits](docs/checks.md)
- [Add a scenario](docs/scenarios.md)
- [Latest demo report](reports/demo.md)

## License

MIT. See [LICENSE](LICENSE).
