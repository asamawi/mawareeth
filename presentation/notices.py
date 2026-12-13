"""Which notices accompany an answer. One owner; only some notices have copy so far."""
import i18n

NOTICE_CODES = ('disclaimer', 'country_notice', 'citation', 'civil_law', 'obligatory_bequest_prompt', 'locale_beta',
                'country_beta')
ENABLED_NOTICES = frozenset({'disclaimer', 'country_beta', 'obligatory_bequest_prompt'})


def select_notices(resolved_basis, locale, outcome, enabled=ENABLED_NOTICES, country=None, bequest_prompt=False):
    """The codes of the notices that apply, in a fixed order."""
    kind = resolved_basis.basis.kind
    applies = {
        'disclaimer': True,
        'country_notice': kind == 'country',
        'citation': kind == 'country',
        'civil_law': kind == 'school',
        'obligatory_bequest_prompt': bool(bequest_prompt) and kind in ('school', 'compare'),
        'country_beta': kind == 'country' and bool(country and country.get('beta')),
        'locale_beta': i18n.locale_config(i18n.resolve_locale(locale))['review'] == 'pending',
    }
    return tuple(code for code in NOTICE_CODES if code in enabled and applies[code])


def notice_text(code, locale):
    """The disclaimer, the Country Beta notice and the bequest prompt have copy; every other notice is still without text."""
    return i18n.term(f'notice.{code}', locale) if code in ('disclaimer', 'country_beta', 'obligatory_bequest_prompt') else None
