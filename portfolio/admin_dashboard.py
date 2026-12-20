"""Context used by the task-oriented Django administration home page."""

from datetime import timedelta

from django.db.models import Q, Sum
from django.utils import timezone
from django.urls import reverse

from .models import ContactLink, MediaAsset, PageView, Profile, Project, Skill


def _can(user, action, model):
    return user.has_perm(f"{model._meta.app_label}.{action}_{model._meta.model_name}")


def admin_dashboard(request):
    """Expose only actions the current staff member is allowed to perform."""
    if not request.path.startswith("/admin/") or not request.user.is_authenticated:
        return {}

    user = request.user
    profile = Profile.objects.order_by("pk").first()
    can_change_profile = _can(user, "change", Profile)
    can_add_profile = _can(user, "add", Profile)
    can_add_project = _can(user, "add", Project)
    can_change_project = _can(user, "change", Project)
    can_add_media = _can(user, "add", MediaAsset)
    latest_draft = (
        Project.objects.filter(draft_revision__isnull=False).order_by("-draft_revision__updated_at").first()
        if can_change_project else None
    )
    can_add_contact = _can(user, "add", ContactLink)
    can_add_skill = _can(user, "add", Skill)
    on_home = request.path == reverse("admin:index")
    visits = None
    if on_home and user.has_perm("portfolio.view_pageview"):
        recent = PageView.objects.filter(day__gt=timezone.localdate() - timedelta(days=30))
        visits = {"total": recent.aggregate(total=Sum("views"))["total"] or 0,
                  "pages": list(recent.values("path").annotate(total=Sum("views")).order_by("-total")[:5]),
                  "sources": list(recent.exclude(referrer="").values("referrer").annotate(total=Sum("views")).order_by("-total")[:5]),
                  "url": reverse("admin:portfolio_pageview_changelist")}
    return {"admin_dashboard": {
        "contact_add_url": reverse("admin:portfolio_contactlink_add") if can_add_contact else None,
        "skill_list_url": reverse("admin:portfolio_skill_changelist") if _can(user, "change", Skill) else None,
        "needs_contact": on_home and can_add_contact and not ContactLink.objects.filter(is_visible=True).exists(),
        "needs_skills": on_home and can_add_skill and not Skill.objects.exists(),
        "skill_add_url": reverse("admin:portfolio_skill_add") if can_add_skill else None,
        "waiting": list(Project.objects.filter(Q(draft_revision__isnull=False) | Q(status=Project.Status.DRAFT))[:5])
        if on_home and can_change_project else [],
        "profile_url": (reverse("admin:portfolio_profile_change", args=(profile.pk,)) if profile and can_change_profile
                        else reverse("admin:portfolio_profile_add") if not profile and can_add_profile else None),
        "project_add_url": reverse("admin:portfolio_project_add") if can_add_project else None,
        "project_list_url": reverse("admin:portfolio_project_changelist") if can_change_project else None,
        "media_add_url": reverse("admin:portfolio_mediaasset_add") if can_add_media else None,
        "latest_draft_url": reverse("admin:portfolio_project_change", args=(latest_draft.pk,)) if latest_draft else None,
        "has_profile": bool(profile),
        "visits": visits,
    }}
