"""Presentation only: every number, comparison, School line and evidence text is the PresentedResult's.

The report draws `body['presented']` (the one server-produced PresentedResult) and adds only layout and the
names the visitor typed, which the preview never carries.
"""
import html
import re
import unicodedata

from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _, gettext_noop

import i18n
from api import anonymous_case
from presentation import format_datetime, format_money, minor_units


COMBINATION_RELATIONS = {
    'tamathul': gettext_noop('Equality'),
    'tawafuq': gettext_noop('Common factor'),
    'tabayun': gettext_noop('Coprime'),
    'no_share': gettext_noop('No share'),
}
LABEL_KINDS = ('rule', 'group', 'condition', 'blocked_by', 'verse', 'school_rule', 'option')


def _label(entry, kind):
    if kind == 'verse':
        return '; '.join(verse['text'] for verse in entry['verses']) or None
    if kind == 'group':
        return None if entry['group'] is None else entry['group']['text']
    label = entry[kind]
    return None if label is None else label['text']


def build_context(case, body):
    presented = body['presented']
    locale = presented['locale']
    config = i18n.locale_config(locale)
    rows = anonymous_case._rows({**case, 'deaths': case.get('deaths', [])})
    relationships = {row['person']: row['relationship']['translated']['text'] for row in presented['rows']}

    def own(row):
        return row.get('name') or i18n.term(f"relationship.{row['relationship']}", locale)

    def person_of(key):
        while rows[key].get('same_as'):
            key = rows[key]['same_as']
        return key

    # In an estate a person is shown as that estate's own heir, so a wife who later dies is a mother there.
    in_estate = {order: {person_of(row['id']): own(row) for row in entries}
                 for order, (_key, _deceased, entries) in enumerate(anonymous_case._layers(
                     {**case, 'deaths': case.get('deaths', [])}), 1)}

    def name(key, order=1):
        if key in in_estate.get(order, {}):
            return in_estate[order][key]
        row = rows.get(key)
        return (row.get('name') if row else None) or relationships.get(key) or (own(row) if row else key)

    block = presented.get('bequest')
    bequest = None
    if block is not None:
        paid = {row['person'] for row in presented['rows'] if not row['blocked']}
        parents = {item['id']: item for item in case.get('died_before', [])}

        def named(ids):
            # a person with no name to show is left out, never printed as an id
            found = []
            for person in ids:
                if person in parents:
                    label = parents[person].get('name') or (
                        i18n.term(f"relationship.{parents[person]['relationship']}", locale)
                        if parents[person].get('relationship') else None)
                    if label:
                        found.append(label)
                elif person in rows or person in relationships:
                    found.append(name(person))
            return found

        bequest = {
            'label': block['label'], 'share': block['share'], 'amount': block['amount'], 'method': block['method']['text'],
            'voluntary': block.get('voluntary'),
            'show': block['share']['fraction']['numerator'] > 0 or 'voluntary' in block, 'sources': block['sources'],
            'beneficiaries': named([person for person in block['beneficiaries'] if person in paid]), 'remainder': block['remainder'],
            'steps': [{**step, 'names': named(step['persons'])} for step in block['steps']],
            'terms': {key: i18n.term(f'bequest.{key}', locale)
                      for key in ('beneficiary_note', 'beneficiaries', 'steps_heading', 'source')}}
    shares = [{**row, 'name': name(row['person']), 'relationship': row['relationship']['translated']['text'], 'translated': row['relationship']['translated'],
               'original': (row['relationship']['original']
                            if row['relationship']['original']['text'] != row['relationship']['translated']['text'] else None),
               'fraction': row['share'], 'bequest': block is not None and row['kind'] == 'bequest' and not row['blocked']}
              for row in presented['rows']]
    layered = len(presented['evidence']) > 1
    evidence = [{'order': entry['order'] if layered else None,
                 'deceased': name(entry['deceased']) if entry['deceased'] else '',
                 'heirs': [{'name': name(heir['person'], entry['order']), 'labels': {kind: _label(heir, kind) for kind in LABEL_KINDS},
                           'sources': heir['sources'] or []}
                           for heir in entry['heirs']],
                 'school_rules': [rule['text'] for rule in entry['school_rules']]}
                for entry in presented['evidence']]
    table = presented['table']
    tables = []
    if table:
        for layer in (table['layers'] if 'layers' in table else [{'order': None, 'table': table}]):
            relation = layer.get('relation')
            tables.append({
                **layer, 'deceased': name(layer['heir']) if layer.get('heir') else '',
                'relation_label': _(COMBINATION_RELATIONS[relation]) if relation else '',
                'columns': layer['table']['columns'],
                'rows': [{**row, 'name': name(row['heir'], layer['order'] or 1)} for row in layer['table']['rows']],
                'parts': [{'name': name(part['heir']), 'value': part['value']} for part in layer.get('parts', [])],
                'unallocated_cells': layer.get('unallocated_cells', []),
            })
    estate = body['basis']['estate']
    # The heading shows the estate in the preview's effective currency (SAR for a legacy case), in the Locale's own format.
    estate_text = estate
    code = body['basis'].get('currency') or 'SAR'
    if estate is not None:
        estate_text = format_money(minor_units(str(estate), code), code, locale)
    # A chosen School whose shares match the other three still names that School; the agreement is said
    # on its own line (Epic 11 follow-up review). With no School chosen, the agreement is the School line.
    line = presented['school_line']
    basis = presented['basis']
    chosen_agrees = basis.get('kind') == 'school' and line is not None and line['code'] == 'same_in_all_schools'
    school = i18n.term(f"school.{basis['school']}", locale) if chosen_agrees else line['text']
    agreement = line['text'] if chosen_agrees else None
    # A Country answer names its law in the header: the line (preset and version date), a Beta badge and its note.
    country = None
    if basis.get('kind') == 'country':
        beta = next((n['text'] for n in presented['notices'] if n['code'] == 'country_beta'), None)
        notice = next((n['text'] for n in presented['notices'] if n['code'] == 'country_notice'), None)
        country = {'line': line['text'], 'beta': beta, 'beta_label': i18n.term('basis.beta', locale) if beta else None,
                   'notice': notice}
        # The pin is stamped raw (id and ISO date); a newer current version is said for information only.
        update = body.get('country_update')
        pinned = case['country']
        country['stamp'] = i18n.term('basis.country_stamp', locale).format(
            preset_id=pinned['preset_id'], preset_version=pinned['preset_version'])
        newer = (update or {}).get('newer')
        if newer:
            # The date is bidi-isolated like every other value in the header, so an ISO or Latin-digit date keeps
            # its order inside an Arabic sentence.
            before, _placeholder, after = i18n.term('basis.country_newer', locale).partition('{date}')
            label = newer['version_label']
            rtl = any('؀' <= char <= 'ۿ' for char in label)
            country['newer'] = {'before': before, 'date': label, 'after': after, 'dir': 'rtl' if rtl else 'ltr'}
        else:
            country['newer'] = None
    disclaimer = next((n['text'] for n in presented['notices'] if n['code'] == 'disclaimer'), None) \
        or i18n.term('notice.disclaimer', locale)
    civil_law = next((n['text'] for n in presented['notices'] if n['code'] == 'civil_law'), None)
    locale_beta = next((n['text'] for n in presented['notices'] if n['code'] == 'locale_beta'), None)
    locale_beta = {'label': i18n.term('basis.beta', locale), 'text': locale_beta} if locale_beta else None
    supplied_facts = i18n.term('notice.supplied_facts' if estate is not None else 'notice.supplied_facts_no_amount', locale)
    font_family = mark_safe(', '.join([f'"{family}"' for family in config['pdf_font_stack']] + ['sans-serif']))
    # A Locale with its own pair writes it outside the Arabic isolate, so full-width brackets are never mirrored.
    pair = i18n.term_parentheses(locale)
    return {'locale': locale, 'language': i18n.language_tag(locale),
            'parentheses': None if pair == i18n.DEFAULT_TERM_PARENTHESES else pair,
            'direction': config['direction'], 'font_family': font_family,
            'generated': format_datetime(timezone.now(), locale),
            'school': school, 'agreement': agreement, 'country': country,
            'deceased': _('Male') if case['deceased']['gender'] == 'male' else _('Female'),
            'estate': estate_text, 'with_amount': estate is not None,
            'disclaimer': disclaimer, 'civil_law': civil_law, 'locale_beta': locale_beta, 'supplied_facts': supplied_facts,
            'shares': shares, 'evidence': evidence, 'tables': tables, 'bequest': bequest,
            'rounding': presented['rounding'], 'unallocated': presented['unallocated']}


_AUTO_NAME = re.compile(r'<bdi dir="auto">(.*?)</bdi>', re.S)


def _with_name_directions(page):
    """Give every `dir="auto"` name the direction of its own first strong character. WeasyPrint has no
    `dir="auto"`: such a name would take the page's direction and misplace its punctuation."""
    def resolved(match):
        strong = (unicodedata.bidirectional(char) for char in html.unescape(match[1]))
        first = next((kind for kind in strong if kind in ('L', 'R', 'AL')), 'L')
        return f'<bdi dir="{"ltr" if first == "L" else "rtl"}">{match[1]}</bdi>'
    return _AUTO_NAME.sub(resolved, page)


def render_html(case, body):
    return render_to_string('reports/draft.html', build_context(case, body))


def render_pdf(case, body):
    # Native libraries may be absent on development hosts. Keep Django importable.
    from weasyprint import HTML
    return HTML(string=_with_name_directions(render_html(case, body))).write_pdf()
