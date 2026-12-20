import re
import uuid

from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language, gettext_lazy as _


RTL_LANGUAGES = {"fa"}
MAX_IMAGE_SIZE = 8 * 1024 * 1024
MAX_VIDEO_SIZE = 80 * 1024 * 1024


def validate_media_size(uploaded_file):
    limit = MAX_VIDEO_SIZE if uploaded_file.name.lower().endswith((".mp4", ".webm")) else MAX_IMAGE_SIZE
    if uploaded_file.size > limit:
        raise ValidationError(_("The selected file is too large."))


class TranslatableContentMixin:
    """French source fields are canonical; other language fields fall back to them."""
    def localized(self, field):
        language = (get_language() or "fr").split("-")[0]
        if language == "fr":
            return {"text": getattr(self, field), "language": "fr", "direction": "ltr"}
        translated = getattr(self, f"{field}_{language}", "")
        return {
            "text": translated or getattr(self, field),
            "language": language if translated else "fr",
            "direction": "rtl" if language == "fa" and translated else "ltr",
        }


class Profile(TranslatableContentMixin, models.Model):
    full_name = models.CharField(_("Name"), max_length=120, blank=True)
    full_name_en = models.CharField(_("Name (English)"), max_length=120, blank=True)
    full_name_fa = models.CharField(_("Name (Persian)"), max_length=120, blank=True)
    full_name_de = models.CharField(_("Name (German)"), max_length=120, blank=True)
    tagline = models.CharField(_("Tagline (French)"), max_length=400, blank=True)
    tagline_en = models.CharField(_("Tagline (English)"), max_length=400, blank=True)
    tagline_fa = models.CharField(_("Tagline (Persian)"), max_length=400, blank=True)
    tagline_de = models.CharField(_("Tagline (German)"), max_length=400, blank=True)
    portrait = models.ImageField(_("Portrait"), upload_to="profile/", blank=True)
    portrait_alt = models.CharField(_("Portrait alternative text (French)"), max_length=180, blank=True)
    portrait_alt_en = models.CharField(_("Portrait alternative text (English)"), max_length=180, blank=True)
    portrait_alt_fa = models.CharField(_("Portrait alternative text (Persian)"), max_length=180, blank=True)
    portrait_alt_de = models.CharField(_("Portrait alternative text (German)"), max_length=180, blank=True)
    biography = models.TextField(_("Biography (French)"), blank=True)
    biography_en = models.TextField(_("Biography (English)"), blank=True)
    biography_fa = models.TextField(_("Biography (Persian)"), blank=True)
    biography_de = models.TextField(_("Biography (German)"), blank=True)
    learning_path = models.TextField(_("Learning path (French)"), blank=True)
    learning_path_en = models.TextField(_("Learning path (English)"), blank=True)
    learning_path_fa = models.TextField(_("Learning path (Persian)"), blank=True)
    learning_path_de = models.TextField(_("Learning path (German)"), blank=True)
    education = models.TextField(_("Education (French)"), blank=True)
    education_en = models.TextField(_("Education (English)"), blank=True)
    education_fa = models.TextField(_("Education (Persian)"), blank=True)
    education_de = models.TextField(_("Education (German)"), blank=True)

    class Meta:
        verbose_name = _("Profile")
        verbose_name_plural = _("Profile")

    def __str__(self):
        return self.full_name or "Profil à compléter"

    @property
    def display_tagline(self): return self.localized("tagline")
    @property
    def display_full_name(self): return self.localized("full_name")
    @property
    def display_portrait_alt(self): return self.localized("portrait_alt")
    @property
    def display_biography(self): return self.localized("biography")
    @property
    def display_learning_path(self): return self.localized("learning_path")
    @property
    def display_education(self): return self.localized("education")


class Skill(TranslatableContentMixin, models.Model):
    name = models.CharField(_("Skill (French)"), max_length=80, unique=True)
    name_en = models.CharField(_("Skill (English)"), max_length=80, blank=True)
    name_fa = models.CharField(_("Skill (Persian)"), max_length=80, blank=True)
    name_de = models.CharField(_("Skill (German)"), max_length=80, blank=True)
    category = models.CharField(_("Category (French)"), max_length=80, blank=True)
    category_en = models.CharField(_("Category (English)"), max_length=80, blank=True)
    category_fa = models.CharField(_("Category (Persian)"), max_length=80, blank=True)
    category_de = models.CharField(_("Category (German)"), max_length=80, blank=True)
    order = models.PositiveIntegerField(_("Order"), default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = _("Skill")
        verbose_name_plural = _("Skills")

    def __str__(self):
        return self.name

    @property
    def display_name(self): return self.localized("name")
    @property
    def display_category(self): return self.localized("category")


class ContactLink(TranslatableContentMixin, models.Model):
    class Kind(models.TextChoices):
        EMAIL = "email", _("Email")
        PHONE = "phone", _("Phone")
        GITHUB = "github", "GitHub"
        LINKEDIN = "linkedin", "LinkedIn"
        INSTAGRAM = "instagram", "Instagram"
        TELEGRAM = "telegram", "Telegram"
        WEBSITE = "website", _("Website")

    PROFILE_URLS = {
        Kind.GITHUB: "https://github.com/", Kind.LINKEDIN: "https://www.linkedin.com/in/",
        Kind.INSTAGRAM: "https://www.instagram.com/", Kind.TELEGRAM: "https://t.me/",
    }

    kind = models.CharField(_("Contact type"), max_length=12, choices=Kind.choices, default=Kind.WEBSITE)
    is_visible = models.BooleanField(_("Show on the contact page"), default=True)
    label = models.CharField(_("Label (French)"), max_length=80, blank=True)
    label_en = models.CharField(_("Label (English)"), max_length=80, blank=True)
    label_fa = models.CharField(_("Label (Persian)"), max_length=80, blank=True)
    label_de = models.CharField(_("Label (German)"), max_length=80, blank=True)
    url = models.CharField(_("Address"), max_length=500, help_text=_("Type an email address, a phone number, a link, or only your username for GitHub, LinkedIn, Instagram and Telegram."))
    order = models.PositiveIntegerField(_("Order"), default=0)

    class Meta:
        ordering = ["order", "label"]
        verbose_name = _("Contact")
        verbose_name_plural = _("Contacts")

    def __str__(self):
        return self.label or str(self.get_kind_display())

    def clean(self):
        """Accept what people naturally type and store one safe, predictable form."""
        super().clean()
        value = (self.url or "").strip()
        if not value:
            return
        try:
            if self.kind == self.Kind.EMAIL:
                value = re.sub(r"^mailto:", "", value, flags=re.I)
                validate_email(value)
            elif self.kind == self.Kind.PHONE:
                value = re.sub(r"^tel:", "", value, flags=re.I)
                if not re.fullmatch(r"\+?[0-9][0-9 ()./-]{4,28}", value):
                    raise ValidationError("")
            else:
                prefix = self.PROFILE_URLS.get(self.kind)
                if prefix and re.fullmatch(r"@?[\w.-]+", value) and not re.search(r"\.(com|me|org)$", value):
                    value = prefix + value.lstrip("@")
                elif "://" not in value:
                    value = "https://" + value
                URLValidator(schemes=["http", "https"])(value)
        except ValidationError:
            messages = {
                self.Kind.EMAIL: _("Enter a valid email address, for example: name@example.com."),
                self.Kind.PHONE: _("Enter a valid phone number, for example: +41 22 000 00 00."),
            }
            raise ValidationError({"url": messages.get(self.kind, _("Enter a valid link, for example: https://example.com."))}) from None
        self.url = value

    @property
    def href(self):
        if self.kind == self.Kind.EMAIL:
            return f"mailto:{self.url}"
        if self.kind == self.Kind.PHONE:
            return "tel:" + re.sub(r"[^0-9+]", "", self.url)
        return self.url

    @property
    def display_address(self):
        return re.sub(r"^https?://(www\.)?", "", self.url).rstrip("/")

    @property
    def display_label(self):
        label = self.localized("label")
        if label["text"]:
            return label
        language = (get_language() or "fr").split("-")[0]
        return {"text": self.get_kind_display(), "language": language, "direction": "rtl" if language in RTL_LANGUAGES else "ltr"}


class Project(TranslatableContentMixin, models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")

    public_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    title = models.CharField(_("Title (French)"), max_length=160)
    title_en = models.CharField(_("Title (English)"), max_length=160, blank=True)
    title_fa = models.CharField(_("Title (Persian)"), max_length=160, blank=True)
    title_de = models.CharField(_("Title (German)"), max_length=160, blank=True)
    summary = models.CharField(_("Summary (French)"), max_length=280)
    summary_en = models.CharField(_("Summary (English)"), max_length=280, blank=True)
    summary_fa = models.CharField(_("Summary (Persian)"), max_length=280, blank=True)
    summary_de = models.CharField(_("Summary (German)"), max_length=280, blank=True)
    problem = models.TextField(_("Problem (French)"), blank=True)
    problem_en = models.TextField(_("Problem (English)"), blank=True)
    problem_fa = models.TextField(_("Problem (Persian)"), blank=True)
    problem_de = models.TextField(_("Problem (German)"), blank=True)
    approach = models.TextField(_("Approach (French)"), blank=True)
    approach_en = models.TextField(_("Approach (English)"), blank=True)
    approach_fa = models.TextField(_("Approach (Persian)"), blank=True)
    approach_de = models.TextField(_("Approach (German)"), blank=True)
    technical_decision = models.TextField(_("Technical decision (French)"), blank=True)
    technical_decision_en = models.TextField(_("Technical decision (English)"), blank=True)
    technical_decision_fa = models.TextField(_("Technical decision (Persian)"), blank=True)
    technical_decision_de = models.TextField(_("Technical decision (German)"), blank=True)
    outcome = models.TextField(_("Outcome and learning (French)"), blank=True)
    outcome_en = models.TextField(_("Outcome and learning (English)"), blank=True)
    outcome_fa = models.TextField(_("Outcome and learning (Persian)"), blank=True)
    outcome_de = models.TextField(_("Outcome and learning (German)"), blank=True)
    technologies = models.CharField(_("Technologies"), max_length=250, blank=True)
    image = models.ImageField(_("Image"), upload_to="projects/", blank=True)
    image_alt = models.CharField(_("Image alternative text (French)"), max_length=180, blank=True)
    image_alt_en = models.CharField(_("Image alternative text (English)"), max_length=180, blank=True)
    image_alt_fa = models.CharField(_("Image alternative text (Persian)"), max_length=180, blank=True)
    image_alt_de = models.CharField(_("Image alternative text (German)"), max_length=180, blank=True)
    code_url = models.URLField(_("Code link"), blank=True)
    demo_url = models.URLField(_("Demo link"), blank=True)
    status = models.CharField(_("Status"), max_length=12, choices=Status.choices, default=Status.DRAFT)
    featured = models.BooleanField(_("Show on the home page"), default=False)
    published_at = models.DateTimeField(_("Published on"), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name = _("Project")
        verbose_name_plural = _("Projects")

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.status == self.Status.PUBLISHED and not self.published_at:
            self.published_at = timezone.now()
        if self.status == self.Status.DRAFT:
            self.published_at = None
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("project_detail", kwargs={"public_id": self.public_id})

    def get_preview_url(self):
        return reverse("project_preview", kwargs={"public_id": self.public_id})

    @property
    def display_title(self): return self.localized("title")
    @property
    def display_summary(self): return self.localized("summary")
    @property
    def display_problem(self): return self.localized("problem")
    @property
    def display_approach(self): return self.localized("approach")
    @property
    def display_technical_decision(self): return self.localized("technical_decision")
    @property
    def display_outcome(self): return self.localized("outcome")
    @property
    def display_image_alt(self): return self.localized("image_alt")

    @property
    def technology_list(self):
        return [item.strip() for item in self.technologies.split(",") if item.strip()]

    @property
    def translation_completion(self):
        fields = ("title", "summary", "problem", "approach", "outcome", "image_alt")
        return ", ".join(language.upper() for language in ("en", "fa", "de") if all(getattr(self, f"{field}_{language}", "") for field in fields)) or "FR"


class MediaAsset(TranslatableContentMixin, models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", _("Image")
        VIDEO = "video", _("Video")

    media_type = models.CharField(_("Media type"), max_length=8, choices=MediaType.choices)
    file = models.FileField(_("File"), upload_to="library/%Y/%m/", validators=[validate_media_size])
    poster = models.ImageField(_("Video poster"), upload_to="library/posters/%Y/%m/", blank=True, validators=[validate_media_size])
    alt_text = models.CharField(_("Alternative text (French)"), max_length=180, blank=True)
    alt_text_en = models.CharField(_("Alternative text (English)"), max_length=180, blank=True)
    alt_text_fa = models.CharField(_("Alternative text (Persian)"), max_length=180, blank=True)
    alt_text_de = models.CharField(_("Alternative text (German)"), max_length=180, blank=True)
    caption = models.TextField(_("Description (French)"), blank=True)
    caption_en = models.TextField(_("Description (English)"), blank=True)
    caption_fa = models.TextField(_("Description (Persian)"), blank=True)
    caption_de = models.TextField(_("Description (German)"), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Media")
        verbose_name_plural = _("Media library")

    def clean(self):
        super().clean()
        if self.file:
            image_extensions = ("jpg", "jpeg", "png", "webp")
            video_extensions = ("mp4", "webm")
            extension = self.file.name.rsplit(".", 1)[-1].lower() if "." in self.file.name else ""
            allowed = image_extensions if self.media_type == self.MediaType.IMAGE else video_extensions
            if extension not in allowed:
                raise ValidationError({"file": _("This file type is not allowed for the selected media type.")})
        if self.media_type == self.MediaType.IMAGE and self.poster:
            raise ValidationError({"poster": _("Only videos can have a poster image.")})

    def __str__(self):
        return self.file.name if self.file else str(self.pk)

    @property
    def display_alt_text(self): return self.localized("alt_text")
    @property
    def display_caption(self): return self.localized("caption")

    def usage_locations(self):
        locations = []
        for block in self.content_blocks.all():
            locations.append(block.location_label)
        for block in self.gallery_blocks.all():
            locations.append(block.location_label)
        return locations


class SiteSettings(TranslatableContentMixin, models.Model):
    accent_color = models.CharField(_("Accent colour"), max_length=7, choices=[("#146fe0", "Blue"), ("#16697a", "Teal"), ("#5b3f9b", "Violet"), ("#9a3f2d", "Terracotta")], default="#16697a")
    site_title = models.CharField(_("Site title (French)"), max_length=100, blank=True)
    site_title_en = models.CharField(_("Site title (English)"), max_length=100, blank=True)
    site_title_fa = models.CharField(_("Site title (Persian)"), max_length=100, blank=True)
    site_title_de = models.CharField(_("Site title (German)"), max_length=100, blank=True)
    footer_text = models.CharField(_("Footer text (French)"), max_length=180, blank=True)
    footer_text_en = models.CharField(_("Footer text (English)"), max_length=180, blank=True)
    footer_text_fa = models.CharField(_("Footer text (Persian)"), max_length=180, blank=True)
    footer_text_de = models.CharField(_("Footer text (German)"), max_length=180, blank=True)
    menu_order = models.CharField(_("Menu order"), max_length=80, default="home,about,projects,contact", help_text=_("Use: home,about,projects,contact"))

    class Meta:
        verbose_name = _("Site settings")
        verbose_name_plural = _("Site settings")

    def __str__(self): return str(_("Site settings"))
    @property
    def display_site_title(self): return self.localized("site_title")
    @property
    def display_footer_text(self): return self.localized("footer_text")


class ContentBlock(TranslatableContentMixin, models.Model):
    class Page(models.TextChoices):
        HOME = "home", _("Home")
        ABOUT = "about", _("About")
    class BlockType(models.TextChoices):
        TEXT = "text", _("Text")
        IMAGE = "image", _("Image")
        GALLERY = "gallery", _("Gallery")
        VIDEO = "video", _("Video")
        BUTTON = "button", _("Link button")
        FEATURED = "featured", _("Featured projects")

    page = models.CharField(_("Page"), max_length=10, choices=Page.choices, blank=True)
    project = models.ForeignKey(Project, verbose_name=_("Project"), null=True, blank=True, on_delete=models.CASCADE, related_name="blocks")
    block_type = models.CharField(_("Block type"), max_length=10, choices=BlockType.choices)
    order = models.PositiveIntegerField(_("Order"), default=0)
    is_visible = models.BooleanField(_("Visible"), default=True)
    is_published = models.BooleanField(_("Published"), default=False)
    highlight = models.BooleanField(_("Coloured background"), default=False)
    text = models.TextField(_("Text (French)"), blank=True)
    text_en = models.TextField(_("Text (English)"), blank=True)
    text_fa = models.TextField(_("Text (Persian)"), blank=True)
    text_de = models.TextField(_("Text (German)"), blank=True)
    media = models.ForeignKey(MediaAsset, verbose_name=_("Media"), null=True, blank=True, on_delete=models.PROTECT, related_name="content_blocks")
    gallery = models.ManyToManyField(MediaAsset, verbose_name=_("Gallery"), blank=True, related_name="gallery_blocks")
    link_label = models.CharField(_("Button label (French)"), max_length=80, blank=True)
    link_label_en = models.CharField(_("Button label (English)"), max_length=80, blank=True)
    link_label_fa = models.CharField(_("Button label (Persian)"), max_length=80, blank=True)
    link_label_de = models.CharField(_("Button label (German)"), max_length=80, blank=True)
    link_url = models.CharField(_("Button URL"), max_length=500, blank=True, help_text=_("Use a full URL or an internal path such as /about/."))

    class Meta:
        ordering = ("order", "pk")
        verbose_name = _("Content block")
        verbose_name_plural = _("Content blocks")

    def clean(self):
        super().clean()
        if bool(self.page) == bool(self.project):
            raise ValidationError(_("Choose exactly one page or project."))
        if self.block_type in {self.BlockType.IMAGE, self.BlockType.VIDEO} and not self.media:
            raise ValidationError({"media": _("This block type needs one media item.")})
        if self.block_type == self.BlockType.GALLERY and not self.pk:
            return
        if self.block_type == self.BlockType.BUTTON and (not self.link_label or not self.link_url):
            raise ValidationError(_("A link button needs a label and URL."))

    def __str__(self):
        return f"{self.location_label} · {self.get_block_type_display()}"

    @property
    def location_label(self):
        return self.project.title if self.project_id else self.get_page_display()
    @property
    def display_text(self): return self.localized("text")
    @property
    def display_link_label(self): return self.localized("link_label")


class ProjectRevision(models.Model):
    project = models.OneToOneField(Project, on_delete=models.CASCADE, related_name="draft_revision")
    values = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Project draft")
        verbose_name_plural = _("Project drafts")


class PageView(models.Model):
    """Anonymous daily totals: no IP address, cookie or browser fingerprint is stored."""
    day = models.DateField(_("Day"), db_index=True)
    path = models.CharField(_("Page"), max_length=200)
    language = models.CharField(_("Language"), max_length=5)
    referrer = models.CharField(_("Came from"), max_length=100, blank=True)
    views = models.PositiveIntegerField(_("Views"), default=0)

    class Meta:
        ordering = ["-day", "-views"]
        verbose_name = _("Visit")
        verbose_name_plural = _("Visits")
        constraints = [models.UniqueConstraint(fields=["day", "path", "language", "referrer"], name="one_row_per_page_day")]

    def __str__(self):
        return f"{self.day} {self.path}"
