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

| Way | easy | hard | medium |
|---|---|---|---|
| Static creator | 100.0% | 97.5% | 100.0% |
| Static creator & Dynamic judge | 100.0% | 97.5% | 100.0% |
| Dynamic creator, new tree each time | 100.0% | 95.0% | 100.0% |
| Dynamic creator, one tree kept | 100.0% | 90.8% | 100.0% |

## Success for each command

How many tables were right, for every command and way.

| Command | Text | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|---|
| 1 | Put all cubes into the blue box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 2 | Put every cube into the box that has the same colour as the cube. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 3 | Put the rightmost cube into the leftmost box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 4 | If there is exactly one cube, put it into the red box. Otherwise, put all cubes into the blue box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 5 | Pour the rightmost measuring cylinder that still holds liquid into the bowl. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 6 | Pour the green liquid into the bowl. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 7 | Empty every measuring cylinder into the bowl, and then shake each of them two times. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 8 | Pour the leftmost measuring cylinder into the bowl, and then shake that cylinder three times. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 9 | Pour every measuring cylinder into the bowl, except the one with the red liquid. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 10 | Pour the two leftmost measuring cylinders into the bowl and leave the others alone. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 11 | Pour the red liquid into the cylinder with the black liquid. Then pour that cylinder into the bowl. | 7 of 10 | 7 of 10 | 5 of 10 | 0 of 10 |
| 12 | If more than two measuring cylinders hold liquid, pour only the red liquid into the bowl. Otherwise, empty all measuring cylinders into the bowl. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 13 | Put all cubes that are not red into the red box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 14 | Put one blue cube and one green cube into the red box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 15 | Put the three frontmost cubes into the red box, the frontmost one first. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 16 | If there are at least two green cubes, put all green cubes into the red box. Otherwise, put all blue cubes into the red box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 17 | Put the red cuboids into the rightmost crate and all other cuboids into the leftmost crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 18 | Put the backmost cuboid into the rightmost crate and the frontmost cuboid into the leftmost crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 19 | Put three of the red cuboids into the rightmost crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 20 | If there is a brown cuboid, put it into the rightmost crate. If there is none, put all red cuboids into the rightmost crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 21 | Pour the black liquid into the measuring cylinder with the red liquid. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 22 | Pour the second measuring cylinder from the left into the leftmost one. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 23 | If one of the measuring cylinders is empty, pour the red liquid into it. If none is empty, do nothing. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 24 | Pour the red liquid into the measuring cylinder with the black liquid. Then shake the cylinder that held the red liquid four times. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 25 | Put all packages that are on the left side of the table into the blue box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 26 | Put the frontmost marked package onto the palette. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 27 | If exactly two packages are marked, put both of them onto the palette. Otherwise, put all packages into the blue box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 28 | Put all packages onto the palette, first the marked ones and then the others. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 29 | Put the cubes into the red box and the cuboids into the crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 30 | Put every block that is not red into the crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 31 | Put the leftmost cube into the red box and the rightmost cube into the crate. | 10 of 10 | 10 of 10 | 9 of 10 | 9 of 10 |
| 32 | Put the cuboids in the front third of the table into the red box and all other cuboids into the crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 33 | Close all test tubes that are still open. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 34 | Shake the leftmost test tube three times without spilling anything, and then put it onto the foam holder. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 35 | Put all unused caps onto the foam holder. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| 36 | If there are at least three unused caps, close all open test tubes. Otherwise, do nothing. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |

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

