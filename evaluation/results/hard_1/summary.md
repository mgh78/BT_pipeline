Not complete: 864 of 1296 jobs

# Summary of `hard_1`

Set `hard`, 36 commands, 3 round(s), model `gpt-6-luna`. Prices in dollars for 1 million tokens: {'input': 0.1, 'cached_input': 0.01, 'output': 0.5}.

| Metric | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|
| Success rate | 30.0% (216 of 720) | 41.4% (298 of 720) | 55.1% (397 of 720) | 45.7% (329 of 720) |
| Input tokens | 331,597 | 1,353,823 | 3,909,191 | 390,735 |
| Output tokens | 159,535 | 472,758 | 1,937,474 | 191,483 |
| Cost per 100 right results | $0.0523 | $0.1248 | $0.3425 | $0.0410 |
| Cost per 100 right results, with the cache discount | $0.0388 | $0.0902 | $0.2756 | $0.0329 |
| Waiting time for 10 tables | 10.0 s | 31.4 s | 121.8 s | 12.0 s |
| Right on all 10 versions | 20.8% | 23.6% | 29.2% | 23.6% |
| Goal mismatch | 61.8% | 11.7% | 41.0% | 46.8% |
| Spread over the rounds | 29.7% to 30.3% | 36.9% to 45.8% | 52.8% to 57.5% | 42.8% to 48.6% |

Success rate, goal mismatch: of all results of the way (one per tree and table; for the judge mode only the final tree). Tokens and cost: every call of the way, with every repair, every judge call and every rejected tree; a kept Dynamic creator tree costs the jobs of version 1. Cost: all input tokens at the normal input price. Waiting time: the seconds of all LLM calls for one command (one job for a kept tree, all 10 jobs for a new tree each time), averaged over the commands and rounds. Right on all 10 versions: commands with 10 of 10 right, of the finished pairs of command and round.

## Success for each kind of change

| Way | 1: original | 2: an object is gone | 3: more objects | 4: objects moved | 5: a location moved | 6: other colours or liquids | 7: a similar object added | 8: another location or object added | 9: the named object is missing | 10: part already done |
|---|---|---|---|---|---|---|---|---|---|---|
| Static creator | 26.4% | 29.2% | 29.2% | 26.4% | 29.2% | 27.8% | 26.4% | 26.4% | 52.8% | 26.4% |
| Static creator & Dynamic judge | 47.2% | 37.5% | 26.4% | 44.4% | 45.8% | 38.9% | 43.1% | 40.3% | 44.4% | 45.8% |
| Dynamic creator, new tree each time | 50.0% | 63.9% | 43.1% | 52.8% | 61.1% | 54.2% | 56.9% | 48.6% | 70.8% | 50.0% |
| Dynamic creator, one tree kept | 50.0% | 44.4% | 27.8% | 45.8% | 51.4% | 43.1% | 43.1% | 47.2% | 55.6% | 48.6% |

The exact change of each version in each scene is in `runs.csv` (column change) and `evaluation/study_set.py`. The Dynamic creator writes a new tree for each version; the other ways test one tree on all of them.

## Success for each level

| Way | remember | all but | in turn | numbers | relation | long |
|---|---|---|---|---|---|---|
| Static creator | 66.7% | 2.5% | 8.3% | 42.5% | 19.2% | 40.8% |
| Static creator & Dynamic judge | 82.5% | 11.7% | 26.7% | 73.3% | 20.8% | 33.3% |
| Dynamic creator, new tree each time | 79.2% | 29.2% | 29.2% | 92.5% | 39.2% | 61.7% |
| Dynamic creator, one tree kept | 83.3% | 3.3% | 25.8% | 68.3% | 33.3% | 60.0% |

## Success for each command

How many tables were right, for every command and way.

| Command | Text | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|---|
| H1 | Put the cubes from the left side of the table into the right crate, and the cubes from the right side of the table into the left crate. | 20 of 20 | 20 of 20 | 17 of 20 | 20 of 20 |
| H2 | Put all cubes into the right crate, except the leftmost cube. | 0 of 20 | 0 of 20 | 9 of 20 | 1 of 20 |
| H3 | Put the cubes into the two crates in turn, from left to right: the first cube into the left crate, the second cube into the right crate, the third cube into the left crate, and so on. | 0 of 20 | 14 of 20 | 6 of 20 | 9 of 20 |
| H4 | Put half of the cubes into the left crate. If the number of cubes is odd, round down. | 0 of 20 | 16 of 20 | 19 of 20 | 14 of 20 |
| H5 | Put as many red cubes into the crate as there are blue cubes. If there are fewer red cubes than blue ones, put all red cubes into the crate. | 8 of 20 | 14 of 20 | 14 of 20 | 7 of 20 |
| H6 | Find the most common colour of the cubes, and put all cubes with this colour into the crate. | 0 of 20 | 16 of 20 | 20 of 20 | 16 of 20 |
| H7 | Leave one cube of every colour on the table, and put all the other cubes into the crate. | 0 of 20 | 0 of 20 | 9 of 20 | 1 of 20 |
| H8 | Put all cubes that have the same colour as the leftmost cube into the crate, but leave the leftmost cube itself where it is. | 0 of 20 | 0 of 20 | 12 of 20 | 8 of 20 |
| H9 | Put all cubes that stand to the left of the red box into the red box. | 0 of 20 | 6 of 20 | 6 of 20 | 6 of 20 |
| H10 | Put the object that stands directly to the right of the red box into the crate. | 4 of 20 | 0 of 20 | 7 of 20 | 6 of 20 |
| H11 | Put everything that stands between the red box and the blue box into the crate. | 0 of 20 | 0 of 20 | 2 of 20 | 0 of 20 |
| H12 | Put every cube into the next box on its right. Cubes that have no box on their right stay where they are. | 0 of 20 | 0 of 20 | 0 of 20 | 0 of 20 |
| H13 | Pour the red liquid into the measuring cylinder with the black liquid. Then pour this mixture into the measuring cylinder with the green liquid, and then pour that cylinder into the bowl. | 20 of 20 | 18 of 20 | 17 of 20 | 20 of 20 |
| H14 | Swap the red and the black liquid, so that each of them ends up in the measuring cylinder where the other one was. Use the empty cup as a helper. | 0 of 20 | 20 of 20 | 20 of 20 | 20 of 20 |
| H15 | Pour the leftmost measuring cylinder into the next one on its right, then that one into the next one, and so on, until all the liquid is in the rightmost measuring cylinder. | 0 of 20 | 0 of 20 | 15 of 20 | 12 of 20 |
| H16 | Move every liquid one measuring cylinder to the left: pour the leftmost one into the bowl, then the second one into the leftmost one, then the third one into the second one, and so on. | 0 of 20 | 0 of 20 | 6 of 20 | 0 of 20 |
| H17 | Pour one measuring cylinder that holds liquid into each empty measuring cylinder, and never use the same one twice. | 2 of 20 | 2 of 20 | 2 of 20 | 1 of 20 |
| H18 | Collect all the red liquid in the leftmost measuring cylinder that holds red liquid. | 1 of 20 | 0 of 20 | 3 of 20 | 0 of 20 |
| H19 | If at least twice as many measuring cylinders hold liquid as are empty, pour all that hold liquid into the bowl. Otherwise, shake every empty one two times. | 11 of 20 | 10 of 20 | 18 of 20 | 13 of 20 |
| H20 | Pour the two leftmost measuring cylinders that hold liquid into the bowl. Then shake every measuring cylinder two times that was already empty at the start. | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 |
| H21 | Close the open test tubes and shake them two times. Put the other test tubes onto the foam holder. | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 |
| H22 | Shake the leftmost test tube once, the second one from the left two times, the third one three times, and so on. Nothing may spill. | 2 of 20 | 16 of 20 | 20 of 20 | 16 of 20 |
| H23 | Shake every test tube two times, except the leftmost one with red liquid. Nothing may spill. | 0 of 20 | 9 of 20 | 5 of 20 | 0 of 20 |
| H24 | Shake the test tubes with red liquid three times and all other test tubes once. Nothing may spill. Then put every test tube that was open at the start onto the foam holder, and all caps that are still unused into the box. | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 |
| H25 | If there are enough unused caps to close every open test tube, close all of them. Otherwise, close none. | 12 of 20 | 12 of 20 | 20 of 20 | 12 of 20 |
| H26 | Keep one unused cap for every open test tube, and put all other unused caps into the box. | 2 of 20 | 0 of 20 | 7 of 20 | 2 of 20 |
| H27 | Close as many open test tubes as possible, beginning on the left. | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 |
| H28 | Put the test tubes onto the foam holder, but leave one open and one closed test tube where they are. | 0 of 20 | 5 of 20 | 2 of 20 | 0 of 20 |
| H29 | Put exactly one cube into each box. | 2 of 20 | 0 of 20 | 2 of 20 | 2 of 20 |
| H30 | Deal the cubes out to the boxes, always from left to right: the first cube into the first box, the second cube into the second box, and so on. After the last box, start again with the first box, until every cube is in a box. | 2 of 20 | 0 of 20 | 3 of 20 | 1 of 20 |
| H31 | Put every cube into the box that has the same colour. Cubes that have no box of their own colour go into the crate. | 19 of 20 | 19 of 20 | 20 of 20 | 20 of 20 |
| H32 | Put exactly two cubes into each box. | 2 of 20 | 0 of 20 | 2 of 20 | 2 of 20 |
| H33 | Tidy up the table: put the cubes into the red box, the cuboids into the crate, the marked packages onto the palette and the other packages into the blue box. But leave everything that is white where it is, and also the leftmost cuboid. | 1 of 20 | 0 of 20 | 7 of 20 | 8 of 20 |
| H34 | If there are two or more marked packages, put the two frontmost ones of them onto the palette and all other packages into the blue box. If there is exactly one marked package, put only this one into the red box. If there is none, leave the packages alone. After that, close all open test tubes. | 20 of 20 | 20 of 20 | 15 of 20 | 18 of 20 |
| H35 | If at least three blocks are not red, put all blocks that are not red into the blue box. Otherwise, put them onto the palette. The red blocks go into the crate in both cases. | 8 of 20 | 0 of 20 | 11 of 20 | 14 of 20 |
| H36 | Pour all measuring cylinders into the bowl. Then shake the one that held the red liquid three times, and put all the others onto the palette. | 0 of 20 | 1 of 20 | 1 of 20 | 0 of 20 |

## Judge effect

The first tree of the Static creator & Dynamic judge that passed the syntax check, against the final result, for every command, round and version.

|  | Tables |
|---|---|
| Repaired: wrong before, right after | 124 |
| Broken: right before, wrong or no tree after | 39 |
| Right before and after | 174 |
| Wrong before and after | 383 |
| No tree passed the syntax check | 0 |
| Trees written for one command (average) | 2.33 |
| Judge calls for one command (average) | 2.19 |

## Break-even

The smallest number of tables at which one tree of the Static creator & Dynamic judge costs less than a new Dynamic creator tree for every table.

|  | One judged tree | One Dynamic creator tree | Break-even |
|---|---|---|---|
| Cost | $0.0052 | $0.0019 | 3 tables |
| Waiting time | 31.4 s | 12.2 s | 3 tables |

