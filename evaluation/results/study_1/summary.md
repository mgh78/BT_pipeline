Not complete: 432 of 2160 jobs

# Summary of `study_1`

Set `study`, 36 commands, 5 round(s), model `gpt-6-luna`. Prices in dollars for 1 million tokens: {'input': 0.1, 'cached_input': 0.01, 'output': 0.5}.

| Metric | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|
| Success rate | 99.2% (357 of 360) | 99.2% (357 of 360) | 98.3% (354 of 360) | 96.9% (349 of 360) |
| Input tokens | 165,171 | 296,306 | 1,778,925 | 176,557 |
| Output tokens | 31,204 | 43,195 | 313,439 | 31,206 |
| Cost per 100 right results | $0.0090 | $0.0143 | $0.0945 | $0.0095 |
| Cost per 100 right results, with the cache discount | $0.0049 | $0.0077 | $0.0580 | $0.0059 |
| Waiting time for 10 tables | 4.6 s | 6.9 s | 45.1 s | 4.6 s |
| Right on all 10 versions | 97.2% | 97.2% | 94.4% | 94.4% |
| Goal mismatch | 0.8% | 0.8% | 0.3% | 0.3% |
| Spread over the rounds | - | - | - | - |

Success rate, goal mismatch: of all results of the way (one per tree and table; for the judge mode only the final tree). Tokens and cost: every call of the way, with every repair, every judge call and every rejected tree; a kept Dynamic creator tree costs the jobs of version 1. Cost: all input tokens at the normal input price. Waiting time: the seconds of all LLM calls for one command (one job for a kept tree, all 10 jobs for a new tree each time), averaged over the commands and rounds. Right on all 10 versions: commands with 10 of 10 right, of the finished pairs of command and round.

## Success for each kind of change

| Way | 1: original | 2: an object is gone | 3: more objects | 4: objects moved | 5: a location moved | 6: other colours or liquids | 7: a similar object added | 8: another location or object added | 9: the named object is missing | 10: part already done |
|---|---|---|---|---|---|---|---|---|---|---|
| Static creator | 100.0% | 100.0% | 97.2% | 97.2% | 100.0% | 97.2% | 100.0% | 100.0% | 100.0% | 100.0% |
| Static creator & Dynamic judge | 100.0% | 100.0% | 97.2% | 97.2% | 100.0% | 97.2% | 100.0% | 100.0% | 100.0% | 100.0% |
| Dynamic creator, new tree each time | 97.2% | 100.0% | 97.2% | 97.2% | 94.4% | 97.2% | 100.0% | 100.0% | 100.0% | 100.0% |
| Dynamic creator, one tree kept | 97.2% | 97.2% | 97.2% | 97.2% | 94.4% | 97.2% | 97.2% | 97.2% | 97.2% | 97.2% |

The exact change of each version in each scene is in `runs.csv` (column change) and `evaluation/study_set.py`. The Dynamic creator writes a new tree for each version; the other ways test one tree on all of them.

## Success for each level

| Way | easy | medium | hard |
|---|---|---|---|
| Static creator | 100.0% | 100.0% | 97.5% |
| Static creator & Dynamic judge | 100.0% | 100.0% | 97.5% |
| Dynamic creator, new tree each time | 100.0% | 100.0% | 95.0% |
| Dynamic creator, one tree kept | 100.0% | 100.0% | 90.8% |

## Judge effect

The first tree of the Static creator & Dynamic judge that passed the syntax check, against the final result, for every command, round and version.

|  | Tables |
|---|---|
| Repaired: wrong before, right after | 10 |
| Broken: right before, wrong or no tree after | 0 |
| Right before and after | 347 |
| Wrong before and after | 3 |
| No tree passed the syntax check | 0 |
| Trees written for one command (average) | 1.14 |
| Judge calls for one command (average) | 1.06 |

## Break-even

The smallest number of tables at which one tree of the Static creator & Dynamic judge costs less than a new Dynamic creator tree for every table.

|  | One judged tree | One Dynamic creator tree | Break-even |
|---|---|---|---|
| Cost | $0.0014 | $0.0009 | 2 tables |
| Waiting time | 6.9 s | 4.5 s | 2 tables |

