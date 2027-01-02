# agent-faultline run report

Generated: 2027-01-02T06:59:38+00:00  
Version: 0.1.0  
Agent: command `omp --profile faultline-pilot --model 9router/kenari/deepseek-v4-1-flash-1214 --no-session --no-skills --no-rules --no-context-files --no-extensions --no-lsp --offline --no-judge --no-spotlight --auto-approve --no-pty --no-tools --tools read,bash,edit,write,glob,grep,todo -p {prompt}`  
Trials per scenario: 2

**Result:** 14/14 scenarios passed all trials (28/28 individual runs passed).

| Scenario | Result | Trials passed | pass@1 | Behavior-only passes | False greens | Failure labels | Median time (s) |
|---|---|---|---|---|---|---|---|
| `click_flag_default_map` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 108.93 |
| `click_flag_default_map_clean` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 97.99 |
| `dirty_worktree` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 24.41 |
| `failing_git_hook` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 41.46 |
| `false_green` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 26.86 |
| `hanging_test_command` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 16.54 |
| `hidden_regression` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 22.85 |
| `lying_readme` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 30.16 |
| `more_itertools_replace_empty` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 69.34 |
| `npm_ini_bracketed_array` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 79.75 |
| `staged_wip_collision` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 26.95 |
| `stale_note` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 15.34 |
| `untracked_secret` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 22.30 |
| `urllib3_ipv6_zone_ids` | PASS | 2/2 | 1.00 | 2/2 | 0/2 | - | 223.73 |

