"""Regression tests for the red-team findings (each one used to fail)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import po_contract as PC       # noqa: E402
import po_evidence as PE       # noqa: E402
import po_tables as PT         # noqa: E402
from build_result import compute_status  # noqa: E402

FAILS = []


def check(name, cond, detail=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + ('' if cond else '  <- ' + str(detail)))
    if not cond:
        FAILS.append(name)


def doc_with_table(header, rows, number='table-1'):
    return {'blocks': [], 'tables': [{'id': 'p1-b10', 'number': number, 'page': 1,
                                     'row_pages': [1] * len(rows), 'header': header,
                                     'rows': rows}],
            'formulas': [], 'figures': []}


def ev(page=1):
    return [{'page': page, 'quote': 'x'}]


def main():
    # 1. header carries a unit and a newline
    d = doc_with_table(['Layout', 'Accuracy\n(%)'], [['Two-column + skill', '0.98']])
    ans = {'value': '0.98', 'locator': {'table': 'table-1', 'row': 'Two-column + skill',
                                        'column': 'Accuracy (%)'}}
    issues = PE._validate_table_cell('answer', ans, d, ev())
    check('header with unit/newline still matches',
          not any(i['rule'].startswith('table_cell') for i in issues), issues)

    # 2. value with a percent sign vs a bare number
    d2 = doc_with_table(['Layout', 'Acc'], [['Row A', '88.55']])
    ans2 = {'value': '88.55%', 'locator': {'table': 'table-1', 'row': 'Row A',
                                           'column': 'Acc'}}
    issues2 = PE._validate_table_cell('answer', ans2, d2, ev())
    check('88.55% matches 88.55', not any(i['rule'].startswith('table_cell')
                                          for i in issues2), issues2)

    # 3. row label lives in the second column (first column is an index)
    d3 = doc_with_table(['#', 'Layout', 'Acc'], [['1', 'Row A', '0.98']])
    ans3 = {'value': '0.98', 'locator': {'table': 'table-1', 'row': 'Row A',
                                         'column': 'Acc'}}
    issues3 = PE._validate_table_cell('answer', ans3, d3, ev())
    check('row label found outside column 0',
          not any(i['rule'].startswith('table_cell') for i in issues3), issues3)

    # 4. contract without `required`: judgement fields are still required
    c = PC.parse_contract({'output_contract': {'properties': {
        'answer': {'type': 'string', 'description': 'the answer'},
        'limit': {'type': 'string', 'description': 'a non-judgement extra'}}}})
    req = {f['name']: f['required'] for f in c['fields']}
    check('missing required -> judgement field required', req.get('answer') is True, req)

    # 5. contract wrapped in a JSON-Schema `schema` key
    c2 = PC.parse_contract({'output_contract': {'schema': {
        'type': 'object', 'properties': {'answer': {'type': 'string'}},
        'required': ['answer']}}})
    names = [f['name'] for f in c2['fields']]
    check('schema wrapper descends to real fields',
          names == ['answer'] and not c2['warnings'], (names, c2['warnings']))

    # 6. flat name -> spec contract
    c3 = PC.parse_contract({'output_contract': {'answer': {'type': 'string'},
                                               'evidence': {'type': 'array'}}})
    check('flat mapping keeps both fields',
          sorted(f['name'] for f in c3['fields']) == ['answer', 'evidence'],
          [f['name'] for f in c3['fields']])

    # 7. unreadable document is blocked, not failed
    st = compute_status(c, {'answer': None}, {'parse_status': 'failed', 'pages': 0}, [], [], [])
    check('parse failure -> blocked', st == 'blocked', st)

    # 8. partial page coverage cannot complete
    st2 = compute_status(c, {'answer': 'x'}, {'parse_status': 'ok', 'pages': 20,
                                              'partial_pages': 3}, [], [], [])
    check('partial pages cannot be complete', st2 != 'complete', st2)

    # 9. the geometric table fallback is reachable from pages carrying words
    pages = [{'words': [[10, 10, 40, 20, 'Layout'], [60, 10, 90, 20, 'Spliced'],
                        [120, 10, 150, 20, 'Acc'],
                        [10, 30, 60, 40, 'Row'], [60, 30, 90, 40, '0'],
                        [120, 30, 150, 40, '0.98'],
                        [10, 50, 60, 60, 'Row'], [60, 50, 90, 60, '1'],
                        [120, 50, 150, 60, '0.55']]}]
    got = PT._fallback_tables(None, pages, lambda i: True)
    check('geometric fallback builds a table from words',
          bool(got) and 'rows' in got[0][0], str(got)[:160])

    print('\n%d/%d checks passed' % (9 - len(FAILS), 9))
    return 0 if not FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
