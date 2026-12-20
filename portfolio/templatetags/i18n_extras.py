import re

from django import template
from django.template.defaultfilters import linebreaksbr
from django.urls import translate_url
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def prose(text):
    """Render plain text as paragraphs; a line starting with "## " becomes a heading."""
    parts = []
    for paragraph in re.split(r"\n\s*\n", (text or "").replace("\r\n", "\n").strip()):
        first, _separator, rest = paragraph.partition("\n")
        if first.startswith("## "):
            parts.append(format_html("<h2>{}</h2>", first[3:].strip()))
            paragraph = rest
        if paragraph.strip():
            parts.append(format_html("<p>{}</p>", linebreaksbr(paragraph, autoescape=True)))
    return format_html_join("", "{}", ((part,) for part in parts))


@register.simple_tag
def main_menu(site_settings=None):
    """Return the menu in the configured order; a missing or misspelt entry never hides a page."""
    items = {
        "home": {"url_name": "home", "label": _("Home")},
        "about": {"url_name": "about", "label": _("About")},
        "projects": {"url_name": "project_list", "label": _("Projects")},
        "contact": {"url_name": "contact", "label": _("Contact")},
    }
    configured = [key.strip().lower() for key in (getattr(site_settings, "menu_order", "") or "").split(",")]
    return [items[key] for key in dict.fromkeys([*configured, *items]) if key in items]


@register.simple_tag
def localized_url(path, language):
    """Keep the historic French public URLs free of a language prefix."""
    language = language.split("-", 1)[0]
    internal_paths = {"/", "/about/", "/projects/", "/contact/"}
    if path in internal_paths:
        return path if language == "fr" else f"/{language}{path}"
    if language == "fr":
        for prefix in ("/fr/", "/en/", "/fa/", "/de/"):
            if path.startswith(prefix):
                return "/" + path[len(prefix):]
        if path in {"/fr", "/en", "/fa", "/de"}:
            return "/"
        return path
    return translate_url(path, language)
