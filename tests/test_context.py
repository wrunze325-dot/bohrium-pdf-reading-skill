"""Unit checks for sentence context and derivation (no PDF needed)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import po_context as PCX  # noqa: E402

FAILS = []


def check(name, cond, detail=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + ('' if cond else '  <- ' + str(detail)))
    if not cond:
        FAILS.append(name)


def main():
    text = ('We measure accuracy on three datasets. In particular, the best model reaches '
            'the accuracy of 88.55% on ImageNet. A second run reproduces it.')
    hit = {'kind': 'body', 'text': text, 'block_id': 'p2-b2', 'page': 2}
    ev = PCX.enrich({'page': 2, 'block_id': 'p2-b2', 'quote': '88.55% on ImageNet',
                     'matched_text': text}, '88.55% on ImageNet', {})
    ctx = ev['context']
    check('sentence context is found', ctx['kind'] == 'sentence', ctx)
    check('sentence contains the quote', '88.55% on ImageNet' in ctx['sentence'], ctx['sentence'])
    check('previous sentence is attached',
          ctx['before'] and 'three datasets' in ctx['before'], ctx['before'])
    check('next sentence is attached',
          ctx['after'] and 'second run' in ctx['after'], ctx['after'])
    check('derivation names the block', ev['derivation']['block_id'] == 'p2-b2', ev['derivation'])

    table_hit = {'kind': 'table_row', 'text': 'Two-column + skill | 0 | 0.98',
                 'header': ['Layout', 'Spliced', 'Order acc.'], 'block_id': 'p1-b10', 'page': 2}
    ev2 = PCX.enrich({'page': 2, 'block_id': 'p1-b10', 'quote': 'Two-column + skill',
                      'kind': 'table_row', 'header': ['Layout', 'Spliced', 'Order acc.'],
                      'matched_text': 'Two-column + skill | 0 | 0.98'},
                     'Two-column + skill', {'locator': {'table': 'table-1',
                                                       'row': 'Two-column + skill',
                                                       'column': 'Order acc.'}})
    check('table context keeps the header', ev2['context']['kind'] == 'table_row', ev2['context'])
    check('table sentence shows header and row',
          'Order acc.' in ev2['context']['sentence'] and '0.98' in ev2['context']['sentence'],
          ev2['context']['sentence'])
    check('table derivation names row/column',
          ev2['derivation'].get('row') == 'Two-column + skill'
          and ev2['derivation'].get('column') == 'Order acc.', ev2['derivation'])

    print('\n%d/%d checks passed' % (6 - len(FAILS), 6))
    return 0 if not FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
