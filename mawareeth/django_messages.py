"""Django's own messages for a Locale whose code is not the name Django ships them under.

Django looks a catalog up by the language code alone. Where the registry's language tag differs from the code, its
own messages (password rules, field errors) live under the tag's name and would be served in English.
"""
import gettext

from django.utils.translation import to_locale
from django.utils.translation.trans_real import DjangoTranslation

import i18n


def install():
    """Let every catalog directory answer for a Locale under its code or, failing that, its language tag."""
    original = DjangoTranslation._new_gnu_trans
    if getattr(original, 'reads_language_tag', False):
        return

    def _new_gnu_trans(self, localedir, use_null_fallback=True):
        code = self.language()
        tag = i18n.language_tag(code)
        if tag == code:
            return original(self, localedir, use_null_fallback)
        # gettext chains the catalogs it finds, the code's own first.
        found = gettext.translation(domain=self.domain, localedir=localedir,
                                    languages=[to_locale(code), to_locale(tag)], fallback=use_null_fallback)
        # Where a directory has both, they become one catalog: a chained one would rank behind Django's own text,
        # so the project could not correct it.
        behind = getattr(found, '_fallback', None)
        if behind is not None:
            found._catalog = {**behind._catalog, **found._catalog}
        return found

    _new_gnu_trans.reads_language_tag = True
    DjangoTranslation._new_gnu_trans = _new_gnu_trans
