"""The metrics of an evaluation run, made only from its jobs/ folder.

    python -m evaluation.summary small_test

Writes runs.csv, llm_calls.csv, summary.md, summary.csv and README.md of
evaluation/results/<name>/ again. The runner calls it after every round.
"""

import csv
import sys
from collections import defaultdict

from evaluation import jobs

WAY_TITLES = {
    'static_creator': 'Static creator',
    'static_creator_dynamic_judge': 'Static creator & Dynamic judge',
    'dynamic_creator': 'Dynamic creator, new tree each time',
    'dynamic_creator_one_tree': 'Dynamic creator, one tree kept',
}


def levels_of(commands):
    """The levels of a set's commands, in the order in which they first appear: easy,
    medium, hard for the study set; the six kinds of difficulty for the hard set."""
    return list(dict.fromkeys(command.level for command in commands))
# What changes in each version, the same kind of change in every scene (study_set.CHANGES).
VERSION_KINDS = ('original', 'an object is gone', 'more objects', 'objects moved',
                 'a location moved', 'other colours or liquids', 'a similar object added',
                 'another location or object added', 'the named object is missing',
                 'part already done')


def _jobs_of_way(found, way):
    """The jobs whose LLM calls a way pays for."""
    if way == 'dynamic_creator_one_tree':
        return [data for _, data in found
                if data['mode'] == 'dynamic_creator' and data['version'] == 1]
    return [data for _, data in found if data['mode'] == way]


def _rate(part, whole):
    return part / whole if whole else None


def _percent(value):
    return '-' if value is None else f'{100 * value:.1f}%'


def _cost(tokens, prices, cached_discount=False):
    if cached_discount:
        uncached = tokens['input_tokens'] - tokens['cached_input_tokens']
        dollars = (uncached * prices['input'] + tokens['cached_input_tokens']
                   * prices['cached_input'] + tokens['output_tokens'] * prices['output'])
    else:
        dollars = tokens['input_tokens'] * prices['input'] + tokens['output_tokens'] * prices['output']
    return dollars / 1_000_000


def _tokens(job_list):
    keys = ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_tokens')
    return {key: sum(call.get(key) or 0 for data in job_list for call in data['llm_calls'])
            for key in keys}


def _seconds(job_list):
    return sum(call.get('seconds') or 0 for data in job_list for call in data['llm_calls'])


def metrics(settings, found):
    """Every number of summary.md, as a dict."""
    prices = settings['prices_per_million_tokens'][settings['model']]
    rounds = settings['rounds']
    rows = [dict(r, round=data['round'], command=data['command'], level=data['level'])
            for _, data in found for r in data['results']]
    final = [r for r in rows if r['is_final']]

    commands = jobs.SETS[settings['set']]
    levels = levels_of(commands)
    main, by_version, by_level, by_command = {}, {}, {}, {}
    for way in WAY_TITLES:
        mine = [r for r in final if r['way'] == way]
        right = sum(r['outcome'] == 'right' for r in mine)
        job_list = _jobs_of_way(found, way)
        tokens = _tokens(job_list)
        cost, cost_cached = _cost(tokens, prices), _cost(tokens, prices, True)

        # Waiting time for 10 tables: the LLM seconds of one command, for the pairs
        # (round, command) whose jobs are all there.
        needed = jobs.VERSIONS if way == 'dynamic_creator' else 1
        per_pair = defaultdict(list)
        for data in job_list:
            per_pair[(data['round'], data['command'])].append(data)
        waits = [_seconds(pair) for pair in per_pair.values() if len(pair) == needed]

        # Right on all 10 versions: of the pairs (round, command) that are finished for
        # this way, i.e. that have a result on all 10 versions. A run that is not complete
        # must not count the rounds that were never run.
        tens, tables = defaultdict(int), defaultdict(int)
        for r in mine:
            tens[(r['round'], r['command'])] += r['outcome'] == 'right'
            tables[(r['round'], r['command'])] += 1
        finished = [pair for pair, n in tables.items() if n == jobs.VERSIONS]
        per_round = []
        for n in range(1, rounds + 1):
            in_round = [r for r in mine if r['round'] == n]
            if in_round:
                per_round.append(_rate(sum(r['outcome'] == 'right' for r in in_round),
                                       len(in_round)))

        main[way] = {
            'results': len(mine), 'right': right,
            'success_rate': _rate(right, len(mine)),
            'input_tokens': tokens['input_tokens'], 'output_tokens': tokens['output_tokens'],
            'cached_input_tokens': tokens['cached_input_tokens'],
            'reasoning_tokens': tokens['reasoning_tokens'],
            'llm_calls': sum(len(d['llm_calls']) for d in job_list),
            'cost': cost, 'cost_with_cache_discount': cost_cached,
            'cost_per_100_right': cost / right * 100 if right else None,
            'cost_per_100_right_with_cache_discount': cost_cached / right * 100 if right else None,
            'waiting_seconds_for_10_tables': sum(waits) / len(waits) if waits else None,
            'right_on_all_10': _rate(sum(tens[pair] == jobs.VERSIONS for pair in finished),
                                     len(finished)),
            'goal_mismatch': _rate(sum(r['outcome'] == 'goal_mismatch' for r in mine), len(mine)),
            'no_tree': _rate(sum(r['outcome'] == 'no_tree' for r in mine), len(mine)),
            'failure': _rate(sum(r['outcome'] == 'failure' for r in mine), len(mine)),
            'spread': (min(per_round), max(per_round)) if len(per_round) > 1 else None,
        }
        by_version[way] = [_rate(sum(r['outcome'] == 'right' for r in mine if r['version'] == v),
                                 sum(r['version'] == v for r in mine))
                           for v in range(1, jobs.VERSIONS + 1)]
        by_level[way] = [_rate(sum(r['outcome'] == 'right' for r in mine if r['level'] == level),
                               sum(r['level'] == level for r in mine)) for level in levels]
        by_command[way] = [(sum(r['outcome'] == 'right' for r in mine if r['command'] == c.number),
                            sum(r['command'] == c.number for r in mine)) for c in commands]

    return {'main': main, 'by_version': by_version, 'by_level': by_level, 'levels': levels,
            'by_command': by_command, 'commands': [(c.number, c.text) for c in commands],
            'judge': judge_effect(found), 'break_even': break_even(found, prices)}


def judge_effect(found):
    """The first tree that passed the syntax check against the final result, for every
    command and version of the Static creator & Dynamic judge."""
    counts = defaultdict(int)
    judged = [data for _, data in found if data['mode'] == 'static_creator_dynamic_judge']
    for data in judged:
        first_attempt = min((r['attempt'] for r in data['results'] if r['attempt'] is not None),
                            default=None)
        for v in range(1, jobs.VERSIONS + 1):
            final = next(r for r in data['results'] if r['is_final'] and r['version'] == v)
            if first_attempt is None:
                counts['no tree passed the syntax check'] += 1
                continue
            first = next(r for r in data['results']
                         if r['attempt'] == first_attempt and r['version'] == v)
            before, after = first['outcome'] == 'right', final['outcome'] == 'right'
            counts[{(False, True): 'repaired', (True, False): 'broken',
                    (True, True): 'right before and after',
                    (False, False): 'wrong before and after'}[(before, after)]] += 1
    n = len(judged)
    return {'tables': dict(counts), 'jobs': n,
            'trees_per_command': _rate(sum(sum(a['kind'] == 'code' for a in d['attempts'])
                                           for d in judged), n),
            'judge_calls_per_command': _rate(sum(d['counts']['judge_calls'] for d in judged), n),
            'creator_calls_per_command': _rate(sum(d['counts']['generator_calls'] for d in judged), n)}


def break_even(found, prices):
    """The smallest number of tables at which one judged tree costs less than a new
    Dynamic creator tree for every table."""
    judged = [d for _, d in found if d['mode'] == 'static_creator_dynamic_judge']
    dynamic = [d for _, d in found if d['mode'] == 'dynamic_creator']
    if not judged or not dynamic:
        return None
    one = {'cost': _cost(_tokens(judged), prices) / len(judged),
           'seconds': _seconds(judged) / len(judged)}
    each = {'cost': _cost(_tokens(dynamic), prices) / len(dynamic),
            'seconds': _seconds(dynamic) / len(dynamic)}
    result = {}
    for key in ('cost', 'seconds'):
        tables = int(one[key] // each[key]) + 1 if each[key] else None
        result[key] = {'judged_tree': one[key], 'dynamic_tree_per_table': each[key],
                       'tables': tables}
    return result


# --- Writing ------------------------------------------------------------------------------

def _money(value):
    return '-' if value is None else f'${value:.4f}'


def _secs(value):
    return '-' if value is None else f'{value:.1f} s'


def _table(header, rows):
    lines = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    lines += ['| ' + ' | '.join(str(cell) for cell in row) + ' |' for row in rows]
    return '\n'.join(lines)


def markdown(settings, found, m):
    ways = list(WAY_TITLES)
    main = m['main']
    lines = []
    if len(found) < settings['jobs']:
        lines += [f'Not complete: {len(found)} of {settings["jobs"]} jobs', '']
    lines += [f'# Summary of `{settings["name"]}`', '',
              f'Set `{settings["set"]}`, {len(settings["commands"])} commands, '
              f'{settings["rounds"]} round(s), model `{settings["model"]}`'
              f'{" (fake run: no API was called)" if settings["fake"] else ""}. '
              f'Prices in dollars for 1 million tokens: '
              f'{settings["prices_per_million_tokens"][settings["model"]]}.', '']

    def spread(way):
        if settings['rounds'] < 2:
            return 'needs more than 1 round'
        value = main[way]['spread']
        return '-' if value is None else f'{_percent(value[0])} to {_percent(value[1])}'

    rows = [
        ['Success rate'] + [f'{_percent(main[w]["success_rate"])} ({main[w]["right"]} of {main[w]["results"]})' for w in ways],
        ['Input tokens'] + [f'{main[w]["input_tokens"]:,}' for w in ways],
        ['Output tokens'] + [f'{main[w]["output_tokens"]:,}' for w in ways],
        ['Cost per 100 right results'] + [_money(main[w]['cost_per_100_right']) for w in ways],
        ['Cost per 100 right results, with the cache discount'] + [_money(main[w]['cost_per_100_right_with_cache_discount']) for w in ways],
        ['Waiting time for 10 tables'] + [_secs(main[w]['waiting_seconds_for_10_tables']) for w in ways],
        ['Right on all 10 versions'] + [_percent(main[w]['right_on_all_10']) for w in ways],
        ['Goal mismatch'] + [_percent(main[w]['goal_mismatch']) for w in ways],
        ['Spread over the rounds'] + [spread(w) for w in ways],
    ]
    lines += [_table(['Metric'] + [WAY_TITLES[w] for w in ways], rows), '',
              'Success rate, goal mismatch: of all results of the way (one per tree and table; '
              'for the judge mode only the final tree). Tokens and cost: every call of the way, '
              'with every repair, every judge call and every rejected tree; a kept Dynamic '
              'creator tree costs the jobs of version 1. Cost: all input tokens at the normal '
              'input price. Waiting time: the seconds of all LLM calls for one command (one job '
              'for a kept tree, all 10 jobs for a new tree each time), averaged over the '
              'commands and rounds. Right on all 10 versions: commands with 10 of 10 right, of the '
              'finished pairs of command and round.', '']

    lines += ['## Success for each kind of change', '',
              _table(['Way'] + [f'{v}: {VERSION_KINDS[v - 1]}' for v in range(1, jobs.VERSIONS + 1)],
                     [[WAY_TITLES[w]] + [_percent(x) for x in m['by_version'][w]] for w in ways]),
              '', 'The exact change of each version in each scene is in `runs.csv` (column '
              'change) and `evaluation/study_set.py`. The Dynamic creator writes a new tree '
              'for each version; the other ways test one tree on all of them.', '']

    lines += ['## Success for each level', '',
              _table(['Way'] + m['levels'],
                     [[WAY_TITLES[w]] + [_percent(x) for x in m['by_level'][w]] for w in ways]), '']

    lines += ['## Success for each command', '',
              'How many tables were right, for every command and way.', '',
              _table(['Command', 'Text'] + [WAY_TITLES[w] for w in ways],
                     [[number, text.replace('|', '/')]
                      + [f'{right} of {total}' for right, total in
                         (m['by_command'][w][i] for w in ways)]
                      for i, (number, text) in enumerate(m['commands'])]), '']

    judge = m['judge']
    tables = judge['tables']
    lines += ['## Judge effect', '',
              'The first tree of the Static creator & Dynamic judge that passed the syntax '
              'check, against the final result, for every command, round and version.', '',
              _table(['', 'Tables'], [
                  ['Repaired: wrong before, right after', tables.get('repaired', 0)],
                  ['Broken: right before, wrong or no tree after', tables.get('broken', 0)],
                  ['Right before and after', tables.get('right before and after', 0)],
                  ['Wrong before and after', tables.get('wrong before and after', 0)],
                  ['No tree passed the syntax check', tables.get('no tree passed the syntax check', 0)],
                  ['Trees written for one command (average)', _num(judge['trees_per_command'])],
                  ['Judge calls for one command (average)', _num(judge['judge_calls_per_command'])],
              ]), '']

    lines += ['## Break-even', '']
    even = m['break_even']
    if even is None:
        lines += ['Needs jobs of both the judge mode and the Dynamic creator.', '']
    else:
        lines += ['The smallest number of tables at which one tree of the Static creator & '
                  'Dynamic judge costs less than a new Dynamic creator tree for every table.', '',
                  _table(['', 'One judged tree', 'One Dynamic creator tree', 'Break-even'], [
                      ['Cost', _money(even['cost']['judged_tree']),
                       _money(even['cost']['dynamic_tree_per_table']),
                       _tables(even['cost']['tables'])],
                      ['Waiting time', _secs(even['seconds']['judged_tree']),
                       _secs(even['seconds']['dynamic_tree_per_table']),
                       _tables(even['seconds']['tables'])],
                  ]), '']
    return '\n'.join(lines)


def _num(value):
    return '-' if value is None else f'{value:.2f}'


def _tables(value):
    return '-' if value is None else f'{value} table{"s" if value != 1 else ""}'


def csv_rows(settings, found, m):
    rows = []
    for way, values in m['main'].items():
        for key, value in values.items():
            if key == 'spread':
                value = '' if value is None else f'{value[0]:.6f}-{value[1]:.6f}'
            rows.append(('main', key, way, value))
    for way, values in m['by_version'].items():
        rows += [('by_version', f'version_{v}', way, x) for v, x in enumerate(values, 1)]
    for way, values in m['by_level'].items():
        rows += [('by_level', level, way, x) for level, x in zip(m['levels'], values)]
    for way, values in m['by_command'].items():
        rows += [('by_command', f'{number}_right', way, right)
                 for (number, _), (right, _total) in zip(m['commands'], values)]
        rows += [('by_command', f'{number}_tables', way, total)
                 for (number, _), (_right, total) in zip(m['commands'], values)]
    for key, value in m['judge']['tables'].items():
        rows.append(('judge_effect', key, 'static_creator_dynamic_judge', value))
    for key in ('trees_per_command', 'judge_calls_per_command', 'creator_calls_per_command'):
        rows.append(('judge_effect', key, 'static_creator_dynamic_judge', m['judge'][key]))
    if m['break_even']:
        for kind, values in m['break_even'].items():
            for key, value in values.items():
                rows.append(('break_even', f'{kind}_{key}', '', value))
    rows.append(('progress', 'jobs_complete', '', len(found)))
    rows.append(('progress', 'jobs_planned', '', settings['jobs']))
    return [('section', 'metric', 'way', 'value')] + [
        tuple('' if v is None else v for v in row) for row in rows]


def write(results_dir, settings, found):
    m = metrics(settings, found)
    (results_dir / 'summary.md').write_text(markdown(settings, found, m) + '\n', encoding='utf-8')
    with open(results_dir / 'summary.csv', 'w', newline='', encoding='utf-8') as handle:
        csv.writer(handle).writerows(csv_rows(settings, found, m))
    return m


def main(argv=None):
    from evaluation import store
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        sys.exit('usage: python -m evaluation.summary <name>')
    results_dir = store.RESULTS_DIR / argv[0]
    if not (results_dir / 'settings.json').is_file():
        sys.exit(f'There is no evaluation run in {results_dir}.')
    store.refresh(results_dir)
    print((results_dir / 'summary.md').read_text(encoding='utf-8'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
