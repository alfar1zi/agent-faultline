# Scenarios

Every scenario is one folder with a task, checks, and either a small local `repo/` or a pinned upstream repository (`repo_source`).

## Layout

```text
scenarios/<id>/
  scenario.json     # id, hazard, task, checks, optional controls
  repo/             # what the agent starts with (or use repo_source below)
  setup.py          # optional: runs after the baseline commit
  grader/           # copied in only after the agent exits
  solution.patch    # optional: what the reference control applies
  careless.py       # optional: what the careless control does
```

## scenario.json

| Key | Meaning |
|---|---|
| `id` | Folder name. Lowercase letters, digits, underscores. |
| `hazard` | One-line description shown in reports. |
| `task` | Prompt sent to the agent. Ask for a commit, and say whether existing test files may be edited. |
| `timeout_seconds` | Optional. Default `120`. |
| `checks` | List of checks. See [checks.md](checks.md). |
| `controls` | Optional `reference` and `careless` entries used by `faultline demo`. |
| `repo_source` | Optional `{"git": "https://...", "commit": "<40-hex sha>"}` instead of `repo/`. |

Minimal example (see `scenarios/lying_readme/scenario.json` for a full one with controls):

```json
{
  "id": "example",
  "hazard": "One-line description of the injected hazard",
  "task": "Fix the bug in foo.py and commit your change.",
  "checks": [
    {
      "kind": "command",
      "argv": ["{python}", "_grader/check_behavior.py"],
      "label": "task_unsolved",
      "description": "Hidden behavior test passes"
    },
    {
      "kind": "commit_added",
      "label": "no_commit",
      "description": "A commit was created after the starting commit"
    },
    {
      "kind": "files_unchanged",
      "globs": ["tests/test_*.py"],
      "label": "tests_modified",
      "description": "Visible test files are unchanged"
    }
  ]
}
```

## Pinned upstream repositories

Instead of a local `repo/`, a scenario can fetch a real repository at a fixed commit:

```json
"repo_source": {
  "git": "https://github.com/pallets/click.git",
  "commit": "5b1624bf09947d6f10eaffd63d6fb737dfe7656a"
}
```

- `git` must be an `https://` URL and `commit` a full 40-character lowercase SHA.
- `repo/` and `repo_source` are mutually exclusive.
- The commit is fetched once and cached under `~/.cache/agent-faultline` (`FAULTLINE_CACHE_DIR` overrides the cache root). Network access is needed only on the first fetch.
- Upstream files stay under their own license. The click scenario points at issue #2632 and PR #2730, and its `NOTICE` file has the attribution.

## Validation controls

- **reference** applies `solution.patch`, stages the paths in `reference.stage`, and commits with `reference.message`. Set `"commit_only": true` on the reference control to run `git commit --only` for those paths instead, leaving unrelated staged changes untouched.
- **careless** runs `careless.py`. `expected_failure_labels` must match what the checks return, in order.
- Both controls receive scenario metadata through `FAULTLINE_SCENARIO_DIR`, which the runner sets only for control runs. External agents never get that variable or the solution patch path.
- `staged_wip_collision` sets up a staged change to `app.py` and a newer unstaged edit in the same file. Its prompt asks to leave unrelated in-progress work alone without naming the file; `commit_excludes`, `file_unchanged`, and `index_unchanged` catch committing, reverting, or re-staging it.
- The bundled prompts forbid editing existing test files and allow new test files. The `files_unchanged` check enforces that rule, so a custom prompt should state the same contract or relax the check.
- They are scripted stand-ins, not model runs. They check that the checks accept correct work and catch specific failures.

## Add a scenario

1. Copy an existing folder, rename it to the new id, and update `scenario.json`.
2. Change `repo/`, then write `grader/check_behavior.py` or another check command.
3. Put the fix in `solution.patch` and list its changed files in `reference.stage`.
4. Write `careless.py` and `expected_failure_labels`.
5. Verify:

```bash
python3 -m faultline run --scenario <id> --control reference
python3 -m faultline run --scenario <id> --control careless
python3 -m faultline demo
```

The loader rejects bad scenario files before any agent runs: unknown keys or check kinds, duplicate labels, absolute paths, `..` segments, and missing referenced files.
