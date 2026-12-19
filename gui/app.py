"""The pipeline window.

On the left, one column holds every setting of a run: the scene and its photo, the
command, the mode, the models and their efforts, and the world the Execution tabs run on.
To its right are two panes of the same kind (gui/run_pane.py): the tree made **with** the
ontology and the tree made **without** it, each with its own run button. Each click is its
own pipeline run, made with the settings on the left; only ``payload['ontology']``
differs. Along the bottom, the log, the pipeline module panels and the scene's object list
are tabs that can be hidden to give the trees more room.

Nothing blocks the window: a run happens on a worker thread and each module reports
back as it finishes. Only one run goes at a time, because the logging follows one active
run, so both run buttons are off while a run is going.
"""

import json
import os
import threading

import customtkinter
from PIL import Image

import config
from core import logging_setup
from core.pipeline import Pipeline, StageResult, StageStatus
from core.run_context import RunContext
from gui.log_view import LogView
from gui.run_pane import RunPane
from gui.stage_panel import StagePanel, open_path, wrap_to_width
from modules import modes
from modules.command import CommandStage
from modules.graph import TreeGraphStage
from modules.loop_stage import GenerationLoopStage
from modules.scene import SceneStage, load_scene

MONOSPACE = ('Menlo', 11) if os.name != 'nt' else ('Consolas', 11)
LEFT_WIDTH = 400
SCENE_IMAGE_WIDTH = 330
PAST_RUNS = 'Past runs'

# What the status line says a run in each mode will do.
MODE_TEXT = {
    'static_creator': 'The creator gets only the command. Syntax errors are repaired; the '
                      'tree is not judged.',
    'static_creator_dynamic_judge': 'The creator gets only the command. The judge sees '
                                    'the scene and the physical facts and sends a '
                                    'rejected tree back, up to three times.',
    'dynamic_creator': 'The creator gets the command, the scene and the physical facts. '
                       'Syntax errors are repaired; there is no judge.',
}

log = logging_setup.get_logger('gui')


class ScenePanel(customtkinter.CTkFrame):
    """The scene menu and its photo. The object list goes to the Objects tab."""

    def __init__(self, master, on_scene_change, on_objects):
        super().__init__(master, fg_color='transparent')
        self.on_scene_change = on_scene_change
        self.on_objects = on_objects
        self.scene = None
        self._image = None  # kept so Tk does not discard it

        self.grid_columnconfigure(1, weight=1)
        customtkinter.CTkLabel(self, text='Scene', font=('Arial', 15, 'bold')).grid(
            row=0, column=0, padx=(0, 10), sticky='w')
        self.menu = customtkinter.CTkOptionMenu(
            self, values=config.SCENES, command=self.select)
        self.menu.grid(row=0, column=1, sticky='ew')
        self.menu.set('Choose a scene')

        self.image_label = customtkinter.CTkLabel(self, text='No scene selected',
                                                  text_color='gray55')
        self.image_label.grid(row=1, column=0, columnspan=2, pady=(8, 0))

    def select(self, scene_number):
        self.scene = scene_number
        try:
            scene = load_scene(scene_number)
        except Exception as error:  # noqa: BLE001 - shown in the Objects tab instead
            self.on_objects(str(error))
            log.error('could not load %s: %s', scene_number, error)
            return

        if scene.image_path:
            image = Image.open(scene.image_path)
            height = round(image.height * SCENE_IMAGE_WIDTH / image.width)
            self._image = customtkinter.CTkImage(light_image=image, dark_image=image,
                                                 size=(SCENE_IMAGE_WIDTH, height))
            self.image_label.configure(image=self._image, text='')
        else:
            self.image_label.configure(image=None, text=f'No photo for {scene_number}')

        self.on_objects(scene.objects_block())
        log.info('scene %s selected: %d objects', scene_number, len(scene.objects))
        self.on_scene_change(scene_number)


class App(customtkinter.CTk):
    """The window, and the controller that runs the pipeline behind it."""

    def __init__(self):
        super().__init__()
        self.title('Natural command → Behavior tree')
        self.geometry('1680x1020')
        self.minsize(1380, 860)

        self.stages = [SceneStage(), CommandStage(), GenerationLoopStage(),
                       TreeGraphStage()]
        self.pipeline = Pipeline(self.stages, on_update=self._stage_updated)
        self.panels = {}
        self.context = None        # the run the Run folder button opens: the latest one
        self.running = False
        self._running_pane = None
        self._stored_runs = {}     # run menu label -> StoredRun

        self.grid_columnconfigure(0, weight=0, minsize=LEFT_WIDTH)
        self.grid_columnconfigure((1, 2), weight=1, uniform='panes')
        # The right margin is a column of its own, so both panes get the same padding and
        # stay exactly as wide as each other.
        self.grid_columnconfigure(3, weight=0, minsize=10)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_settings_column()
        self.panes = {
            ontology: RunPane(self, ontology=ontology,
                              on_run=lambda ontology=ontology: self.run_pipeline(ontology),
                              on_status=self.status, world_settings=self.execution_settings)
            for ontology in (True, False)}
        self.panes[True].grid(row=1, column=1, sticky='nsew', padx=(0, 6), pady=(0, 8))
        self.panes[False].grid(row=1, column=2, sticky='nsew', padx=(0, 6), pady=(0, 8))
        self._build_bottom()

        self._refresh_runs()
        self.status('Choose a scene, type a command, then run it with or without the '
                    'ontology.')
        log.info('interface ready')

    # --- Layout ---------------------------------------------------------

    def _build_header(self):
        header = customtkinter.CTkFrame(self, fg_color='transparent')
        header.grid(row=0, column=0, columnspan=4, sticky='ew', padx=16, pady=(12, 8))
        header.grid_columnconfigure(0, weight=1)

        self.status_label = customtkinter.CTkLabel(
            header, text='', anchor='w', justify='left', text_color='gray60',
            font=('Arial', 12))
        self.status_label.grid(row=0, column=0, sticky='ew', padx=(0, 16))
        # The run menu and the button take their width; the status line wraps in the rest.
        wrap_to_width(header, self.status_label, margin=470 + 100 + 40, minimum=200)

        self.run_menu = customtkinter.CTkOptionMenu(
            header, values=[PAST_RUNS], width=470, dynamic_resizing=False,
            command=self.open_run)
        self.run_menu.grid(row=0, column=1, padx=(0, 8))
        self.run_menu.set(PAST_RUNS)

        self.folder_button = customtkinter.CTkButton(
            header, text='Run folder', width=100, fg_color='#2b3a4a',
            hover_color='#36506b', state='disabled',
            command=lambda: open_path(self.context.directory) if self.context else None)
        self.folder_button.grid(row=0, column=2)

    def _build_settings_column(self):
        """Every setting of a run, in one column. They apply to both panes."""
        column = customtkinter.CTkFrame(self, corner_radius=8, width=LEFT_WIDTH)
        column.grid(row=1, column=0, sticky='nsew', padx=(16, 6), pady=(0, 8))
        column.grid_columnconfigure(0, weight=1)

        self.scene_panel = ScenePanel(column, on_scene_change=self._scene_changed,
                                      on_objects=self._set_objects)
        self.scene_panel.grid(row=0, column=0, sticky='ew', padx=14, pady=(12, 8))

        customtkinter.CTkLabel(column, text='Command', font=('Arial', 15, 'bold')).grid(
            row=1, column=0, padx=14, pady=(4, 4), sticky='w')
        self.command_box = customtkinter.CTkTextbox(column, height=64, wrap='word',
                                                    font=('Arial', 13))
        self.command_box.grid(row=2, column=0, padx=14, pady=(0, 10), sticky='ew')

        settings = customtkinter.CTkFrame(column, fg_color='transparent')
        settings.grid(row=3, column=0, padx=14, pady=(0, 12), sticky='ew')

        def label(text, row, column_=0, padx=(0, 6)):
            customtkinter.CTkLabel(settings, text=text, text_color='gray60',
                                   font=('Arial', 10)).grid(row=row, column=column_,
                                                            padx=padx, pady=(0, 6),
                                                            sticky='w')

        # The mode: three titles on one line do not fit the column, so a menu.
        label('mode', 0)
        self.mode_menu = customtkinter.CTkOptionMenu(
            settings, values=[mode.title for mode in modes.MODES.values()], width=300,
            height=28, font=('Arial', 11), dynamic_resizing=False,
            command=self.mode_changed)
        self.mode_menu.set(modes.get(config.DEFAULT_MODE).title)
        self.mode_menu.grid(row=0, column=1, columnspan=3, pady=(0, 6), sticky='w')

        label('tree', 1)
        self.model_menu = customtkinter.CTkOptionMenu(
            settings, values=config.AVAILABLE_MODELS, width=112, height=28,
            font=('Arial', 11), command=self.models_changed)
        self.model_menu.set(config.BT_GENERATION_MODEL)
        self.model_menu.grid(row=1, column=1, pady=(0, 6))
        label('judge', 1, 2, padx=(10, 6))
        self.judge_menu = customtkinter.CTkOptionMenu(
            settings, values=config.AVAILABLE_MODELS, width=112, height=28,
            font=('Arial', 11), command=self.models_changed)
        self.judge_menu.set(config.JUDGE_MODEL)
        self.judge_menu.grid(row=1, column=3, pady=(0, 6))

        # The reasoning effort of each model. It only applies to a model that is called
        # through the Responses API, so the menu is greyed out for any other.
        label('effort', 2)
        self.effort_menu = customtkinter.CTkOptionMenu(
            settings, values=config.REASONING_EFFORTS, width=112, height=28,
            font=('Arial', 11))
        self.effort_menu.set(config.BT_GENERATION_REASONING_EFFORT)
        self.effort_menu.grid(row=2, column=1, pady=(0, 6))
        label('effort', 2, 2, padx=(10, 6))
        self.judge_effort_menu = customtkinter.CTkOptionMenu(
            settings, values=config.REASONING_EFFORTS, width=112, height=28,
            font=('Arial', 11))
        self.judge_effort_menu.set(config.JUDGE_REASONING_EFFORT)
        self.judge_effort_menu.grid(row=2, column=3, pady=(0, 6))

        # Where the Execution tabs run a tree: the mock world, or Unity in one of its two
        # modes. They set the payload, not config.py.
        label('world', 3)
        self.world_selector = customtkinter.CTkSegmentedButton(
            settings, values=['Mock', 'Unity'], font=('Arial', 11),
            command=self.world_changed)
        self.world_selector.set(config.EXECUTION_WORLD.capitalize())
        self.world_selector.grid(row=3, column=1, pady=(0, 6), sticky='w')
        label('unity', 3, 2, padx=(10, 6))
        self.unity_mode_selector = customtkinter.CTkSegmentedButton(
            settings, values=['Object', 'Arm'], font=('Arial', 11),
            command=self.world_changed)
        self.unity_mode_selector.set(config.UNITY_ACTION_MODE.capitalize())
        self.unity_mode_selector.grid(row=3, column=3, pady=(0, 6), sticky='w')

        self.mode_changed()
        self.world_changed()

    def _build_bottom(self):
        """The log, the module panels and the object list, as tabs that can be hidden."""
        self.bottom = customtkinter.CTkFrame(self, fg_color='transparent', height=230)
        self.bottom.grid(row=2, column=0, columnspan=4, sticky='ew', padx=16, pady=(0, 12))
        self.bottom.grid_columnconfigure(0, weight=1)
        self.bottom.grid_propagate(False)
        self.bottom.grid_rowconfigure(1, weight=1)

        self.bottom_bar = customtkinter.CTkFrame(self.bottom, fg_color='transparent')
        self.bottom_bar.grid(row=0, column=0, sticky='ew')
        self.bottom_bar.grid_columnconfigure(0, weight=1)
        self.hidden_label = customtkinter.CTkLabel(
            self.bottom_bar, text='Log, pipeline modules and objects are hidden.',
            text_color='gray55', font=('Arial', 11), anchor='w')
        self.hide_button = customtkinter.CTkButton(
            self.bottom_bar, text='Hide', width=70, height=24, font=('Arial', 11),
            fg_color='#2b3a4a', hover_color='#36506b', command=self.toggle_bottom)
        self.hide_button.grid(row=0, column=1, sticky='e')

        self.bottom_tabs = customtkinter.CTkTabview(self.bottom, corner_radius=8)
        self.bottom_tabs.grid(row=1, column=0, sticky='nsew')
        for name in ('Log', 'Pipeline modules', 'Objects'):
            self.bottom_tabs.add(name)
            self.bottom_tabs.tab(name).grid_columnconfigure(0, weight=1)
            self.bottom_tabs.tab(name).grid_rowconfigure(0, weight=1)

        self.log_view = LogView(self.bottom_tabs.tab('Log'), fg_color='transparent')
        self.log_view.grid(row=0, column=0, sticky='nsew')

        panels = customtkinter.CTkScrollableFrame(self.bottom_tabs.tab('Pipeline modules'),
                                                  fg_color='transparent')
        panels.grid(row=0, column=0, sticky='nsew')
        panels.grid_columnconfigure(0, weight=1)
        for index, stage in enumerate(self.stages, start=1):
            panel = StagePanel(panels, stage, index)
            panel.grid(row=index, column=0, sticky='ew', padx=6, pady=4)
            self.panels[stage.name] = panel

        self.objects_box = customtkinter.CTkTextbox(self.bottom_tabs.tab('Objects'),
                                                    wrap='none', font=MONOSPACE)
        self.objects_box.grid(row=0, column=0, sticky='nsew', padx=4, pady=4)
        self.objects_box.configure(state='disabled')
        self._set_objects('Choose a scene to see its objects.')

    def toggle_bottom(self):
        """Hide the bottom tabs to give the trees the height, or show them again."""
        if self.bottom_tabs.winfo_ismapped():
            self.bottom_tabs.grid_remove()
            self.hidden_label.grid(row=0, column=0, sticky='w')
            self.bottom.configure(height=30)
            self.hide_button.configure(text='Show')
        else:
            self.hidden_label.grid_remove()
            self.bottom_tabs.grid()
            self.bottom.configure(height=230)
            self.hide_button.configure(text='Hide')

    def _set_objects(self, text):
        self.objects_box.configure(state='normal')
        self.objects_box.delete('1.0', 'end')
        self.objects_box.insert('1.0', text)
        self.objects_box.configure(state='disabled')

    # --- Settings -------------------------------------------------------

    @property
    def mode(self):
        """The mode chosen in the menu."""
        title = self.mode_menu.get()
        return next(mode for mode in modes.MODES.values() if mode.title == title)

    def execution_settings(self):
        """Where the Execution tabs run a tree, as chosen in the World and Unity selectors."""
        world = self.world_selector.get().lower()
        return {'world': world,
                'unity_mode': self.unity_mode_selector.get().lower() if world == 'unity'
                else None,
                'time_scale': config.UNITY_TIME_SCALE if world == 'unity' else None}

    def world_changed(self, _value=None):
        """The Unity selector only means something for Unity."""
        unity = self.world_selector.get() == 'Unity'
        self.unity_mode_selector.configure(state='normal' if unity else 'disabled')

    def models_changed(self, _model=None):
        """Enable an effort menu only for a model that takes a reasoning effort."""
        takes_effort = config.RESPONSES_API_MODELS
        self.effort_menu.configure(
            state='normal' if self.model_menu.get() in takes_effort else 'disabled')
        self.judge_effort_menu.configure(
            state='normal' if self.mode.uses_judge and self.judge_menu.get() in takes_effort
            else 'disabled')

    def mode_changed(self, _title=None):
        """Grey out the judge's menus in a mode without one, and say what the run will do."""
        mode = self.mode
        self.judge_menu.configure(state='normal' if mode.uses_judge else 'disabled')
        self.models_changed()
        self.status(f'{mode.title}: {MODE_TEXT[mode.id]}')

    def _scene_changed(self, scene_number):
        self.status(f'Scene {scene_number} loaded. Type a command and run it with or '
                    f'without the ontology.')

    # --- Running --------------------------------------------------------

    def run_pipeline(self, ontology):
        """Start one pipeline run for the pane with or without the ontology."""
        if self.running:
            return
        scene = self.scene_panel.scene
        command = self.command_box.get('1.0', 'end').strip()
        if not scene:
            self.status('Choose a scene first.', error=True)
            return
        if not command:
            self.status('Type a command first.', error=True)
            return

        for panel in self.panels.values():
            panel.reset()

        mode = self.mode.id
        context = RunContext(scene=scene, mode=mode)
        payload = {
            'scene': scene,
            'command': command,
            'generation_model': self.model_menu.get(),
            'judge_model': self.judge_menu.get(),
            'generation_reasoning_effort': self.effort_menu.get(),
            'judge_reasoning_effort': self.judge_effort_menu.get(),
            'execution': self.execution_settings(),
            'mode': mode,
            'ontology': ontology,
        }
        pane = self.panes[ontology]
        self.context = context
        self.running = True
        self._running_pane = pane
        for each in self.panes.values():
            each.set_run_enabled(False)
        pane.show_running(context, scene, mode, command)
        self.folder_button.configure(state='normal')
        self.status(f'Run {context.run_id} started ({self.mode.title}, {pane.kind}).')

        threading.Thread(target=self._run, args=(context, payload), daemon=True).start()

    def _run(self, context, payload):
        """The worker thread: run the pipeline, then hand the results back."""
        try:
            self.pipeline.run(context, payload)
        except Exception as error:  # noqa: BLE001 - never lose the window to an error
            log.exception('the run failed outside a stage')
            message = f'The run failed: {error}'
            self.after(0, lambda: self.status(message, error=True))
        finally:
            self.after(0, lambda: self._run_finished(context, payload))

    def _stage_updated(self, name, result):
        """Called from the worker thread as each module starts and finishes."""
        self.after(0, lambda: self._apply_stage(name, result))

    def _apply_stage(self, name, result):
        panel = self.panels.get(name)
        if panel:
            panel.set_result(result)
        if result.status == StageStatus.RUNNING:
            self.status(f'{self.pipeline.stage(name).title}…')

    def _run_finished(self, context, payload):
        pane = self._running_pane
        self.running = False
        self._running_pane = None
        for each in self.panes.values():
            each.set_run_enabled(True)
        pane.show_outputs(payload, self._total_seconds(context))
        self._refresh_runs()

        results = self.pipeline.results
        failed = [name for name, result in results.items()
                  if result.status in (StageStatus.FAILED, StageStatus.REJECTED)]
        record = payload.get('loop_record') or {}
        if failed:
            self.status(f'{pane.kind.capitalize()}: {self.pipeline.stage(failed[0]).title} '
                        f'— {results[failed[0]].summary}', error=True)
            if failed[0] == 'loop' and record.get('status') == 'failed_syntax_cap':
                pane.tabs.set('Checks')
        elif record.get('status') == 'no_judge':
            self.status(f'{pane.kind.capitalize()}, {modes.get(payload["mode"]).title}: the '
                        f'tree was built and checked; this mode has no judge. Everything is '
                        f'in {context.directory.name}.')
        else:
            attempts = len(record.get('attempts', []))
            self.status(f'{pane.kind.capitalize()}: accepted after {attempts} attempt'
                        f'{"s" if attempts != 1 else ""}. '
                        f'Everything is in {context.directory.name}.')

    @staticmethod
    def _total_seconds(context):
        """The run's time as summary.json records it."""
        try:
            summary = json.loads((context.directory / 'summary.json').read_text(
                encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return 0
        return summary.get('total_seconds') or 0

    # --- Past runs ------------------------------------------------------

    def _refresh_runs(self):
        runs = RunContext.existing_runs()[:40]
        self._stored_runs = {run.label: run for run in runs}
        self.run_menu.configure(values=[PAST_RUNS, *self._stored_runs])
        self.run_menu.set(PAST_RUNS)

    def open_run(self, label):
        """Reopen a finished run in its pane: with the ontology, or without it.

        A run from before the setting existed goes into the pane with the ontology, and
        its header says the ontology was not recorded.
        """
        if label == PAST_RUNS:
            return
        stored = self._stored_runs.get(label) or RunContext.find(label)
        if stored is None:
            self.status(f'There is no run {label}.', error=True)
            return
        run_id, directory = stored.run_id, stored.directory
        summary_file = directory / 'summary.json'
        if not summary_file.exists():
            self.status(f'{run_id} has no summary.json.', error=True)
            return

        summary = json.loads(summary_file.read_text(encoding='utf-8'))
        self.context = RunContext.load(directory)
        self.folder_button.configure(state='normal')

        for panel in self.panels.values():
            panel.reset()
        for name, payload in summary.get('stages', {}).items():
            result = StageResult.from_dict(payload)
            if name in self.panels:
                self.panels[name].set_result(result)

        pane = self.panes[stored.ontology is not False]
        pane.show_stored(self.context, directory, summary)

        kind = stored.ontology_title or 'ontology not recorded'
        self.status(f'Showing {run_id}, {stored.mode_title}, {kind} '
                    f'({summary.get("total_seconds", 0):.1f}s).')
        log.info('reopened run %s', run_id)

    # --- Small helpers --------------------------------------------------

    def status(self, text, error=False, warn=False):
        colour = '#d9534f' if error else '#d5a05b' if warn else 'gray60'
        self.status_label.configure(text=text, text_color=colour)


def main():
    logging_setup.configure()
    customtkinter.set_appearance_mode('dark')
    customtkinter.set_default_color_theme('blue')
    App().mainloop()
