"""Search engines, link previews and browser icons."""
import json
from urllib.parse import urlsplit

from django.conf import settings
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import redirect
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.html import strip_tags
from django.utils.text import Truncator
from django.utils.translation import gettext as _

from .models import PageView, Profile, Project
from .templatetags.i18n_extras import localized_url

LANGUAGES = ("fr", "en", "fa", "de")
OG_LOCALES = {"fr": "fr_CH", "en": "en_GB", "fa": "fa_IR", "de": "de_CH"}
PAGES = ("home", "about", "project_list", "contact")


def proper(name):
    """'HOSSEIN KAZEMPOUR' -> 'Hossein Kazempour' for titles; names typed normally are left alone."""
    return name.title() if name.isupper() else name


def owner_name():
    profile = Profile.objects.first()
    return proper(profile.display_full_name["text"]) if profile and profile.full_name else ""


def describe(text, limit=158):
    return Truncator(" ".join(strip_tags(text or "").split())).chars(limit)


def page_meta(title, description="", image=None, kind="website", index=True):
    """What a view tells base.html about itself: shared by <title>, Google and link previews."""
    return {"title": title, "description": describe(description), "image": image, "kind": kind, "index": index}


def seo(request):
    """Canonical address and its translations, for every public page."""
    if request.path.startswith("/admin/"):
        return {}
    language = (translation.get_language() or "fr").split("-")[0]
    absolute = request.build_absolute_uri
    alternates = [(code, absolute(localized_url(request.path, code))) for code in LANGUAGES]
    return {"seo": {
        "canonical": absolute(localized_url(request.path, language)),
        "alternates": alternates,
        "default": alternates[0][1],
        "locale": OG_LOCALES.get(language, "fr_CH"),
        "other_locales": [OG_LOCALES[code] for code in LANGUAGES if code != language],
        "card": absolute(static("img/og-card.jpg")),
    }}


def robots_txt(request):
    lines = ["User-agent: *", "Disallow: /admin/", "Disallow: /*/preview/", "", f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    with translation.override(settings.LANGUAGE_CODE):  # the default language has no prefix
        entries = [(reverse(name), None) for name in PAGES]
        entries += [(project.get_absolute_url(), project.updated_at) for project in Project.objects.filter(status=Project.Status.PUBLISHED)]
    absolute = request.build_absolute_uri
    rows = []
    for path, changed in entries:
        links = "".join(f'<xhtml:link rel="alternate" hreflang="{code}" href="{absolute(localized_url(path, code))}"/>' for code in LANGUAGES)
        links += f'<xhtml:link rel="alternate" hreflang="x-default" href="{absolute(path)}"/>'
        stamp = f"<lastmod>{changed.date().isoformat()}</lastmod>" if changed else ""
        for code in LANGUAGES:
            rows.append(f"<url><loc>{absolute(localized_url(path, code))}</loc>{stamp}{links}</url>")
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">' + "".join(rows) + "</urlset>\n")
    return HttpResponse(body, content_type="application/xml; charset=utf-8")


def web_manifest(request):
    name = owner_name() or _("Portfolio")
    manifest = {"name": name, "short_name": name.split()[0] if name else "K", "start_url": "/", "display": "browser",
                "background_color": "#070d18", "theme_color": "#070d18",
                "icons": [{"src": static(f"img/icon-{size}.png"), "sizes": f"{size}x{size}", "type": "image/png"} for size in (192, 512)]}
    return HttpResponse(json.dumps(manifest, ensure_ascii=False), content_type="application/manifest+json")


def icon(name):
    def view(request):
        return redirect(static(name), permanent=False)
    return view


def person_schema(request, profile, contacts, skills):
    """schema.org data that lets search engines connect the site to its owner."""
    if not profile or not profile.full_name:
        return ""
    data = {"@context": "https://schema.org", "@type": "Person", "name": proper(profile.full_name),
            "url": request.build_absolute_uri("/"),
            "address": {"@type": "PostalAddress", "addressLocality": "Genève", "addressCountry": "CH"},
            "knowsAbout": [skill.name for skill in skills],
            "sameAs": [contact.href for contact in contacts if contact.href.startswith("https://")]}
    if profile.portrait:
        data["image"] = request.build_absolute_uri(reverse("profile_portrait"))
    if profile.tagline:
        data["description"] = describe(profile.tagline, 300)
    # json.dumps does not escape "</": make the block impossible to close early.
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def _script(data):
    # json.dumps does not escape "</": make the block impossible to close early.
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def website_schema(request, profile):
    """Lets search engines show the site under its owner's name."""
    home = request.build_absolute_uri("/")
    name = proper(profile.full_name) if profile and profile.full_name else request.get_host()
    return _script({"@context": "https://schema.org", "@type": "WebSite", "name": name, "url": home,
                    "inLanguage": list(LANGUAGES), "author": {"@type": "Person", "name": name, "url": home}})


def project_schema(request, project, profile, image=None):
    """A case study as a creative work by the site's owner, with its place in the site."""
    home = request.build_absolute_uri("/")
    page = request.build_absolute_uri(request.path)
    title = project.display_title["text"]
    work = {"@type": "CreativeWork", "name": title, "headline": title, "url": page,
            "description": describe(project.display_summary["text"], 300),
            "inLanguage": (translation.get_language() or "fr").split("-")[0],
            "dateModified": project.updated_at.isoformat()}
    if project.published_at:
        work["datePublished"] = project.published_at.isoformat()
    if profile and profile.full_name:
        work["author"] = {"@type": "Person", "name": proper(profile.full_name), "url": home}
    if image:
        work["image"] = image
    keywords = [word.strip() for word in (project.technologies or "").split(",") if word.strip()]
    if keywords:
        work["keywords"] = keywords
    links = [url for url in (project.demo_url, project.code_url) if url]
    if links:
        work["sameAs"] = links
    language = translation.get_language() or "fr"
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": _("Home"),
         "item": request.build_absolute_uri(localized_url("/", language))},
        {"@type": "ListItem", "position": 2, "name": _("Projects"),
         "item": request.build_absolute_uri(localized_url("/projects/", language))},
        {"@type": "ListItem", "position": 3, "name": title, "item": page}]}
    return _script({"@context": "https://schema.org", "@graph": [work, crumbs]})


BOTS = ("bot", "crawl", "spider", "slurp", "preview", "monitor", "uptime", "curl", "wget", "python", "headless", "lighthouse", "facebookexternalhit", "whatsapp", "telegram")


class PageViewMiddleware:
    """Count public page views per day. Bots, the site owner and link previews are not counted."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            if self.counts(request, response):
                self.record(request)
        except DatabaseError:
            pass  # a visit counter must never break a page
        return response

    @staticmethod
    def counts(request, response):
        agent = request.headers.get("User-Agent", "").lower()
        return (request.method == "GET" and response.status_code == 200
                and response.get("Content-Type", "").startswith("text/html")
                and not request.path.startswith(("/admin/", "/i18n/", "/media/"))
                and "preview" not in request.path
                and agent and not any(word in agent for word in BOTS)
                and request.headers.get("Sec-Purpose", request.headers.get("Purpose", "")).find("prefetch") < 0
                and not getattr(getattr(request, "user", None), "is_staff", False))

    @staticmethod
    def record(request):
        host = urlsplit(request.headers.get("Referer", "")).hostname or ""
        own = request.get_host().split(":")[0]
        referrer = "" if host in {own, f"www.{own}"} else host.removeprefix("www.")[:100]
        key = {"day": timezone.localdate(), "path": request.path[:200],
               "language": (translation.get_language() or "fr").split("-")[0][:5], "referrer": referrer}
        if not PageView.objects.filter(**key).update(views=F("views") + 1):
            try:
                with transaction.atomic():
                    PageView.objects.create(**key, views=1)
            except IntegrityError:
                PageView.objects.filter(**key).update(views=F("views") + 1)
