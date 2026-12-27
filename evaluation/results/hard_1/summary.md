Not complete: 1296 of 2160 jobs

# Summary of `hard_1`

Set `hard`, 36 commands, 5 round(s), model `gpt-6-luna`. Prices in dollars for 1 million tokens: {'input': 0.1, 'cached_input': 0.01, 'output': 0.5}.

| Metric | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|
| Success rate | 29.4% (317 of 1080) | 40.3% (435 of 1080) | 54.5% (589 of 1080) | 47.6% (514 of 1080) |
| Input tokens | 500,113 | 2,043,548 | 5,836,399 | 588,812 |
| Output tokens | 248,080 | 713,115 | 2,872,592 | 278,952 |
| Cost per 100 right results | $0.0549 | $0.1289 | $0.3429 | $0.0386 |
| Cost per 100 right results, with the cache discount | $0.0411 | $0.0930 | $0.2757 | $0.0308 |
| Waiting time for 10 tables | 10.3 s | 31.7 s | 120.1 s | 11.6 s |
| Right on all 10 versions | 18.5% | 23.1% | 27.8% | 25.0% |
| Goal mismatch | 59.9% | 11.7% | 40.6% | 46.1% |
| Spread over the rounds | 28.1% to 30.3% | 36.9% to 45.8% | 52.8% to 57.5% | 42.8% to 51.4% |

Success rate, goal mismatch: of all results of the way (one per tree and table; for the judge mode only the final tree). Tokens and cost: every call of the way, with every repair, every judge call and every rejected tree; a kept Dynamic creator tree costs the jobs of version 1. Cost: all input tokens at the normal input price. Waiting time: the seconds of all LLM calls for one command (one job for a kept tree, all 10 jobs for a new tree each time), averaged over the commands and rounds. Right on all 10 versions: commands with 10 of 10 right, of the finished pairs of command and round.

## Success for each kind of change

| Way | 1: original | 2: an object is gone | 3: more objects | 4: objects moved | 5: a location moved | 6: other colours or liquids | 7: a similar object added | 8: another location or object added | 9: the named object is missing | 10: part already done |
|---|---|---|---|---|---|---|---|---|---|---|
| Static creator | 25.0% | 30.6% | 28.7% | 25.0% | 27.8% | 25.9% | 25.9% | 26.9% | 51.9% | 25.9% |
| Static creator & Dynamic judge | 46.3% | 37.0% | 25.9% | 44.4% | 45.4% | 38.0% | 41.7% | 38.9% | 41.7% | 43.5% |
| Dynamic creator, new tree each time | 51.9% | 61.1% | 43.5% | 50.9% | 56.5% | 55.6% | 57.4% | 50.0% | 72.2% | 46.3% |
| Dynamic creator, one tree kept | 51.9% | 43.5% | 29.6% | 50.0% | 53.7% | 46.3% | 47.2% | 46.3% | 59.3% | 48.1% |

The exact change of each version in each scene is in `runs.csv` (column change) and `evaluation/study_set.py`. The Dynamic creator writes a new tree for each version; the other ways test one tree on all of them.

## Success for each level

| Way | remember | all but | in turn | numbers | relation | long |
|---|---|---|---|---|---|---|
| Static creator | 61.7% | 2.2% | 8.3% | 44.4% | 18.9% | 40.6% |
| Static creator & Dynamic judge | 82.8% | 7.8% | 26.7% | 70.6% | 18.9% | 35.0% |
| Dynamic creator, new tree each time | 76.7% | 30.6% | 30.0% | 91.7% | 36.1% | 62.2% |
| Dynamic creator, one tree kept | 83.3% | 12.2% | 27.8% | 71.1% | 29.4% | 61.7% |

## Success for each command

How many tables were right, for every command and way.

| Command | Text | Static creator | Static creator & Dynamic judge | Dynamic creator, new tree each time | Dynamic creator, one tree kept |
|---|---|---|---|---|---|
| H1 | Put the cubes from the left side of the table into the right crate, and the cubes from the right side of the table into the left crate. | 30 of 30 | 30 of 30 | 24 of 30 | 30 of 30 |
| H2 | Put all cubes into the right crate, except the leftmost cube. | 0 of 30 | 0 of 30 | 16 of 30 | 8 of 30 |
| H3 | Put the cubes into the two crates in turn, from left to right: the first cube into the left crate, the second cube into the right crate, the third cube into the left crate, and so on. | 0 of 30 | 21 of 30 | 10 of 30 | 16 of 30 |
| H4 | Put half of the cubes into the left crate. If the number of cubes is odd, round down. | 9 of 30 | 23 of 30 | 26 of 30 | 16 of 30 |
| H5 | Put as many red cubes into the crate as there are blue cubes. If there are fewer red cubes than blue ones, put all red cubes into the crate. | 12 of 30 | 21 of 30 | 24 of 30 | 14 of 30 |
| H6 | Find the most common colour of the cubes, and put all cubes with this colour into the crate. | 0 of 30 | 16 of 30 | 28 of 30 | 24 of 30 |
| H7 | Leave one cube of every colour on the table, and put all the other cubes into the crate. | 0 of 30 | 0 of 30 | 13 of 30 | 6 of 30 |
| H8 | Put all cubes that have the same colour as the leftmost cube into the crate, but leave the leftmost cube itself where it is. | 0 of 30 | 0 of 30 | 14 of 30 | 9 of 30 |
| H9 | Put all cubes that stand to the left of the red box into the red box. | 0 of 30 | 6 of 30 | 10 of 30 | 6 of 30 |
| H10 | Put the object that stands directly to the right of the red box into the crate. | 6 of 30 | 0 of 30 | 9 of 30 | 8 of 30 |
| H11 | Put everything that stands between the red box and the blue box into the crate. | 0 of 30 | 0 of 30 | 2 of 30 | 0 of 30 |
| H12 | Put every cube into the next box on its right. Cubes that have no box on their right stay where they are. | 0 of 30 | 0 of 30 | 0 of 30 | 0 of 30 |
| H13 | Pour the red liquid into the measuring cylinder with the black liquid. Then pour this mixture into the measuring cylinder with the green liquid, and then pour that cylinder into the bowl. | 20 of 30 | 28 of 30 | 23 of 30 | 30 of 30 |
| H14 | Swap the red and the black liquid, so that each of them ends up in the measuring cylinder where the other one was. Use the empty cup as a helper. | 0 of 30 | 30 of 30 | 30 of 30 | 30 of 30 |
| H15 | Pour the leftmost measuring cylinder into the next one on its right, then that one into the next one, and so on, until all the liquid is in the rightmost measuring cylinder. | 0 of 30 | 6 of 30 | 23 of 30 | 18 of 30 |
| H16 | Move every liquid one measuring cylinder to the left: pour the leftmost one into the bowl, then the second one into the leftmost one, then the third one into the second one, and so on. | 0 of 30 | 0 of 30 | 11 of 30 | 7 of 30 |
| H17 | Pour one measuring cylinder that holds liquid into each empty measuring cylinder, and never use the same one twice. | 3 of 30 | 2 of 30 | 3 of 30 | 2 of 30 |
| H18 | Collect all the red liquid in the leftmost measuring cylinder that holds red liquid. | 1 of 30 | 0 of 30 | 4 of 30 | 0 of 30 |
| H19 | If at least twice as many measuring cylinders hold liquid as are empty, pour all that hold liquid into the bowl. Otherwise, shake every empty one two times. | 16 of 30 | 20 of 30 | 28 of 30 | 23 of 30 |
| H20 | Pour the two leftmost measuring cylinders that hold liquid into the bowl. Then shake every measuring cylinder two times that was already empty at the start. | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 |
| H21 | Close the open test tubes and shake them two times. Put the other test tubes onto the foam holder. | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 |
| H22 | Shake the leftmost test tube once, the second one from the left two times, the third one three times, and so on. Nothing may spill. | 3 of 30 | 25 of 30 | 30 of 30 | 24 of 30 |
| H23 | Shake every test tube two times, except the leftmost one with red liquid. Nothing may spill. | 0 of 30 | 9 of 30 | 7 of 30 | 0 of 30 |
| H24 | Shake the test tubes with red liquid three times and all other test tubes once. Nothing may spill. Then put every test tube that was open at the start onto the foam holder, and all caps that are still unused into the box. | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 |
| H25 | If there are enough unused caps to close every open test tube, close all of them. Otherwise, close none. | 17 of 30 | 17 of 30 | 29 of 30 | 21 of 30 |
| H26 | Keep one unused cap for every open test tube, and put all other unused caps into the box. | 3 of 30 | 0 of 30 | 11 of 30 | 3 of 30 |
| H27 | Close as many open test tubes as possible, beginning on the left. | 26 of 30 | 30 of 30 | 30 of 30 | 30 of 30 |
| H28 | Put the test tubes onto the foam holder, but leave one open and one closed test tube where they are. | 0 of 30 | 5 of 30 | 4 of 30 | 5 of 30 |
| H29 | Put exactly one cube into each box. | 3 of 30 | 0 of 30 | 3 of 30 | 3 of 30 |
| H30 | Deal the cubes out to the boxes, always from left to right: the first cube into the first box, the second cube into the second box, and so on. After the last box, start again with the first box, until every cube is in a box. | 3 of 30 | 0 of 30 | 5 of 30 | 2 of 30 |
| H31 | Put every cube into the box that has the same colour. Cubes that have no box of their own colour go into the crate. | 28 of 30 | 28 of 30 | 30 of 30 | 30 of 30 |
| H32 | Put exactly two cubes into each box. | 3 of 30 | 0 of 30 | 3 of 30 | 3 of 30 |
| H33 | Tidy up the table: put the cubes into the red box, the cuboids into the crate, the marked packages onto the palette and the other packages into the blue box. But leave everything that is white where it is, and also the leftmost cuboid. | 1 of 30 | 0 of 30 | 10 of 30 | 10 of 30 |
| H34 | If there are two or more marked packages, put the two frontmost ones of them onto the palette and all other packages into the blue box. If there is exactly one marked package, put only this one into the red box. If there is none, leave the packages alone. After that, close all open test tubes. | 30 of 30 | 20 of 30 | 23 of 30 | 28 of 30 |
| H35 | If at least three blocks are not red, put all blocks that are not red into the blue box. Otherwise, put them onto the palette. The red blocks go into the crate in both cases. | 12 of 30 | 7 of 30 | 15 of 30 | 18 of 30 |
| H36 | Pour all measuring cylinders into the bowl. Then shake the one that held the red liquid three times, and put all the others onto the palette. | 1 of 30 | 1 of 30 | 1 of 30 | 0 of 30 |

## Judge effect

The first tree of the Static creator & Dynamic judge that passed the syntax check, against the final result, for every command, round and version.

|  | Tables |
|---|---|
| Repaired: wrong before, right after | 182 |
| Broken: right before, wrong or no tree after | 61 |
| Right before and after | 253 |
| Wrong before and after | 574 |
| No tree passed the syntax check | 10 |
| Trees written for one command (average) | 2.37 |
| Judge calls for one command (average) | 2.19 |

## Break-even

The smallest number of tables at which one tree of the Static creator & Dynamic judge costs less than a new Dynamic creator tree for every table.

|  | One judged tree | One Dynamic creator tree | Break-even |
|---|---|---|---|
| Cost | $0.0052 | $0.0019 | 3 tables |
| Waiting time | 31.7 s | 12.0 s | 3 tables |

