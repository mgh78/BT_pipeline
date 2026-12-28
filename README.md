# Natural command → Behavior tree

A typed command becomes a behavior tree written in XML, which is checked, built with
py_trees, judged (in the mode that has a judge), repaired until it is right, and drawn.
Every run is made in one of [three modes](#the-three-modes), which differ in what the
tree's creator is shown and whether a judge checks its tree. The tree can then be **run on a world**: the **mock world**, a plain-Python copy of the scene that applies the
physical rules, or the **Unity simulation** of the same scene, reached over a local TCP
connection ([Running a tree in Unity](#running-a-tree-in-unity)). Either way you can
watch, tick by tick, what every node does. Nothing here talks to a real robot.

```
Making a tree:   Scene → Command → [ Behavior tree → Syntax check → Judge ] → Graph
Running a tree:  bt.xml or attempts/NN/tree.xml → mock world or Unity, of the scene → executor → trace
```

The bracket is a loop. A tree that fails the syntax check, or that the judge rejects, goes
back to the generator with the reason, and the run ends when a tree is accepted or a cap
is reached. In the two modes without a judge, the first tree that passes the syntax check
is the result.

**Nothing ever waits for a person.** The generator always returns a tree (an unclear
command is read the most reasonable way rather than questioned), and the command goes to
it exactly as typed.

**Making and running are separate.** A pipeline run makes, checks and judges a tree but
never runs it. Running is done afterwards, from the terminal (`run_tree.py`) or from the
window's **Execution** tab.

Everything runs in one window, and every module reports what it did, how long it took and
every file it produced.

---

## Contents

1. [Quick start](#quick-start)
2. [Words used in this README](#words-used-in-this-readme)
3. [What is where](#what-is-where)
4. [The window](#the-window)
5. [The modules of a pipeline run](#the-modules-of-a-pipeline-run)
6. [The trees are XML, built by py_trees](#the-trees-are-xml-built-by-py_trees)
7. [Generic trees: find and check nodes](#generic-trees-find-and-check-nodes)
8. [The blackboard and the `{key}` notation](#the-blackboard-and-the-key-notation)
9. [Where the grammar comes from](#where-the-grammar-comes-from)
10. [Who decides what](#who-decides-what)
11. [The three modes](#the-three-modes)
12. [The generation loop, its caps, and how a run ends](#the-generation-loop-its-caps-and-how-a-run-ends)
13. [The judgement form](#the-judgement-form)
14. [What the judge sees on a later attempt](#what-the-judge-sees-on-a-later-attempt)
15. [What the generator is told when a tree comes back](#what-the-generator-is-told-when-a-tree-comes-back)
16. [What the syntax check checks](#what-the-syntax-check-checks)
17. [The ontology](#the-ontology), and [runs without it](#runs-without-the-ontology)
18. [Running a tree on a world](#running-a-tree-on-a-world): the mock world, [Unity](#running-a-tree-in-unity), [comparing the two](#compare_worldspy)
19. [What a run leaves behind](#what-a-run-leaves-behind)
20. [The graph](#the-graph)
21. [The prompts](#the-prompts)
22. [The scenes](#the-scenes)
23. [The scene photo is not sent to the model](#the-scene-photo-is-not-sent-to-the-model)
24. [Evaluation](#evaluation)
25. [Settings](#settings)
26. [Logging](#logging)
27. [Tests](#tests)
28. [Requirements](#requirements)
29. [Branches](#branches)
30. [Known gaps](#known-gaps)

---

## Quick start

Everything runs in the contextual-asr virtual environment, from the `pipeline` folder.

```bash
cd ~/Desktop/Contextual-asr/pipeline
source ../contextual-asr/venv/bin/activate      # then "python" is the right Python
```

Without activating, write `../contextual-asr/venv/bin/python` instead of `python`. The
system `python3` does not have py_trees, and macOS has no plain `python` command.

| To… | Run |
|---|---|
| open the window | `python main.py` |
| run a run's accepted tree on the mock world | `python run_tree.py --run data/runs/<mode id>/<run id>` |
| …the same, by the run's id alone | `python run_tree.py --run <run id>` |
| …pausing after every tick | `python run_tree.py --run <run id> --step` |
| run one attempt's tree | `python run_tree.py data/runs/<mode id>/<run id>/attempts/01/tree.xml --scene scene8` |
| run your latest run of a mode | `python run_tree.py --run $(ls -t data/runs/dynamic_creator \| grep -v README \| head -1) --step` |
| run an old run (made before the modes) | `python run_tree.py --run data/runs/<run id>` |
| run a tree in Unity (the scene open and in Play) | `python run_tree.py --run <run id> --world unity --unity-mode object` |
| …with the robot arm, twice as fast | `python run_tree.py --run <run id> --world unity --unity-mode arm --time-scale 2` |
| run one tree on the mock world and in Unity, and compare | `python compare_worlds.py --run <run id> --unity-mode object` |
| …the test tree of every scene | `python compare_worlds.py --suite tests/world_trees --unity-mode object` |
| run the tests | `python -m pytest tests -q` |
| install the requirements | `pip install -r requirements.txt` |

In the window: pick one of the nine scenes, type a command, choose a mode, press **Run
with ontology** or **Run without ontology** (one pipeline run each; see
[the window](#the-window)).

The API key goes in `.env` in the `pipeline` folder, as the line
`OPENAI_API_KEY=<your key>`. The file is not in git. An `OPENAI_API_KEY` set in the shell
takes precedence over the file.

---

## Words used in this README

| Word | Meaning |
|---|---|
| **run** | One press of **Run with ontology** or **Run without ontology**: one scene, one command, one mode, with or without the ontology, every attempt, in one folder `data/runs/<mode id>/<run id>/`. |
| **attempt** | One tree the generator wrote during a run. A run has 1 to 5 attempts (at most 2 syntax failures plus 3 judged trees; at most 3 in a mode without a judge); each keeps its own folder `attempts/NN/`. |
| **behavior tree** | A tree of nodes the robot runs from the top. Inner nodes decide the order; leaves act or check. |
| **node** | One element of the tree, one XML tag: `Sequence`, `FindOne`, `Place`, … |
| **composite** | A node with several children: `Sequence` or `Selector`. |
| **decorator** | A node that wraps exactly one child and changes how it runs or what it returns: `ForEach`, `Inverter`, `Retry`, `Repeat`, `Timeout`, `FailureIsSuccess`. |
| **leaf** | A node with no children: one of the four actions or the four find/check nodes. |
| **action** | A leaf that makes the robot do something: `Place`, `Pour`, `Shake`, `Close`. |
| **find node** | `FindOne` or `FindAll`: finds objects on the table by their properties and stores them on the blackboard. |
| **condition** | `HasProperty` or `HasCount`: succeeds or fails and changes nothing. |
| **status** | What a node returns when it runs: `SUCCESS`, `FAILURE` or `RUNNING` (not finished yet; run me again next tick). |
| **tick** | One pass over the tree from the root. A long task (a `ForEach` over five objects) takes several ticks. |
| **memory** | `memory="true"` on a `Sequence` or `Selector`: a child that returned `RUNNING` is resumed on the next tick instead of starting from the first child again. |
| **blackboard** | The py_trees shared store the nodes read and write while the tree runs: `/objects`, `/object`, `/palette`, … |
| **key** | The name of a blackboard entry. Written plain (`key="palette"`) where a node writes it, and `{palette}` where a node reads the object stored there. |
| **port** | A py_trees input that the XML parser wires to a blackboard key at build time. Every `{key}` argument is a port. |
| **generic tree** | A tree that never names a scene object. It describes the objects it needs by what the robot perceives and finds them while it runs, so the same tree works on any table. |
| **perception properties** | What the robot knows about each object: `type`, `color`, `liquid_color`, `graspable`, `holds_liquid`, `closed`, `in_use`, `marked` ([prompts/shared/perception.txt](prompts/shared/perception.txt)). |
| **mode** | Which of the three set-ups a run is made in: which creator prompt is loaded and whether the judge is called ([modes/README.md](modes/README.md), [modules/modes.py](modules/modes.py)). |
| **Static creator** | The mode `static_creator`: the creator gets only the command; no judge. |
| **Static creator & Dynamic judge** | The mode `static_creator_dynamic_judge`: the creator gets only the command; the judge sees the scene and the physical facts and sends a rejected tree back, up to three times. The default. |
| **Dynamic creator** | The mode `dynamic_creator`: the creator gets the command and the scene object list; no judge. All three creators get the same rules, the physical facts among them. |
| **generator**, **creator** | The model that writes the tree. In every mode it is asked to make the tree physically possible, with the physical facts; only the Dynamic creator also sees the table. |
| **syntax check** | The static check of the XML: can this tree be built, and does it follow the grammar? No physical rules. |
| **judge** | The model that decides whether a tree does what the user asked, in a physically possible way. |
| **world** | Something a tree can act on. It answers "which objects have these properties?" and carries out actions. The mock world or the Unity world. |
| **mock world** | The plain-Python world: a copy of one scene's objects plus the physical rules ([modules/mock_world.py](modules/mock_world.py)). |
| **Unity world** | The Unity simulation of the scene, behind the same interface ([modules/unity_world.py](modules/unity_world.py)); the protocol is [update/SIM_PROTOCOL.md](update/SIM_PROTOCOL.md). |
| **Unity mode** | How Unity carries out an action: `object` (the object moves on its own, in seconds) or `arm` (the robot arm does it, 30–95 s per action). |
| **time scale** | How fast Unity's clock runs: 1, 2, 3 or 4. |
| **executor** | `execute()` in [modules/executor.py](modules/executor.py): checks a tree, builds it for a world, ticks it to the end and records everything. |
| **trace** | What the executor records: for every tick, the nodes that ran, the blackboard reads and writes, the blackboard afterwards and the world's events. |
| **outcome** | The world's answer to an action: did it happen, why not, and did anything go wrong (`Outcome` in [modules/world.py](modules/world.py)). |
| **done** | An action that was carried out. |
| **refused** | An action the world would not carry out because a rule was broken. Nothing on the table changes. |
| **fault** | Something that went physically wrong although the action was carried out: `spill` (both worlds) or `disturbed` (Unity only: another object moved more than 1 cm). |
| **registry** | The tag → class map the py_trees parser builds the leaves from. |
| **old run** | A run made before the modes existed, directly in `data/runs/<run id>/`. It is shown with the mode it matches and "(old run)"; many of them first rewrote the command with the scene's object names (the enrichment stage, since removed). |

---

## What is where

```
pipeline/
├── main.py                  opens the window
├── run_tree.py              runs a tree on the mock world or in Unity from the terminal
├── compare_worlds.py        runs one tree on both worlds and shows where they differ
├── config.py                every path and setting, in one place
├── requirements.txt
├── core/
│   ├── pipeline.py          Stage, Pipeline, StageResult, StageStatus, Check, StageError
│   ├── run_context.py       RunContext: the run id, its mode and folder; lists and finds runs
│   └── logging_setup.py     the log files, the per-run logs, the window's log buffer
├── modules/
│   ├── scene.py             load_scene(): the objects of a scene, with unique ids
│   ├── command.py           CommandStage: the typed command
│   ├── modes.py             MODES, get(): the three modes, their prompt files, the judge or not
│   ├── llm.py               ask(): the one place that calls the OpenAI API
│   ├── prompt_files.py      load_prompt(): reads a prompt and its {{include: …}} lines
│   ├── generator.py         BTGenerator: asks for the tree; as_document() writes bt.xml
│   ├── xml_tree.py          extract_xml(), check_xml(), build_tree(): read, check, build XML
│   ├── tester.py            SyntaxTestStage: runs check_xml() and reports it
│   ├── judge.py             SemanticJudge: asks the judge, returns its form
│   ├── loop.py              run_generation_loop(): generator → check → judge, the caps
│   ├── loop_stage.py        GenerationLoopStage: runs the loop, writes attempts/ and bt.xml
│   ├── graph.py             TreeGraphStage: lays the tree out, the PNG, DOT and JSON
│   ├── bt_nodes.py          the 8 leaf node classes, REGISTRY and registry(world)
│   ├── world.py             the world interface: WorldObject, Outcome, World
│   ├── ontology.py          loads and checks ontology/ontology.json; is_a, affordances, the prompt text
│   ├── world_rules.py       what both worlds share: building objects, finding, ordering, the rules
│   ├── mock_world.py        MockWorld: a scene in Python, with the physical rules
│   ├── unity_client.py      UnityClient: the TCP connection to Unity, one request at a time
│   ├── unity_world.py       UnityWorld: the scene in Unity, behind the world interface
│   ├── worlds.py            build_world(): the one place that chooses mock or Unity
│   └── executor.py          execute(): run a tree on a world, the trace, the text output
├── gui/
│   ├── app.py               the window and its controller: the settings, the two panes
│   ├── run_pane.py          one pane: a run's header, its attempts and the five tabs
│   ├── stage_panel.py       one panel per pipeline module; the Checks table
│   ├── graph_view.py        the Tree graph tab's canvas
│   ├── log_view.py          the Log tab along the bottom
│   ├── execution_view.py    the Execution tab
│   └── execution_text.py    the Execution tab's text (testable without the window)
├── evaluation/              the study: commands, table versions, result check, runner, summary
│   └── results/<name>/      every evaluation run, in git (see Evaluation)
├── modes/                   one folder per mode: its prompts and a README of what each model sees
│   ├── README.md            the three modes side by side, and how to compare them
│   ├── static_creator/
│   ├── static_creator_dynamic_judge/
│   └── dynamic_creator/
├── ontology/
│   └── ontology.json        what each object is, what it can do, what each action needs
├── prompts/
│   ├── shared/              the prompt parts more than one mode includes; object_types.txt,
│   │                        generic_actions.txt and physical_facts.txt are generated from
│   │                        the ontology
│   ├── without_ontology/    perception.txt: what a run without the ontology uses instead
│   │                        of the shared one (see Runs without the ontology)
│   └── actions.txt          the older actions with object ids; not used
├── tests/                   the test suite
│   └── world_trees/         one test tree per scene, for compare_worlds.py --suite
├── update/                  task notes: what was changed and why, SCENES.md, SIM_PROTOCOL.md
└── data/                    runs (data/runs/<mode id>/<run id>/), world checks
                             (data/world_checks/) and logs (not in git)
```

---

## The window

Open it with `python main.py`.

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ status line …                                          [past runs ▾] [Run folder] │
├───────────────────┬──────────────────────────────┬───────────────────────────────┤
│ Scene [scene7 ▾]  │▌WITH ONTOLOGY                │▌WITHOUT ONTOLOGY              │
│ [scene photo]     │          [Run with ontology] │       [Run without ontology]  │
│                   │ scene7 · Static creator      │ scene7 · Static creator       │
│ Command           │ "Put all blocks into …"      │ "Put all blocks into …"       │
│ [               ] │ ● Built · 1 attempt · 8 s    │ ● Built · 2 attempts · 15 s   │
│                   │ Attempt [▾]                  │ Attempt [▾]                   │
│ mode   [▾]        │ Graph XML Checks Judge Exec. │ Graph XML Checks Judge Exec.  │
│ tree   [model ▾]  │ ┌──────────────────────────┐ │ ┌───────────────────────────┐ │
│ judge  [model ▾]  │ │          tree            │ │ │           tree            │ │
│ world  [Mock|…]   │ └──────────────────────────┘ │ └───────────────────────────┘ │
├───────────────────┴──────────────────────────────┴───────────────────────────────┤
│ [Log | Pipeline modules | Objects]                                        [Hide] │
└──────────────────────────────────────────────────────────────────────────────────┘
```

| Part | What it is |
|---|---|
| **Left column: the settings** | Everything a run is made with, for both panes: the scene menu and photo; the command box; the **mode** menu (**Static creator**, **Static creator & Dynamic judge**, **Dynamic creator**; the default is `DEFAULT_MODE`), and choosing one puts in the status line what a run in that mode will do; the tree and judge model menus and their reasoning-effort menus (the judge's are enabled only in Static creator & Dynamic judge); the **world** selector (**Mock**, **Unity**) and the **unity** selector (**Object**, **Arm**; enabled only for Unity), which decide where the Execution tabs run a tree. |
| **Middle and right: the two panes** | The run made **with** the ontology (teal, left) and the run made **without** it (amber, right; see [Runs without the ontology](#runs-without-the-ontology)). They are always equally wide. Each pane is the same class, [gui/run_pane.py](gui/run_pane.py), and keeps its own run. |
| **Pane header** | **Run with ontology** / **Run without ontology** starts a pipeline run with the settings on the left; only `payload['ontology']` differs. A run changes only its own pane, and the other one stays usable. One run goes at a time, so both buttons are off while a run is going. Under the title: the scene, mode, command, result, number of attempts and time **of the run in the pane**, since the settings may have changed since. An empty pane says "No run yet. Press Run with ontology." (or without). |
| **Top right: past runs** | Reopens any past run in the pane it belongs to: every run of the three mode folders and every old run, each shown as `<run id> · <mode title> · with ontology` (or `without ontology`; old runs with "(old run)"). Opening one of each compares them. A run made before the setting has no `ontology` entry: it goes into the left pane, and its header says "ontology not recorded". **Run folder** opens the folder of the latest run started or opened. |
| **Bottom tabs** | **Log**: every module's log as it happens; filter by module and level; **Log folder** opens `data/logs/`. **Pipeline modules**: one panel per stage (Scene, Command, Generation loop, Tree graph) of the latest run: a coloured dot, what it did, how long it took; open a panel for its details and a button for every file it wrote. **Objects**: the scene's object list with ids, colours, roles and positions (the judge and the Dynamic creator are shown this list; the Static creator is not). **Hide** puts the tabs away to give the trees the height; **Show** brings them back. |
| **Attempt menu** (in each pane) | Picks which attempt of the run the tabs below show: `1 · judge rejected`, `2 · judge accepted`, `1 · not judged` (a mode without a judge), `1 · syntax failed`, `1 · no code in the reply`. |
| **Tree graph tab** | The attempt's tree on a canvas: zoom with −, + or the mouse wheel, drag to pan, click a node to see its arguments. The tree fits its pane whenever the window changes size, until you zoom or drag it; **Fit** fits it and turns that on again. **Open image** opens `bt_graph.png`. |
| **XML tab** | The attempt's XML, with **Copy**. |
| **Checks tab** | Every syntax check with its result and line number. |
| **Judge tab** | The analysis, the verdict, the errors and the reason, and the tree outline the judge was shown. In a mode without a judge: "This mode has no judge." |
| **Execution tab** | **Run tree** runs the chosen attempt's tree on a fresh world of the run's scene (the mock world, or Unity after a reset, as the world selector says) and shows the whole execution (see [The Execution tab](#the-execution-tab)). |

---

## The modules of a pipeline run

| Module | File | What it does |
|---|---|---|
| Scene | [modules/scene.py](modules/scene.py) | Loads a scene and gives every object a unique id (`transparent_test_tube_1`). Produces the object list the judge and the Dynamic creator see. |
| Command | [modules/command.py](modules/command.py) | The typed command. Isolated so the ASR can replace it later without touching anything else. |
| Behavior tree | [modules/generator.py](modules/generator.py) | Asks the model for the tree as an XML document, using the mode's `creator_prompt.txt` ([modes/](modes/README.md)). Every creator gets the physical facts and is asked to make the plan physically possible; only the Dynamic creator is also shown the scene. |
| Syntax check | [modules/xml_tree.py](modules/xml_tree.py), [modules/tester.py](modules/tester.py) | Reads the XML with its line numbers, checks it, then builds it with the py_trees XML parser. Nothing physical: only whether the tree can be built and follows the grammar. |
| Semantic judge | [modules/judge.py](modules/judge.py) | Only in Static creator & Dynamic judge. Fills in the judgement form: accept or reject, the problems in its own words, and why. On a rejection that form becomes the generator's feedback. |
| Generation loop | [modules/loop.py](modules/loop.py), [modules/loop_stage.py](modules/loop_stage.py) | Reads the mode ([modules/modes.py](modules/modes.py)), then runs the three above until a tree is accepted or a cap is reached, and keeps every attempt's files apart. |
| Tree graph | [modules/graph.py](modules/graph.py) | Lays the tree out once and draws it on the canvas, to a PNG and to a `.dot` file. |

The generator, the syntax check and the judge are not separate panels in the window: they
run inside the **Generation loop** stage. Every model call goes through `llm.ask()`
([modules/llm.py](modules/llm.py)), which saves the exact system prompt, user message and
raw reply of the call in the run folder.

---

## The trees are XML, built by py_trees

The generator writes the tree in the BehaviorTree.CPP XML format, and py_trees 2.6 builds
it with its XML parser (`py_trees.parsers.behaviour_tree_xml.parse_behaviour_tree_xml`).

```xml
<root main_tree_to_execute="MainTree">
  <BehaviorTree ID="MainTree">
    <Sequence name="Root" memory="true">
      <FindOne name="FindBlueBox" key="box" type="box" color="blue"/>
      <FindAll name="FindPackages" key="packages" type="package"/>
      <ForEach name="ForEachPackage" source_key="packages" target_key="package">
        <Place name="PlacePackageInBox" obj="{package}" location="{box}"/>
      </ForEach>
    </Sequence>
  </BehaviorTree>
</root>
```

**The frame** is always `<root main_tree_to_execute="MainTree">` holding one
`<BehaviorTree ID="MainTree">`, which holds one root node: `<Sequence name="Root"
memory="true">`. Every node has a unique `name` of letters and digits.

**The nodes the grammar allows:**

| Node | Kind | Arguments | What it does |
|---|---|---|---|
| `Sequence` | composite | `name`, `memory` | runs its children in order and stops at the first failure |
| `Selector` | composite | `name`, `memory` | tries its children in order until one succeeds |
| `ForEach` | decorator | `source_key`, `target_key` | runs its child once for every item of a list |
| `Inverter` | decorator | — | "not": SUCCESS becomes FAILURE and back; only around `HasProperty` or `HasCount` |
| `Retry` | decorator | `num_failures` | runs its child again after a failure, up to `num_failures` times |
| `Repeat` | decorator | `num_success` | runs its child until it has succeeded `num_success` times |
| `Timeout` | decorator | `duration` (optional) | fails its child if it is still running after `duration` seconds |
| `FailureIsSuccess` | decorator | — | turns its child's FAILURE into SUCCESS |
| `Place` | action | `obj`, `location` | puts `obj` at `location` |
| `Pour` | action | `source`, `target` | pours the liquid in `source` into `target` |
| `Shake` | action | `obj`, `times` | shakes `obj` `times` times |
| `Close` | action | `obj`, `closing_obj` | closes `obj` with the cap `closing_obj` |
| `FindOne` | find | `key`, properties, `position`, `nth` | stores one object under `key` |
| `FindAll` | find | `key`, properties, `position`, `limit` | stores a list of objects under `key` |
| `HasProperty` | condition | `obj`, `property`, `value` | succeeds when the object has that property value |
| `HasCount` | condition | `key`, `count`, `comparison` | succeeds when a `FindAll` list has that many objects |

The decorators allowed are `GRAMMAR_DECORATORS` in [config.py](config.py).

**Who builds what.** The parser builds `Sequence`, `Selector` and the py_trees decorators
from their tag names itself; those are py_trees' own classes. The four actions and the
four find/check nodes are this project's classes in [modules/bt_nodes.py](modules/bt_nodes.py),
written as py_trees *ports* nodes (`py_trees.ports.BehaviourWithPorts`), because the
parser only builds leaves of that kind. They are passed to the parser as an explicit
`node_registry`, so it builds nothing else; `"auto"` is never used.

**How an attribute reaches a node.** An object argument such as `obj="{rack}"` is an
input port: the parser wires it to the blackboard key `/rack`. Every other attribute is a
constructor argument, converted to the type the class annotates (`times="2"` becomes `2`,
`marked="False"` becomes `False`).

**Names.** The parser prefixes every node name with its parents' names
(`Root.ForEachFlask.PlaceFlask`). After building, the nodes are renamed back to the names
in the XML (`_label()` in [modules/xml_tree.py](modules/xml_tree.py)), which the check
keeps unique. Each built node also gets an `arguments` dict with its XML attributes, which
the graph and the judge outline show.

**The parser accepts more than the prompt allows**, and its messages have no line
numbers. So [modules/xml_tree.py](modules/xml_tree.py) checks the document first, and
only a tree that passes is handed to the parser.

---

## Generic trees: find and check nodes

The generator writes **generic** trees, in every mode: the same tree does the task on any
table. It never names an object; the Static creator is not even shown them, and the
Dynamic creator is shown them only to check its tree against today's table. Instead the tree describes the objects
it needs by what the robot perceives, finds them while it runs, and the rest of the tree
refers to them through the blackboard.

**Perception properties** ([prompts/shared/perception.txt](prompts/shared/perception.txt), and the same
lists in [config.py](config.py); the types come from [the ontology](#the-ontology)):

| Property | Values | Setting |
|---|---|---|
| `type` | cube, cuboid, package, test tube, measuring cylinder, bottle, cup, test tube cap, box, crate, bowl, mortar, palette, test tube holder, foam test tube holder; a find node may also ask for a class: block, liquid_vessel, closure, receptacle, carrier, tube_holder | `PERCEPTION_TYPES` (from the ontology) |
| `color` | a lowercase colour name; glass is `transparent` | `PERCEPTION_COLOR_PROPERTIES` |
| `liquid_color` | the liquid's colour, `""` when it holds none | `PERCEPTION_COLOR_PROPERTIES` |
| `graspable` | `True` for objects the robot can pick up; `False` for boxes, crates, bowls, palettes, mortars and holders | `PERCEPTION_BOOLEAN_PROPERTIES` |
| `holds_liquid` | `True` when it contains liquid | `PERCEPTION_BOOLEAN_PROPERTIES` |
| `closed` | `True` when it is closed with a cap | `PERCEPTION_BOOLEAN_PROPERTIES` |
| `in_use` | `True` when it is a cap or lid that already closes a container; `False` for every object at the start and for everything that is not a cap | `PERCEPTION_BOOLEAN_PROPERTIES` |
| `marked` | `True` when it carries a marker, such as a marked package | `PERCEPTION_BOOLEAN_PROPERTIES` |
| `pour_container` | `True` for objects that can pour and be poured into (measuring cylinder, bottle, cup, bowl, mortar); derived from the type through the ontology, never stored | `PERCEPTION_BOOLEAN_PROPERTIES` (from the ontology) |
| `closable` | `True` for objects a cap or lid closes (test tube); derived from the type, never stored | `PERCEPTION_BOOLEAN_PROPERTIES` (from the ontology) |
| `area` | where it stands on the table: one of the 9 cells or 4 groups of [the location layer](#the-location-layer); worked out from the position, never stored | `PERCEPTION_LOCATION_PROPERTIES` |

**The four find and check nodes:**

- `FindOne(name, key, <properties>, position, nth)` stores the nth object (default 1) that
  has all the properties under `key`. It **fails** when fewer than `nth` objects match.
  `position` (`leftmost`, `rightmost`, `backmost`, `frontmost`; `FIND_POSITIONS`) and `nth`
  pick among several: "the second box from the left" is `position="leftmost" nth="2"`.
- `FindAll(name, key, <properties>, position, limit)` stores the list of all matching
  objects, or only the first `limit`. It **never fails**; the list can be empty. A
  `ForEach` loops over it, or a `HasCount` counts it.
- `HasProperty(name, obj, property, value)` checks one object while the tree runs, for
  "if …, otherwise …" commands.
- `HasCount(name, key, count, comparison)` succeeds when a `FindAll` list holds `count`
  objects. `comparison` is `"exactly"` (the default), `"at least"` or `"at most"`
  (`HAS_COUNT_COMPARISONS`). `key` is the plain key of a `FindAll`, never a `{key}`, a
  `FindOne` key or a `ForEach` target.

**The order objects are found in.** Without `position`, scan order: left to right (lowest
`y` first), and among objects with the same `y`, back to front (lowest `x` first). With
`position`: `leftmost` is lowest `y` first, `rightmost` highest `y` first, `backmost` lowest
`x` first, `frontmost` highest `x` first. Ties are broken by the other axis (see
[Finding objects](#finding-objects)).

**Choices.** `Inverter` means "not" and may only wrap `HasProperty` or `HasCount`. A
choice is a `Selector` with one branch per case, each starting with its condition;
"otherwise" is the condition again inside an `Inverter`, and a choice with no "otherwise"
ends in a branch made only of inverted conditions.

**Placement.** Find nodes can stand anywhere: inside a branch, inside a `ForEach`, or
after an action, so an object is found right before it is used. A key must only be stored
before it is used, in the order the tree runs.

**Who sees the scene.** In Static creator & Dynamic judge only the judge sees the scene's
objects, so it can work out what each find node finds on this table. Its reason must not
list the objects or their ids, so the creator's tree stays generic. In Dynamic creator
the creator sees them, and its prompt tells it never to write their ids. In every mode
the syntax check refuses a tree that names an object.

**A known limit.** There is no "the same property as another object" relation. A command
like "put each block in the box of the matching colour" makes the generator write one
branch per colour in the perception list, which gives very large trees.

---

## The blackboard and the `{key}` notation

The blackboard is py_trees' shared store. Find nodes and `ForEach` **write** to it; actions
and conditions **read** from it. In the XML there are two spellings:

| In the XML | Means | Used by |
|---|---|---|
| `{key}` (braces) | the object stored under `key`, read when the node runs (a port) | `obj`, `location`, `source`, `target`, `closing_obj` of the actions; `obj` of `HasProperty` |
| `key` (plain) | the name of a blackboard entry | where `FindOne`/`FindAll` store (`key`) and where `ForEach` writes each item (`target_key`); which list `ForEach` reads (`source_key`) and `HasCount` counts (`key`) |

```xml
<FindOne name="FindPalette" key="palette" type="palette"/>              <!-- WRITES /palette -->
<Place name="PlaceMarked" obj="{object}" location="{palette}"/>          <!-- READS /object and /palette -->
```

In the trace you see both sides:

```
WRITE /palette = brown_palette by FindPalette
READ  /palette = brown_palette by PlaceMarked
```

**The graph uses one rule:** braces always mean "read from the blackboard". So the graph
also draws the two keys that are read but written plain in the XML in braces:
`source_key = {objects}` on a `ForEach` and `key = {objects}` on a `HasCount`. That is
display only: the XML, the checks and the judge's outline keep them plain.

---

## Where the grammar comes from

The grammar the generation prompt gives the model (the composites `Sequence` and
`Selector` and the decorators) is based on the **py_trees** library:
<https://github.com/splintered-reality/py_trees>. The node names, their arguments and what
each one does follow py_trees 2.x (checked against the installed 2.6.0). Only the four
actions and the four find/check nodes are this project's own.

**The prompt is the grammar, and the syntax check enforces it.** `GRAMMAR_DECORATORS` in
[config.py](config.py) names the py_trees decorators the prompt allows. A tag the prompt
does not name, such as `OneShot`, `Parallel` or `SubTree`, is refused as "not allowed"
before the tree is built, even though the py_trees XML parser would build it.
[modules/xml_tree.py](modules/xml_tree.py) knows how to check every decorator in its
`DECORATORS` table, so widening the grammar is two edits: add the decorator to the prompt
and to `GRAMMAR_DECORATORS`. If you change one and not the other, the syntax check and the
prompt disagree.

---

## Who decides what

Each part has exactly one job, and they are deliberately kept apart.

| Part | Decides | Does not |
|---|---|---|
| Generator | What the command says to do, and in what order, and the steps the physical facts make necessary. | In the two Static modes: what each find node finds on today's table, which it never sees. |
| Syntax check | Whether the XML can be built, uses only the grammar, and stores every key before it is used. | What the tree means. No physical rules. |
| Semantic judge (Static creator & Dynamic judge only) | Whether the tree does what the user asked, in a physically possible way. | Write or repair trees. Judge node names or style. |
| Mock world | What happens on the table when the tree runs: what is found, what is refused, what goes wrong. | Whether the run was the right thing to do. |

A Static creator that shakes an open test tube because the command never mentioned a cap
is **intended**: in Static creator & Dynamic judge the judge catches it and the loop
repairs it, and in Static creator nothing does, which is what that mode measures. That
split is the point of the design: mistakes have to be able to reach the judge, so the
Static creator is not allowed to prevent them. The Dynamic creator is the opposite set-up:
the same knowledge, given to the creator instead.

---

## The three modes

Every run is made in one mode, chosen with the mode menu in the window's left column (the default is
`DEFAULT_MODE` in [config.py](config.py)). The code is shared: one generator, one judge,
one loop, one syntax check. A mode decides only which creator prompt is loaded and
whether the judge is called ([modules/modes.py](modules/modes.py)). Each mode has its own
folder in [modes/](modes/README.md), with its prompts and a README that says exactly what
every model sees in it, with real messages from a run.

| Mode id (code, folders, `summary.json`) | Title (window, README) | Creator sees | Judge |
|---|---|---|---|
| `static_creator` | Static creator | the command and the physical facts | none |
| `static_creator_dynamic_judge` | Static creator & Dynamic judge | the command and the physical facts | sees the scene and the physical facts; up to 3 rounds |
| `dynamic_creator` | Dynamic creator | the command, the physical facts and **the scene object list** | none |

**Static creator** ([modes/static_creator/README.md](modes/static_creator/README.md)).
The creator gets the command and the shared description of the robot, the perception,
the grammar, the actions and the physical facts. A tree that fails the syntax check is sent back; the first
one that passes is the result, final status `no_judge`. It shows what the creator
produces on its own, including the mistakes a judge would catch. Running its tree in the
Execution tab shows what those mistakes do on the table.

**Static creator & Dynamic judge**
([modes/static_creator_dynamic_judge/README.md](modes/static_creator_dynamic_judge/README.md)).
The same creator prompt, word for word (its `creator_prompt.txt` is one include line of
the Static creator's). Every tree that passes the syntax check goes to the judge, which
sees the scene object list and the physical facts. A rejected tree goes back with the
judge's errors and reason, up to three rejections.

**Dynamic creator** ([modes/dynamic_creator/README.md](modes/dynamic_creator/README.md)).
The creator gets the scene object list as well, and is asked to check its tree against
it. Nothing
judges it; the loop is the Static creator's. Its trees are still generic: it must not
name an object, and the syntax check refuses one.

Modes 1 and 2 differ only in the judge; modes 1 and 3 only in what the creator is given.
Modes 2 and 3 differ in two things at once: where the knowledge sits and how many tries
there are. [modes/README.md](modes/README.md) says how to compare them.

| | Static creator | Static creator & Dynamic judge | Dynamic creator |
|---|---|---|---|
| A failed syntax check | sent back with the errors, up to 3 trees | the same | the same |
| A tree that passes the syntax check | **is the result** | goes to the judge | **is the result** |
| A rejected tree | — | sent back with the judge's form | — |
| Final status | `no_judge` or `failed_syntax_cap` | `accepted`, `failed_judge_cap`, `failed_syntax_cap`, `judge_error` | `no_judge` or `failed_syntax_cap` |

`summary.json` records the mode as `mode` (the id) and `loop.mode` (`{"id", "title"}`).
Runs made before the modes are listed as the mode they match, with "(old run)": their
`loop.judge_enabled` false is Static creator, true or missing is Static creator & Dynamic
judge. Many of them first rewrote the command with the scene's object names (an
enrichment stage that has since been removed), so they are not exactly the new mode.

---

## The generation loop, its caps, and how a run ends

`run_generation_loop()` in [modules/loop.py](modules/loop.py), driven by
`GenerationLoopStage` in [modules/loop_stage.py](modules/loop_stage.py):

1. Send the generator the command (and, on a repair, the previous tree and its problems).
2. Take the XML out of the reply (`extract_xml()`). No XML at all counts as a syntax
   failure, and the generator is asked again.
3. Run the syntax check. On failure, send the errors back (step 1).
4. A mode without a judge (Static creator, Dynamic creator): stop here; the tree is the
   result (`no_judge`).
5. Static creator & Dynamic judge: send the judge the command, the tree as an outline, and its own earlier
   judgements. A reply that is not a valid form is asked again, up to
   `JUDGE_FORMAT_RETRIES` times.
6. `accept` → the run ends (`accepted`). `reject` → the form goes back to the generator
   (step 1).

The caps, all in [config.py](config.py) and counted per run:

| Setting | Default | Meaning |
|---|---|---|
| `SYNTAX_FAILURE_LIMIT` | 3 | The run ends at the 3rd tree the syntax check rejects. A reply holding no tree counts as one. |
| `JUDGE_REJECTION_LIMIT` | 3 | The run ends at the 3rd rejected tree, so the judge sees at most three. From the study design. |
| `JUDGE_FORMAT_RETRIES` | 2 | Extra judge calls when a reply is not a valid form. |

Syntax failures do not count toward the judge cap.

| Final status | Meaning |
|---|---|
| `accepted` | the judge accepted a tree; it is saved as `bt.xml` |
| `no_judge` | a mode without a judge: the first tree that passed the syntax check; saved as `bt.xml` |
| `failed_judge_cap` | the judge rejected 3 trees |
| `failed_syntax_cap` | 3 trees (or replies without a tree) failed the syntax check |
| `judge_error` | the judge never returned a valid form. **A judge that fails is never treated as an accept.** |
| `error` | something outside the loop failed |

---

## The judgement form

The judge answers with JSON and nothing else, re-validated by `parse_judgement()` even
when the model returns structured output:

```json
{"analysis": "The tree has every requested action, but Shake runs while the vial is open.",
 "verdict": "reject",
 "errors": ["vial is shaken while open"],
 "reason": "ShakeVialTwoTimes shakes the vial stored under vial while it is open and holds liquid."}
```

`analysis` is the first field on purpose. With structured output the model writes the
fields in the order of the schema, so it works through its checks before it commits to a
`verdict`. The analysis is saved in each attempt's `judge_form.json` and shown at the top
of the Judge tab, but it is **not** sent to the generator: the feedback is the errors and
the reason.

`errors` is a list of short phrases in the judge's own words. There is no fixed set of
categories.

A form without exactly the four keys, with an empty analysis, an accept carrying errors,
or a reject with no error or no reason, is refused, and the judge is asked again.

---

## What the judge sees on a later attempt

Every tree is a new judge call, but from the second judged tree on the message also carries
an `EARLIER JUDGEMENTS:` block before the `BEHAVIOR TREE:`: for each tree the judge already
judged in this run, the attempt number, the tree as an outline, and the verdict, errors and
reason it gave. The analysis is not repeated, and a tree that failed the syntax check is not
listed, because the judge never saw it. The judge prompt says these are for reference and
that the new tree is judged on its own merits. The block is saved with the rest of the
message in `attempts/NN/judge/01/user_message.txt`.

The outline the judge reads comes from `outline_for_judge()` in
[modules/loop.py](modules/loop.py): one node per line, its type, its arguments exactly as
in the XML, and its name in brackets, children indented.

---

## What the generator is told when a tree comes back

**The system prompt never changes.** On every attempt the generator gets its mode's
identical creator prompt. All the feedback goes into the **user message**:

```
COMMAND: shake the left test tube 3 times
PREVIOUS TREE:
<root main_tree_to_execute="MainTree">
  <BehaviorTree ID="MainTree">
    <Sequence name="Root" memory="true">
      <FindOne name="FindLeftTube" key="tube" type="test tube" position="leftmost"/>
      <Shake name="ShakeLeftTube" obj="{tube}" times="3"/>
    </Sequence>
  </BehaviorTree>
</root>
REVIEWER FINDINGS:
Problems: Shake runs while the tube is open.
Reason: ShakeLeftTube shakes the tube stored under tube while it is open and holds liquid, so the liquid will spill; it must be closed with a test tube cap first.
```

| Part | Where it comes from |
|---|---|
| `COMMAND:` | the same every attempt: the command exactly as typed |
| `PREVIOUS TREE:` | the exact XML of the tree that was sent back |
| `Problems:` | the judge's `errors` phrases, verbatim |
| `Reason:` | the judge's explanation, verbatim |

The generator learns *what* is wrong and *why*, in the judge's words. It never sees the
analysis, the JSON, or the judge's prompt.

`REVIEWER FINDINGS:` only exist in Static creator & Dynamic judge. A failed syntax check,
in every mode, uses the same shape, with `SYNTAX CHECK ERRORS:` in place of
`REVIEWER FINDINGS:` and each blocking check listed with its line number. A reply that held
no XML tree has no tree to send back, so it gets the demand alone:

```
COMMAND: shake the left test tube 3 times
Your reply contained no ```xml block with the tree. Return the tree.
```

**Only the last tree is sent.** On the third attempt the generator sees the second tree
and the second set of findings, not the whole history.

---

## What the syntax check checks

It is a *static* test: nothing runs. `check_xml()` in [modules/xml_tree.py](modules/xml_tree.py)
reads the document with its line numbers and checks it; only a tree that passes every
error check is handed to the py_trees XML parser, built with `bt_nodes.REGISTRY`, the node
classes **without a world**. The build proves the document really is a tree; the built
nodes cannot be ticked (see [The nodes act on a world](#the-nodes-act-on-a-world)).

| Group | Checks |
|---|---|
| Syntax | the reply is well-formed XML; it is a `<root main_tree_to_execute="MainTree">` holding exactly one `<BehaviorTree ID="MainTree">` with one root node; nothing but tags between the tags (a warning) |
| Structure | the root is a `Sequence` named `Root`; only the tags the prompt allows; no composite turns `memory` off, and a missing `memory="true"` is a warning (py_trees then uses true); a composite has children, a decorator exactly one, a leaf none; node names are unique across the tree; names are PascalCase (a warning); an `Inverter` wraps only `HasProperty` or `HasCount` |
| Arguments | every node gets exactly its own attributes; `times`, `num_failures`, `num_success` are whole numbers of 1 or more and `duration` a number above 0; every node has a name of letters and digits (no dots: the parser uses them to join names) |
| Objects | find nodes use only the properties and values in `PERCEPTION_*` (`type` from the closed list, colours lowercase, the rest `True`/`False`); `position` is one of `FIND_POSITIONS`; `nth` and `limit` are whole numbers of 1 or more; every key is a plain name stored once; every object argument is a `"{key}"` stored by a find node that runs earlier, or the `target_key` of a `ForEach` it sits inside; a `FindAll` list is only looped over or counted, and a `FindOne` object is never looped over; `HasCount` names the plain key of a `FindAll`, its `count` is a whole number of 0 or more and its `comparison` one of `HAS_COUNT_COMPARISONS`; curly braces appear only in object references |
| Build | the py_trees XML parser builds the tree, and the built tree holds every node the XML declares |

A failed *warning* is reported but does not stop the run; only a failed *error* does.
Every attempt's results are saved in `attempts/NN/tester_report.json` and shown in the
Checks tab.

There are **no physical rules here**. "A container holding liquid is closed before it is
shaken" is the judge's to make (or, in the Dynamic creator mode, the creator's), so a
`Shake` without a `Close` passes this stage.

---

## The ontology

[ontology/ontology.json](ontology/ontology.json) says in one file what each object is, what
it can do, and what each action needs. [modules/ontology.py](modules/ontology.py) loads it,
checks it, and answers questions about it (standard library only; it never imports
`config`, which reads from it).

```
object
├── block           [graspable]   cube, cuboid
├── package         [graspable]
├── liquid_vessel   [graspable]   test tube [closable], measuring cylinder, bottle, cup
├── closure         [graspable]   test tube cap
├── receptacle                    box, crate, bowl, mortar
└── carrier                       palette
    └── tube_holder               test tube holder, foam test tube holder
pour_container: measuring cylinder, bottle, cup, bowl, mortar
```

**The five sections:**

| Section | What it holds |
|---|---|
| `taxonomy` | A tree from the root `object`. A node with `kind: "type"` is a concrete type that perception reports: the object's name in the scene file without the word `marked`. A node with `kind: "class"` only groups types; perception never reports it, but a find node may ask for it. |
| `affordances` | What an object can do: `graspable`, `pour_container` (can pour and be poured into), `closable`. An affordance on a class holds for every type below it. A type without `graspable` is fixed. |
| `properties` | The perception properties (`type`, `color`, `liquid_color`, `graspable`, `holds_liquid`, `closed`, `in_use`, `marked`, `pour_container`, `closable`), each marked static or dynamic, with what changes it. A property with a `affordance` field is derived from that affordance of the object's type: nothing is perceived or stored. `applies_to` names the taxonomy nodes and affordances a property applies to: `closed` only to `closable` types (test tube), `in_use` only to `closure`, `marked` only to `package`, `holds_liquid` and `liquid_color` only to `liquid_vessel` and `pour_container`. `default` is the value it always has on every other object (`False`, or `""` for `liquid_color`). |
| `relations` | `fits` (a static fact: a test tube cap closes a test tube), and the state relations the worlds keep: `on` and `closed_by`. |
| `actions` | Place, Pour, Shake and Close: what each argument must be, the preconditions in the order and with the refusal sentences of `world_rules.RULES`, and the effects. Each action has a `prompt` sentence for `generic_actions.txt`, `_intro` is that file's opening, and three rules carry a `fact` sentence for `physical_facts.txt`. A rule may carry a `note` instead of a `fact`: Pour's "target is not closed" keeps its check and refusal (world_rules has the same rule) but never fails with the current types, because no closable type is a `pour_container`; it gets a fact again when one exists. |

**Who reads it:**

- [config.py](config.py): `PERCEPTION_TYPES` (the concrete types, in the ontology's order),
  `SUPPORT_OBJECTS` (every type without `graspable`), and the derived properties at the end
  of `PERCEPTION_BOOLEAN_PROPERTIES`.
- [modules/world.py](modules/world.py): `WorldObject` answers `pour_container` and
  `closable` from its type through the ontology (`__getattr__`); they are no fields, so
  `as_dict()` and the snapshots do not hold them.
- [modules/world_rules.py](modules/world_rules.py): `POUR_CONTAINERS` (the types with
  `pour_container`) and `CAPS_FIT` (the relation `fits`).
- `world_rules.matches()`: an object matches `type=X` when `ontology.is_a(obj.type, X)`.
- The syntax check ([modules/xml_tree.py](modules/xml_tree.py)): a `type` value must be a
  type or a class, not the root `object`.
- Four generated prompt parts, written by `python -m modules.ontology --write`
  (`python -m modules.ontology` prints them without writing). **Never edit them by hand**:
  change `ontology.json` and write them again; `tests/test_ontology.py` fails while one is
  out of date.
  - [prompts/shared/object_types.txt](prompts/shared/object_types.txt): the type
    hierarchy, the graspable, pour_container and closable lines, the sentence that tells
    the creator to search by affordance (from `affordances._use`), and which objects
    each property applies to; included by `perception.txt`, so every mode and the judge
    get it.
  - [prompts/shared/locations.txt](prompts/shared/locations.txt): the `area` property,
    the view, the nine areas and four groups, when to use `area` and when `position`, and
    the lines in metres; generated from the `locations` section (`locations_text()`) and
    included by `perception.txt` after `object_types.txt`.
  - [prompts/shared/generic_actions.txt](prompts/shared/generic_actions.txt): the actions'
    `_intro` and `prompt` sentences; every mode includes it.
  - [prompts/shared/physical_facts.txt](prompts/shared/physical_facts.txt): the `fact`
    sentences, in the order of the actions; only the Dynamic creator and the judge include
    it.

**Type lists in the texts.** A sentence in `ontology.json` names types through a
placeholder: `[[any: X]]` becomes the concrete types that match `X`, in taxonomy order and
joined with "or", and `[[all: X]]` the same joined with "and". `X` is terms joined with
`and` and `or`; a term is a taxonomy node or an affordance, optionally after `not`, so
`[[any: graspable and pour_container]]` becomes "measuring cylinder, bottle or cup". The
loader refuses a placeholder with an unknown name or one that matches no type. There are
no brackets, so the loader also refuses names that would make a placeholder ambiguous: a
taxonomy node or affordance whose name holds the word "and" or "or" or starts with "not",
and a name that is both a taxonomy node and an affordance.

**Asking for a class.** A find node or `HasProperty` may use a class as the type, and then
finds every object whose type lies below it. `type="block"` finds every cube and cuboid;
`type="receptacle"` finds boxes, crates, bowls and mortars but not a palette;
`type="tube_holder"` finds both kinds of holder, while `type="test tube holder"` still
finds only that type. Both worlds use the same `world_rules.matches()`, so the mock world
and Unity find the same objects.

**Asking for an affordance.** A find node or `HasProperty` may also use
`pour_container="True"` or `closable="True"`, like `graspable`. Nothing new is perceived:
the ontology answers from the object's type. "Every vessel that holds liquid and can pour"
is one find node:
`<FindAll … type="liquid_vessel" holds_liquid="True" pour_container="True"/>`.
The generated perception part tells the creators to do this: after the affordance lines
comes the sentence in `affordances._use` ("When the command or an action needs objects
that can do something, ask for it in the find node with one of these properties, not with
one find node per type"), with `{names}` filled in. Its example is on purpose the pour
*target* (`type="receptacle" pour_container="True"`), not the pour source. The loader
checks it: it must say `{names}`, every `type="…"` in it must be a taxonomy node, and every
`…="True"` an affordance property.

### The location layer

The `locations` section says where an object stands, the second half of the ontology: a
find node names a general location (an **area**), each object has a specific location (its
position), and an object matches when it has the right type and lies in the area
(`is_a ∧ is_in`).

```xml
<FindAll name="FindFrontPackages" key="packages" type="package" area="front"/>
```

- **The view.** All directions are as seen in the scene image. The camera looks from the
  front edge of the table toward the robot: left is smaller `y`, right is larger `y`; back
  is smaller `x` (the robot's side), front is larger `x` (the camera's side).
- **The thirds.** The table is cut into thirds each way. Columns: `y = -0.20` and `+0.20`
  (thirds of the table's `y` range, -0.60 to 0.60). Rows: `x = 0.283` and `0.567` (thirds
  of the table in front of the robot, `x` 0 to 0.85). A position exactly on a line belongs
  to the middle or center third. The table's size comes from Unity's `FrankaTable`
  collider and is the same in every scene.

  |  | left (`y < -0.2`) | center | right (`y > 0.2`) |
  |---|---|---|---|
  | **back** (`x < 0.283`) | back left | back center | back right |
  | **middle** | middle left | center | middle right |
  | **front** (`x > 0.567`) | front left | front center | front right |

- **9 cells and 4 groups.** `left`, `right`, `back` and `front` each hold the three cells
  along their side: `area="left"` finds back left, middle left and front left. There is no
  group for a whole middle row or center column; `center` is the single middle cell. The
  root `table` holds everything and is not a value a tree may use.
- **Nothing is stored.** `WorldObject.area` is `ontology.area_of(position)`, worked out
  whenever it is asked for, so it changes when `Place` moves the object. `as_dict()` and
  the snapshots have no `area`. `world_rules.matches()` checks `ontology.is_in(obj.area,
  value)`, so the mock world and Unity find the same objects; nothing changed in Unity.
- **Area or position.** `area` names a part of the table ("every cube on the left side" is
  `area="left"`); `position` compares objects with each other ("the cube on the left" is
  `position="leftmost"`). `locations.txt` says so; the creator prompts give only the
  position half.
- **The orders were renamed to the same view:** `nearest` is now `backmost` (lowest `x`
  first) and `farthest` is `frontmost` (highest `x` first). The old names are refused.
- The syntax check refuses an `area` that is not in `ontology.areas()`, such as `table`,
  `middle` or `left side`. The loader refuses a `locations` section with a missing cell, a
  group that does not hold exactly its row or column, an `is_in` to an unknown area, an
  area named like a taxonomy node or affordance, or lines not in increasing order.

**Adding an object type:**

1. Add it under its class in `ontology/ontology.json`, with an affordance if it needs one
   (for example `pour_container`, or `closable` and a `fits` fact).
2. Check it against each property's `applies_to`: should `closed`, `marked` or
   `holds_liquid` apply to it? If so, the type must lie below a node or have an affordance
   that the property names.
3. Run `python -m modules.ontology --write`. It regenerates all three prompt parts, and
   the action and fact sentences then name the new type by themselves.
4. Run `python -m pytest tests -q`.

The type's name must equal the object's name in the scene files (without `marked`), and
Unity must know the object.

**Not in it yet:**

- The worlds still carry their own rule code (`world_rules.RULES`). `tests/test_ontology.py`
  keeps it equal to the ontology's action rules: on every scene and 40 random states per
  scene, both refuse exactly the same actions with the same sentences. The one allowed
  difference: for a cap that closes a tube, `world_rules` names the tube and the ontology
  says "a container".

### Runs without the ontology

To see what the ontology changes, a run can be made without it: the window's right pane
(**Run without ontology**), or `payload['ontology'] = False`. It works in all three modes.
`True` (the default) is exactly the run described above. `False` changes two things, and
nothing else: the modes, the loop, the worlds and the executor are the same.

**The prompts.** A run without the ontology takes a shared prompt file from
[prompts/without_ontology/](prompts/without_ontology) instead, when one of the same name is
there (`load_prompt(path, use_ontology=False)` in
[modules/prompt_files.py](modules/prompt_files.py)). There is one:
[perception.txt](prompts/without_ontology/perception.txt). It is the shared
`perception.txt` with its two include lines (`object_types.txt` and `locations.txt`)
replaced by a plain list: the 15 types with no classes, no affordances and no `applies_to`
lines, and in plain words which objects are fixed and which can be poured into. It ends with
one sentence on directions (as seen in the scene image; back is the robot's side, front the
camera's). So there is no `area`, no class and no affordance in it. Every other shared file
is the same in both kinds of run, and the mode prompts are the same file either way.

**The syntax check.** `check_xml(text, use_ontology=False)` refuses the classes (`block`,
`liquid_vessel`, `closure`, `receptacle`, `carrier`, `tube_holder`) and the properties
`pour_container`, `closable` and `area` (`xml_tree.ONTOLOGY_PROPERTIES`), in find nodes and
in `HasProperty`. Its messages go back to the creator, so they never list these words as
allowed. The generation loop passes the setting on.

**The record.** `summary.json` has `ontology: true` or `false` (and the generator, the judge
and the loop record it too); the run menu shows `with ontology` or `without ontology` after
the mode. A run made before the setting has no `ontology` entry.

A tree made without the ontology runs on both worlds like any other: it only uses what the
worlds already understand.

---

## Running a tree on a world

A pipeline run never runs its tree. Running is a separate step: the executor takes an XML
tree and a world, ticks the tree to the end, and records what every node did.

```
XML ──► check_xml() ──► Blackboard.clear() ──► build_tree(xml, registry(world)) ──► tick, tick, tick… ──► result
                                                                    │                       │
                                                                    ▼                       ▼
                                                            nodes ask the world      trace of every tick
```

### The world interface

[modules/world.py](modules/world.py) defines what any world must offer. The tree's nodes
only ever talk to this interface, so the mock world and the Unity world are swapped
without changing the nodes.

**`WorldObject`**: one object on the table. Its field names are the perception property
names, so a node can read a property with `getattr(obj, "marked")`.

| Field | Meaning |
|---|---|
| `id` | the scene id, e.g. `white_marked_package_1` |
| `type`, `color`, `liquid_color` | as in [the perception properties](#generic-trees-find-and-check-nodes) |
| `graspable`, `holds_liquid`, `closed`, `in_use`, `marked` | `True` / `False` |
| `position` | `{'x', 'y', 'z'}` in metres |
| `on` | the id of the location it stands on or in; `None` on the table. A cap that closes a container is not in a location, so its `on` is `None` |
| `closed_by` | the id of the cap that closes it; this is the only place a cap's container is recorded |
| `spilled` | liquid was spilled from it |

It prints as its id, so the blackboard stays readable, and `as_dict()` gives it as JSON.

**`Outcome`**: the world's answer to an action.

| Field | Meaning |
|---|---|
| `action_happened` | `True` when the action was carried out; `False` when it was refused, and then nothing changed |
| `reason` | for a refusal, why, in one sentence that names the objects; for a fault, what went wrong |
| `fault` | something that went physically wrong although the action was carried out (`"spill"`, `"disturbed"`, or both as `"spill,disturbed"`); `''` otherwise |

**`World`**: the methods.

| Method | What it does |
|---|---|
| `perceive(properties, position=None)` | every object that has all the properties, in order |
| `matches(obj, properties)` | `True` when `obj` has all the properties, by the same rule as `perceive` |
| `place(obj, location)`, `pour(source, target)`, `shake(obj, times)`, `close(obj, closing_obj)` | carry out an action; return an `Outcome` |
| `snapshot()` | the whole table as JSON-ready data: every object, and every fault so far |
| `take_events()` | the actions carried out since the last call, oldest first, then forgets them |

### The mock world

`MockWorld` in [modules/mock_world.py](modules/mock_world.py) keeps a list of
`WorldObject`s and changes them as actions run. `MockWorld.from_scene(load_scene("scene6"))`
builds one from a scene; every call makes **fresh copies**, so two worlds never share an
object, and the scene files are never changed.

What the two worlds share is in [modules/world_rules.py](modules/world_rules.py): how an
object is built from the scene, how objects are found and ordered, and the rules that
refuse an action. Both worlds call the same functions, so they find the same objects in
the same order and refuse the same actions with the same sentences.

**From a scene object to a `WorldObject`** (`from_scene_object()`):

| Field | From the scene |
|---|---|
| `type` | the object's name with the word `marked` removed (`marked package` → `package`) |
| `marked` | `True` when the name contains `marked` |
| `color`, `liquid_color` | the scene's colours, lowercase; `liquid_color` is `''` when it holds no liquid |
| `graspable` | `False` for the role `valid location` (`SUPPORT_OBJECTS` in [config.py](config.py)) |
| `holds_liquid` | `True` when the scene gives it a liquid |
| `closed` | `False`: at the start nothing is closed |
| `in_use` | `False`: at the start no cap closes anything |
| `on` | from `INITIAL_ON` in [modules/mock_world.py](modules/mock_world.py), because the scene files do not record it: in scene4 the five cuboids start in `dark_green_crate_1`, in scene7 the ten cubes and cuboids on `brown_palette`, in scene8 the three test tubes in `grey_test_tube_holder`. These come from the Unity scenes. Every other object starts with `None`. (The Unity world takes `on` from Unity itself.) |

#### Finding objects

`perceive()` keeps the objects for which `matches()` is true, then sorts them:

- **Colours match loosely** (`color` and `liquid_color` only): a colour matches when it is
  equal, or when the object's colour **ends with it as a whole word**, ignoring case. So
  `red` finds `transparent red`, `green` finds `dark green`, but `transparent` does not
  find `transparent red`, and `red` does not find `infrared`. `''` matches only `''`.
- **Everything else must be equal**: `type`, and `True`/`False` as booleans.
- **A property no object has** matches nothing. **No properties at all** matches every
  object, which is why `FindAll key="objects"` on its own also finds boxes and palettes.
- **The order** (`ORDERS`), with a second key so a tie always has the same answer:

| `position` | Sort by |
|---|---|
| none (scan order) | `y`, then `x` |
| `leftmost` | `y`, then `x` |
| `rightmost` | `-y`, then `x` |
| `backmost` | `x`, then `y` |
| `frontmost` | `-x`, then `y` |

#### Three results of an action

Every action ends in one of three ways:

| Result | `Outcome` | The table | Shown as | Node status |
|---|---|---|---|---|
| **done** | `action_happened=True` | changed as intended | `done` | SUCCESS |
| **done with a fault** | `action_happened=True, fault="spill"` | changed, and something went wrong | `done, FAULT: spill` (red) | SUCCESS, or FAILURE when `MOCK_SPILL_FAILS_ACTION = True` |
| **refused** | `action_happened=False`, reason | **nothing changed** | `refused — <reason>` (red) | FAILURE |

A **refusal** means the action could not take place. A **fault** means it took place but
caused a mess. The world always reports what really happened; the action node decides what
a fault means for its status.

#### The rules: when an action is refused

Each action checks its rules in order and refuses with the **first** one that is broken.
The tables are at the top of [modules/world_rules.py](modules/world_rules.py), and both
worlds use them; the Unity world refuses by them before anything is sent to Unity. Every
action also refuses an object id that is not on the table ("… is not on the table").

**`Place(obj, location)`** (`PLACE_RULES`). Effect: `obj.on = location.id`, and `obj` takes
the location's position.

| Rule | Refused with |
|---|---|
| `obj` is graspable | `<obj> is fixed and cannot be grasped` |
| `location` is not graspable | `<location> is not a place to put things` |
| they are different objects | `<obj> cannot be placed on itself` |
| `obj` is not a cap closing something (some container's `closed_by` is `obj`) | `<obj> closes <container> and cannot be moved on its own` |

**`Pour(source, target)`** (`POUR_RULES`). Effect: the target holds the source's liquid
(`"mixed"` once two different liquids have reached it, even if one was poured on); the
source is empty.

| Rule | Refused with |
|---|---|
| `source` is graspable | `<source> is fixed and cannot be grasped` |
| `source` holds liquid | `<source> holds no liquid` |
| `source` is not closed | `<source> is closed and cannot be poured from` |
| they are different objects | `<source> cannot be poured into itself` |
| `source` is a type in `POUR_CONTAINERS` (measuring cylinder, bowl, bottle, cup, mortar); a test tube is not | `<source> cannot pour` |
| `target` is a type in `POUR_CONTAINERS`; a box, crate, palette, test tube holder or test tube is not | `<target> cannot be poured into` |
| `target` is not closed | `<target> is closed; nothing can be poured into a closed container` |

**`Shake(obj, times)`** (`SHAKE_RULES`). Effect: none, unless it spills (below).

| Rule | Refused with |
|---|---|
| `obj` is graspable | `<obj> is fixed and cannot be grasped` |
| `times` is a whole number of 1 or more (`True` is not) | `<obj> cannot be shaken <times> times; times must be a whole number of 1 or more` |

**`Close(obj, closing_obj)`** (`CLOSE_RULES`). Effect: `obj.closed = True`,
`obj.closed_by = closing_obj.id`, and the cap's `on` becomes `None`: the cap is lifted onto
the container, which is not a location, as in Unity. The cap's `in_use` becomes `True`.

**`in_use`** is set in one place, `apply_in_use()` in [modules/world.py](modules/world.py): an
object is in use exactly when some other object's `closed_by` is its id. The mock world
calls it after a Close that is done (a refused Close changes nothing); the Unity world
calls it every time it applies Unity's state, so it follows the `closed_by` Unity reports.
Nothing sets it back, as there is no Open action; a reset gives the start state. A find
node with `in_use="False"` therefore finds only the caps that are still free, so a loop
over the tubes takes a new cap each time. The end-of-run table shows a cap as
`closes <tube>, in use`.

| Rule | Refused with |
|---|---|
| `closing_obj` is a cap that fits `obj` (`CAPS_FIT`: a test tube cap fits a test tube) | `<closing_obj> is not a cap or lid that fits <obj>` |
| `closing_obj` is graspable | `<closing_obj> is fixed and cannot be grasped` |
| `obj` is not already closed | `<obj> is already closed` |
| the cap does not already close another object | `<closing_obj> already closes another container; one cap closes one container` |

#### Faults

The mock world has one fault: **`spill`**. (Unity can also report **`disturbed`**: another
object moved more than 1 cm.) Shaking an object that holds liquid and is not
closed sets `spilled = True` and returns
`Outcome(action_happened=True, fault="spill", reason="<obj> was shaken while open and spilled")`.
It follows the first physical fact in
[prompts/shared/physical_facts.txt](prompts/shared/physical_facts.txt). Every fault is kept
in the world's `faults` list for the whole run, and `snapshot()["faults"]` returns it. A
spilled object still holds its liquid.

`MOCK_SPILL_FAILS_ACTION` in [config.py](config.py) decides what an action node makes of a
fault: `False` (default), the node succeeds; `True`, it fails. Either way the world reports
the fault. That is a question for the supervisor.

So a tree can end in **SUCCESS and still have a fault**: shaking an open tube is done, but
the liquid is on the table.

### The nodes act on a world

The leaf classes in [modules/bt_nodes.py](modules/bt_nodes.py) really act: each one's
`act()` asks the world. The world reaches a node through its **class**:

- `REGISTRY` is the plain tag → class map, with `world = None`. The syntax check builds with
  it and never ticks. Ticking a node without a world raises
  `RuntimeError: … was built without a world; build the tree with bt_nodes.registry(world)`.
- `registry(world)` makes, for every node class, a subclass carrying `world` as a class
  attribute. The executor builds with it, so every node py_trees creates can use
  `self.world`. It must be a real subclass and not `functools.partial`: py_trees converts
  `marked="False"` to `False` and `limit="2"` to `2` by reading the class's and its parents'
  `__init__`, which a partial hides.

| Node | What `act()` does | Status |
|---|---|---|
| `FindOne` | `world.perceive(properties, position)`, then writes the nth object to the blackboard under `key` | FAILURE when fewer than `nth` match |
| `FindAll` | `world.perceive(...)`, then writes the list (or the first `limit`) under `key` | always SUCCESS, even for `[]` |
| `HasProperty` | reads `obj` through its port; `True`/`False` values become booleans; `world.matches(obj, {property: value})` | SUCCESS or FAILURE; colours match loosely here too |
| `HasCount` | reads the list under `key`, compares its length with `count` | SUCCESS or FAILURE |
| `Place`, `Pour`, `Shake`, `Close` | read their objects through their ports and call `world.place(...)` etc. | from the `Outcome` (`_Action.report()`) |

Find nodes create their blackboard client on their first tick, not when they are built, so
the syntax check's builds register nothing. Every node leaves a `feedback_message`: one
sentence about what it did (`placed white_package_1 in blue_box`, `found only 0 object(s)
with type='cup'`), which the trace shows.

`ForEach` is our own decorator (`bt_nodes.ForEach`, in `REGISTRY`, so the parser takes it
before py_trees' built-in one): when it starts it reads the list at `source_key`; it
writes one item to `target_key`, runs its child, and moves to the next item on the next
tick (returning RUNNING); it succeeds after the last item and fails as soon as its child
fails. For an **empty list** it succeeds at once and never ticks its child. py_trees' own
`ForEach` ticks its child once even then, because every py_trees decorator ticks its child
before its own `update()`: a loop over nothing stopped with `NoDataAvailable`, or did its
action once.

### The executor

`execute(tree_xml, world, max_ticks=None)` in [modules/executor.py](modules/executor.py):

1. **Check.** `xml_tree.check_xml(tree_xml)`. If it fails, return at once with status
   `INVALID` and the errors. A tree that fails the check is never ticked.
2. **Empty the blackboard.** The py_trees blackboard is global, so without
   `Blackboard.clear()` a run would see the previous run's values. The activity stream,
   which records every read and write, is switched on.
3. **Build for this world.** `xml_tree.build_tree(tree_xml, bt_nodes.registry(world))`,
   wrapped in a `py_trees.trees.BehaviourTree` with a `SnapshotVisitor`, which records which
   nodes ran in each tick.
4. **Tick** until the root returns SUCCESS or FAILURE, or until `max_ticks`
   (`EXECUTION_MAX_TICKS`, 200). A node that raises stops the run with status `ERROR` and
   its message; it never crashes the program.
5. **Record every tick** (one trace entry each):
   ```python
   {'tick': 3,
    'visited':    [{'node': 'PlaceUnmarkedObject', 'type': 'Place', 'status': 'SUCCESS',
                    'feedback': 'placed white_package_2 in blue_box'}, …],
    'activity':   [{'key': '/object', 'action': 'READ', 'by': 'PlaceUnmarkedObject',
                    'value': 'white_package_2'}, …],
    'blackboard': {'/bluebox': 'blue_box', '/object': 'white_marked_package_2', …},
    'events':     [{'action': 'Place', 'arguments': {'obj': 'white_package_2',
                    'location': 'blue_box'}, 'action_happened': True,
                    'reason': '', 'fault': ''}]}
   ```
   Names are the short XML names; objects are their ids; the first write to a key is
   shown as `WRITE`; a port read that py_trees logs twice is shown once.
6. **Return** the result:

| Key | Meaning |
|---|---|
| `status` | `SUCCESS`, `FAILURE`, `RUNNING` (not finished at `max_ticks`), `INVALID` (failed the check), `ERROR` (a node raised) |
| `stopped` | `finished`, `max_ticks`, `invalid` or `error` |
| `ticks` | how many ticks ran |
| `trace` | one entry per tick, as above |
| `final_table` | `world.snapshot()`: every object, and every fault |
| `check_errors` | the blocking check messages, for `INVALID` |
| `error` | the message, for `ERROR` |

The result goes through `json.dumps`. `format_trace(result)` turns it into the text
`run_tree.py` prints: per tick the nodes that ran, the blackboard reads and writes, the
world's events and the blackboard afterwards; then the status, where every graspable object
ended up, and the faults.

### `run_tree.py`

The terminal command around `execute()`. It reads the XML, builds a fresh world of the
scene with `build_world()` (the mock world by default, Unity with `--world unity`), prints
`World: …`, calls `execute()` and prints `format_trace()`.

```bash
python run_tree.py --run data/runs/<mode id>/<run id>  # the run's bt.xml, on the run's scene
python run_tree.py --run <run id>                      # the same run, found by its id
python run_tree.py --run data/runs/<run id>            # an old run, made before the modes
python run_tree.py tree.xml --scene scene6             # any XML file, on the scene you name
python run_tree.py --run <run id> --step               # pause after every tick (Enter)
python run_tree.py --run <run id> --json out.json      # also save the full result
python run_tree.py --run <run id> --world unity        # in Unity (object mode, time scale 1)
python run_tree.py --run <run id> --world unity --unity-mode arm --time-scale 2
```

- `--run` takes a run folder or a run id, finds the run in whichever mode folder it is
  (or among the old runs, `RunContext.find()`), and takes the tree from its `bt.xml` and
  the scene from its `summary.json`. A run without an accepted tree has no `bt.xml`; run
  one of its attempts instead.
- To run a particular attempt, give its `attempts/NN/tree.xml` with `--scene`.
- In a terminal, refusals and faults are printed in red; written to a file or a pipe, the
  text has no colour codes.
- Runs from before the switch to XML have no `tree.xml` and cannot be run.
- `--world`, `--unity-mode` and `--time-scale` default to `EXECUTION_WORLD`,
  `UNITY_ACTION_MODE` and `UNITY_TIME_SCALE` in [config.py](config.py). With `--json`
  the file also gets an `execution` block: the world, the Unity mode and the time scale.
- When Unity cannot be used, the command stops with one sentence that says what to do
  (see [the errors](#when-unity-cannot-be-used)) and exit code 1.

### The Execution tab

The same executor, in the window. Reopen a run (or finish one), choose an attempt in the
**Attempt** menu, choose the **World** (and for Unity the **Mode**), open **Execution**,
press **Run tree**. Every press uses a fresh world of the run's scene: a new mock world,
or Unity after a `reset`.

- The button is greyed out, with the reason next to it, when the attempt has no XML tree,
  did not pass the syntax check, or a pipeline run is in progress.
- Choosing another attempt empties the view until **Run tree** is pressed again.
- The whole execution is shown at once, read-only:
  1. a header: attempt number, status, why it stopped, ticks, faults, the last failure
     (the failed action or check in the last tick of a failed run, or the error), and
     where it ran (`World: mock`, or `World: unity    Mode: arm    Time scale: 1`);
  2. every tick, under "Tick N": the nodes that ran (SUCCESS green, FAILURE red, RUNNING
     amber, with their feedback), the blackboard reads and writes (writes bold), the
     blackboard after the tick (new keys marked `← new`, changed keys `← changed`), and the
     world's events (`done`; `done, FAULT: …` and `refused — …` in red);
  3. the table at the end: where every graspable object is, what is closed, what holds
     which liquid, and the faults.

  If Unity cannot be used, the tab shows the error sentence instead.

The text comes from `execution_lines()` in [gui/execution_text.py](gui/execution_text.py),
which needs no window and is tested on its own.

### Running a tree in Unity

`UnityWorld` in [modules/unity_world.py](modules/unity_world.py) is the same world
interface, carried out in the Unity simulation. Unity is the server, on
`127.0.0.1:8053`; [modules/unity_client.py](modules/unity_client.py) connects to it and
sends one request at a time. Every message is a 4-byte big-endian length followed by
UTF-8 JSON. The protocol is [update/SIM_PROTOCOL.md](update/SIM_PROTOCOL.md).

**Before a run**, open the run's scene in Unity and press **Play**. Then:

```bash
python run_tree.py --run <run id> --world unity --unity-mode object
```

or, in the window, set **World** to **Unity**, pick **Object** or **Arm**, and press
**Run tree**.

**What happens when the world is built** (`UnityWorld.from_scene()`):

1. `hello`: Unity must speak protocol 1, offer the chosen mode, and have this scene open.
2. `set_time_scale`, then `reset`: the scene goes back to its start.
3. `state`: every object of the scene file must be in Unity, no other object may be, and
   each must be within 3 cm (`UNITY_POSITION_TOLERANCE_M`) of its position in the file.
4. The objects are built from the scene files with the same `from_scene_object()` as the
   mock world (type, colour, graspable, marked), and what changes is taken from Unity's
   state: `position`, `on`, `closed_by` (and so `closed` and the caps' `in_use`), `holds_liquid` (fill above
   0.001), `liquid_color` (Unity's `liquid_name`) and `spilled`.

**Finding objects** refreshes the state from Unity first, then uses the same matching and
ordering as the mock world.

**An action** is first checked against the shared rules. A refused action is **never sent
to Unity**; its event has `world: "pipeline"`. Otherwise the pipeline sends `act` with the
action and the mode (Close's `closing_obj` is sent as `cap`) and waits for the answer, which
in arm mode takes 30–95 s. The answer's `action_happened` becomes the `Outcome`'s, with its
`reason` and `fault`, and the objects in the answer update the table. Every event also
records Unity's `code`, `duration_s` and `world: "unity"`. An `act` answer without
`action_happened`, or a lost connection during an action, makes the action not done (code
`protocol` or `connection`). The nodes still return only SUCCESS or FAILURE.

`snapshot()` also gives `world`, `mode` and `time_scale`. The connection is closed with
`disconnect()` (`close()` is the Close action); `run_tree.py` and the Execution tab do
this through `release()` in [modules/worlds.py](modules/worlds.py), next to
`build_world()`, the one function both use to choose the world.

#### When Unity cannot be used

The run stops before the first tick with a `UnityError`, whose sentence says what to do:

| Cause | Message (shortened) |
|---|---|
| Unity is not in Play, or not running | `Unity is not reachable on 127.0.0.1:8053. Open the scene in Unity and press Play.` |
| another scene is open | `Unity has scene4 open, but this run is for scene1. Open scene1 in Unity and press Play.` |
| the objects differ | `Unity's objects do not match scene6: missing in Unity: …; … is 4.2 cm from its position in the scene file (allowed 3 cm).` |
| the mode is not offered | `Unity does not offer the 'arm' mode (it offers object).` |
| another protocol | `Unity speaks protocol …, but the pipeline speaks protocol 1. Use the same SIM_PROTOCOL.md on both sides.` |
| no answer in time | `Unity did not answer "state" within 30 s. Check that the scene is still in Play and not paused.` (`act` waits up to 600 s) |
| the connection drops, a reply is not JSON or has the wrong id | a sentence naming the request, and to restart Play |

### `compare_worlds.py`

Runs one tree on a fresh mock world and in Unity (after a reset), and shows where the two
worlds differ. It never decides which one is right.

```bash
python compare_worlds.py tree.xml --scene scene6 --unity-mode object
python compare_worlds.py --run <run id> --unity-mode arm           # the run's bt.xml, on its scene
python compare_worlds.py --suite tests/world_trees --unity-mode object
```

The output gives both statuses, the events side by side (done or refused in each world,
Unity's code and seconds; `*` marks a refusal by the pipeline's rules, not sent to Unity),
every object whose `on`, `closed_by`, `holds_liquid`, `liquid_color` or `spilled` differs
at the end, the faults of each world, and a verdict: **SAME**, or **DIFFERENT** with the
number of differences. Everything is saved to `data/world_checks/<timestamp>.json`.

With `--suite`, every `<scene>.xml` in the folder is run on its scene, in the order of
`SCENES`; before each one it asks you to open that scene in Unity and press Enter, and at
the end it prints one table of all scenes. [tests/world_trees/](tests/world_trees) holds
one tree per scene, each with a comment that says what it does. The exit code is 0 only when
every verdict is SAME.

### A worked example

The scene6 command "place every object either in the palette if they are marked or in the
blue box if not" was accepted by the judge as:

```xml
<FindAll name="FindEveryObject" key="objects"/>
<ForEach name="ForEachObject" source_key="objects" target_key="object">
  <Selector name="ChooseObjectDestination" memory="true">
    <Sequence name="PlaceMarkedObjectInPalette" memory="true">
      <HasProperty name="ObjectIsMarked" obj="{object}" property="marked" value="True"/>
      <FindOne name="FindPalette" key="palette" type="palette"/>
      <Place name="PlaceMarkedObject" obj="{object}" location="{palette}"/>
    </Sequence>
    <Sequence name="PlaceUnmarkedObjectInBlueBox" memory="true">
      <HasProperty name="ObjectIsUnmarked" obj="{object}" property="marked" value="False"/>
      <FindOne name="FindBlueBox" key="bluebox" type="box" color="blue"/>
      <Place name="PlaceUnmarkedObject" obj="{object}" location="{bluebox}"/>
    </Sequence>
  </Selector>
</ForEach>
```

| Tick | What happens | World event |
|---|---|---|
| 1 | `FindEveryObject` has no properties, so it stores all 7 objects: the 5 packages, `brown_palette`, `blue_box`. `ForEach` writes `white_package_1` to `/object`; it is not marked, so the second branch finds the blue box and places it. | `Place(white_package_1, blue_box) done` |
| 2–5 | One package per tick, marked ones on the palette, the others in the box. | 4 × `done` |
| 6 | `ForEach` reaches `brown_palette`. Not marked → second branch → `Place`. Refused → the `Sequence` fails → the `Selector` has no branch left → `ForEach` fails → `Root` fails. | `Place(brown_palette, blue_box) refused — brown_palette is fixed and cannot be grasped` |

Status **FAILURE** after 6 ticks, although every package ended in the right place. With
`graspable="True"` on `FindEveryObject` the list holds only the packages, and the run ends
in **SUCCESS** after 5 ticks. The judge missed this; running the tree shows it.

---

## What a run leaves behind

Every run writes a folder named after its id, inside its mode's folder, and **every attempt
keeps its own folder**, so a repaired tree never overwrites the one it replaces. Run ids
are unique across the modes.

```
data/runs/static_creator_dynamic_judge/2026-11-14_12-17-47_ddb0/
├── run.log                  every module together, in order
├── events.jsonl             the same records as JSON, one per line
├── logs/<module>.log        each module on its own
├── summary.json             scene, command, mode, ontology (true/false), models and their
│                            prompt files, efforts,
│                            the loop's status, counters, every attempt with its judgement
│                            form, the caps, the times
├── scene.jpg                the scene photo (shown in the window, not sent to the model)
├── scene_objects.txt        the scene's object list (the {scene_objects} of the judge and
│                            the Dynamic creator)
├── command.txt              what was typed
├── attempts/
│   ├── 01/
│   │   ├── generation/          system_prompt.txt · user_message.txt · raw_reply.txt
│   │   ├── tree.xml             the tree the generator wrote
│   │   ├── tester_report.json   every syntax check with its result and line number
│   │   ├── judge_outline.txt    the tree exactly as the judge was shown it
│   │   ├── judge/01/            one folder per judge call
│   │   └── judge_form.json      the judgement form
│   └── 02/ …                    the repair, and its own judgement
├── bt.xml                   the resulting tree, with a comment: scene, mode, command, model
├── bt_graph.png             that tree as a picture, with its legend
├── bt_graph.dot             the same graph as DOT source
└── bt_graph.json            the tree structure and the legend's notation lines, to redraw it
```

Files that do not apply are missing: no `judge/`, `judge_outline.txt` or `judge_form.json`
in a mode without a judge, no `bt.xml` when no tree was accepted. Running a tree writes nothing to
the run folder; use `run_tree.py --json` to save a result.

Each attempt in `summary.json` carries a `ground_truth` field, left `null` on purpose. It
is filled in by hand with `"correct"` or `"faulty"`; without it the judge cannot be
evaluated.

Each mode folder has a `README.txt` saying which mode it is and pointing at
`modes/<mode id>/README.md`. Runs made before the modes are still directly in
`data/runs/<run id>/`, untouched; some of them hold the files of the old enrichment stage
(`enrichment/`, `enriched_command.txt`, `scene_knowledge.json`).

Any past run can be reopened from the run menu at the top right of the window, and the
**Attempt** menu switches every tab between that run's attempts.

---

## The graph

No graph library places the nodes. The layout is our own code, computed once (`layout()`
in [modules/graph.py](modules/graph.py)): every box is sized from its text, leaves go left
to right, and each parent is centred over its children. That one layout is then drawn
three ways, so they all show the same picture:

| Output | Drawn with | Where |
|---|---|---|
| the canvas in the window | a tkinter `Canvas` (the buttons around it are customtkinter) | `GraphView` in [gui/graph_view.py](gui/graph_view.py) |
| `bt_graph.png` | Pillow (`ImageDraw`) | `render_png()` in [modules/graph.py](modules/graph.py) |
| `bt_graph.dot` | plain text, written by hand | `to_dot()` in [modules/graph.py](modules/graph.py) |
Every node type has its own colour, and a **legend** under the tree declares them:

| Node | Colour | Symbol | Meaning |
|---|---|---|---|
| Sequence | blue | `→` | runs its children in order and stops at the first failure |
| Selector | orange | `?` | tries its children in order until one succeeds |
| Action | green | — | a robot action: Place, Pour, Shake or Close; the box lists its arguments |
| Find / check | teal | — | `FindOne`, `FindAll`, `HasProperty` or `HasCount`; the class name is under the title |
| Decorator | purple | — | wraps the node under it and changes how it runs or what it returns; the class name is under the title |
| Condition / blackboard | yellow | — | any other py_trees behaviour (not used by the current grammar) |

The legend lists only the node types the tree contains. The colours are `GRAPH_COLORS` in
[config.py](config.py).

**The notation lines.** Under the node types, the legend explains the blackboard notation,
when the tree uses it:

```
{key}      a value read from the blackboard: obj = {object}, source_key = {objects}
plain key  where a find node or ForEach writes: key = objects, target_key = object
           (in the XML, source_key and HasCount's key are written without braces)
```

The `{key}` line appears when an argument is drawn in braces; the plain-key line when a
find node or `ForEach` writes a key. As explained in
[the blackboard section](#the-blackboard-and-the-key-notation), the graph draws a
`ForEach`'s `source_key` and a `HasCount`'s `key` in braces (`READ_KEYS` in
[modules/graph.py](modules/graph.py)). The lines are saved in `bt_graph.json`; an older file
without them is redrawn with the lines worked out from the tree.

The `.dot` file is written always (without the notation lines). When the Graphviz `dot`
program is installed, `render_graphviz()` runs it with `subprocess` to render a
`bt_graph_graphviz.png` as well. Graphviz lays the tree out itself, so that picture can
differ from ours. No Python package is needed for it, only the program:

```bash
brew install graphviz
```

Without it nothing is lost: the PNG and the canvas do not need graphviz.

---

## The prompts

Each mode's prompts are in its folder under [modes](modes/README.md); the parts more than
one mode includes are in [prompts/shared](prompts/shared):

```
modes/
├── static_creator/
│   └── creator_prompt.txt          {{include: ../../prompts/shared/robot_and_workspace.txt}}
│                                   {{include: ../../prompts/shared/perception.txt}}
│                                   {{include: ../../prompts/shared/generic_actions.txt}}
├── static_creator_dynamic_judge/
│   ├── creator_prompt.txt          {{include: ../static_creator/creator_prompt.txt}}
│   └── judge_prompt.txt            {{include: …/robot_and_workspace.txt}}
│                                   {{include: …/perception.txt}}
│                                   {scene_objects}
│                                   {{include: …/generic_actions.txt}}
│                                   {{include: …/physical_facts.txt}}
└── dynamic_creator/
    └── creator_prompt.txt          {{include: …/robot_and_workspace.txt}}
                                    {{include: …/perception.txt}}
                                    {scene_objects}
                                    {{include: …/generic_actions.txt}}
                                    {{include: …/physical_facts.txt}}
prompts/
├── shared/
│   ├── robot_and_workspace.txt     the robot and the axes
│   ├── perception.txt              what the robot perceives; includes object_types.txt
│   │                               and locations.txt
│   ├── locations.txt               the area property and the areas of the table;
│   │                               generated
│   ├── object_types.txt            the types, the classes, the graspable,
│   │                               pour_container and closable lines; generated
│   ├── generic_actions.txt         the four actions with {key} references; generated
│   └── physical_facts.txt          the facts a tree must respect (the judge and the
│                                   Dynamic creator); generated
│   (generated: written from ontology/ontology.json by python -m modules.ontology --write)
├── without_ontology/
│   └── perception.txt              used instead of shared/perception.txt in a run without
│                                   the ontology: the types in plain words, no areas
└── actions.txt                     the four actions with object ids (from the older,
                                    non-generic trees; not used now)
```

A line `{{include: file.txt}}` is replaced by that file's text when the prompt is loaded
(`load_prompt()` in [modules/prompt_files.py](modules/prompt_files.py)), so the model
receives one continuous prompt. The path is relative to the file that contains the line.
`{scene_objects}` is filled with `str.replace`, never `str.format`, because the prompts
contain braces. `BTGenerator.system_prompt()` checks the placeholder against the mode: a
Static creator prompt with `{scene_objects}`, or a Dynamic creator prompt without it, is a
`StageError`, so a run never quietly gives the wrong creator the scene.

All creators get the same rules: the job paragraph (a tree the robot can physically carry
out, with the steps the physical facts make necessary, checked before answering), the
physical facts, and the rule on describing objects (add the properties the physical facts
make necessary, such as `graspable="True"`). The Dynamic creator's prompt is the Static
creator's with three changes, all about seeing the table: the generic paragraph (it is
shown the table to check its tree), the Scene block, and the rule for a type that no
object on today's table has. `tests/test_modes.py` checks this. The judge prompt
explains how to read the tree outline: how find nodes order objects, `FindOne`'s `nth`,
`FindAll`'s `limit`, `HasCount`'s `comparison`, and what each decorator does.

**The physical facts** ([prompts/shared/physical_facts.txt](prompts/shared/physical_facts.txt),
generated from the `fact` sentences of the ontology): every fixed type holds or supports
other objects and cannot be grasped or moved; a container that holds liquid spills when
shaken while open, so it must be closed first; one cap closes one container. The mock world
applies the same facts: the spill as the `spill` fault, the others as refusals.

---

## The scenes

Nine scenes: `scene1`, `scene2_1`, `scene2_2`, `scene3` to `scene8` (`SCENES` in
[config.py](config.py)). [update/SCENES.md](update/SCENES.md) lists every object of every
scene with its id, name, colour, role, liquid and position, every object name with its
perception type, and every liquid.

`load_scene()` in [modules/scene.py](modules/scene.py) reads a scene, normalises the object
and colour names with the contextual-asr CSV files, and gives every object a stable id: the
colour and name (`yellow_bowl`), with a number only when two would collide
(`red_cuboid_1`, `red_cuboid_2`, numbered left to right). Objects whose name is in
`SUPPORT_OBJECTS` get the role `valid location`; the rest are `graspable`.

The scenes, their photos, the name CSVs and the API key are read from the contextual-asr
project beside this one:

```
Contextual-asr/
├── contextual-asr/contextual-asr/prompt/   ← scenes, photos and name CSVs
└── pipeline/                               ← this repository
```

Nothing is duplicated. If you clone this repository on its own, point `CONTEXTUAL_ASR_DIR`
in [config.py](config.py) at that project, or copy `prompt/workspace_knowledge` next to it.

---

## The scene photo is not sent to the model

All model stages work from text alone. The photo is still loaded and shown in the window,
and still copied into the run folder; it is simply not part of any request.

To send it again, set `BT_GENERATION_SEND_SCENE_IMAGE` and `JUDGE_SEND_SCENE_IMAGE` to
`True` in [config.py](config.py). The prompts do not mention a photo, so they would need a
sentence about it.

---

## Evaluation

The study compares the three modes with numbers. The question: should a robot keep **one**
tree when the table changes, or ask the LLM for a **new** tree every time? Every command is
given to every mode, every tree is run on the mock world on the 10 versions of its table,
and a program decides whether the table is right afterwards. Nothing is judged by hand.

**What it uses.** [evaluation/study_set.py](evaluation/study_set.py): the 36 study commands
(`COMMANDS`), 6 practice commands for a small test (`PRACTICE`), the 10 versions of every
scene (`versions()`), the version as the LLM sees it (`scene_of()`), and the result check
(`is_correct()`). [evaluation/study_trees.py](evaluation/study_trees.py): a correct and some
wrong trees for every command, written by hand, used only by the tests and by `--fake`.
Both files are used as they were given, unchanged.

**The hard set** (`--set hard`). In round 1 of `study_1` all four ways were right on 97 to
99 % of the tables, too easy to show a difference. [evaluation/hard_set.py](evaluation/hard_set.py)
has 36 hard commands, `H1` to `H36`, on 9 new tables (`crates`, `colours`, …), with six kinds
of difficulty in the field `level`: `remember`, `all but`, `in turn`, `numbers`, `relation`
and `long`. These tables have no scene file and no photo: `hard_set.tables(command)` gives
the 10 versions, each as the objects for the mock world and the Scene the LLM is shown, and
`hard_set.is_correct` checks the result. [evaluation/hard_trees.py](evaluation/hard_trees.py)
has one tree per command that is right on all 10 versions (`RIGHT`, used by `--fake`) and
wrong trees (`SIMPLE`, `TODAY`); `tests/test_hard_set.py` checks them (about half a minute).
Both files are used unchanged, and a resume is refused when one of them differs. Everything
else is as for the other sets: the modes, the jobs, the outcomes, the order and the saving.

**A job** writes one tree with the pipeline's own `GenerationLoopStage`, with the ontology
on, on `gpt-6-luna` with reasoning effort medium:

| Way | Jobs per command and round | Table the LLM sees | The tree is tested on |
|---|---|---|---|
| Static creator | 1 | none | all 10 versions |
| Static creator & Dynamic judge | 1 | the judge sees version 1 | all 10 versions; every tree that passed the syntax check, not only the final one |
| Dynamic creator, new tree each time | 10, one per version | the creator sees this version | this version |
| Dynamic creator, one tree kept | none: the Dynamic creator's tree of version 1 | - | all 10 versions |

A result is `right` (the tree said SUCCESS and the table is right), `goal_mismatch` (SUCCESS,
but the table is wrong), `failure` (the tree did not say SUCCESS) or `no_tree` (the syntax
check or the judge stopped the run). Only `right` counts. An API error is not a result: the
job is tried again up to 3 times with a pause, then written to `errors.log`; `--resume` tries
it again. No credits, an unknown model or a missing key stop the run.

**How to start:**

```bash
python -m evaluation.run --set practice --rounds 1 --name small_test --dry-run   # count only
python -m evaluation.run --set practice --rounds 1 --name small_test             # 72 jobs
python -m evaluation.run --set study --rounds 5 --name study_1                   # 2,160 jobs
python -m evaluation.run --set hard --rounds 1 --name hard_1                     # 432 jobs, 468 to 612 calls
```

`--dry-run` prints the number of jobs and the lowest and highest number of LLM calls without
repairs, and calls nothing. `--fake` calls no API: the creator answers with the correct
trees of `study_trees.py` and the judge accepts, so every way must reach 100%.
`--max-calls N` stops before a job that could take the run above N calls. The API key is
read from `.env` as for the window. A run does not start when the code has uncommitted
changes. The jobs run one at a time, round by round and command by command, and the jobs of
one command run in a random order seeded with the round number.

**How to resume:** `python -m evaluation.run --name small_test --resume` (add `--fake` for a
fake run). It skips every complete job and repeats the others. It refuses when the prompts,
the ontology, the study files or the settings differ from the ones at the start (their
sha256 is in `settings.json`). A name that exists is never started again without `--resume`.
The one change a resume allows is more rounds: `python -m evaluation.run --name hard_1
--resume --rounds 2` keeps round 1 and runs round 2 (fewer rounds are refused, and
`settings.json` notes the change under `resumes`).

**Where the results are:** `evaluation/results/<name>/`, which is in git. After every
round the runner rebuilds the tables and commits only this folder ("Results: small_test,
round 1"); a fake run is not committed. A resume first commits the changed settings as
"Results: small_test, resumed" ("…, resumed with 5 rounds" when it adds rounds); a round
that was complete before the resume is not committed again. The folder has its own `README.md` saying what
every file holds: `settings.json`, `summary.md` (the metrics as tables, with the success for each kind of change, for each level of the set and for each command), `summary.csv`,
`runs.csv` (one line for every tree on every table), `llm_calls.csv` (one line for every
call, with input, cached, output and reasoning tokens), `errors.log`, `prompts/` (every exact
system prompt once), `tables/` (every object list the LLM can see) and `jobs/` (every job:
`job.json`, `bt.xml` and every reply, tree and judge form). `python -m evaluation.summary
<name>` makes the CSV files and the summary again from `jobs/` alone.

The code: [evaluation/run.py](evaluation/run.py) (the runner),
[evaluation/jobs.py](evaluation/jobs.py) (one job and its folder),
[evaluation/outcomes.py](evaluation/outcomes.py) (running a tree on a version and naming
the outcome), [evaluation/store.py](evaluation/store.py) (the results folder, settings,
resume and commits) and [evaluation/summary.py](evaluation/summary.py) (the metrics). The
token numbers come from `modules/llm.py`, which adds every call to the context's
`llm_calls` list when the context has one.

---

## Settings

All in [config.py](config.py). The window's menus override the mode, the models and the
efforts per run.

| Setting | Default | Meaning |
|---|---|---|
| `CONTEXTUAL_ASR_DIR` and the paths under it | `../contextual-asr/contextual-asr` | where the scenes and the CSVs are read from |
| `MODES_DIR` | `modes` | one folder per mode, with its prompts (see [modules/modes.py](modules/modes.py)) |
| `SHARED_PROMPTS_DIR` | `prompts/shared` | the prompt parts more than one mode includes |
| `WITHOUT_ONTOLOGY_PROMPTS_DIR` | `prompts/without_ontology` | what a run without the ontology uses instead of a shared file of the same name ([Runs without the ontology](#runs-without-the-ontology)) |
| `DEFAULT_MODE` | `static_creator_dynamic_judge` | the mode when the window or the payload does not choose one |
| `ENV_FILE` | `.env` | the file with `OPENAI_API_KEY=…`, read when the shell does not set it |
| `RUNS_DIR`, `LOG_DIR` | `data/runs`, `data/logs` | where runs (in `<mode id>/<run id>/`) and logs are written |
| `SCENES` | the nine scenes | the scene menu |
| `SUPPORT_OBJECTS` | box, crate, bowl, palette, mortar, test tube holder, foam test tube holder | objects that hold or support others: never graspable. Read from the ontology: every type without `graspable` |
| `BT_GENERATION_MODEL`, `JUDGE_MODEL` | `gpt-6-luna` | the two models |
| `BT_GENERATION_TEMPERATURE`, `JUDGE_TEMPERATURE` | 0 | dropped automatically for a model that refuses it |
| `BT_GENERATION_SEND_SCENE_IMAGE`, `JUDGE_SEND_SCENE_IMAGE` | `False` | send the photo with the request |
| `JUDGE_USE_STRUCTURED_OUTPUT` | `True` | ask the judge for the JSON schema |
| `GRAMMAR_DECORATORS` | ForEach, Inverter, Retry, Repeat, Timeout, FailureIsSuccess | the decorators the prompt allows and the check accepts |
| `PERCEPTION_TYPES` | the concrete types of the ontology, in its order | read from `ontology/ontology.json` |
| `PERCEPTION_COLOR_PROPERTIES`, `PERCEPTION_BOOLEAN_PROPERTIES` | see [the perception properties](#generic-trees-find-and-check-nodes) | must match `prompts/shared/perception.txt` |
| `FIND_POSITIONS` | leftmost, rightmost, backmost, frontmost | the `position` values |
| `PERCEPTION_LOCATION_PROPERTIES` | area | the location property; its values are the areas of the ontology |
| `HAS_COUNT_COMPARISONS` | exactly, at least, at most | the `comparison` values |
| `AVAILABLE_MODELS` | gpt-4o, gpt-4o-mini, gpt-4.1, gpt-4.1-mini, gpt-5, gpt-6-luna | the model menus |
| `RESPONSES_API_MODELS` | `{'gpt-6-luna'}` | models called through the Responses API, with a reasoning effort and no temperature |
| `REASONING_EFFORTS` | low, medium, high | the effort menus |
| `BT_GENERATION_REASONING_EFFORT`, `JUDGE_REASONING_EFFORT` | medium | the defaults of the effort menus |
| `EVALUATION_PRICES` | gpt-6-luna: input 0.10, cached input 0.01, output 0.50 dollars for 1 million tokens | the evaluation's cost (December 2026, check on the OpenAI price page) |
| `SYNTAX_FAILURE_LIMIT` | 3 | see [the caps](#the-generation-loop-its-caps-and-how-a-run-ends) |
| `JUDGE_REJECTION_LIMIT` | 3 | see the caps |
| `JUDGE_FORMAT_RETRIES` | 2 | see the caps |
| `MOCK_SPILL_FAILS_ACTION` | `False` | whether an action with a fault fails its node (see [Faults](#faults)) |
| `EXECUTION_MAX_TICKS` | 200 | the executor stops a tree that has not finished by then |
| `EXECUTION_WORLD` | `mock` | where a tree runs when `run_tree.py` and the window do not choose: `mock` or `unity` |
| `UNITY_HOST`, `UNITY_PORT` | `127.0.0.1`, `8053` | where Unity's server listens |
| `UNITY_ACTION_MODE` | `object` | the Unity mode: `object` or `arm` |
| `UNITY_TIME_SCALE` | 1 | Unity's speed, 1 to 4, sent before the run |
| `UNITY_REQUEST_TIMEOUT_S`, `UNITY_ACTION_TIMEOUT_S` | 30, 600 | how long to wait for an answer: any request, and an `act` |
| `UNITY_POSITION_TOLERANCE_M` | 0.03 | how far a Unity object may be from its scene-file position |
| `CONSOLE_LOG_LEVEL`, `FILE_LOG_LEVEL` | INFO, DEBUG | log levels |
| `LOG_BACKUP_COUNT` | 10 | days of global logs kept |
| `GUI_LOG_BUFFER` | 4000 | log records kept for the window's log pane |
| `GRAPH_EXPORT_DOT`, `GRAPH_EXPORT_GRAPHVIZ`, `GRAPH_EXPORT_FORMAT` | `True`, `True`, `png` | write the `.dot`, render it with graphviz when it exists, and in which format |
| `GRAPH_COLORS` | — | the graph's colours, shared by the canvas and the PNG |

A model in `RESPONSES_API_MODELS` takes a reasoning effort and is sent no temperature; its
effort menu is enabled in the window. Any other model keeps using chat completions and never
receives an effort. The effort that was sent is recorded in `summary.json`.

---

## Logging

[core/logging_setup.py](core/logging_setup.py) sets up three kinds of logs:

- **Global**, in `data/logs/`: `debug.log`, `info.log` and `error.log`, rotated at midnight,
  `LOG_BACKUP_COUNT` days kept. `error.log` alone tells you everything that has ever broken.
- **Per run**, in the run folder: `run.log`, `events.jsonl` and `logs/<module>.log`.
- **In the window**: the log pane along the bottom, filterable by module (pipeline, scene,
  command, generator, tester, judge, loop, graph, gui) and level.

---

## Tests

```bash
python -m pytest tests -q
```

No test calls a model: the loop is driven with scripted replies. No test needs Unity:
the Unity world is tested against a fake Unity server in the tests, which answers the
protocol the same way. 684 tests:

| File | Tests | What it covers |
|---|---|---|
| [tests/test_loop.py](tests/test_loop.py) | 36 | the real loop with scripted replies and the real syntax check: acceptance, repair after a rejection or a syntax failure, each cap, a reply with no tree, invalid judgement forms, the modes without a judge, one folder per attempt, the judge's message and earlier judgements, and the form's validation |
| [tests/test_modes.py](tests/test_modes.py) | 16 | the three modes; what each creator and the judge are shown on scene8; that the two creator prompts differ only in the three places about seeing the table; the placeholder check in both directions; the mode in the summary |
| [tests/test_run_context.py](tests/test_run_context.py) | 6 | runs in their mode folder, old flat runs listed with their mode, finding a run by id or folder, `run_tree.py --run` on a mode folder |
| [tests/test_xml_tree.py](tests/test_xml_tree.py) | 59 | reading, checking and building XML trees: every check group, line numbers, the grammar, generic trees, `in_use` accepted and unknown properties refused |
| [tests/test_graph.py](tests/test_graph.py) | 23 | node kinds, the layout, the legend and its notation lines, braces on read keys, the PNG, DOT and JSON |
| [tests/test_ontology.py](tests/test_ontology.py) | 101 | the ontology loads and refuses a broken file; every scene object's type is in it with the right graspable; a property that does not apply to an object has its default, in every scene and after every world tree; its action rules refuse exactly what `world_rules` refuses, on every scene and 40 random states each; the placeholders and the names they forbid; the affordance sentence and its example; the generated prompt parts are up to date; the areas, `area_of`, `is_in`, the area of every scene object, and a broken `locations` section |
| [tests/test_ontology_trees.py](tests/test_ontology_trees.py) | 21 | find nodes and `HasProperty` with a class or an affordance (`pour_container`, `closable`) on the real scenes, the syntax check for both, a tree that puts every block into a box, a tree that pours every vessel that can pour into the bowl |
| [tests/test_prompt_files.py](tests/test_prompt_files.py) | 15 | includes, that the two Static creator prompts are identical, that the prompts and `config.py` agree, and that the judge and the Dynamic creator share the rule for types not on the table |
| [tests/test_llm_responses.py](tests/test_llm_responses.py) | 7 | the Responses API path: efforts, no temperature |
| [tests/test_world.py](tests/test_world.py) | 5 | the world interface, `in_use` and `apply_in_use()` |
| [tests/test_mock_world.py](tests/test_mock_world.py) | 76 | finding, loose colours, ordering and ties, every action rule, faults, events, every real scene, caps in both worlds, `in_use` after a Close |
| [tests/test_unity_world.py](tests/test_unity_world.py) | 55 | the client's framing and errors, the checks when the world is built, the state mapping, actions sent and refused, faults, every error message; against the fake Unity |
| [tests/test_worlds.py](tests/test_worlds.py) | 7 | the settings and `build_world()` for both worlds |
| [tests/test_world_trees.py](tests/test_world_trees.py) | 22 | the trees in `tests/world_trees/` on the mock world and the fake Unity, and `compare_worlds.py` |
| [tests/test_nodes_run.py](tests/test_nodes_run.py) | 38 | every node acting on a world, the registry trap, the spill setting |
| [tests/test_executor.py](tests/test_executor.py) | 29 | whole runs on the real scenes, the trace, stopping, invalid trees, the text output |
| [tests/test_execution_view.py](tests/test_execution_view.py) | 13 | the Execution tab's text, and the world it ran on |
| [tests/test_foreach.py](tests/test_foreach.py) | 9 | our `ForEach`: once per item, nothing for an empty list, a failing child ends the loop, nested loops, every built tree uses it, the three-FindAll pour tree on scene2_2 |
| [tests/test_location_layer.py](tests/test_location_layer.py) | 11 | `area` in find nodes and `HasProperty` on the mock world, the area after `Place`, no stored area, the front-blocks tree on scene7, the syntax check for areas and the renamed orders |
| [tests/test_hard_set.py](tests/test_hard_set.py) | 74 | the hard set: 36 commands and 10 versions per table, the right tree of every command right on all 10 versions, the wrong trees found, the model sees "closed" and "in use" |
| [tests/test_evaluation_summary.py](tests/test_evaluation_summary.py) | 1 | a run with one of five rounds: "Right on all 10 versions" counts only the finished pairs of command and round |
| [tests/test_evaluation_resume.py](tests/test_evaluation_resume.py) | 5 | a resume may add rounds (the job count follows), but not remove them, change the set, or excuse another change; it commits once as "resumed", and rounds complete before it are not committed again |
| [tests/test_evaluation.py](tests/test_evaluation.py) | 53 | the study set: 36 + 6 commands and 10 versions per scene, the correct tree of every command right on all 10 versions, the wrong tree "only ten blocks" of P4 wrong on version 3 only (with SUCCESS), version 1 shown as the scene file lists it |
| [tests/test_without_ontology.py](tests/test_without_ontology.py) | 2 | the prompts without the ontology name none of its words, and the syntax check refuses a class and an area only without it |

---

## Requirements

```bash
../contextual-asr/venv/bin/pip install -r requirements.txt
```

| Package | Used for |
|---|---|
| `py_trees>=2.6` | builds and runs the XML tree (2.6 brought the XML parser) |
| `openai>=1.0` | the model calls |
| `customtkinter>=5.2` | the window |
| `pillow>=10.0` | the scene photos and `bt_graph.png` |
| `pytest>=8.0` | the tests |

`py_trees` was the only addition to the contextual-asr environment. The graph's canvas uses
tkinter, which comes with Python, and the optional `bt_graph_graphviz.png` needs only the
Graphviz program (`brew install graphviz`), not a Python package. The mock world and the
executor use nothing beyond py_trees and the standard library, and the Unity client only
the standard library (`socket`, `struct`, `json`).

---

## Branches

Each step of the work is on its own branch, each one built on the one before:

| Branch | What it adds |
|---|---|
| `main` | the first pipeline: command to tree, checked and drawn |
| `BT_Grammar` | the py_trees decorator grammar, enforced by the check |
| `Generalizable-behaviour-tree` | generic trees: find/check nodes, only the judge sees the scene |
| `Generalizable/XML` | the trees are XML, built by the py_trees parser |
| `mock-world` | the world interface, the mock world, `update/SCENES.md` |
| `executor` | the nodes act on a world, the executor, `run_tree.py` |
| `execution-tab` | the Execution tab, the legend's notation, braces on read keys, `action_happened`, done/refused |
| `three-modes` | enrichment removed; the three modes, each with its prompt folder, README and run folder |
| `simulation` | the Unity world, the shared world rules, the World and Mode selectors, `compare_worlds.py`, `in_use` |
| `Ontology` | `ontology/ontology.json`: the types, their classes, affordances and action rules; find nodes may ask for a class |
| `compare-ontology` | runs without the ontology; the window with the two panes, with and without it |
| `evaluation-version-1` | gpt-6-luna for every call; the same rules for all three modes; the evaluation (`evaluation/`) |
| `evaluation-version-2` | the hard set; the summary counts only finished rounds, and has a table for each command |

---

## Known gaps

- **No "matching property" relation**, so "the box of the matching colour" gives very large
  trees (see [generic trees](#generic-trees-find-and-check-nodes)).
- **A spilled container keeps its liquid** in the mock world.
- **Running is not part of a pipeline run.** The executor's result is not saved in the run
  folder, `summary.json` has no `execution` block, and nothing fills `ground_truth` from it.
- **The window freezes during a Unity run.** The Execution tab waits for every action, which
  in arm mode can take minutes per action.
- **Modes 2 and 3 differ in two things at once**: where the knowledge sits and how many
  tries there are (see [modes/README.md](modes/README.md)).
- **Old runs are not exactly a mode.** Many of them rewrote the command first with the
  removed enrichment stage.
