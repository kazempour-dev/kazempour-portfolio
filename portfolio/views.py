from django.contrib.admin.views.decorators import staff_member_required
from django.http import FileResponse, Http404, HttpResponseBadRequest
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from .models import ContactLink, ContentBlock, MediaAsset, Profile, Project, SiteSettings, Skill
from .seo import page_meta, person_schema, project_schema, proper, website_schema


def site_name():
    settings = SiteSettings.objects.first()
    return (settings.display_site_title["text"] if settings and settings.site_title else "") or _("Portfolio")


def titled(page, owner=None):
    """'About · Hossein Kazempour': the page first, then who the site belongs to."""
    name = proper(owner.display_full_name["text"]) if owner and owner.full_name else site_name()
    return f"{page} · {name}" if page else name


def profile():
    return Profile.objects.first()


def featured():
    return Project.objects.filter(status=Project.Status.PUBLISHED, featured=True)


def apply_draft(project):
    revision = getattr(project, "draft_revision", None)
    if revision:
        for name, value in revision.values.items():
            setattr(project, name, value)


def skill_groups():
    """Group skills under their translated category, keeping the owner's order."""
    groups = {}
    for skill in Skill.objects.all():
        category = skill.display_category
        groups.setdefault(category["text"], {"category": category, "skills": []})["skills"].append(skill)
    return list(groups.values())


def about_blocks():
    return ContentBlock.objects.filter(page=ContentBlock.Page.ABOUT, is_visible=True, is_published=True)


def home(request):
    featured_projects = featured()
    blocks = ContentBlock.objects.filter(page=ContentBlock.Page.HOME, is_visible=True, is_published=True)
    buttons = blocks.filter(block_type=ContentBlock.BlockType.BUTTON)
    owner = profile()
    title = f"{proper(owner.display_full_name['text'])} · {_('Python & Django in Geneva')}" if owner and owner.full_name else site_name()
    skills = Skill.objects.all()
    return render(request, 'portfolio/home_v5.html', {'profile': owner, 'projects': featured_projects,
        'meta': page_meta(title, owner.display_tagline["text"] if owner else ""),
        'person_schema': person_schema(request, owner, ContactLink.objects.filter(is_visible=True), skills),
        'structured_data': website_schema(request, owner),
        'buttons': buttons, 'blocks': blocks.exclude(block_type=ContentBlock.BlockType.BUTTON),
        'story_blocks': about_blocks(), 'skill_groups': skill_groups(), 'featured_projects': featured_projects,
        'has_featured_block': blocks.filter(block_type=ContentBlock.BlockType.FEATURED).exists()})


def about(request):
    owner = profile()
    name = proper(owner.display_full_name["text"]) if owner and owner.full_name else site_name()
    return render(request, 'portfolio/about_v4.html', {'profile': owner,
        'meta': page_meta(titled(_("About"), owner), _("%(name)s’s journey: how an interest in networks began, the skills learned so far and the plans for studying computing in Geneva.") % {"name": name}),
        'skill_groups': skill_groups(), 'story_blocks': about_blocks(), 'featured_projects': featured()})


def profile_portrait(request):
    owner = profile()
    if not owner or not owner.portrait:
        raise Http404
    return FileResponse(owner.portrait.open("rb"), as_attachment=False)


def project_list(request):
    projects = Project.objects.filter(status=Project.Status.PUBLISHED)
    owner = profile()
    name = proper(owner.display_full_name["text"]) if owner and owner.full_name else site_name()
    return render(request, 'portfolio/project_list.html', {'projects': projects,
        'meta': page_meta(titled(_("Projects"), owner), _("Projects by %(name)s, each explained: the problem, how it was built and what was learned.") % {"name": name})})


def project_detail(request, public_id):
    project = get_object_or_404(Project, public_id=public_id, status=Project.Status.PUBLISHED)
    image = request.build_absolute_uri(reverse("project_image", args=[project.public_id])) if project.image else None
    meta = page_meta(titled(project.display_title["text"], profile()), project.display_summary["text"], image=image, kind="article")
    return render(request, 'portfolio/project_detail_v4.html', {'project': project, 'meta': meta,
        'structured_data': project_schema(request, project, profile(), image), 'blocks': project.blocks.filter(is_visible=True, is_published=True), 'featured_projects': featured()})


@staff_member_required
def project_preview(request, public_id):
    project = get_object_or_404(Project, public_id=public_id)
    apply_draft(project)
    return render(request, 'portfolio/project_detail_v4.html', {'project': project, 'is_preview': True, 'meta': page_meta(titled(project.display_title["text"], profile()), index=False), 'blocks': project.blocks.filter(is_visible=True), 'featured_projects': featured()})


def project_image(request, public_id):
    """Serve a project image publicly only when the project is published."""
    project = get_object_or_404(Project, public_id=public_id)
    if project.status != Project.Status.PUBLISHED and not request.user.is_staff:
        raise Http404
    if request.user.is_staff and "draft" in request.GET:
        apply_draft(project)
    if not project.image:
        raise Http404
    return FileResponse(project.image.open("rb"), as_attachment=False)


def contact(request):
    owner = profile()
    name = proper(owner.display_full_name["text"]) if owner and owner.full_name else site_name()
    return render(request, 'portfolio/contact.html', {'contacts': ContactLink.objects.filter(is_visible=True),
        'meta': page_meta(titled(_("Contact"), owner), _("Write to %(name)s about a website for your club, association or small business, or simply to get in touch.") % {"name": name})})


def accessible_asset(request, pk):
    asset = get_object_or_404(MediaAsset, pk=pk)
    public_use = asset.content_blocks.filter(is_visible=True, is_published=True).filter(
        Q(page__in=[ContentBlock.Page.HOME, ContentBlock.Page.ABOUT]) |
        Q(project__status=Project.Status.PUBLISHED)
    ).exists() or asset.gallery_blocks.filter(is_visible=True, is_published=True).filter(
        Q(page__in=[ContentBlock.Page.HOME, ContentBlock.Page.ABOUT]) |
        Q(project__status=Project.Status.PUBLISHED)
    ).exists()
    if not public_use and not request.user.is_staff:
        raise Http404
    return asset


def media_asset(request, pk):
    asset = accessible_asset(request, pk)
    if not asset.file:
        raise Http404
    return FileResponse(asset.file.open("rb"), as_attachment=False)


def media_poster(request, pk):
    asset = accessible_asset(request, pk)
    if not asset.poster:
        raise Http404
    return FileResponse(asset.poster.open("rb"), as_attachment=False)


@staff_member_required
def admin_set_language(request):
    if request.method != 'POST':
        return HttpResponseBadRequest(_('A POST request is required.'))
    language = request.POST.get('language')
    if language not in {'fr', 'en', 'fa', 'de'}:
        return HttpResponseBadRequest(_('Unsupported language.'))
    request.session['admin_language'] = language
    next_url = request.POST.get('next', '/admin/')
    if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
        next_url = '/admin/'
    return redirect(next_url)


@staff_member_required
def admin_site_guide(request):
    """Protected, task-oriented documentation for the site owner."""
    return render(request, "admin/site_guide.html")
