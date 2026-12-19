"""Load a prompt that is split over several files.

A prompt file can pull in another file with a line of its own::

    {{include: generation/actions.txt}}

The path is relative to the file that contains the line. The line is replaced by the
included file's text, so the model receives one continuous prompt. The placeholders
(``{scene_objects}``) are filled in afterwards, on the assembled text.

A run without the ontology (``use_ontology=False``) takes a file of ``prompts/shared/``
from ``prompts/without_ontology/`` instead, when that folder has a file of the same
name. An empty file there removes the include line completely. A shared file with no
counterpart there is the same in both kinds of run.
"""

import re

import config
from core.pipeline import StageError

INCLUDE_PATTERN = re.compile(r'^\{\{include:\s*(.+?)\s*\}\}$\n?', re.MULTILINE)
MAX_DEPTH = 5


def _without_ontology(path):
    """The replacement of a shared prompt file in a run without the ontology, or None."""
    resolved = path.resolve()
    if resolved.parent != config.SHARED_PROMPTS_DIR.resolve():
        return None
    replacement = config.WITHOUT_ONTOLOGY_PROMPTS_DIR / resolved.name
    return replacement if replacement.exists() else None


def load_prompt(path, use_ontology=True, _depth=0):
    """Return the text of ``path`` with every include line replaced by its file."""
    if not path.exists():
        raise StageError(f'The prompt file is missing: {path}')
    if _depth > MAX_DEPTH:
        raise StageError(f'Prompt includes are nested too deeply at {path}')

    def expand(match):
        included = path.parent / match.group(1)
        if not use_ontology:
            included = _without_ontology(included) or included
        text = load_prompt(included, use_ontology, _depth + 1).rstrip('\n')
        if not text:
            return ''       # an empty file takes its include line with it
        return text + ('\n' if match.group(0).endswith('\n') else '')

    return INCLUDE_PATTERN.sub(expand, path.read_text(encoding='utf-8'))
