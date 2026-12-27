# Evaluation run `study_1`

The question of the study: should a robot keep **one** tree when the table changes, or ask
the LLM for a **new** tree every time? This run gives every command of the
`study` set to the three modes, 5 round(s), and checks every
tree on the 10 versions of its table (`evaluation/study_set.py`).



| | |
|---|---|
| State | not complete: 432 of 2160 jobs |
| LLM calls | 500 |
| API errors in `errors.log` | 0 |
| Started | 2026-12-27T11:52:41 at commit `a926404aec` |
| Model asked for | `gpt-6-luna`, reasoning effort `medium` (creator) and `medium` (judge) |
| Model the API reported | `gpt-6-luna` |
| Resumed | 0 time(s) |

Continue a stopped run with `python -m evaluation.run --name study_1 --resume`.
Make the CSV files and the summary again with `python -m evaluation.summary study_1`.

## Files

| File | What it holds |
|---|---|
| `README.md` | this page |
| `settings.json` | date, git commit, model asked for and model the API reported, efforts, limits, rounds, prices, package versions, and the sha256 of every prompt and study file (a resume is refused when one differs) |
| `summary.md` | the metrics as tables, for people |
| `summary.csv` | the same numbers, for a program |
| `runs.csv` | one line for every tree on every table: round, way, command, scene, level, version, change, tree_status, table_right, outcome, job_folder; for the judge mode also attempt and is_final (the metrics use only is_final lines) |
| `llm_calls.csv` | one line for every LLM call: round, mode, command, version, attempt, role (creator or judge), input, cached input, output and reasoning tokens, seconds, model asked for, model reported, time |
| `errors.log` | API errors; each failed job was tried again up to 3 times, and `--resume` tries it once more |
| `prompts/` | every exact system prompt, each once: `creator_<sha>.txt`, `judge_<sha>.txt`. A call's folder has `system_prompt.ref` naming its file |
| `tables/` | the object list of every version of every scene in the set, exactly as the LLM sees it, for example `scene1_version_03.txt` |
| `jobs/<mode>/round_<n>/command_<c>/` | one job of the Static creator, or of the Static creator & Dynamic judge |
| `jobs/dynamic_creator/round_<n>/command_<c>/version_<vv>/` | one job of the Dynamic creator, for one version of the table |

In a job folder: `job.json` (command, version, status, attempts, tokens, seconds, start and
end time, every LLM call, and the result of every tree on every table), `bt.xml` (the final
tree, if there is one) and `attempts/NN/` (every reply of the creator and the judge, every
tree, every syntax report and judge form).

## Outcomes

| The tree says | The table is | `outcome` |
|---|---|---|
| SUCCESS | right | `right` |
| SUCCESS | wrong | `goal_mismatch` |
| anything else | right or wrong | `failure` |
| no tree: the judge or the syntax check stopped the run | - | `no_tree`, on every table of the job |

Only `right` counts as a success. An API error is not a result: it is in `errors.log`.
