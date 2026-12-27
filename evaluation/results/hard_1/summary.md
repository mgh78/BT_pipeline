# Summary of `hard_1`

Set `hard`, 36 commands, 1 round(s), model `gpt-6-luna`. Prices in dollars for 1 million tokens: {'input': 0.1, 'cached_input': 0.01, 'output': 0.5}.

| Metric | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|
| Success rate | 29.7% (107 of 360) | 45.8% (165 of 360) | 52.8% (190 of 360) | 42.8% (154 of 360) |
| Input tokens | 161,326 | 662,634 | 1,999,446 | 192,954 |
| Output tokens | 78,342 | 227,628 | 990,735 | 93,485 |
| Cost per 100 right results | $0.0517 | $0.1091 | $0.3660 | $0.0429 |
| Cost per 100 right results, with the cache discount | $0.0387 | $0.0785 | $0.2945 | $0.0344 |
| Waiting time for 10 tables | 9.8 s | 29.9 s | 122.6 s | 11.5 s |
| Right on all 10 versions | 22.2% | 25.0% | 25.0% | 25.0% |
| Goal mismatch | 64.4% | 10.3% | 43.3% | 46.7% |
| Spread over the rounds | needs more than 1 round | needs more than 1 round | needs more than 1 round | needs more than 1 round |

Success rate, goal mismatch: of all results of the way (one per tree and table; for the judge mode only the final tree). Tokens and cost: every call of the way, with every repair, every judge call and every rejected tree; a kept Dynamic creator tree costs the jobs of version 1. Cost: all input tokens at the normal input price. Waiting time: the seconds of all LLM calls for one command (one job for a kept tree, all 10 jobs for a new tree each time), averaged over the commands and rounds. Right on all 10 versions: commands with 10 of 10 right, of the finished pairs of command and round.

## Success for each kind of change

| Way | 1: original | 2: an object is gone | 3: more objects | 4: objects moved | 5: a location moved | 6: other colours or liquids | 7: a similar object added | 8: another location or object added | 9: the named object is missing | 10: part already done |
|---|---|---|---|---|---|---|---|---|---|---|
| Static creator | 25.0% | 30.6% | 30.6% | 25.0% | 27.8% | 27.8% | 25.0% | 27.8% | 50.0% | 27.8% |
| Static creator & Dynamic judge | 52.8% | 44.4% | 27.8% | 47.2% | 50.0% | 44.4% | 47.2% | 44.4% | 50.0% | 50.0% |
| Dynamic creator, new tree each time | 44.4% | 63.9% | 38.9% | 52.8% | 66.7% | 50.0% | 52.8% | 47.2% | 61.1% | 50.0% |
| Dynamic creator, one tree kept | 44.4% | 36.1% | 27.8% | 44.4% | 50.0% | 38.9% | 38.9% | 44.4% | 58.3% | 44.4% |

The exact change of each version in each scene is in `runs.csv` (column change) and `evaluation/study_set.py`. The Dynamic creator writes a new tree for each version; the other ways test one tree on all of them.

## Success for each level

| Way | remember | all but | in turn | numbers | relation | long |
|---|---|---|---|---|---|---|
| Static creator | 66.7% | 1.7% | 8.3% | 41.7% | 20.0% | 40.0% |
| Static creator & Dynamic judge | 81.7% | 23.3% | 26.7% | 83.3% | 26.7% | 33.3% |
| Dynamic creator, new tree each time | 76.7% | 28.3% | 26.7% | 88.3% | 35.0% | 61.7% |
| Dynamic creator, one tree kept | 83.3% | 3.3% | 30.0% | 63.3% | 20.0% | 56.7% |

## Success for each command

How many tables were right, for every command and way.

| Command | Text | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|---|
| H1 | Put the cubes from the left side of the table into the right crate, and the cubes from the right side of the table into the left crate. | 10 of 10 | 10 of 10 | 7 of 10 | 10 of 10 |
| H2 | Put all cubes into the right crate, except the leftmost cube. | 0 of 10 | 0 of 10 | 5 of 10 | 0 of 10 |
| H3 | Put the cubes into the two crates in turn, from left to right: the first cube into the left crate, the second cube into the right crate, the third cube into the left crate, and so on. | 0 of 10 | 7 of 10 | 2 of 10 | 7 of 10 |
| H4 | Put half of the cubes into the left crate. If the number of cubes is odd, round down. | 0 of 10 | 9 of 10 | 9 of 10 | 7 of 10 |
| H5 | Put as many red cubes into the crate as there are blue cubes. If there are fewer red cubes than blue ones, put all red cubes into the crate. | 4 of 10 | 7 of 10 | 6 of 10 | 4 of 10 |
| H6 | Find the most common colour of the cubes, and put all cubes with this colour into the crate. | 0 of 10 | 8 of 10 | 10 of 10 | 8 of 10 |
| H7 | Leave one cube of every colour on the table, and put all the other cubes into the crate. | 0 of 10 | 0 of 10 | 3 of 10 | 1 of 10 |
| H8 | Put all cubes that have the same colour as the leftmost cube into the crate, but leave the leftmost cube itself where it is. | 0 of 10 | 0 of 10 | 4 of 10 | 0 of 10 |
| H9 | Put all cubes that stand to the left of the red box into the red box. | 0 of 10 | 6 of 10 | 3 of 10 | 0 of 10 |
| H10 | Put the object that stands directly to the right of the red box into the crate. | 2 of 10 | 0 of 10 | 2 of 10 | 2 of 10 |
| H11 | Put everything that stands between the red box and the blue box into the crate. | 0 of 10 | 0 of 10 | 2 of 10 | 0 of 10 |
| H12 | Put every cube into the next box on its right. Cubes that have no box on their right stay where they are. | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| H13 | Pour the red liquid into the measuring cylinder with the black liquid. Then pour this mixture into the measuring cylinder with the green liquid, and then pour that cylinder into the bowl. | 10 of 10 | 8 of 10 | 8 of 10 | 10 of 10 |
| H14 | Swap the red and the black liquid, so that each of them ends up in the measuring cylinder where the other one was. Use the empty cup as a helper. | 0 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| H15 | Pour the leftmost measuring cylinder into the next one on its right, then that one into the next one, and so on, until all the liquid is in the rightmost measuring cylinder. | 0 of 10 | 0 of 10 | 6 of 10 | 6 of 10 |
| H16 | Move every liquid one measuring cylinder to the left: pour the leftmost one into the bowl, then the second one into the leftmost one, then the third one into the second one, and so on. | 0 of 10 | 0 of 10 | 4 of 10 | 0 of 10 |
| H17 | Pour one measuring cylinder that holds liquid into each empty measuring cylinder, and never use the same one twice. | 1 of 10 | 1 of 10 | 1 of 10 | 1 of 10 |
| H18 | Collect all the red liquid in the leftmost measuring cylinder that holds red liquid. | 0 of 10 | 0 of 10 | 2 of 10 | 0 of 10 |
| H19 | If at least twice as many measuring cylinders hold liquid as are empty, pour all that hold liquid into the bowl. Otherwise, shake every empty one two times. | 5 of 10 | 10 of 10 | 8 of 10 | 4 of 10 |
| H20 | Pour the two leftmost measuring cylinders that hold liquid into the bowl. Then shake every measuring cylinder two times that was already empty at the start. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| H21 | Close the open test tubes and shake them two times. Put the other test tubes onto the foam holder. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| H22 | Shake the leftmost test tube once, the second one from the left two times, the third one three times, and so on. Nothing may spill. | 1 of 10 | 8 of 10 | 10 of 10 | 8 of 10 |
| H23 | Shake every test tube two times, except the leftmost one with red liquid. Nothing may spill. | 0 of 10 | 9 of 10 | 2 of 10 | 0 of 10 |
| H24 | Shake the test tubes with red liquid three times and all other test tubes once. Nothing may spill. Then put every test tube that was open at the start onto the foam holder, and all caps that are still unused into the box. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| H25 | If there are enough unused caps to close every open test tube, close all of them. Otherwise, close none. | 6 of 10 | 6 of 10 | 10 of 10 | 5 of 10 |
| H26 | Keep one unused cap for every open test tube, and put all other unused caps into the box. | 1 of 10 | 0 of 10 | 4 of 10 | 1 of 10 |
| H27 | Close as many open test tubes as possible, beginning on the left. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| H28 | Put the test tubes onto the foam holder, but leave one open and one closed test tube where they are. | 0 of 10 | 5 of 10 | 1 of 10 | 0 of 10 |
| H29 | Put exactly one cube into each box. | 1 of 10 | 0 of 10 | 1 of 10 | 1 of 10 |
| H30 | Deal the cubes out to the boxes, always from left to right: the first cube into the first box, the second cube into the second box, and so on. After the last box, start again with the first box, until every cube is in a box. | 1 of 10 | 0 of 10 | 1 of 10 | 0 of 10 |
| H31 | Put every cube into the box that has the same colour. Cubes that have no box of their own colour go into the crate. | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| H32 | Put exactly two cubes into each box. | 1 of 10 | 0 of 10 | 1 of 10 | 1 of 10 |
| H33 | Tidy up the table: put the cubes into the red box, the cuboids into the crate, the marked packages onto the palette and the other packages into the blue box. But leave everything that is white where it is, and also the leftmost cuboid. | 0 of 10 | 0 of 10 | 4 of 10 | 1 of 10 |
| H34 | If there are two or more marked packages, put the two frontmost ones of them onto the palette and all other packages into the blue box. If there is exactly one marked package, put only this one into the red box. If there is none, leave the packages alone. After that, close all open test tubes. | 10 of 10 | 10 of 10 | 7 of 10 | 10 of 10 |
| H35 | If at least three blocks are not red, put all blocks that are not red into the blue box. Otherwise, put them onto the palette. The red blocks go into the crate in both cases. | 4 of 10 | 0 of 10 | 6 of 10 | 7 of 10 |
| H36 | Pour all measuring cylinders into the bowl. Then shake the one that held the red liquid three times, and put all the others onto the palette. | 0 of 10 | 1 of 10 | 1 of 10 | 0 of 10 |

## Judge effect

The first tree of the Static creator & Dynamic judge that passed the syntax check, against the final result, for every command, round and version.

|  | Tables |
|---|---|
| Repaired: wrong before, right after | 80 |
| Broken: right before, wrong or no tree after | 17 |
| Right before and after | 85 |
| Wrong before and after | 178 |
| No tree passed the syntax check | 0 |
| Trees written for one command (average) | 2.25 |
| Judge calls for one command (average) | 2.19 |

## Break-even

The smallest number of tables at which one tree of the Static creator & Dynamic judge costs less than a new Dynamic creator tree for every table.

|  | One judged tree | One Dynamic creator tree | Break-even |
|---|---|---|---|
| Cost | $0.0050 | $0.0019 | 3 tables |
| Waiting time | 29.9 s | 12.3 s | 3 tables |

