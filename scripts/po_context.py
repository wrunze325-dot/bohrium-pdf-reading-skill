"""Add sentence context and a derivation trail to every evidence item.

Nothing about the parser changes: this only enriches what the answer points at, so
a reviewer (or judge) can see the sentence the quote lives in, and for a table cell
the header that gives the column its meaning.
"""
import re
import unicodedata

SENT_SPLIT = re.compile(r'(?<=[.!?。！？])\s+')


def _norm(s):
    """Same normalisation the quote matcher uses: NFKC folds ligatures like 'fi'."""
    s = unicodedata.normalize('NFKC', s or '')
    s = s.replace('\u00ad', '').replace('\u2010', '-').replace('\u2011', '-')
    s = s.replace('\u2012', '-').replace('\u2013', '-').replace('\u2014', '-')
    return re.sub(r'\s+', ' ', s).strip().lower()


def _sentences(text):
    parts = [p.strip() for p in SENT_SPLIT.split(text or '') if p.strip()]
    return parts or [text or '']


def context_for_hit(hit, quote):
    """Return {sentence, before, after, basis} for one resolved quote."""
    text = (hit.get('text') or hit.get('matched_text') or '').strip()
    if hit.get('kind') in ('table_row', 'table_header'):
        header = hit.get('header')
        if header:
            head = ' | '.join(str(c) for c in header)
            return {'kind': 'table_row', 'basis': 'header + matched row',
                    'header': header,
                    'sentence': f'{head}  ->  {text}', 'before': None, 'after': None}
        return {'kind': 'table_row', 'basis': 'matched row (header not located)',
                'header': None, 'sentence': text, 'before': None, 'after': None}
    qn = _norm(quote)
    sents = _sentences(text)
    idx = None
    for i, s in enumerate(sents):
        if qn and qn in _norm(s):
            idx = i
            break
    if idx is None:
        return {'kind': 'block', 'basis': 'quote not aligned to a sentence',
                'sentence': text, 'before': None, 'after': None}
    return {
        'kind': 'sentence',
        'basis': 'sentence containing the quote',
        'sentence': sents[idx],
        'before': sents[idx - 1] if idx > 0 else None,
        'after': sents[idx + 1] if idx + 1 < len(sents) else None,
    }


def derivation_for(hit, answer):
    """How the value was obtained, in a form a reviewer can repeat."""
    if hit.get('kind') == 'table_row':
        loc = (answer or {}).get('locator') or {}
        return {
            'method': 'table_row_lookup',
            'table': loc.get('table'),
            'row': loc.get('row'),
            'column': loc.get('column'),
            'row_text': hit.get('text') or hit.get('matched_text'),
            'block_id': hit.get('block_id'),
            'page': hit.get('page'),
        }
    return {
        'method': 'text_quote',
        'block_id': hit.get('block_id'),
        'block_type': hit.get('kind'),
        'page': hit.get('page'),
    }


def enrich(evidence, quote, answer):
    """Attach context and derivation to one evidence entry (in place, returns it)."""
    evidence['context'] = context_for_hit(evidence, quote)
    evidence['derivation'] = derivation_for(evidence, answer)
    return evidence
