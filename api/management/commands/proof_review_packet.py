"""Write, or check, the owner's review packet for the proof, refusal and kinship wording (Story 12.3).

The packet is built from live sources only (the term catalogs, `calc/proof.py`, `api/kinship.py`, the
interview preview and `deferred-work.md`), so it is byte-stable: no timestamps and sorted keys.
`--check` exits non-zero when the committed file differs from what the sources now produce.
"""
import json
from pathlib import Path

import i18n
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import translation

from api import kinship, preview
from calc import proof as calc_proof
from engine.contracts import codes

LOCALES = ('en', 'ar', 'fr')
PACKET = Path('_bmad-output') / 'implementation-artifacts' / 'epic-12-proof-refusal-review-packet.md'
DEFERRED = Path('_bmad-output') / 'implementation-artifacts' / 'deferred-work.md'
CHECKLIST = 'epic-12-copy-review-checklist.md'
BASELINE = 'ab2e18a1'
# The English refusal texts at the baseline commit that Story 12.3 rewrote, to read beside the new ones.
BASELINE_EN = {
    'refusal.invalid_family': 'This family is not possible (for example two fathers, or a husband for a male '
                              'deceased), so no shares are shown. Please check the heirs.',
    'refusal.malikiyya_disputed': 'Scholars of the Maliki school disagree about this family (the Malikiyya case), '
                                  'so no shares are shown.',
}
GRANDMOTHER_RULES = ('father_blocks_his_mother', 'grandmother_inherits_with_her_son', 'radd', 'radd_later_scholars')
# The deferred-work entries that are still open questions for a qualified scholar, by the start of their summary.
OPEN_QUESTIONS = (
    ('The derivation table and ambiguity questions', 'Qualified review of the automatic relatives derivation table'),
    ('Layered previews', 'Arrange qualified fiqh review of layered previews'),
    ('The Malikiyya ruling', 'Get a ruling on the Malikiyya'),
    ('Shibh al-Malikiyya', 'Decide whether Maliki should also refuse the family like Malikiyya'),
    ('The verse given to each relationship', "Have a qualified reviewer check the proof's codes"),
    ('The grandmother rules', 'Have a qualified reviewer read the grandmother rules'),
    ('Radd, later scholars and the spouse', 'Have a qualified reviewer and native Arabic and French speakers check the `radd_later_scholars`'),
    ('The manasikhat matrix', 'Have qualified reviewers check the manasikhat matrix'),
)
# The wording of the hints, ambiguity questions and spouse labels of the interview, by their checklist consumer.
INTERVIEW_WORDING = ('kinship questions', 'errors on the kinship', 'add-heir picker', 'add relatives panel',
                     'add relative here', 'hint under the estate')


def cell(text):
    return str(text).replace('\\', '\\\\').replace('|', '\\|').replace('\n', ' ')


def table(header, rows):
    lines = ['| ' + ' | '.join(header) + ' |', '| ' + ' | '.join('---' for _ in header) + ' |']
    lines += ['| ' + ' | '.join(cell(c) for c in row) + ' |' for row in rows]
    return lines


def term(key, locale):
    return i18n.term(key, locale)


def triple(key):
    return [term(key, locale) for locale in LOCALES]


def proof_codes():
    keys = sorted(k for k in i18n.catalog('en').terms if k.startswith('proof.'))
    rows = [[f'`{key}`', *triple(key)] for key in keys]
    return ['## Proof codes', '',
            'Every `proof.*` term. Review states live in `i18n/terms/*.json` and the review UI, not here.', '',
            *table(['Key', 'English', 'Arabic', 'French'], rows)]


def verses():
    out = ['## Verses by relationship', '',
           f'`calc/proof.py` `VERSES` gives a verse only to a heir whose rule is one of '
           f'{", ".join(f"`{r}`" for r in calc_proof.VERSE_RULES)} (`VERSE_RULES`).', '']
    rows = []
    for relationship in codes.RELATIONSHIPS:
        verse = calc_proof.VERSES.get(relationship)
        label = [term(f'relationship.{relationship}', l) for l in LOCALES]
        text = ['none'] * 3 if verse is None else [term(f'proof.verse.quran_{verse.replace(":", "_")}', l) for l in LOCALES]
        rows.append([f'`{relationship}`', *label, verse or 'none', *text])
    return out + table(['Relationship', 'English', 'Arabic', 'French', 'Verse', 'Verse (en)', 'Verse (ar)', 'Verse (fr)'], rows)


def grandmothers():
    rows = [[f'`proof.school_rule.{rule}`', *triple(f'proof.school_rule.{rule}')] for rule in GRANDMOTHER_RULES]
    return ['## Grandmother positions', '',
            'The school rules that state the grandmother and radd positions. Whether the plain radd label should '
            'also say that a spouse takes no radd is an open question (see the last section).', '',
            *table(['Key', 'English', 'Arabic', 'French'], rows)]


def refusals():
    keys = sorted(k for k in i18n.catalog('en').terms if k.startswith('refusal.'))
    out = ['## Refusals', '',
           f'Every `refusal.*` term. The two refusals Story 12.3 rewrote show the English text at baseline '
           f'`{BASELINE}` beside the new one.', '']
    rows = []
    for key in keys:
        old = BASELINE_EN.get(key)
        rows.append([f'`{key}`', old or 'unchanged', *triple(key)])
    out += table(['Key', f'English at {BASELINE}', 'English', 'Arabic', 'French'], rows)
    return out


def kinship_paths():
    rows = [[f'`{relationship}`', ', '.join(f'`{p}`' for p in kinship.PATHS[relationship]),
             *[term(f'relationship.{relationship}', l) for l in LOCALES]] for relationship in sorted(kinship.PATHS)]
    return ['## Kinship and lineage', '',
            f'All {len(rows)} lineage paths of `api/kinship.py` `PATHS` (f father, m mother, s son, d daughter, '
            'p spouse; several paths record both parents of a full sibling).', '',
            *table(['Relationship', 'Path codes', 'English', 'Arabic', 'French'], rows)]


def interview_wording():
    entries = json.loads((Path(settings.BASE_DIR) / 'i18n' / 'copy-review.json').read_text(encoding='utf-8'))['entries']
    rows = []
    for entry in sorted(entries, key=lambda e: e['key']):
        if entry['key'].startswith('messages:') and any(w in entry['consumer'].lower() for w in INTERVIEW_WORDING):
            rows.append([f'`{entry["key"]}`', entry['consumer'], '; '.join(entry['backlog']) or 'none'])
    return ['## Hints, ambiguity questions and spouse wording', '',
            'These live in `web/src/i18n/locales/<code>.messages.ts`. Read each in en/ar/fr in the review page, or in its row '
            f'of `{CHECKLIST}` under the backlog reference shown.', '',
            *table(['Key', 'Consumer', f'Row in {CHECKLIST} under backlog reference'], rows)]


def case(school, relationships, deceased='male'):
    return {'id': 'c1', 'started_at': '2026-11-07T10:00:00Z', 'madhab': school,
            'deceased': {'gender': deceased, 'estate': '1000'},
            'heirs': [{'id': f'h{i}', 'relationship': r, 'gender': 'female' if r in (
                'wife', 'mother', 'daughter', 'paternal_grandmother', 'maternal_grandmother', 'maternal_sister',
                'sister') else 'male', 'name': None} for i, r in enumerate(relationships, 1)]}


EXAMPLES = (
    ('Two wives and a son', case('hanafi', ['wife', 'wife', 'son'])),
    ('Paternal grandmother, maternal grandmother and a son (Hanbali)',
     case('hanbali', ['paternal_grandmother', 'maternal_grandmother', 'son'])),
    ('A single wife and a son (no group line)', case('hanafi', ['wife', 'son'])),
    ('The Malikiyya family (Maliki)',
     case('maliki', ['husband', 'mother', 'grandfather', 'maternal_brother', 'maternal_sister', 'paternal_brother'],
          'female')),
    ('School Jafari', case('jafari', ['wife', 'son'])),
    ('An invalid family (two fathers)', case('hanbali', ['father', 'father', 'son'])),
)


def example(title, kase, locale):
    with translation.override(locale):
        body = preview.preview(kase, offer_prompt=False)
    shown = body.get('presented')
    if shown is None:
        return [f'- {locale}: not ready']
    lines = [f'- {locale}: state `{shown["state"]}`']
    for row in shown['rows']:
        lines.append(f'  - {row["relationship"]["translated"]["text"]} (`{row["person"]}`): {row["share"]["text"]}')
    for refusal in shown['refusals']:
        lines.append(f'  - refusal `{refusal["reason"]}`: {refusal["text"]}')
    for entry in shown['evidence']:
        for heir in entry['heirs']:
            if heir['group'] is not None:
                lines.append(f'  - proof of `{heir["person"]}`: {heir["group"]["text"]}')
    if shown['evidence'] and not any(h['group'] for e in shown['evidence'] for h in e['heirs']):
        lines.append('  - no group line in the proof')
    return lines


def examples():
    out = ['## Worked examples', '',
           'Each case is previewed by `api.preview.preview` under `translation.override` for en, ar and fr. '
           'The estate is 1000 in each; only shares and proof or refusal text are shown.', '']
    for title, kase in EXAMPLES:
        out += [f'### {title}', '']
        for locale in LOCALES:
            out += example(title, kase, locale)
        out.append('')
    return out[:-1]


def manasikhat():
    return ['## Manasikhat', '', *table(['Key', 'English', 'Arabic', 'French'],
                                        [['`refusal.manasikhat_unsupported`', *triple('refusal.manasikhat_unsupported')]])]


def open_questions():
    lines = (Path(settings.BASE_DIR) / DEFERRED).read_text(encoding='utf-8').splitlines()
    out = ['## Open questions for a qualified scholar', '',
           'Quoted from `deferred-work.md`. This packet does not resolve any of them.', '']
    for heading, start in OPEN_QUESTIONS:
        index = next((i for i, line in enumerate(lines) if line.strip().startswith('summary: ' + start)), None)
        if index is None:
            raise CommandError(f'deferred-work.md has no entry whose summary starts "{start}"')
        quote = [lines[index].strip()]
        if index + 1 < len(lines) and lines[index + 1].strip().startswith('evidence:'):
            quote.append(lines[index + 1].strip())
        out += [f'### {heading}', ''] + [f'> {q}' for q in quote] + ['']
    return out[:-1]


def build():
    parts = [
        ['# Epic 12 proof, refusal and kinship review packet', '',
         f'Written for Story 12.3 (baseline commit {BASELINE}). Generated by `python manage.py proof_review_packet`; '
         'do not edit by hand. `python manage.py proof_review_packet --check` fails when this file drifts from its sources.',
         '',
         '**No outside legal or scholarly sign-off is claimed. Only the owner sets owner-reviewed; no test, AI edit or '
         'browser test may.**', '',
         'Arabic and French text here is AI-drafted and awaits owner and native review.'],
        proof_codes(), verses(), grandmothers(), refusals(), kinship_paths(), interview_wording(), examples(),
        manasikhat(), open_questions(),
    ]
    return '\n\n'.join('\n'.join(part) for part in parts) + '\n'


class Command(BaseCommand):
    requires_system_checks = []
    help = 'Write the owner review packet for the proof, refusal and kinship wording, or --check it for drift.'

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true', help='Exit non-zero when the packet file is out of date.')

    def handle(self, **options):
        path = Path(settings.BASE_DIR) / PACKET
        text = build()
        if options['check']:
            current = path.read_bytes().replace(b'\r\n', b'\n').decode('utf-8') if path.exists() else None
            if current != text:
                self.stderr.write(f'{PACKET.as_posix()} is out of date: run python manage.py proof_review_packet')
                raise SystemExit(1)
            self.stdout.write('proof review packet is up to date')
            return
        path.write_bytes(text.encode('utf-8'))
        self.stdout.write(f'wrote {PACKET.as_posix()}')
