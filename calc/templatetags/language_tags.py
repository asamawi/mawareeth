from django import template

import i18n

register = template.Library()


@register.filter
def language_tag(code):
    """The `lang` value of a Locale, from the registry."""
    return i18n.language_tag(code)
