from django.contrib import admin
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import FileField, Max
from django.http import Http404, HttpResponseNotAllowed
from django.urls import path, reverse
from django.shortcuts import get_object_or_404, redirect
from django.utils.html import format_html
from django.utils.http import url_has_allowed_host_and_scheme
from django.forms import HiddenInput, ModelForm
from django.utils.text import Truncator
from django.utils.translation import gettext_lazy as _
from .models import ContactLink, ContentBlock, MediaAsset, PageView, Profile, Project, ProjectRevision, SiteSettings, Skill


def _set_help(form, **texts):
    """Set help texts; a read-only user's form does not contain every field."""
    for name, text in texts.items():
        if name in form.base_fields:
            form.base_fields[name].help_text = text


class ContextualAdminMixin:
    """Add short, truthful guidance above forms without changing admin permissions."""

    change_form_template = "admin/change_form_help.html"
    guidance_anchor = "checks"
    guidance_title = _("Where this appears")
    guidance_message = _("Use the management guide to check the public location and the next step.")

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        context["editor_guidance"] = {
            "title": self.guidance_title,
            "message": self.guidance_message,
            "anchor": self.guidance_anchor,
        }
        return super().render_change_form(request, context, add, change, form_url, obj)

@admin.register(Profile)
class ProfileAdmin(ContextualAdminMixin, admin.ModelAdmin):
    list_display = ("full_name", "tagline")
    fieldsets = ((_("Portrait"), {"fields": ("portrait",)}), (_("French content"), {"classes": ("lang-tab",), "fields": ("full_name", "tagline", "portrait_alt", "biography", "learning_path", "education",)}), (_("English content"), {"classes": ("lang-tab",), "fields": ("full_name_en", "tagline_en", "portrait_alt_en", "biography_en", "learning_path_en", "education_en",)}), (_("Persian content"), {"classes": ("lang-tab",), "fields": ("full_name_fa", "tagline_fa", "portrait_alt_fa", "biography_fa", "learning_path_fa", "education_fa",)}), (_("German content"), {"classes": ("lang-tab",), "fields": ("full_name_de", "tagline_de", "portrait_alt_de", "biography_de", "learning_path_de", "education_de",)}))
    guidance_anchor = "introduction"
    guidance_message = _("This content appears on the home and about pages. Saving a profile changes the published site immediately.")

@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "order")
    list_editable = ("order",)
    fieldsets = ((_("French content"), {"classes": ("lang-tab",), "fields": ("name", "category",)}), (_("English content"), {"classes": ("lang-tab",), "fields": ("name_en", "category_en",)}), (_("Persian content"), {"classes": ("lang-tab",), "fields": ("name_fa", "category_fa",)}), (_("German content"), {"classes": ("lang-tab",), "fields": ("name_de", "category_de",)}), (_("Ordering"), {"fields": ("order",)}))

@admin.register(ContactLink)
class ContactLinkAdmin(ContextualAdminMixin, admin.ModelAdmin):
    list_display = ("kind", "url", "is_visible", "order")

    def get_changeform_initial_data(self, request):
        return {"kind": ContactLink.Kind.EMAIL, **super().get_changeform_initial_data(request)}

    list_editable = ("is_visible", "order")
    fieldsets = (
        (None, {"fields": ("kind", "url", "is_visible", "order")}),
        (_("Custom label (optional)"), {
            "classes": ("collapse",), "fields": ("label", "label_en", "label_fa", "label_de"),
            "description": _("Leave these empty to show the contact type, such as Email or GitHub."),
        }),
    )
    guidance_anchor = "contact"
    guidance_message = _("This appears on the public contact page as soon as you save it. Turn off Show on the contact page to hide it without deleting it.")

@admin.register(Project)
class ProjectAdmin(ContextualAdminMixin, admin.ModelAdmin):
    list_display = ("title", "status", "featured", "published_at", "updated_at")
    list_filter = ("status", "featured")
    search_fields = ("title", "summary", "technologies")
    readonly_fields = ("public_id", "published_at", "created_at", "updated_at")
    def view_on_site(self, obj):
        return obj.get_absolute_url() if obj.status == Project.Status.PUBLISHED else obj.get_preview_url()

    guidance_anchor = "projects"
    guidance_message = _("Only the French title and summary are required. Save as a private draft whenever you like; visitors see nothing new until you choose Publish.")

    def get_object(self, request, object_id, from_field=None):
        obj = super().get_object(request, object_id, from_field)
        revision = getattr(obj, "draft_revision", None) if obj else None
        if revision and self.has_change_permission(request, obj):
            for name, value in revision.values.items():
                setattr(obj, name, value)
        return obj

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        _set_help(
            form,
            summary=_("A short public introduction, for example: a school project that solves a specific problem."),
            technologies=_("Separate technologies with commas, for example: Django, PostgreSQL, Caddy."),
        )
        if "status" in form.base_fields:
            form.base_fields["status"].widget = HiddenInput()  # The buttons below the form set it.
        return form

ProjectAdmin.fieldsets = (
    (_("French content"), {"classes": ("lang-tab",), "fields": ("title", "summary", "problem", "approach", "technical_decision", "outcome", "image_alt",)}),
    (_("English content"), {"classes": ("lang-tab",), "fields": ("title_en", "summary_en", "problem_en", "approach_en", "technical_decision_en", "outcome_en", "image_alt_en",)}),
    (_("Persian content"), {"classes": ("lang-tab",), "fields": ("title_fa", "summary_fa", "problem_fa", "approach_fa", "technical_decision_fa", "outcome_fa", "image_alt_fa",)}),
    (_("German content"), {"classes": ("lang-tab",), "fields": ("title_de", "summary_de", "problem_de", "approach_de", "technical_decision_de", "outcome_de", "image_alt_de",)}),
    (_("Shared media and links"), {"fields": ("technologies", "image", "code_url", "demo_url")}),
    (_("Publication"), {"fields": ("status", "featured")}),
    (_("Technical details"), {"classes": ("collapse",), "fields": ("public_id", "published_at", "created_at", "updated_at")}),
)


@admin.register(MediaAsset)
class MediaAssetAdmin(ContextualAdminMixin, admin.ModelAdmin):
    list_display = ("preview", "file", "media_type", "usage")
    search_fields = ("file", "caption", "alt_text")
    readonly_fields = ("preview", "usage")
    fieldsets = ((_("File and validation"), {"fields": ("media_type", "file", "poster", "preview", "usage"), "description": _("Images: JPG, JPEG, PNG or WebP up to 8 MB. Videos: MP4 or WebM up to 80 MB.")}), (_("French content"), {"classes": ("lang-tab",), "fields": ("alt_text", "caption",)}), (_("English content"), {"classes": ("lang-tab",), "fields": ("alt_text_en", "caption_en",)}), (_("Persian content"), {"classes": ("lang-tab",), "fields": ("alt_text_fa", "caption_fa",)}), (_("German content"), {"classes": ("lang-tab",), "fields": ("alt_text_de", "caption_de",)}))
    def preview(self, obj):
        if obj.file and obj.media_type == MediaAsset.MediaType.IMAGE:
            return format_html('<img src="{}" alt="" style="max-width:120px;max-height:80px">', obj.file.url)
        return obj.media_type
    def usage(self, obj):
        locations = obj.usage_locations()
        return ", ".join(locations) if locations else _("Not used")
    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (not obj or not obj.usage_locations())
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        _set_help(form, file=_("Image: JPG, JPEG, PNG or WebP up to 8 MB. Video: MP4 or WebM up to 80 MB."), alt_text=_("Describe what is visible, for example: Screenshot of the project home page."))
        return form
    guidance_anchor = "media"
    guidance_message = _("This file is kept in the media library. It appears publicly only after a visible, published content block uses it. Images: JPG, JPEG, PNG or WebP up to 8 MB; videos: MP4 or WebM up to 80 MB.")


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = ((_("French content"), {"classes": ("lang-tab",), "fields": ("site_title", "footer_text",)}), (_("English content"), {"classes": ("lang-tab",), "fields": ("site_title_en", "footer_text_en",)}), (_("Persian content"), {"classes": ("lang-tab",), "fields": ("site_title_fa", "footer_text_fa",)}), (_("German content"), {"classes": ("lang-tab",), "fields": ("site_title_de", "footer_text_de",)}), (_("Design"), {"fields": ("accent_color", "menu_order")}))
    def has_add_permission(self, request): return not SiteSettings.objects.exists()


class ContentBlockForm(ModelForm):
    class Meta:
        model = ContentBlock
        fields = "__all__"
    class Media:
        js = ("admin/js/content_block_form.js",)


@admin.register(ContentBlock)
class ContentBlockAdmin(ContextualAdminMixin, admin.ModelAdmin):
    form = ContentBlockForm
    change_form_template = "admin/content_block_change_form.html"
    change_list_template = "admin/content_block_change_list.html"
    list_display = ("location", "block_type", "excerpt", "is_published", "is_visible", "move")
    list_editable = ("is_published", "is_visible")
    list_filter = ("page", "project", "block_type", "is_visible", "is_published")
    readonly_fields = ("move",)
    guidance_anchor = "media"
    guidance_message = _("This block appears on the selected page or project only when Visible and Published are selected. Use Order or the arrow buttons to choose its place.")
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        heading_help = _("Leave an empty line between paragraphs. Start a line with ## to make it a heading.")
        _set_help(
            form,
            order=_("Lower numbers appear first. Keep 0 for a new block to place it at the end."),
            is_published=_("Only published, visible blocks can appear on the public site."),
            text=heading_help, text_en=heading_help, text_fa=heading_help, text_de=heading_help,
        )
        return form
    fieldsets = ((_("Placement"), {"fields": ("page", "project", "block_type")}), (_("French content"), {"classes": ("lang-tab",), "fields": ("text", "link_label",)}), (_("English content"), {"classes": ("lang-tab",), "fields": ("text_en", "link_label_en",)}), (_("Persian content"), {"classes": ("lang-tab",), "fields": ("text_fa", "link_label_fa",)}), (_("German content"), {"classes": ("lang-tab",), "fields": ("text_de", "link_label_de",)}), (_("Media content"), {"fields": ("media", "gallery")}), (_("Button content"), {"fields": ("link_url",)}), (_("Publication"), {"fields": ("is_published", "is_visible", "highlight", "order", "move")}))
    @admin.display(description=_("Placement"))
    def location(self, obj): return obj.location_label
    @admin.display(description=_("Content"))
    def excerpt(self, obj):
        text = obj.display_text["text"] or obj.display_link_label["text"] or (str(obj.media) if obj.media_id else "")
        return Truncator(text.removeprefix("## ")).chars(60) or "—"
    def save_model(self, request, obj, form, change):
        if not change and not obj.order:
            last = ContentBlock.objects.filter(page=obj.page, project=obj.project).aggregate(last=Max("order"))["last"]
            obj.order = 0 if last is None else last + 10
        super().save_model(request, obj, form, change)
    @admin.display(description=_("Order"))
    def move(self, obj):
        if not obj.pk: return "—"
        up = reverse("admin:portfolio_contentblock_move", args=(obj.pk, "up"))
        down = reverse("admin:portfolio_contentblock_move", args=(obj.pk, "down"))
        # The buttons belong to a separate POST form (see the two templates above),
        # so they never submit the surrounding admin form.
        return format_html(
            '<button type="submit" class="button" form="block-move-form" formaction="{}" aria-label="↑">↑</button> '
            '<button type="submit" class="button" form="block-move-form" formaction="{}" aria-label="↓">↓</button>',
            up, down,
        )
    def get_urls(self):
        return [path("<int:pk>/move/<str:direction>/", self.admin_site.admin_view(self.move_view), name="portfolio_contentblock_move")] + super().get_urls()
    def move_view(self, request, pk, direction):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if direction not in {"up", "down"}:
            raise Http404
        block = get_object_or_404(ContentBlock, pk=pk)
        if not self.has_change_permission(request, block):
            raise PermissionDenied
        with transaction.atomic():
            blocks = list(ContentBlock.objects.filter(project=block.project, page=block.page).order_by("order", "pk"))
            orders = [item.order for item in blocks]
            index = blocks.index(block)
            target = index - 1 if direction == "up" else index + 1
            if 0 <= target < len(blocks):
                blocks[index], blocks[target] = blocks[target], blocks[index]
                # Reuse the existing numbers; only raise them where equal numbers would hide the move.
                previous = -1
                for item, order in zip(blocks, orders):
                    previous = max(order, previous + 1)
                    if item.order != previous:
                        item.order = previous
                        item.save(update_fields=["order"])
        next_url = request.META.get("HTTP_REFERER", "")
        if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
            next_url = reverse("admin:portfolio_contentblock_changelist")
        return redirect(next_url)


def _revision_values(project):
    excluded = {"id", "public_id", "created_at", "updated_at", "published_at", "status"}
    values = {}
    for field in Project._meta.fields:
        if field.name in excluded:
            continue
        if isinstance(field, FileField):
            # Store a newly uploaded file now; JSON can only keep its name.
            values[field.name] = field.pre_save(project, add=False).name or ""
        else:
            values[field.name] = getattr(project, field.name)
    return values


def _save_project_draft(modeladmin, request, queryset):
    for project in queryset:
        revision = getattr(project, "draft_revision", None)
        if revision:
            for name, value in revision.values.items(): setattr(project, name, value)
            project.save()
            revision.delete()
    modeladmin.message_user(request, _("Selected draft changes were published."), messages.SUCCESS)
_save_project_draft.allowed_permissions = ("change",)
_save_project_draft.short_description = _("Publish saved draft changes")
ProjectAdmin.actions = (_save_project_draft,)
ProjectAdmin.list_display = ("title", "status", "featured", "updated_at", "translation_status", "draft_status")
ProjectAdmin.list_filter = ("status", "featured")
ProjectAdmin.search_fields = ("title", "title_en", "title_fa", "title_de", "summary")
def _translation_status(self, obj): return obj.translation_completion
def _draft_status(self, obj): return _("Draft changes saved") if hasattr(obj, "draft_revision") else _("Current")
ProjectAdmin.translation_status = _translation_status
ProjectAdmin.draft_status = _draft_status
ProjectAdmin.translation_status.short_description = _("Translation completion")
ProjectAdmin.draft_status.short_description = _("Version")
_original_project_save_model = ProjectAdmin.save_model
def _project_save_model(self, request, obj, form, change):
    was_published = change and Project.objects.get(pk=obj.pk).status == Project.Status.PUBLISHED
    publish = "_publish" in request.POST
    if publish:
        obj.status = Project.Status.PUBLISHED
    elif "_unpublish" in request.POST:
        obj.status = Project.Status.DRAFT
    if was_published and obj.status == Project.Status.PUBLISHED and not publish:
        ProjectRevision.objects.update_or_create(project_id=obj.pk, defaults={"values": _revision_values(obj)})
        preview = obj.get_preview_url()
        self.message_user(request, format_html('{} <a href="{}">{}</a>', _("Draft saved. It is not public yet."), preview, _("Preview draft")), messages.INFO)
        return
    _original_project_save_model(self, request, obj, form, change)
    # The project row now holds every edited value, so an older private draft is obsolete.
    ProjectRevision.objects.filter(project_id=obj.pk).delete()
    if publish:
        self.message_user(request, format_html('{} <a href="{}">{}</a>', _("The project is now public."), obj.get_absolute_url(), _("View it on the site")), messages.SUCCESS)
    elif was_published:
        self.message_user(request, _("The project is no longer public."), messages.WARNING)
ProjectAdmin.save_model = _project_save_model


def _preview_or(default):
    def response(self, request, obj, *args, **kwargs):
        if "_preview" in request.POST:
            return redirect(obj.get_preview_url())
        return default(self, request, obj, *args, **kwargs)
    return response
ProjectAdmin.response_add = _preview_or(ProjectAdmin.response_add)
ProjectAdmin.response_change = _preview_or(ProjectAdmin.response_change)


@admin.register(PageView)
class PageViewAdmin(admin.ModelAdmin):
    """Read-only: the numbers are written by the site itself."""
    list_display = ("day", "path", "language", "referrer", "views")
    list_filter = ("language", "day")
    date_hierarchy = "day"
    search_fields = ("path", "referrer")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
