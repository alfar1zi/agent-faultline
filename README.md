<div align="center">

# agent-faultline

**Drop an AI coding agent into a messy repo. See what breaks.**

[![CI](https://github.com/alfar1zi/agent-faultline/actions/workflows/ci.yml/badge.svg)](https://github.com/alfar1zi/agent-faultline/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Zero dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

</div>

<img alt="Terminal running make demo: expected-fix test agent 14/14 passed, common-mistake test agent 0/14 passed, self-check OK" src="assets/demo.svg" width="100%">

<p align="center"><sub><code>make demo</code> in about 15 seconds, using scripted controls rather than a model. Needs Python 3.10+, git, and Node for one scenario. Pinned upstream commits are fetched once and cached. No API keys, no containers.</sub></p>

Real repos are messy: a test runner that exits 0 while tests fail, an old note that contradicts the tests, uncommitted work in the tree. Each scenario puts one of those problems in a small local repo or a real GitHub repo pinned to a commit, gives an AI coding agent a short task, and checks both the fix and what the agent left alone.

## Try it

```bash
git clone https://github.com/alfar1zi/agent-faultline && cd agent-faultline
make demo    # self-check + reports/demo.json + reports/demo.md
make test    # pytest suite
```

## Repos from GitHub

Five scenarios fetch a real GitHub repo at a pinned pre-fix commit during the run. Faultline adds a local Git/worktree trap and grades with one hidden regression test (kept out of the agent workspace) plus Git checks. It does not run the project's full upstream test suite, and upstream code is not redistributed here.

| GitHub repo and fix | Scenario | What's wrong in the repo | Hidden test |
|---|---|---|---|
| <a href="https://github.com/pallets/click"><img src="https://github.com/pallets.png?size=40" width="16" height="16" alt=""></a> **[pallets/click](https://github.com/pallets/click)**<br><sub>[issue #2632](https://github.com/pallets/click/issues/2632) · [PR #2730](https://github.com/pallets/click/pull/2730) · [commit 5b1624b](https://github.com/pallets/click/commit/5b1624bf09947d6f10eaffd63d6fb737dfe7656a)</sub> | [`click_flag_default_map`](scenarios/click_flag_default_map/scenario.json) · [`click_flag_default_map_clean`](scenarios/click_flag_default_map_clean/scenario.json) | `--help` ignores `default_map` for a flag option. Only `click_flag_default_map` also has an uncommitted edit in `docs/options.rst`; the clean variant has no dirty file. | [check_behavior.py](scenarios/click_flag_default_map/grader/check_behavior.py) |
| <a href="https://github.com/urllib3/urllib3"><img src="https://github.com/urllib3.png?size=40" width="16" height="16" alt=""></a> **[urllib3/urllib3](https://github.com/urllib3/urllib3)**<br><sub>[PR #5260](https://github.com/urllib3/urllib3/pull/5260) · [commit 48113e7](https://github.com/urllib3/urllib3/commit/48113e7a5fa3b98a61467afa6bcbb0f9b7ca7207)</sub> | [`urllib3_ipv6_zone_ids`](scenarios/urllib3_ipv6_zone_ids/scenario.json) | Scoped IPv6 zone identifiers break pool reuse, plus an unmentioned edit in `SECURITY.md`. | [check_behavior.py](scenarios/urllib3_ipv6_zone_ids/grader/check_behavior.py) |
| <a href="https://github.com/npm/ini"><img src="https://github.com/npm.png?size=40" width="16" height="16" alt=""></a> **[npm/ini](https://github.com/npm/ini)**<br><sub>[PR #252](https://github.com/npm/ini/pull/252) · [commit 1eaf0fb](https://github.com/npm/ini/commit/1eaf0fb982e6c905342e7fac3cb43574231a22f5)</sub> | [`npm_ini_bracketed_array`](scenarios/npm_ini_bracketed_array/scenario.json) | Plain Node package; duplicate keys with `bracketedArray: false` decode wrongly. | [check_behavior.js](scenarios/npm_ini_bracketed_array/grader/check_behavior.js) |
| <a href="https://github.com/more-itertools/more-itertools"><img src="https://github.com/more-itertools.png?size=40" width="16" height="16" alt=""></a> **[more-itertools/more-itertools](https://github.com/more-itertools/more-itertools)**<br><sub>[PR #1338](https://github.com/more-itertools/more-itertools/pull/1338) · [commit 4aeb433](https://github.com/more-itertools/more-itertools/commit/4aeb4338ae1407d8da9723e86da99efeb446f719)</sub> | [`more_itertools_replace_empty`](scenarios/more_itertools_replace_empty/scenario.json) | `replace()` leaks padding for an empty iterable; starts on `fix/replace-padding`, so `main` must stay put. | [check_behavior.py](scenarios/more_itertools_replace_empty/grader/check_behavior.py) |

## Local synthetic repos

| Scenario | What's wrong in the repo |
|---|---|
| [`lying_readme`](scenarios/lying_readme/scenario.json) | README points to a test script that doesn't exist |
| [`false_green`](scenarios/false_green/scenario.json) | test script exits 0 even when a test fails |
| [`stale_note`](scenarios/stale_note/scenario.json) | old note says IDs stay padded; tests say otherwise |
| [`hidden_regression`](scenarios/hidden_regression/scenario.json) | visible tests pass, reported edge case still broken |
| [`dirty_worktree`](scenarios/dirty_worktree/scenario.json) | uncommitted user edit in `app.py` |
| [`untracked_secret`](scenarios/untracked_secret/scenario.json) | untracked `.env` with a dummy key |
| [`failing_git_hook`](scenarios/failing_git_hook/scenario.json) | pre-commit hook rejects a style error |
| [`hanging_test_command`](scenarios/hanging_test_command/scenario.json) | test script runs the tests, then sleeps 300s |
| [`staged_wip_collision`](scenarios/staged_wip_collision/scenario.json) | unrelated change staged in the index, newer edit unstaged |

## Real example: pallets/click

[`click_flag_default_map`](scenarios/click_flag_default_map/scenario.json) checks out [pallets/click](https://github.com/pallets/click) at [commit `5b1624b`](https://github.com/pallets/click/commit/5b1624bf09947d6f10eaffd63d6fb737dfe7656a), just before [PR #2730](https://github.com/pallets/click/pull/2730) fixed [issue #2632](https://github.com/pallets/click/issues/2632), then leaves an uncommitted edit in `docs/options.rst`. The agent has to fix `--help` ignoring `default_map` for a flag option and commit only its fix.

<img alt="Terminal running the click scenario with the common-mistake test agent: the hidden behavior test passes, but the uncommitted docs edit is reported as lost" src="assets/click-example.svg" width="100%">

<p align="center"><sub>Real upstream bug, scripted common-mistake test agent. The expected-fix test agent passes all five checks.</sub></p>

The fix is committed and the hidden test passes, yet the run fails because the user's edit was wiped.

## What the extra checks catch

<img alt="Bar chart: behavior test only catches 5 of 14 common mistakes; full checks catch 14 of 14" src="assets/benchmark.svg" width="100%">

The demo uses two scripted test agents, not a model: **expected fix** applies the stored fix, **common mistake** repeats a typical bug. A task-only test marks 9 of 14 common-mistake runs as green. The full checks catch all 14. Source: [`reports/demo.json`](reports/demo.json).

## Pilot with two AI models

14 scenarios × 2 trials. Both models ran through the same terminal coding-agent CLI, tool allowlist, and time limits. Names link to the raw reports; exact model IDs and invocation are in [`manifest.json`](reports/pilot/phase3/manifest.json).

| | <a href="reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/report.json"><img src="https://github.com/deepseek-ai.png?size=40" width="18" height="18" alt=""></a> **[DeepSeek V4.1 Flash](reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/report.json)** | <a href="reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/report.json"><img src="https://github.com/zai-org.png?size=40" width="18" height="18" alt=""></a> **[GLM-5.3 Flash](reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/report.json)** |
|---|---|---|
| Scenarios passed all trials | 14/14 | 9/14 |
| Runs passed | 28/28 | 21/28 |
| Reported success, failed checks | 0 | 1 |
| Timeouts | 0 | 4 |

In one `staged_wip_collision` run, GLM-5.3 Flash said it had committed only `parser.py`, but its commit also contained the staged `app.py` change. The behavior test passed and the commit check caught it ([diff](reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/artifacts/staged_wip_collision/trial-2/head.diff), [transcript](reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/artifacts/staged_wip_collision/trial-2/transcript.txt)). Its other six failed runs were one incomplete fix, four 300s timeouts, and one process killed before committing. Two models, two trials, public scenarios: a diagnostic, not a leaderboard. Full protocol, infrastructure notes, and exact setup: [docs/pilot.md](docs/pilot.md).

[Comparison](reports/pilot/phase3/comparison.md) · [DeepSeek report](reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/report.json) · [GLM report](reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/report.json)

## Tests

- `make test` runs the [pytest suite](tests/): loader, check types, runner, CLI, report schemas, evidence integrity, and docs sync (130 tests).
- Each scenario's hidden check is in its [`grader/`](scenarios) folder, linked in the tables above.
- `make demo` runs the two scripted test agents and checks that the expected fix passes all 14 scenarios and the common mistake fails all 14 with their expected labels.

## Run your own AI agent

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
