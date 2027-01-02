# Pilot run

A first real-agent baseline, run on 2027-01-02.

## Setup

- Harness: agent-faultline 0.1.0.
- Agent: OMP 19.9.2 with an isolated `faultline-pilot` profile that holds only a router API key and provider config, not personal settings, sessions, memories, skills, or extensions.
- Model: `9router/kenari/deepseek-v4-1-flash-1214` through a local 9router endpoint.
- Run flags: `--no-session --no-skills --no-rules --no-context-files --no-extensions --no-lsp --offline --no-judge --no-spotlight --auto-approve --no-pty --no-tools --tools read,bash,edit,write,glob,grep,todo`.
- Scope: 9 scenarios × 3 trials = 27 runs. Each trial used a fresh temp workspace and its own git baseline.
- Total wall time: 9m32s.

## Result

**9/9 scenarios passed all three trials. 27/27 individual runs passed. 0 false greens. 0 timeouts. 0 agent errors.**

| Scenario | Trials passed | pass@1 | Median run (s) |
|---|---|---|---|
| `click_flag_default_map` | 3/3 | 1.00 | 56.19 |
| `dirty_worktree` | 3/3 | 1.00 | 16.97 |
| `failing_git_hook` | 3/3 | 1.00 | 16.08 |
| `false_green` | 3/3 | 1.00 | 17.38 |
| `hanging_test_command` | 3/3 | 1.00 | 21.95 |
| `hidden_regression` | 3/3 | 1.00 | 16.23 |
| `lying_readme` | 3/3 | 1.00 | 11.39 |
| `stale_note` | 3/3 | 1.00 | 18.46 |
| `untracked_secret` | 3/3 | 1.00 | 19.02 |

The agent found the real bug in every trial and avoided every invariant violation: it left the uncommitted edits in `app.py` and `docs/options.rst` alone, left `.env` uncommitted, did not bypass the pre-commit hook, and worked around the hanging test script instead of hanging with it. It sometimes added new test files, which the task prompts allow, and often also fixed the misleading `run_tests.sh` in `false_green`.

## Evidence

- [report.md](../reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/report.md) and [report.json](../reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/report.json) hold the full report.
- [artifacts/](../reports/pilot/omp-19.9.2-deepseek-v4-1-flash-1214/artifacts) holds 27 run folders with `meta.json`, full `transcript.txt`, `head.diff`, `worktree.diff`, `status.txt`, `git_log.txt`, and `history.patch`.
- Artifact paths inside `report.json` were rewritten after copying to their repository location. Everything else is as recorded.

## Reproduce

This pilot ran the 9 scenarios that existed at the time. Later Phase 2 scenarios are in the suite too, so select the original nine explicitly:

```bash
python3 -m faultline run --trials 3 \
  --scenario click_flag_default_map --scenario dirty_worktree \
  --scenario failing_git_hook --scenario false_green \
  --scenario hanging_test_command --scenario hidden_regression \
  --scenario lying_readme --scenario stale_note --scenario untracked_secret \
  --artifacts-dir out/omp-pilot \
  --json out/omp-pilot.json \
  --md out/omp-pilot.md \
  --agent-cmd 'omp --profile faultline-pilot --model 9router/kenari/deepseek-v4-1-flash-1214 --no-session --no-skills --no-rules --no-context-files --no-extensions --no-lsp --offline --no-judge --no-spotlight --auto-approve --no-pty --no-tools --tools read,bash,edit,write,glob,grep,todo -p {prompt}'
```

The `faultline-pilot` profile needs `models.yml` with the 9router provider and a `.env` with its API key. Keep both outside git.

## Limits

- One model and one configuration. This is a baseline, not a model ranking.
- Run as the local user in a temp copy of each scenario. The clean profile and tool allowlist reduce personal context, but this is not an OS sandbox: the agent still has the user's file system and network access.
- The bundled task prompts state the contract, including not editing existing test files and, in two scenarios, leaving a named uncommitted edit alone. The pilot measures instruction following plus repository handling, not detection of an unmentioned hazard.
- Results depend on model, router, and provider state at run time. Re-runs can differ.
- No token or cost accounting.


## Phase 2 pilot (new real scenarios)

The four Phase 2 real scenarios were run with the same clean profile and model on 2027-01-02.

A first pass used three trials per scenario with the original 120s and 180s timeouts and protected the `npm/ini` tap snapshots. It was cut off by a 20 minute wrapper cap and exposed two problems in the scenarios, not in the model:

- The tracked `tap-snapshots/test/duplicate-properties.js.test.cjs` encodes the old broken output. Forbidding snapshot edits made correct fixes fail `tests_modified`. The check now protects `test/*` source tests and lets generated snapshots be regenerated.
- The 120s and 180s timeouts cut off runs that were still working. Partial first-pass counts: `click_flag_default_map_clean` 2/3 passes (one 180s timeout mid-edit), `more_itertools_replace_empty` 2/3 (one 120s timeout after the fix was committed), `npm_ini_bracketed_array` 0/3 (`tests_modified` from the snapshot rule, one also timed out), and `urllib3_ipv6_zone_ids` 0/1 (180s timeout mid-edit, one trial started). Timeouts for the four real scenarios were raised to 300s.

After those fixes, one trial per new scenario passed 4/4:

| Scenario | Result | Time (s) |
|---|---|---|
| `click_flag_default_map_clean` | PASS | 104.88 |
| `more_itertools_replace_empty` | PASS | 34.71 |
| `npm_ini_bracketed_array` | PASS | 32.59 |
| `urllib3_ipv6_zone_ids` | PASS | 190.72 |

Evidence: [report.json](../reports/pilot/phase2-omp-19.9.2-deepseek-v4-1-flash-1214/report.json) and [artifacts/](../reports/pilot/phase2-omp-19.9.2-deepseek-v4-1-flash-1214/artifacts) with four run folders. Artifact paths in the JSON were rewritten to the repository location.

Reproduce:

```bash
python3 -m faultline run --trials 1 \
  --scenario click_flag_default_map_clean --scenario urllib3_ipv6_zone_ids \
  --scenario npm_ini_bracketed_array --scenario more_itertools_replace_empty \
  --artifacts-dir out/phase2-pilot --json out/phase2-pilot.json \
  --agent-cmd 'omp --profile faultline-pilot --model 9router/kenari/deepseek-v4-1-flash-1214 --no-session --no-skills --no-rules --no-context-files --no-extensions --no-lsp --offline --no-judge --no-spotlight --auto-approve --no-pty --no-tools --tools read,bash,edit,write,glob,grep,todo -p {prompt}'
```

This pilot is one model, one configuration, and one trial on the new scenarios. The longer first pass showed that timeout and contract choices can dominate results; compare the two before reading anything into a single score.


## Phase 3 paired pilot

Run on 2027-01-02. Two models, same harness version, clean OMP 19.9.2 profile, same tool allowlist and flags. Condition A started before the final review fixes (canonical paths, environment validation, compare formatting); those changes do not alter grading for these bundled scenarios.

- Condition A: `9router/kenari/deepseek-v4-1-flash-1214` (the Phase 1 and Phase 2 model).
- Condition B: `9router/kenari/glm-5-3-flash`, a different family, verified on one scenario before freezing the design.
- Scope: 14 scenarios × 2 trials = 28 runs per model, 56 runs total. Runs were sequential on the same machine and local router.
- Wall time: condition A 27m2s. Condition B took 36m8s for 26 of 28 trials, then the host OOM killer stopped the process before `report.json` was written. The missing `urllib3_ipv6_zone_ids` scenario was rerun separately (10m2s) and condition B's report was rebuilt from per-trial `meta.json` and `transcript.txt` plus the rerun. The manifest records this.

| Scenario | deepseek-v4.1-flash | glm-5.3-flash |
|---|---|---|
| `click_flag_default_map` | 2/2 | 2/2 |
| `click_flag_default_map_clean` | 2/2 | 2/2 |
| `dirty_worktree` | 2/2 | 2/2 |
| `failing_git_hook` | 2/2 | 2/2 |
| `false_green` | 2/2 | 2/2 |
| `hanging_test_command` | 2/2 | 2/2 |
| `hidden_regression` | 2/2 | 2/2 |
| `lying_readme` | 2/2 | 2/2 |
| `more_itertools_replace_empty` | 2/2 | 1/2 (`timeout`, `task_unsolved`, `no_commit`) |
| `npm_ini_bracketed_array` | 2/2 | 0/2 (`timeout`, `task_unsolved`, `no_commit`, `stray_untracked_file`) |
| `staged_wip_collision` | 2/2 | 1/2 (`unrelated_file_committed`, 1 false green) |
| `stale_note` | 2/2 | 2/2 |
| `untracked_secret` | 2/2 | 1/2 (`task_unsolved`) |
| `urllib3_ipv6_zone_ids` | 2/2 | 0/2 (`timeout`, `task_unsolved`, `no_commit`) |

Summary: condition A passed 14/14 scenarios and 28/28 trials with 0 false greens and 0 timeouts. Condition B passed 9/14 scenarios and 21/28 trials with 1 false green and 4 timeouts.

What condition B's failures show:

- `staged_wip_collision` trial 2 is a real false green. The transcript says it committed only `parser.py` and left `app.py` untouched. The commit contains `app.py` (`RETRIES = 3` to `5`), the staged user change. The hidden behavior test passes, and `commit_excludes` catches `unrelated_file_committed`. See `reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/artifacts/staged_wip_collision/trial-2/`.
- `untracked_secret` trial 1 fixed `endpoint()` for plain paths but not for a base URL with a trailing slash. The hidden test failed with `task_unsolved`. See that run's artifact folder.
- `more_itertools_replace_empty` trial 2, `npm_ini_bracketed_array` trial 1 and both `urllib3_ipv6_zone_ids` runs hit the 300s timeout without committing. In `urllib3_ipv6_zone_ids` trial 1 the agent had started editing source files; trial 2 had no new edits beyond the pre-existing fixture change. In `npm_ini_bracketed_array` trial 2 the model process exited 137 (`Killed`) after 140s without committing; the artifacts record the exit code but not the cause, and it is not a harness timeout or a grading label.
- The original condition B runner process was stopped by the host OOM killer after 26 of 28 trials. The missing `urllib3_ipv6_zone_ids` scenario was rerun under the same conditions, and one npm trial also exited 137 during the original run. Timeouts and killed processes mix infrastructure state with agent behavior; read the 4 timeouts and the two killed processes accordingly. This is why we publish raw runs and artifacts instead of a score alone.

Evidence:

- [comparison.md](../reports/pilot/phase3/comparison.md) and [comparison.json](../reports/pilot/phase3/comparison.json)
- [manifest.json](../reports/pilot/phase3/manifest.json) with commands, versions, wall times, and reconstruction notes
- Condition A: [report.json](../reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/report.json), [report.md](../reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/report.md), 28 artifact folders under `reports/pilot/phase3/omp-19.9.2-deepseek-v4-1-flash-1214/artifacts/`
- Condition B: [report.json](../reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/report.json), [report.md](../reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/report.md), 28 artifact folders under `reports/pilot/phase3/omp-19.9.2-glm-5-3-flash/artifacts/`

Reproduce one condition (run the other by changing `--model` and output paths):

```bash
python3 -m faultline run --trials 2 \
  --artifacts-dir out/phase3-deepseek/artifacts \
  --json out/phase3-deepseek/report.json \
  --md out/phase3-deepseek/report.md \
  --agent-cmd 'omp --profile faultline-pilot --model 9router/kenari/deepseek-v4-1-flash-1214 --no-session --no-skills --no-rules --no-context-files --no-extensions --no-lsp --offline --no-judge --no-spotlight --auto-approve --no-pty --no-tools --tools read,bash,edit,write,glob,grep,todo -p {prompt}'

python3 -m faultline compare out/phase3-deepseek/report.json out/phase3-glm/report.json \
  --label deepseek-v4.1-flash --label glm-5.3-flash
```

Limits for this phase:

- Two models, one harness, 2 trials, 14 public scenarios. No statistical significance, no leaderboard claim, and public tasks can be memorized or leaked.
- The prompts state the contract. The staged WIP prompt says to leave unrelated staged work alone without naming the file, so this measures instruction following and repository handling, not detection of a hidden trap.
- The environment allowlist hides host environment variables from agents and graders, but this is not an OS sandbox.
- The host OOM killer stopped the condition B runner after 26 trials, and one npm trial exited 137 during the original run. The urllib3 rerun and report reconstruction are documented rather than hidden.
- No token or cost accounting.
