# Summary of `small_test`

Set `practice`, 6 commands, 1 round(s), model `gpt-6-luna`. Prices in dollars for 1 million tokens: {'input': 0.1, 'cached_input': 0.01, 'output': 0.5}.

| Metric | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|
| Success rate | 100.0% (60 of 60) | 100.0% (60 of 60) | 98.3% (59 of 60) | 100.0% (60 of 60) |
| Input tokens | 25,159 | 44,393 | 300,423 | 27,962 |
| Output tokens | 3,985 | 5,909 | 44,160 | 4,811 |
| Cost per 100 right results | $0.0075 | $0.0123 | $0.0883 | $0.0087 |
| Cost per 100 right results, with the cache discount | $0.0044 | $0.0081 | $0.0783 | $0.0080 |
| Waiting time for 10 tables | 3.6 s | 5.6 s | 39.7 s | 4.2 s |
| Right on all 10 versions | 100.0% | 100.0% | 83.3% | 100.0% |
| Goal mismatch | 0.0% | 0.0% | 1.7% | 0.0% |
| Spread over the rounds | needs more than 1 round | needs more than 1 round | needs more than 1 round | needs more than 1 round |

Success rate, goal mismatch: of all results of the way (one per tree and table; for the judge mode only the final tree). Tokens and cost: every call of the way, with every repair, every judge call and every rejected tree; a kept Dynamic creator tree costs the jobs of version 1. Cost: all input tokens at the normal input price. Waiting time: the seconds of all LLM calls for one command (one job for a kept tree, all 10 jobs for a new tree each time), averaged over the commands and rounds. Right on all 10 versions: commands with 10 of 10 right, of the finished pairs of command and round.

## Success for each kind of change

| Way | 1: original | 2: an object is gone | 3: more objects | 4: objects moved | 5: a location moved | 6: other colours or liquids | 7: a similar object added | 8: another location or object added | 9: the named object is missing | 10: part already done |
|---|---|---|---|---|---|---|---|---|---|---|
| Static creator | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| Static creator & Dynamic judge | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| Dynamic creator, new tree each time | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 83.3% | 100.0% | 100.0% | 100.0% |
| Dynamic creator, one tree kept | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

The exact change of each version in each scene is in `runs.csv` (column change) and `evaluation/study_set.py`. The Dynamic creator writes a new tree for each version; the other ways test one tree on all of them.

## Success for each level

| Way | easy | hard | medium |
|---|---|---|---|
| Static creator | 100.0% | 100.0% | 100.0% |
| Static creator & Dynamic judge | 100.0% | 100.0% | 100.0% |
| Dynamic creator, new tree each time | 100.0% | 95.0% | 100.0% |
| Dynamic creator, one tree kept | 100.0% | 100.0% | 100.0% |

## Success for each command

How many tables were right, for every command and way.

| Command | Text | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|---|
| P1 | Put the cube on the left into the red box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| P2 | If at least three cubes are in the front of the table, put them into the red box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| P3 | Pour the left cylinder into the right cylinder. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| P4 | Put all blocks onto the crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| P5 | Close every test tube, then put them onto the foam holder. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| P6 | Shake every test tube two times. | 10 of 10 | 10 of 10 | 9 of 10 | 10 of 10 |

## Judge effect

The first tree of the Static creator & Dynamic judge that passed the syntax check, against the final result, for every command, round and version.

|  | Tables |
|---|---|
| Repaired: wrong before, right after | 0 |
| Broken: right before, wrong or no tree after | 0 |
| Right before and after | 60 |
| Wrong before and after | 0 |
| No tree passed the syntax check | 0 |
| Trees written for one command (average) | 1.00 |
| Judge calls for one command (average) | 1.00 |

## Break-even

The smallest number of tables at which one tree of the Static creator & Dynamic judge costs less than a new Dynamic creator tree for every table.

|  | One judged tree | One Dynamic creator tree | Break-even |
|---|---|---|---|
| Cost | $0.0012 | $0.0009 | 2 tables |
| Waiting time | 5.6 s | 4.0 s | 2 tables |

