"""How a Country Basis is named for a reader: the Babel territory name and the long version date.

The preset file holds no display text; Babel is the Locale formatting source, so one helper serves the
choices list and every presented result."""
import i18n
from babel import Locale, dates

from .formatting import formatter


def country_label(preset_id, version, locale):
    """`(name, version_label)` of a preset id and its YYYY-MM-DD version in a Locale."""
    babel_locale = Locale.parse(i18n.locale_config(i18n.resolve_locale(locale))['babel_locale'])
    name = babel_locale.territories.get(preset_id.upper(), preset_id.upper())
    # The version text parsed as an ISO calendar date by Babel: no clock is read.
    return name, formatter(locale).date(dates.parse_date(version, locale='en', format='yyyy-MM-dd'), width='long')
