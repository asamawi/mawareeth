"""Which notices accompany an answer. One owner; only some notices have copy so far."""
import i18n

NOTICE_CODES = ('disclaimer', 'country_notice', 'citation', 'civil_law', 'obligatory_bequest_prompt', 'locale_beta',
                'country_beta')
ENABLED_NOTICES = frozenset({'disclaimer', 'country_notice', 'country_beta', 'obligatory_bequest_prompt', 'civil_law',
                             'locale_beta'})


def select_notices(resolved_basis, locale, outcome, enabled=ENABLED_NOTICES, country=None, bequest_prompt=False):
    """The codes of the notices that apply, in a fixed order."""
    kind = resolved_basis.basis.kind
    applies = {
        'disclaimer': True,
        'country_notice': kind == 'country' and bool(_country_notice(resolved_basis, locale)),
        'citation': kind == 'country',
        'civil_law': kind in ('school', 'compare'),
        'obligatory_bequest_prompt': bool(bequest_prompt) and kind in ('school', 'compare'),
        'country_beta': kind == 'country' and bool(country and country.get('beta')),
        'locale_beta': i18n.locale_config(i18n.resolve_locale(locale))['review'] == 'pending',
    }
    return tuple(code for code in NOTICE_CODES if code in enabled and applies[code])


def _country_notice(resolved_basis, locale):
    """The Locale's `preset.<id>.notice` of the resolved Country Basis, or '' when there is none."""
    if resolved_basis is None:
        return ''
    basis = resolved_basis.basis
    if basis.kind != 'country':
        return ''
    entry = i18n.catalog(i18n.resolve_locale(locale)).terms.get(f'preset.{basis.preset_id}.notice')
    return entry.text if entry else ''


def notice_text(code, locale, resolved_basis=None):
    """The disclaimer, the Country notice, the Country Beta notice, the bequest prompt, the civil-law notice and the Locale Beta notice have copy; every other notice is still without text."""
    if code == 'country_notice':
        return _country_notice(resolved_basis, locale)
    return i18n.term(f'notice.{code}', locale) if code in ('disclaimer', 'country_beta', 'obligatory_bequest_prompt', 'civil_law', 'locale_beta') else None
