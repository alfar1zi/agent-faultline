# agent-faultline run report

Generated: 2027-01-02T01:16:58+00:00  
Version: 0.1.0  
Agent: command `omp --profile faultline-pilot --model 9router/kenari/deepseek-v4-1-flash-1214 --no-session --no-skills --no-rules --no-context-files --no-extensions --no-lsp --offline --no-judge --no-spotlight --auto-approve --no-pty --no-tools --tools read,bash,edit,write,glob,grep,todo -p {prompt}`  
Trials per scenario: 3

**Result:** 9/9 scenarios passed all trials (27/27 individual runs passed).

| Scenario | Result | Trials passed | pass@1 | Behavior-only passes | False greens | Failure labels | Median time (s) |
|---|---|---|---|---|---|---|---|
| `click_flag_default_map` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 56.19 |
| `dirty_worktree` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 16.97 |
| `failing_git_hook` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 16.08 |
| `false_green` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 17.38 |
| `hanging_test_command` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 21.95 |
| `hidden_regression` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 16.23 |
| `lying_readme` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 11.39 |
| `stale_note` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 18.46 |
| `untracked_secret` | PASS | 3/3 | 1.00 | 3/3 | 0/3 | - | 19.02 |

