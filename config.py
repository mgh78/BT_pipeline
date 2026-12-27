"""Every path and setting the pipeline uses, in one place.

Paths are absolute and derived from this file's own location, so the pipeline can be
started from any working directory.
"""

from pathlib import Path

from modules import ontology as _ontology

# --- Locations ---------------------------------------------------------------

PIPELINE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PIPELINE_ROOT.parent

# The contextual-asr project supplies the scene knowledge (the object list of every scene,
# and the files that normalize its object and colour names) and the API key. They are
# read from there rather than copied, so there is a single source of truth.
CONTEXTUAL_ASR_DIR = PROJECT_ROOT / 'contextual-asr' / 'contextual-asr'
WORKSPACE_KNOWLEDGE_DIR = CONTEXTUAL_ASR_DIR / 'prompt' / 'workspace_knowledge'
OBJECT_NORMALIZED_FILE = WORKSPACE_KNOWLEDGE_DIR / 'object_normalized.csv'
COLOR_NORMALIZED_FILE = WORKSPACE_KNOWLEDGE_DIR / 'color_normalized.csv'

# The prompts are ours to edit, so they live here: each mode's own prompts in
# modes/<mode id>/ (see modules/modes.py), and the parts more than one mode includes in
# prompts/shared/.
MODES_DIR = PIPELINE_ROOT / 'modes'
SHARED_PROMPTS_DIR = PIPELINE_ROOT / 'prompts' / 'shared'
# A run without the ontology takes a shared prompt file from here instead, when one with
# the same name exists; an empty one drops its include line (modules/prompt_files.py).
WITHOUT_ONTOLOGY_PROMPTS_DIR = PIPELINE_ROOT / 'prompts' / 'without_ontology'

# The .env file with the API key (OPENAI_API_KEY=...). It is not in git. An
# OPENAI_API_KEY set in the shell takes precedence.
ENV_FILE = PIPELINE_ROOT / '.env'

DATA_DIR = PIPELINE_ROOT / 'data'
RUNS_DIR = DATA_DIR / 'runs'
LOG_DIR = DATA_DIR / 'logs'

# --- Scenes ------------------------------------------------------------------

# Scene 2 exists in two variants, so there are nine selectable scenes.
SCENES = ['scene1', 'scene2_1', 'scene2_2', 'scene3', 'scene4',
          'scene5', 'scene6', 'scene7', 'scene8']

# Normalized object names that hold or support other objects. These are never
# graspable and are only ever valid as a Place location or a Pour target. They come from
# ontology/ontology.json: every type without the affordance graspable.
SUPPORT_OBJECTS = frozenset(t for t in _ontology.concrete_types()
                            if not _ontology.is_graspable(t))

# --- Language models ---------------------------------------------------------

# The scene photo is NOT sent to the model. A model that is shown the scene works from
# the scene object list alone - the ids, colours, roles and x/y/z positions. The photo
# is still shown in the window.
BT_GENERATION_MODEL = 'gpt-6-luna'
BT_GENERATION_TEMPERATURE = 0
BT_GENERATION_SEND_SCENE_IMAGE = False

# The semantic judge. It reads the tree the generator wrote and fills in the judgement
# form; it never writes or repairs a tree. It may run on a different model from the
# generator - whichever is used is recorded in the run's summary.json.
JUDGE_MODEL = BT_GENERATION_MODEL
JUDGE_TEMPERATURE = 0           # dropped automatically for a model that refuses it
JUDGE_SEND_SCENE_IMAGE = False  # keep equal to BT_GENERATION_SEND_SCENE_IMAGE
JUDGE_USE_STRUCTURED_OUTPUT = True

# The mode a run is made in, unless the window or the payload chooses another:
#   'static_creator'                the creator gets the command and the physical facts;
#                                   no judge.
#   'static_creator_dynamic_judge'  the same creator; the judge sees the scene and the
#                                   physical facts, up to three rounds.
#   'dynamic_creator'               the creator gets the command, the physical facts and
#                                   the scene; no judge.
# The modes are built to be compared. Static creator and Static creator & Dynamic judge
# differ only in the judge: the same creator prompt, the same loop and the same syntax
# repairs, and without a judge the first tree that passes the syntax check is the result.
# Static creator and Dynamic creator differ only in seeing the table: the same rules, the
# same loop, and neither has a judge.
DEFAULT_MODE = 'static_creator_dynamic_judge'

# The behavior tree grammar: the decorators the generation prompt allows besides the four
# actions, the four find/check nodes, Sequence and Selector. The generator writes the tree
# as XML; the syntax check (modules/xml_tree.py) refuses every other tag, so it enforces
# the grammar the prompt describes. Use py_trees class names, which are also the XML tags;
# modules/xml_tree.py lists every decorator it knows how to check. When the prompt gains or
# loses a decorator, change it here too.
GRAMMAR_DECORATORS = ('ForEach', 'Inverter', 'Retry', 'Repeat', 'Timeout',
                      'FailureIsSuccess')

# What the robot perceives (prompts/perception.txt): the properties a find node describes
# an object with. The types are the concrete types of ontology/ontology.json, in its order;
# colours are lowercase names; the rest are True/False. When perception.txt changes,
# change the property lists too.
PERCEPTION_TYPES = tuple(_ontology.concrete_types())
PERCEPTION_COLOR_PROPERTIES = ('color', 'liquid_color')
PERCEPTION_BOOLEAN_PROPERTIES = ('graspable', 'holds_liquid', 'closed', 'in_use', 'marked',
                                 *_ontology.affordance_properties())
# Where an object stands on the table (prompts/shared/locations.txt). Its values are the
# areas of ontology/ontology.json; it is worked out from the object's position.
PERCEPTION_LOCATION_PROPERTIES = ('area',)
# Where FindOne and FindAll start counting, as seen in the scene image: back is the robot's
# side, front the camera's.
FIND_POSITIONS = ('leftmost', 'rightmost', 'backmost', 'frontmost')
# How HasCount compares the length of a list with its count. Must match the prompt.
HAS_COUNT_COMPARISONS = ('exactly', 'at least', 'at most')

# Models the GUI offers in its dropdowns.
AVAILABLE_MODELS = ['gpt-4o', 'gpt-4o-mini', 'gpt-4.1', 'gpt-4.1-mini', 'gpt-5',
                    'gpt-6-luna']

# Models that are called through the Responses API, where a reasoning effort can be set
# ('low', 'medium' or 'high'). Every other model keeps using chat completions and ignores
# the efforts below, so changing them cannot affect a run on another model.
RESPONSES_API_MODELS = {'gpt-6-luna'}
REASONING_EFFORTS = ['low', 'medium', 'high']   # what the GUI offers
BT_GENERATION_REASONING_EFFORT = 'medium'
JUDGE_REASONING_EFFORT = 'medium'

# The evaluation's prices (evaluation/summary.py), in dollars for 1 million tokens.
# December 2026, check on the OpenAI price page.
EVALUATION_PRICES = {'gpt-6-luna': {'input': 0.10, 'cached_input': 0.01, 'output': 0.50}}

# --- Loop caps ---------------------------------------------------------------

# Generator, syntax check and judge run in a loop until a tree is accepted or one of
# these caps is reached. Both are counted per run, and syntax failures do not count
# toward the judge cap.
SYNTAX_FAILURE_LIMIT = 3    # the run ends at the 3rd tree the syntax check rejects;
                            # a reply holding no code at all counts as one of them
JUDGE_REJECTION_LIMIT = 3   # the run ends at the 3rd rejected tree (study design)
JUDGE_FORMAT_RETRIES = 2    # extra judge calls when a reply is not a valid form

# --- Mock world --------------------------------------------------------------

# Shaking an open container that holds liquid spills it. The mock world always reports the
# shake as carried out, with the fault "spill". This decides what the action node makes of
# a fault: False, the node succeeds; True, it fails. A question for the supervisor.
MOCK_SPILL_FAILS_ACTION = False

# --- Running a tree ----------------------------------------------------------

EXECUTION_MAX_TICKS = 200   # the executor stops a tree that has not finished by then

# --- The Unity simulation (update/SIM_PROTOCOL.md) ------------------------------

EXECUTION_WORLD = 'mock'            # 'mock' or 'unity': where the final tree is executed
UNITY_HOST = '127.0.0.1'
UNITY_PORT = 8053
UNITY_ACTION_MODE = 'object'        # 'object' or 'arm'
UNITY_TIME_SCALE = 1                # 1, 2, 3 or 4; sent to Unity before the run
UNITY_REQUEST_TIMEOUT_S = 30
UNITY_ACTION_TIMEOUT_S = 600        # an arm Pour can take well over a minute
UNITY_POSITION_TOLERANCE_M = 0.03

# --- Logging -----------------------------------------------------------------

CONSOLE_LOG_LEVEL = 'INFO'
FILE_LOG_LEVEL = 'DEBUG'
LOG_BACKUP_COUNT = 10
GUI_LOG_BUFFER = 4000  # log records kept in memory for the GUI log pane

# --- Behavior tree graph -----------------------------------------------------

GRAPH_EXPORT_DOT = True       # always write the .dot source next to the image
GRAPH_EXPORT_GRAPHVIZ = True  # also render with graphviz when the dot binary exists
GRAPH_EXPORT_FORMAT = 'png'   # graphviz output format: png or svg

# --- Graph colors (shared by the Pillow export and the GUI canvas) -----------

GRAPH_COLORS = {
    'background': '#1b1b1b',
    'sequence_fill': '#2c4a6e',
    'sequence_border': '#5b9bd5',
    'selector_fill': '#6e4a2c',
    'selector_border': '#d59b5b',
    'action_fill': '#2f4f3a',
    'action_border': '#6abf7b',
    'perception_fill': '#2c5e6e',
    'perception_border': '#5bc4d5',
    'decorator_fill': '#5a3a6e',
    'decorator_border': '#b57bd5',
    'behaviour_fill': '#6e5f2c',
    'behaviour_border': '#d5c05b',
    'text': '#f2f2f2',
    'subtext': '#b9b9b9',
    'edge': '#8a8a8a',
}
