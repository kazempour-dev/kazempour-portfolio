"""Idempotently import the owner-approved kazempour-content package."""

import hashlib
import json
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from portfolio.models import ContentBlock, MediaAsset, Profile, Project


LANGUAGES = ("fr", "en", "fa", "de")


class Command(BaseCommand):
    help = "Import kazempour-content. Dry-run is the default; pass --apply to write changes."

    def add_arguments(self, parser):
        parser.add_argument("--source", type=Path, default=Path("kazempour-content"))
        parser.add_argument("--apply", action="store_true", help="Write the approved package to the database and media storage.")

    def handle(self, *args, **options):
        source = options["source"].resolve()
        content_file = source / "content.json"
        instructions = source / "CODEX.md"
        if not instructions.is_file() or not content_file.is_file():
            raise CommandError("The source must contain both CODEX.md and content.json.")
        try:
            payload = json.loads(content_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise CommandError(f"content.json is not valid JSON: {error}") from error
        self._validate(payload, source)
        plan = self._plan(payload)
        for item in plan:
            self.stdout.write(item)
        if not options["apply"]:
            self.stdout.write(self.style.WARNING("Dry run only. Re-run with --apply to import these changes."))
            return

        created_files = []
        try:
            with transaction.atomic():
                profile = self._upsert_profile(payload, source, created_files)
                story_art = self._upsert_art(payload, source, created_files)
                self._upsert_home_button(payload)
                self._upsert_about_blocks(payload, story_art)
                project = self._upsert_project(payload)
        except Exception:
            for storage, name in created_files:
                storage.delete(name)
            raise
        self.stdout.write(self.style.SUCCESS(
            f"Imported profile #{profile.pk}, media #{story_art.pk}, and project {project.public_id}."
        ))

    def _validate(self, payload, source):
        missing = [language for language in LANGUAGES if language not in payload.get("localized", {})]
        if missing:
            raise CommandError(f"Missing translations: {', '.join(missing)}")
        required = {"name", "intro", "cta", "story_title", "story1", "story2", "story3", "now_title", "now", "aim", "skills_title", "skills", "project_title", "project1", "project2", "caption", "portrait_alt"}
        for language in LANGUAGES:
            absent = required - payload["localized"][language].keys()
            if absent:
                raise CommandError(f"{language} is missing: {', '.join(sorted(absent))}")
        for media_name in (payload.get("portrait"), payload.get("story_art")):
            if not media_name or not (source / media_name).is_file():
                raise CommandError(f"Missing package media: {media_name}")

    def _plan(self, payload):
        profile = Profile.objects.filter(full_name=payload["localized"]["fr"]["name"]).first()
        project = Project.objects.filter(title=payload["localized"]["fr"]["project_title"]).first()
        return [
            f"Profile: {'update' if profile else 'create'} ({payload['profile_key']})",
            "Portrait: reuse by SHA-256 or upload once",
            "About story: create or update six ordered blocks and one translated illustration",
            f"Project: {'update, preserving UUID ' + str(project.public_id) if project else 'create'} ({payload['project_key']}, published and featured)",
            "Contacts and unrelated records: unchanged",
        ]

    def _upsert_profile(self, payload, source, created_files):
        french_name = payload["localized"]["fr"]["name"]
        profile = Profile.objects.filter(full_name=french_name).first()
        if profile is None:
            conflicting = Profile.objects.exclude(full_name="")
            if conflicting.exists():
                raise CommandError("A different existing profile needs manual matching; no profile was changed.")
            profile = Profile(full_name=french_name)
        portrait = source / payload["portrait"]
        if not profile.portrait or self._file_hash(profile.portrait) != self._path_hash(portrait):
            saved = profile.portrait.save(portrait.name, ContentFile(portrait.read_bytes()), save=False)
            created_files.append((profile.portrait.storage, profile.portrait.name))
        profile.full_name = french_name
        for language in ("en", "fa", "de"):
            setattr(profile, f"full_name_{language}", payload["localized"][language]["name"])
        for language in LANGUAGES:
            suffix = "" if language == "fr" else f"_{language}"
            setattr(profile, f"tagline{suffix}", payload["localized"][language]["intro"])
            setattr(profile, f"portrait_alt{suffix}", payload["localized"][language]["portrait_alt"])
        profile.save()
        return profile

    def _upsert_art(self, payload, source, created_files):
        artwork = source / payload["story_art"]
        digest = self._path_hash(artwork)
        asset = next((item for item in MediaAsset.objects.all() if item.file and self._file_hash(item.file) == digest), None)
        if asset is None:
            asset = MediaAsset(media_type=MediaAsset.MediaType.IMAGE)
            asset.file.save(artwork.name, ContentFile(artwork.read_bytes()), save=False)
            created_files.append((asset.file.storage, asset.file.name))
        asset.media_type = MediaAsset.MediaType.IMAGE
        for language in LANGUAGES:
            suffix = "" if language == "fr" else f"_{language}"
            values = payload["localized"][language]
            setattr(asset, f"alt_text{suffix}", values["caption"])
            setattr(asset, f"caption{suffix}", values["caption"])
        asset.full_clean()
        asset.save()
        return asset

    def _upsert_home_button(self, payload):
        block, _ = ContentBlock.objects.get_or_create(
            page=ContentBlock.Page.HOME, block_type=ContentBlock.BlockType.BUTTON, link_url="/about/",
            defaults={"order": 10, "is_visible": True, "is_published": True},
        )
        for language in LANGUAGES:
            suffix = "" if language == "fr" else f"_{language}"
            setattr(block, f"link_label{suffix}", payload["localized"][language]["cta"])
        block.order, block.is_visible, block.is_published = 10, True, True
        block.full_clean()
        block.save()

    def _upsert_about_blocks(self, payload, artwork):
        for order, kind in self._about_specs():
            block = ContentBlock.objects.filter(page=ContentBlock.Page.ABOUT, order=order).order_by("pk").first()
            if block is None:
                block = ContentBlock(page=ContentBlock.Page.ABOUT, order=order)
            block.project = None
            block.block_type = ContentBlock.BlockType.IMAGE if kind == "image" else ContentBlock.BlockType.TEXT
            if kind == "image":
                block.media = artwork
                for language in LANGUAGES:
                    suffix = "" if language == "fr" else f"_{language}"
                    setattr(block, f"text{suffix}", "")
            else:
                block.media = None
                for language in LANGUAGES:
                    suffix = "" if language == "fr" else f"_{language}"
                    setattr(block, f"text{suffix}", self._about_text(payload["localized"][language], order))
            block.order, block.is_visible, block.is_published = order, True, True
            block.full_clean()
            block.save()

    @staticmethod
    def _about_specs():
        return [(10, "text"), (20, "text"), (30, "image"), (40, "text"), (50, "text"), (60, "text")]

    @staticmethod
    def _about_text(values, order):
        if order == 10:
            return f"{values['story_title']}\n\n{values['story1']}"
        if order == 20:
            return values["story2"]
        if order == 40:
            return values["story3"]
        if order == 50:
            return f"{values['now_title']}\n\n{values['now']}\n\n{values['aim']}"
        return f"{values['skills_title']}\n\n{values['skills']}"

    def _upsert_project(self, payload):
        french = payload["localized"]["fr"]
        project, _ = Project.objects.get_or_create(
            title=french["project_title"],
            defaults={"summary": french["project_title"]},
        )
        for language in LANGUAGES:
            suffix = "" if language == "fr" else f"_{language}"
            values = payload["localized"][language]
            setattr(project, f"title{suffix}", values["project_title"])
            setattr(project, f"summary{suffix}", values["project_title"])
            setattr(project, f"problem{suffix}", values["project1"])
            setattr(project, f"approach{suffix}", values["project2"])
            setattr(project, f"image_alt{suffix}", values["caption"])
        project.status = Project.Status.PUBLISHED
        project.featured = True
        project.save()
        return project

    @staticmethod
    def _path_hash(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def _file_hash(field_file):
        field_file.open("rb")
        try:
            return hashlib.sha256(field_file.read()).hexdigest()
        finally:
            field_file.close()
