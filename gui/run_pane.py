"""One run on screen: its header, its attempts and the five tabs that show an attempt.

The window has two of these side by side, the run made with the ontology on the left and
the run made without it on the right (see gui/app.py). Each pane keeps its own run, so a
new run in one leaves the other as it is. The header says what the run in the pane was
made from (scene, mode, command, result, attempts, time), because the settings on the left
of the window may have changed since.
"""

import json
import os

import customtkinter

from core.pipeline import Check
from core.run_context import mode_of_summary, ontology_of_summary
from gui.execution_view import ExecutionView
from gui.graph_view import GraphView
from gui.stage_panel import CheckTable, wrap_to_width
from modules import graph as graph_module
from modules import loop, modes

MONOSPACE = ('Menlo', 11) if os.name != 'nt' else ('Consolas', 11)

# The colour of each pane: only its title, the bar beside it and its run button.
PANE_COLORS = {True: ('#2a9d8f', '#23857a'), False: ('#d08c2f', '#b07626')}

# How the header names the way a run ended, and the colour of its dot.
RESULT_TEXT = {
    'accepted': ('Accepted', '#6abf7b'),
    'no_judge': ('Built', '#6abf7b'),
    'failed_judge_cap': ('Rejected by the judge', '#d9534f'),
    'failed_syntax_cap': ('No tree passed the syntax check', '#d9534f'),
    'judge_error': ('The judge gave no valid form', '#d9534f'),
    'error': ('Stopped with an error', '#d9534f'),
}


class RunPane(customtkinter.CTkFrame):
    """The run made with (``ontology=True``) or without the ontology."""

    def __init__(self, master, ontology, on_run, on_status, world_settings, **kwargs):
        super().__init__(master, corner_radius=8, **kwargs)
        self.ontology = ontology
        self.on_status = on_status
        self.context = None        # the run in this pane, for the Run folder button
        self._attempts = []        # the attempts of the run in this pane
        self._payload_png = None   # the saved image of the accepted tree
        self._run_mode = None      # the mode id of the run in this pane
        self._run_scene = None     # its scene, for the Execution tab
        self.kind = 'with ontology' if ontology else 'without ontology'
        color, hover = PANE_COLORS[ontology]

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        # The title, the thin bar beside it, and the run button.
        top = customtkinter.CTkFrame(self, fg_color='transparent')
        top.grid(row=0, column=0, sticky='ew', padx=10, pady=(10, 2))
        top.grid_columnconfigure(1, weight=1)
        customtkinter.CTkFrame(top, width=4, height=22, corner_radius=2,
                               fg_color=color).grid(row=0, column=0, padx=(0, 8))
        customtkinter.CTkLabel(top, text=self.kind.upper(), text_color=color,
                               font=('Arial', 14, 'bold')).grid(row=0, column=1, sticky='w')
        self.run_button = customtkinter.CTkButton(
            top, text=f'Run {self.kind}', height=30, font=('Arial', 12, 'bold'),
            fg_color=color, hover_color=hover, command=on_run)
        self.run_button.grid(row=0, column=2, sticky='e')

        # What the run in this pane was made from, and how it ended.
        info = customtkinter.CTkFrame(self, fg_color='transparent')
        info.grid(row=1, column=0, sticky='ew', padx=14, pady=(2, 4))
        info.grid_columnconfigure(0, weight=1)
        self.origin_label = customtkinter.CTkLabel(
            info, text='', anchor='w', justify='left', font=('Arial', 12))
        self.origin_label.grid(row=0, column=0, sticky='ew')
        self.command_label = customtkinter.CTkLabel(
            info, text='', anchor='w', justify='left', text_color='gray70',
            font=('Arial', 12, 'italic'))
        self.command_label.grid(row=1, column=0, sticky='ew')
        result = customtkinter.CTkFrame(info, fg_color='transparent')
        result.grid(row=2, column=0, sticky='ew')
        self.dot_label = customtkinter.CTkLabel(result, text='', font=('Arial', 14))
        self.dot_label.grid(row=0, column=0, padx=(0, 6))
        self.result_label = customtkinter.CTkLabel(result, text='', anchor='w',
                                                   font=('Arial', 12))
        self.result_label.grid(row=0, column=1, sticky='w')
        for label in (self.origin_label, self.command_label):
            wrap_to_width(info, label)

        # One run can hold several attempts; this picks which one is shown below.
        bar = customtkinter.CTkFrame(self, fg_color='transparent')
        bar.grid(row=2, column=0, sticky='ew', padx=10, pady=(0, 2))
        bar.grid_columnconfigure(1, weight=1)
        customtkinter.CTkLabel(bar, text='Attempt', font=('Arial', 12, 'bold')).grid(
            row=0, column=0, padx=(4, 8), pady=4)
        self.attempt_menu = customtkinter.CTkOptionMenu(
            bar, values=['—'], width=240, height=28, font=('Arial', 11),
            dynamic_resizing=False, command=self.show_attempt)
        self.attempt_menu.grid(row=0, column=1, pady=4, sticky='w')
        self.attempt_menu.configure(state='disabled')

        self.tabs = customtkinter.CTkTabview(self, corner_radius=8)
        self.tabs.grid(row=3, column=0, sticky='nsew', padx=6, pady=(0, 6))
        for name in ('Tree graph', 'XML', 'Checks', 'Judge', 'Execution'):
            self.tabs.add(name)
            self.tabs.tab(name).grid_columnconfigure(0, weight=1)
            self.tabs.tab(name).grid_rowconfigure(0, weight=1)

        self.graph_view = GraphView(self.tabs.tab('Tree graph'), fg_color='transparent')
        self.graph_view.grid(row=0, column=0, sticky='nsew')

        code_tab = self.tabs.tab('XML')
        self.code_box = customtkinter.CTkTextbox(code_tab, wrap='none', font=MONOSPACE)
        self.code_box.grid(row=0, column=0, sticky='nsew', padx=8, pady=8)
        self.code_box.configure(state='disabled')
        customtkinter.CTkButton(code_tab, text='Copy', width=80, height=26,
                                font=('Arial', 11), command=self.copy_code).grid(
            row=1, column=0, sticky='e', padx=8, pady=(0, 8))

        self.check_table = CheckTable(self.tabs.tab('Checks'), label_text='')
        self.check_table.grid(row=0, column=0, sticky='nsew', padx=4, pady=4)

        self.judge_box = customtkinter.CTkTextbox(
            self.tabs.tab('Judge'), wrap='word', font=MONOSPACE)
        self.judge_box.grid(row=0, column=0, sticky='nsew', padx=8, pady=8)
        self.judge_box.configure(state='disabled')

        self.execution_view = ExecutionView(self.tabs.tab('Execution'),
                                            on_status=on_status,
                                            world_settings=world_settings,
                                            fg_color='transparent')
        self.execution_view.grid(row=0, column=0, sticky='nsew')

        self.empty()

    # --- The header -----------------------------------------------------

    def empty(self):
        """No run in this pane yet."""
        self._set_header('', '', '', '')
        self.graph_view.clear(f'No run yet. Press Run {self.kind}.')
        self.execution_view.set_attempt(None, None)

    def set_run_enabled(self, enabled):
        self.run_button.configure(state='normal' if enabled else 'disabled')

    def _set_header(self, origin, command, result, dot_color):
        self.origin_label.configure(text=origin)
        self.command_label.configure(text=f'"{command}"' if command else '')
        self.dot_label.configure(text='●' if result else '', text_color=dot_color or 'gray60')
        self.result_label.configure(text=result)

    @staticmethod
    def _origin(scene, mode_id, ontology_recorded=True):
        parts = [scene or 'no scene', modes.get(mode_id).title if mode_id else 'no mode']
        if not ontology_recorded:
            parts.append('ontology not recorded')
        return ' · '.join(parts)

    @staticmethod
    def _result(status, attempts, seconds):
        text, color = RESULT_TEXT.get(status, ('No result', '#d9534f'))
        count = f'{attempts} attempt{"s" if attempts != 1 else ""}'
        return f'{text} · {count} · {seconds:.0f} s', color

    # --- A run in progress and a finished run ---------------------------

    def show_running(self, context, scene, mode_id, command):
        """A new run of this pane has started: clear the old one."""
        self.context = context
        self._set_header(self._origin(scene, mode_id), command, 'Running…', '#d5a05b')
        self.graph_view.clear('Running…')
        self._set_code('')
        self.check_table.show([])
        self._set_judge('')
        self.attempt_menu.configure(values=['—'], state='disabled')
        self.attempt_menu.set('—')
        self.execution_view.unavailable('Wait for the pipeline run to finish.')

    def show_outputs(self, payload, seconds):
        """Fill the attempt selector and show the attempt that decided the run."""
        record = payload.get('loop_record') or {}
        self._attempts = list(record.get('attempts', []))
        self._payload_png = payload.get('graph_png')
        self._run_mode = payload.get('mode')
        self._run_scene = payload.get('scene')
        result, color = self._result(record.get('status'), len(self._attempts), seconds)
        self._set_header(self._origin(self._run_scene, self._run_mode),
                         payload.get('command'), result, color)

        if not self._attempts:
            self.attempt_menu.configure(values=['—'], state='disabled')
            self.attempt_menu.set('—')
            self._set_code(payload.get('answer') or '')
            self.check_table.show([])
            self._set_judge('')
            self.graph_view.clear('No tree was generated.')
            self.execution_view.set_attempt(None, self._run_scene)
            return
        self._fill_attempt_menu()

    def show_stored(self, context, directory, summary):
        """A finished run reopened from its directory.

        Everything comes off disk: the code, the check report and the judgement form
        of each attempt. The built trees are not stored, so the graph of a past run
        comes from bt_graph.json - the accepted tree only.
        """
        self.context = context
        loop_summary = summary.get('loop') or {}
        stored = loop_summary.get('attempts') or []
        self._attempts = []
        self._payload_png = directory / 'bt_graph.png'
        self._run_mode = mode_of_summary(summary)
        self._run_scene = summary.get('scene')
        result, color = self._result(loop_summary.get('status'), len(stored),
                                     summary.get('total_seconds') or 0)
        self._set_header(
            self._origin(self._run_scene, self._run_mode,
                         ontology_of_summary(summary) is not None),
            summary.get('command'), result, color)

        for entry in stored:
            folder = directory / 'attempts' / f'{entry["n"]:02d}'
            attempt = dict(entry)
            code_file = folder / 'tree.xml'
            if code_file.exists():
                attempt['code'] = code_file.read_text(encoding='utf-8')
            report = folder / 'tester_report.json'
            if report.exists():
                data = json.loads(report.read_text(encoding='utf-8'))
                attempt['checks'] = [Check(**c) for c in data.get('checks', [])]
            outline = folder / 'judge_outline.txt'
            if outline.exists():
                attempt['outline'] = outline.read_text(encoding='utf-8')
            self._attempts.append(attempt)

        if not self._attempts:
            self.attempt_menu.configure(values=['—'], state='disabled')
            self.attempt_menu.set('—')
            self._set_code('')
            self.check_table.show([])
            self._set_judge('')
            self.execution_view.set_attempt(None, self._run_scene)
        else:
            self._fill_attempt_menu()

        graph_file = directory / 'bt_graph.json'
        if graph_file.exists():
            image = directory / 'bt_graph.png'
            self.graph_view.show_from_json(
                json.loads(graph_file.read_text(encoding='utf-8')),
                image if image.exists() else None)
            self.tabs.set('Tree graph')
        else:
            self.graph_view.clear('This run produced no tree.')

    def show_failure(self, message):
        """The run stopped outside a stage."""
        self.result_label.configure(text=message)
        self.dot_label.configure(text='●', text_color='#d9534f')

    # --- Showing one attempt --------------------------------------------

    @property
    def _run_has_judge(self):
        """Whether the run in this pane was made in a mode with a judge."""
        return self._run_mode is None or modes.get(self._run_mode).uses_judge

    def _fill_attempt_menu(self):
        labels = [self._attempt_label(a) for a in self._attempts]
        self.attempt_menu.configure(values=labels, state='normal')
        self.attempt_menu.set(labels[-1])
        self.show_attempt(labels[-1])

    def _attempt_label(self, attempt):
        n = attempt['n']
        if attempt['kind'] == 'no_code':
            return f'{n} · no code in the reply'
        if attempt.get('syntax_passed') is False:
            return f'{n} · syntax failed'
        form = attempt.get('judge_form')
        if form is None:
            return f'{n} · not judged' if not self._run_has_judge else f'{n} · no judgement'
        return f'{n} · judge {form["verdict"]}ed'

    def show_attempt(self, label):
        """Switch the code, checks, judgement and graph to one attempt."""
        attempt = next((a for a in self._attempts
                        if self._attempt_label(a) == label), None)
        if attempt is None:
            return
        self.execution_view.set_attempt(attempt, self._run_scene)

        if attempt['kind'] == 'no_code':
            self._set_code(attempt.get('generator_reply') or '')
            self.check_table.show([])
            self._set_judge('The reply held no ```xml block with the tree, so '
                            'there was nothing to check or judge. It was sent back '
                            'asking for the tree.')
            self.graph_view.clear('This reply held no XML tree, so no tree was built.')
            self.tabs.set('XML')
            return

        self._set_code(attempt.get('code') or '')
        self.check_table.show(attempt.get('checks', []))
        self._set_judge(judgement_text(attempt, self._run_has_judge))

        tree = attempt.get('tree')
        if tree is not None:
            layout = graph_module.layout(graph_module.from_py_trees(tree))
            accepted = attempt.get('judge_form', {}) or {}
            self.graph_view.show(
                layout,
                self._payload_png if accepted.get('verdict') == 'accept' else None)
            self.tabs.set('Tree graph')
        elif attempt.get('syntax_passed'):
            # A run reopened from disk: only the accepted tree is stored as a graph.
            self.graph_view.clear('This run was reopened from disk, which keeps the '
                                  'graph of the accepted tree only.')
        else:
            self.graph_view.clear('The syntax check did not pass, so no tree was built.')
            self.tabs.set('Checks')

    # --- Small helpers --------------------------------------------------

    def _set_judge(self, text):
        self.judge_box.configure(state='normal')
        self.judge_box.delete('1.0', 'end')
        self.judge_box.insert('1.0', text)
        self.judge_box.configure(state='disabled')

    def _set_code(self, text):
        self.code_box.configure(state='normal')
        self.code_box.delete('1.0', 'end')
        self.code_box.insert('1.0', text)
        self.code_box.configure(state='disabled')

    def copy_code(self):
        text = self.code_box.get('1.0', 'end').strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.on_status('Copied to the clipboard.')


def judgement_text(attempt, judged=True):
    """What the Judge tab shows for one attempt."""
    form = attempt.get('judge_form')
    lines = []
    if form is None:
        if not judged:
            lines.append('This mode has no judge.')
        elif attempt.get('syntax_passed') is False:
            lines.append('The syntax check failed, so the judge was never asked.')
        else:
            lines.append('The judge did not return a valid judgement form.')
        for index, raw in enumerate(attempt.get('judge_replies', []), start=1):
            lines += ['', f'Reply {index}:', raw]
    else:
        if form.get('analysis'):  # runs made before the analysis existed have none
            lines += ['Analysis:', form['analysis'], '']
        lines.append(f'Verdict: {form["verdict"]}')
        if form['errors']:
            lines.append('')
            lines.append('What is wrong:')
            lines += [f'  · {sentence}' for sentence in loop.form_sentences(form)]
        if form['reason']:
            lines += ['', 'Reason:', form['reason']]
    if attempt.get('outline') and judged:
        lines += ['', 'The tree the judge was shown:', '', attempt['outline']]
    return '\n'.join(lines)
