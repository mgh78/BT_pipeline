"""A resume may add rounds to a run, and nothing else."""

import argparse
import json

import pytest

from evaluation import jobs, store


def _run(tmp_path, rounds=1):
    """A results folder as store.create leaves it, without running anything."""
    folder = tmp_path / 'hard_x'
    store.create(folder, argparse.Namespace(set='hard', rounds=rounds, fake=True,
                                            max_calls=None))
    return folder


def _resume(folder, **given):
    args = {'set': None, 'rounds': None, 'fake': True, 'max_calls': None, **given}
    return store.open_for_resume(folder, argparse.Namespace(**args))


def test_a_resume_with_more_rounds_raises_the_rounds_and_the_job_count(tmp_path):
    folder = _run(tmp_path)
    settings = _resume(folder, rounds=2)
    assert settings['rounds'] == 2
    assert settings['jobs'] == 2 * len(jobs.SETS['hard']) * 12 == 864
    assert settings['resumes'][-1]['rounds'] == {'from': 1, 'to': 2}
    saved = json.loads((folder / 'settings.json').read_text(encoding='utf-8'))
    assert saved['rounds'] == 2 and saved['jobs'] == 864
    # A later resume without --rounds keeps the 2 rounds.
    assert _resume(folder)['rounds'] == 2


def test_a_resume_cannot_remove_rounds_or_change_the_set(tmp_path):
    folder = _run(tmp_path, rounds=2)
    with pytest.raises(store.StoreError, match='add rounds, not remove them'):
        _resume(folder, rounds=1)
    with pytest.raises(store.StoreError, match='--set hard'):
        _resume(folder, set='study')
    assert json.loads((folder / 'settings.json').read_text(encoding='utf-8'))['rounds'] == 2


def test_more_rounds_do_not_excuse_another_change(tmp_path, monkeypatch):
    folder = _run(tmp_path)
    monkeypatch.setattr(store.config, 'BT_GENERATION_MODEL', 'another-model')
    with pytest.raises(store.StoreError, match='model'):
        _resume(folder, rounds=2)
    assert json.loads((folder / 'settings.json').read_text(encoding='utf-8'))['rounds'] == 1
