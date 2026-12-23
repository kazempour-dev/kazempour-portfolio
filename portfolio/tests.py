import json
import re
import base64
import os
import subprocess
import sys

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from tempfile import TemporaryDirectory
from django.urls import reverse
from django.utils import translation
from .models import ContactLink, ContentBlock, MediaAsset, Profile, Project, ProjectRevision, SiteSettings, Skill


class ProjectVisibilityTests(TestCase):
    def setUp(self):
        self.draft = Project.objects.create(title="Private draft", summary="Draft summary", featured=True)
        self.published = Project.objects.create(title="First title", summary="Public summary", status=Project.Status.PUBLISHED, featured=True)

    def test_only_published_projects_are_public(self):
        self.assertContains(self.client.get(reverse("home")), "First title")
        self.assertNotContains(self.client.get(reverse("home")), "Private draft")
        self.assertContains(self.client.get(reverse("project_list")), "First title")
        self.assertNotContains(self.client.get(reverse("project_list")), "Private draft")
        self.assertEqual(self.client.get(self.draft.get_absolute_url()).status_code, 404)

    def test_published_profile_portrait_uses_controlled_media_route(self):
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            profile = Profile.objects.create(full_name="Portrait owner")
            profile.portrait.save("portrait.webp", SimpleUploadedFile("portrait.webp", b"portrait", content_type="image/webp"))
            response = self.client.get(reverse("profile_portrait"))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "image/webp")
            response.close()

    def test_staff_can_preview_a_draft(self):
        user = get_user_model().objects.create_user("editor", password="safe-test-password", is_staff=True)
        self.client.force_login(user)
        response = self.client.get(self.draft.get_preview_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Private draft")

    def test_uuid_url_survives_title_change(self):
        stable_url = self.published.get_absolute_url()
        self.published.title = "A different title"
        self.published.save()
        response = self.client.get(stable_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A different title")


class InternationalizationTests(TestCase):
    def setUp(self):
        self.project = Project.objects.create(
            title="Titre français", title_en="English title", summary="Résumé français",
            summary_en="English summary", status=Project.Status.PUBLISHED, featured=True,
        )
        self.draft = Project.objects.create(title="Brouillon", summary="Privé", featured=True)

    def test_language_switcher_keeps_the_same_project(self):
        with translation.override('en'):
            english_url = self.project.get_absolute_url()
        response = self.client.get(english_url)
        self.assertEqual(english_url, f'/en/projects/{self.project.public_id}/')
        self.assertContains(response, f'/fa/projects/{self.project.public_id}/')

    def test_language_menu_lists_all_languages_and_keeps_project_url(self):
        response = self.client.get(f'/fa/projects/{self.project.public_id}/')
        self.assertContains(response, '<details class="language-menu">', html=False)
        self.assertContains(response, 'Français')
        self.assertContains(response, 'English')
        self.assertContains(response, 'فارسی')
        self.assertContains(response, 'Deutsch')
        self.assertContains(response, f'/de/projects/{self.project.public_id}/')
        self.assertContains(response, '/static/js/language-menu.js')

    def test_translated_content_and_french_fallback(self):
        self.assertContains(self.client.get(f'/en/projects/{self.project.public_id}/'), 'English title')
        self.assertContains(self.client.get(f'/de/projects/{self.project.public_id}/'), 'Titre français')
        response = self.client.get(f'/fa/projects/{self.project.public_id}/')
        self.assertContains(response, 'lang="fr"')
        self.assertContains(response, 'dir="ltr"')

    def test_public_interface_uses_the_active_catalog_and_rtl(self):
        response = self.client.get('/fa/projects/')
        self.assertContains(response, 'lang="fa"')
        self.assertContains(response, 'dir="rtl"')
        self.assertContains(response, 'پروژه‌ها')
        self.assertContains(self.client.get('/de/projects/'), 'Projekte')

    def test_drafts_are_private_in_every_public_language(self):
        for prefix in ('', '/en', '/fa', '/de'):
            self.assertEqual(self.client.get(f'{prefix}/projects/{self.draft.public_id}/').status_code, 404)

    def test_admin_language_is_stored_separately(self):
        user = get_user_model().objects.create_user('administrator', password='safe-test-password', is_staff=True)
        self.client.force_login(user)
        self.client.cookies['django_language'] = 'en'
        response = self.client.post('/admin/language/', {'language': 'fa', 'next': '/admin/'})
        self.assertRedirects(response, '/admin/')
        self.assertEqual(self.client.session['admin_language'], 'fa')
        self.assertEqual(self.client.cookies['django_language'].value, 'en')


class ContentManagementTests(TestCase):
    def setUp(self):
        self.project = Project.objects.create(title="Public", summary="Visible", status=Project.Status.PUBLISHED)

    def test_block_order_is_preserved_and_hidden_blocks_are_not_public(self):
        ContentBlock.objects.create(page=ContentBlock.Page.HOME, block_type="text", text="Second", order=20, is_published=True)
        ContentBlock.objects.create(page=ContentBlock.Page.HOME, block_type="text", text="First", order=10, is_published=True)
        ContentBlock.objects.create(page=ContentBlock.Page.HOME, block_type="text", text="Hidden", order=0, is_published=True, is_visible=False)
        response = self.client.get('/')
        self.assertLess(response.content.find(b"First"), response.content.find(b"Second"))
        self.assertNotContains(response, "Hidden")

    def test_case_study_tells_the_story_before_its_pictures(self):
        self.project.problem, self.project.demo_url = "The story", "https://example.com/"
        self.project.save()
        ContentBlock.objects.create(project=self.project, block_type="text", text="Picture block", is_published=True)
        page = self.client.get(self.project.get_absolute_url()).content
        page = page[page.find(b"<body"):]  # the head also names the demo, for search engines
        self.assertLess(page.find(b"The story"), page.find(b"https://example.com/"))
        self.assertLess(page.find(b"https://example.com/"), page.find(b"Picture block"))

    def test_invalid_media_file_is_rejected(self):
        asset = MediaAsset(media_type=MediaAsset.MediaType.IMAGE, file=SimpleUploadedFile("unsafe.exe", b"not an image"))
        with self.assertRaises(ValidationError):
            asset.full_clean()

    def test_private_revision_does_not_change_public_project(self):
        ProjectRevision.objects.create(project=self.project, values={"title": "Unpublished title", "summary": "Unpublished summary"})
        public = self.client.get(self.project.get_absolute_url())
        self.assertContains(public, "Public")
        self.assertNotContains(public, "Unpublished title")
        user = get_user_model().objects.create_user("previewer", password="safe-test-password", is_staff=True)
        self.client.force_login(user)
        preview = self.client.get(self.project.get_preview_url())
        self.assertContains(preview, "Unpublished title")

    def test_media_to_project_preview_workflow(self):
        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                image = MediaAsset.objects.create(
                    media_type=MediaAsset.MediaType.IMAGE,
                    file=SimpleUploadedFile("photo.png", b"small test asset", content_type="image/png"),
                    alt_text="Project photograph",
                )
                video = MediaAsset.objects.create(
                    media_type=MediaAsset.MediaType.VIDEO,
                    file=SimpleUploadedFile("clip.mp4", b"small test video", content_type="video/mp4"),
                )
                ContentBlock.objects.create(project=self.project, block_type="image", media=image, is_published=True)
                ContentBlock.objects.create(project=self.project, block_type="video", media=video, is_published=True, order=1)
                response = self.client.get(self.project.get_absolute_url())
                self.assertContains(response, f'/media/assets/{image.pk}/')
                self.assertContains(response, '<video controls preload="metadata"', html=False)

    def test_media_used_only_by_a_draft_is_not_publicly_downloadable(self):
        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                draft = Project.objects.create(title="Private", summary="Private")
                asset = MediaAsset.objects.create(
                    media_type=MediaAsset.MediaType.IMAGE,
                    file=SimpleUploadedFile("private.png", b"private asset", content_type="image/png"),
                )
                ContentBlock.objects.create(project=draft, block_type="image", media=asset, is_published=True)
                media_url = reverse("media_asset", args=[asset.pk])
                self.assertEqual(self.client.get(media_url).status_code, 404)

                user = get_user_model().objects.create_user("media-editor", password="safe-test-password", is_staff=True)
                self.client.force_login(user)
                staff_response = self.client.get(media_url)
                self.assertEqual(staff_response.status_code, 200)
                staff_response.close()


class AdminOwnerWorkflowTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(
            "owner", "owner@example.test", "safe-test-password"
        )
        self.project = Project.objects.create(
            title="Public title", summary="Public summary", status=Project.Status.PUBLISHED
        )
        ProjectRevision.objects.create(
            project=self.project, values={"title": "Private edited title", "summary": "Private summary"}
        )
        self.client.force_login(self.owner)

    def test_admin_home_links_to_permitted_tasks_and_latest_draft(self):
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, reverse("admin:portfolio_profile_add"))
        self.assertContains(response, reverse("admin:portfolio_project_add"))
        self.assertContains(response, reverse("admin:portfolio_mediaasset_add"))
        self.assertContains(response, reverse("admin:portfolio_project_change", args=(self.project.pk,)))
        self.assertContains(response, reverse("admin_site_guide"))

    def test_project_admin_reopens_private_revision_and_public_version_stays_unchanged(self):
        response = self.client.get(reverse("admin:portfolio_project_change", args=(self.project.pk,)))
        self.assertContains(response, "Private edited title")
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, "Public title")
        self.assertContains(self.client.get(self.project.get_absolute_url()), "Public title")

    def test_owner_can_create_preview_and_publish_a_project_from_admin_forms(self):
        response = self.client.post(reverse("admin:portfolio_project_add"), {
            "title": "Admin draft", "summary": "A private project", "status": Project.Status.DRAFT,
            "_continue": "Save and continue editing",
        })
        self.assertEqual(response.status_code, 302)
        project = Project.objects.get(title="Admin draft")
        self.assertEqual(self.client.get(project.get_preview_url()).status_code, 200)
        self.assertEqual(self.client.get(project.get_absolute_url()).status_code, 404)

        response = self.client.post(reverse("admin:portfolio_project_change", args=(project.pk,)), {
            "title": project.title, "summary": project.summary, "status": Project.Status.PUBLISHED,
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(project.get_absolute_url()).status_code, 200)

    def test_guide_is_staff_only_and_hides_tasks_without_permissions(self):
        self.client.logout()
        anonymous = self.client.get(reverse("admin_site_guide"))
        self.assertEqual(anonymous.status_code, 302)
        restricted = get_user_model().objects.create_user(
            "restricted", password="safe-test-password", is_staff=True
        )
        self.client.force_login(restricted)
        response = self.client.get(reverse("admin_site_guide"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("admin:portfolio_project_add"))


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


class RegressionTests(TestCase):
    def setUp(self):
        translation.activate(settings.LANGUAGE_CODE)  # Earlier requests may leave another language active.
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        override = override_settings(MEDIA_ROOT=media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.owner = get_user_model().objects.create_superuser("owner", "owner@example.test", "safe-test-password")
        self.client.force_login(self.owner)
        self.project = Project.objects.create(title="Live", summary="Summary", status=Project.Status.PUBLISHED, featured=True)
        self.change_url = reverse("admin:portfolio_project_change", args=(self.project.pk,))

    def edit(self, **values):
        data = {"title": "Edited", "summary": "Summary", "status": Project.Status.PUBLISHED, "featured": "on", **values}
        response = self.client.post(self.change_url, data)
        self.assertEqual(response.status_code, 302)

    def publish_draft(self, client=None):
        return (client or self.client).post(reverse("admin:portfolio_project_changelist"), {
            "action": "_save_project_draft", "_selected_action": [self.project.pk],
        })

    def test_published_edit_stays_private_until_published(self):
        self.edit(image=SimpleUploadedFile("cover.png", PNG, content_type="image/png"))
        self.project.refresh_from_db()
        self.assertEqual((self.project.title, self.project.image.name), ("Live", ""))
        image_url = reverse("project_image", args=(self.project.public_id,))
        self.assertContains(self.client.get(self.project.get_preview_url()), image_url + "?draft=1")
        self.assertEqual(b"".join(self.client.get(image_url + "?draft=1").streaming_content), PNG)
        self.client.logout()
        self.assertEqual(self.client.get(image_url + "?draft=1").status_code, 404)

        self.client.force_login(self.owner)
        self.edit(title="Edited again")  # A second edit must keep the uploaded image.
        self.publish_draft()
        self.client.logout()
        self.assertContains(self.client.get(self.project.get_absolute_url()), "Edited again")
        self.assertEqual(b"".join(self.client.get(image_url).streaming_content), PNG)
        self.assertFalse(ProjectRevision.objects.exists())

    def test_image_can_be_cleared_in_a_draft(self):
        self.project.image.save("cover.png", SimpleUploadedFile("cover.png", PNG))
        self.edit(**{"image-clear": "on"})
        self.publish_draft()
        self.project.refresh_from_db()
        self.assertFalse(self.project.image)

    def test_published_project_can_be_unpublished(self):
        self.edit(title="Pending")
        self.edit(title="Pending", status=Project.Status.DRAFT)
        self.project.refresh_from_db()
        self.assertEqual((self.project.status, self.project.title), (Project.Status.DRAFT, "Pending"))
        self.assertFalse(ProjectRevision.objects.exists())
        self.client.logout()
        self.assertEqual(self.client.get(self.project.get_absolute_url()).status_code, 404)

    def test_view_only_staff_cannot_publish_a_draft(self):
        self.edit()
        viewer = get_user_model().objects.create_user("viewer", password="safe-test-password", is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(codename="view_project"))
        self.client.force_login(viewer)
        self.publish_draft()
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, "Live")

    def test_site_settings_can_be_saved_and_are_used(self):
        response = self.client.post(reverse("admin:portfolio_sitesettings_add"), {
            "accent_color": "#5b3f9b", "menu_order": "contact,typo,home", "site_title": "Titre", "site_title_fa": "عنوان", "footer_text": "Pied",
        })
        self.assertEqual(response.status_code, 302)
        saved = SiteSettings.objects.get()
        self.assertEqual(self.client.get(reverse("admin:portfolio_sitesettings_change", args=(saved.pk,))).status_code, 200)
        html = self.client.get("/").content.decode()
        self.assertIn('data-accent="#5b3f9b"', html)
        self.assertIn("<title>Titre</title>", html)
        self.assertIn("Pied</div></footer>", html)
        menu = html[html.index('<nav class="main-nav"'):html.index("</nav>")]
        positions = [menu.index(f'href="{url}"') for url in ("/contact/", "/", "/about/", "/projects/")]
        self.assertEqual(positions, sorted(positions))
        self.assertContains(self.client.get("/fa/"), "<title>عنوان</title>")

    def test_project_and_about_show_every_field(self):
        Project.objects.filter(pk=self.project.pk).update(
            technical_decision="Decision text", technologies="Django, Caddy", code_url="https://code.example/", demo_url="https://demo.example/")
        response = self.client.get(self.project.get_absolute_url())
        for text in ("Decision text", "<li>Caddy</li>", "https://code.example/", "https://demo.example/"):
            self.assertContains(response, text)
        Skill.objects.create(name="Python skill")
        Profile.objects.create(full_name="Owner", education="School text", learning_path="Path text")
        response = self.client.get("/about/")
        for text in ("Python skill", "School text", "Path text"):
            self.assertContains(response, text)

    def test_video_gallery_and_featured_blocks(self):
        video = MediaAsset.objects.create(media_type="video", file=SimpleUploadedFile("v.mp4", b"video"), poster=SimpleUploadedFile("p.png", PNG))
        block = ContentBlock.objects.create(page="home", block_type="video", media=video)
        poster = reverse("media_poster", args=(video.pk,))
        self.client.logout()
        self.assertEqual(self.client.get(poster).status_code, 404)
        ContentBlock.objects.filter(pk=block.pk).update(is_published=True)
        self.assertEqual(b"".join(self.client.get(poster).streaming_content), PNG)
        gallery = ContentBlock.objects.create(page="home", block_type="gallery", is_published=True)
        gallery.gallery.add(video)
        ContentBlock.objects.create(page="home", block_type="featured", is_published=True)
        response = self.client.get("/")
        self.assertContains(response, f'poster="{poster}"', count=2)
        self.assertContains(response, f'<source src="{reverse("media_asset", args=(video.pk,))}">', count=2)
        self.assertContains(response, "content-block-featured")
        self.assertContains(response, ">Live</a>", count=1)

    def test_move_requires_post_and_permission_and_handles_equal_orders(self):
        blocks = [ContentBlock.objects.create(page="about", block_type="text", text=name, order=5) for name in "ABC"]
        def names(): return "".join(ContentBlock.objects.filter(page="about").values_list("text", flat=True))
        def url(block, direction): return reverse("admin:portfolio_contentblock_move", args=(block.pk, direction))
        self.assertEqual(self.client.get(url(blocks[2], "up")).status_code, 405)
        self.assertEqual(self.client.post(url(blocks[2], "sideways")).status_code, 404)
        response = self.client.post(url(blocks[2], "up"), headers={"referer": "https://evil.example/"})
        self.assertRedirects(response, reverse("admin:portfolio_contentblock_changelist"))
        self.assertEqual(names(), "ACB")
        self.client.post(url(blocks[0], "down"))
        self.assertEqual(names(), "CAB")
        self.client.post(url(blocks[2], "up"))
        self.assertEqual(names(), "CAB")
        self.client.force_login(get_user_model().objects.create_user("limited", password="safe-test-password", is_staff=True))
        self.assertEqual(self.client.post(url(blocks[0], "up")).status_code, 403)
        self.assertEqual(names(), "CAB")

    def test_production_refuses_the_default_secret_key(self):
        def run(**extra):
            env = {k: v for k, v in os.environ.items() if k != "DJANGO_SECRET_KEY"}
            env.update(DJANGO_DEBUG="0", **extra)
            return subprocess.run([sys.executable, "-c", "import config.settings"], cwd=settings.BASE_DIR, env=env, capture_output=True, text=True)
        failed = run()
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", failed.stderr)
        self.assertEqual(run(DJANGO_SECRET_KEY="a-real-value-for-this-test").returncode, 0)

    def test_text_block_headings_and_escaping(self):
        ContentBlock.objects.create(page="about", block_type="text", is_published=True,
            text="## My <story>\r\n\r\nFirst & line\r\nsecond\r\n\r\n<script>x</script>")
        self.assertContains(self.client.get("/about/"),
            "<h2>My &lt;story&gt;</h2><p>First &amp; line<br>second</p><p>&lt;script&gt;x&lt;/script&gt;</p>")

    def test_contact_accepts_natural_input_and_hides_entries(self):
        add = reverse("admin:portfolio_contactlink_add")
        cases = [("email", " me@example.test ", "mailto:me@example.test"), ("phone", "+41 22 000 00 00", "tel:+41220000000"),
                 ("github", "@someone", "https://github.com/someone"), ("linkedin", "linkedin.com/in/someone", "https://linkedin.com/in/someone")]
        for order, (kind, typed, href) in enumerate(cases):
            response = self.client.post(add, {"kind": kind, "url": typed, "is_visible": "on", "order": order})
            self.assertEqual(response.status_code, 302, kind)
            self.assertContains(self.client.get("/contact/"), f'href="{href}"')
        for kind, typed in (("email", "not-an-email"), ("phone", "call me"), ("website", "javascript:alert(1)"), ("website", "javascript://x.test/%0aalert(1)")):
            self.assertEqual(self.client.post(add, {"kind": kind, "url": typed, "order": 0}).status_code, 200, typed)
        self.assertEqual(ContactLink.objects.count(), 4)
        ContactLink.objects.filter(kind="email").update(is_visible=False)
        self.assertNotContains(self.client.get("/contact/"), "me@example.test")
        self.assertContains(self.client.get("/fa/contact/"), "تلفن")

    def test_project_buttons_publish_preview_and_take_offline(self):
        data = {"title": "Button", "summary": "S", "status": "draft"}
        response = self.client.post(reverse("admin:portfolio_project_add"), {**data, "_preview": "1"})
        project = Project.objects.get(title="Button")
        self.assertRedirects(response, project.get_preview_url())
        self.assertEqual(project.status, "draft")
        url = reverse("admin:portfolio_project_change", args=(project.pk,))
        self.client.post(url, {**data, "_publish": "1"})
        project.refresh_from_db()
        self.assertEqual(project.status, "published")
        self.client.post(url, {**data, "status": "published", "title": "Private edit", "_save": "1"})
        project.refresh_from_db()
        self.assertEqual(project.title, "Button")
        self.client.post(url, {**data, "status": "published", "title": "Public edit", "_publish": "1"})
        project.refresh_from_db()
        self.assertEqual(project.title, "Public edit")
        self.assertFalse(ProjectRevision.objects.filter(project=project).exists())
        self.client.post(url, {**data, "status": "published", "title": "Public edit", "_unpublish": "1"})
        project.refresh_from_db()
        self.assertEqual(project.status, "draft")

    def test_every_admin_page_opens_for_owner_and_view_only_staff(self):
        skill = Skill.objects.create(name="S")
        contact = ContactLink.objects.create(kind="email", url="a@example.test")
        profile = Profile.objects.create(full_name="P")
        block = ContentBlock.objects.create(page="home", block_type="text", text="T")
        asset = MediaAsset.objects.create(media_type="image", file=SimpleUploadedFile("a.png", PNG))
        site = SiteSettings.objects.create()
        viewer = get_user_model().objects.create_user("reader", password="safe-test-password", is_staff=True)
        viewer.user_permissions.set(Permission.objects.filter(codename__startswith="view_", content_type__app_label="portfolio"))
        for user in (self.owner, viewer):
            self.client.force_login(user)
            for language in ("fr", "en", "fa", "de"):
                self.client.post("/admin/language/", {"language": language})
                self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)
            for item in (skill, contact, profile, block, asset, site, self.project):
                name = f"admin:portfolio_{item._meta.model_name}"
                self.assertEqual(self.client.get(reverse(name + "_changelist")).status_code, 200, name)
                self.assertEqual(self.client.get(reverse(name + "_change", args=(item.pk,))).status_code, 200, name)
                if user == self.owner and item not in (site,):
                    self.assertEqual(self.client.get(reverse(name + "_add")).status_code, 200, name)

    def test_new_block_goes_to_the_end(self):
        ContentBlock.objects.create(page="about", block_type="text", text="Old", order=30)
        self.client.post(reverse("admin:portfolio_contentblock_add"), {"page": "about", "block_type": "text", "text": "New", "order": 0, "is_visible": "on"})
        self.assertEqual(ContentBlock.objects.get(text="New").order, 40)

    def test_home_shows_story_grouped_skills_and_contact_band(self):
        ContentBlock.objects.create(page="about", block_type="text", text="## Chapter", is_published=True, highlight=True)
        ContentBlock.objects.create(page="about", block_type="text", text="Hidden chapter", is_published=False)
        ContentBlock.objects.create(page="home", block_type="button", link_label="Story", link_url="/about/", is_published=True)
        for order, (name, category) in enumerate((("A", "One"), ("B", "Two"), ("C", "One"))):
            Skill.objects.create(name=name, category=category, order=order)
        html = self.client.get("/").content.decode()
        self.assertIn("is-highlighted", html)
        self.assertIn("<h2>Chapter</h2>", html)
        self.assertNotIn("Hidden chapter", html)
        self.assertEqual(html.count("<dt "), 2)
        self.assertEqual(html.count(">Story</a>"), 1)
        self.assertNotIn('class="connected"', html)
        ContactLink.objects.create(kind="email", url="me@example.test")
        self.assertContains(self.client.get("/"), 'class="connected"')


BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/140 Safari/537.36"


class SearchAndSharingTests(TestCase):
    def setUp(self):
        translation.activate(settings.LANGUAGE_CODE)
        Profile.objects.create(full_name="Ada Example", tagline="Une présentation </script><b>courte</b>")
        self.project = Project.objects.create(title="Projet public", title_en="Public project", summary="Résumé public", status=Project.Status.PUBLISHED)
        self.draft = Project.objects.create(title="Brouillon", summary="Privé")

    def test_pages_describe_themselves_and_their_translations(self):
        html = self.client.get("/en/about/").content.decode()
        self.assertIn("<title>About · Ada Example</title>", html)
        self.assertIn('<link rel="canonical" href="http://testserver/en/about/">', html)
        for code, path in (("fr", "/about/"), ("en", "/en/about/"), ("fa", "/fa/about/"), ("de", "/de/about/"), ("x-default", "/about/")):
            self.assertIn(f'hreflang="{code}" href="http://testserver{path}"', html)
        self.assertIn('<meta property="og:image" content="http://testserver/static/img/og-card.jpg">', html)
        self.assertIn('<meta name="description" content="Ada Example’s journey', html)
        self.assertNotIn("noindex", html)

    def test_project_page_shares_its_own_summary(self):
        html = self.client.get("/en" + self.project.get_absolute_url()).content.decode()
        self.assertIn("<title>Public project · Ada Example</title>", html)
        self.assertIn('<meta property="og:description" content="Résumé public">', html)
        self.assertIn('<meta property="og:type" content="article">', html)

    def test_person_data_cannot_break_out_of_its_script(self):
        html = self.client.get("/").content.decode()
        start = html.index('<script type="application/ld+json">')
        block = html[start:html.index("</script>", start)]
        self.assertIn('"name": "Ada Example"', block)
        self.assertNotIn("</", block[len('<script type="application/ld+json">'):])
        self.assertIn('content="Une présentation courte"', html)

    def structured(self, html):
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        return [json.loads(block) for block in blocks]

    def test_home_names_the_owner_and_what_they_do(self):
        html = self.client.get("/en/").content.decode()
        self.assertIn("<title>Ada Example · Python &amp; Django in Geneva</title>", html)
        site = [data for data in self.structured(html) if data.get("@type") == "WebSite"][0]
        self.assertEqual((site["name"], site["url"]), ("Ada Example", "http://testserver/"))

    def test_case_study_is_a_creative_work_with_breadcrumbs(self):
        self.project.technologies = "Python, Django"
        self.project.demo_url = "https://demo.example/"
        self.project.title_en = "Public </script> project"
        self.project.save()
        address = "/en" + self.project.get_absolute_url()
        html = self.client.get(address).content.decode()
        work, crumbs = self.structured(html)[0]["@graph"]
        self.assertEqual((work["@type"], work["name"], work["author"]["name"]), ("CreativeWork", "Public </script> project", "Ada Example"))
        self.assertEqual((work["keywords"], work["sameAs"], work["inLanguage"]), (["Python", "Django"], ["https://demo.example/"], "en"))
        self.assertEqual([item["item"] for item in crumbs["itemListElement"]],
                         ["http://testserver/en/", "http://testserver/en/projects/", "http://testserver" + address])

    def test_static_names_fall_back_before_collectstatic(self):
        from django.contrib.staticfiles.storage import staticfiles_storage
        self.assertEqual(staticfiles_storage.url("css/site.css"), "/static/css/site.css")

    def test_not_found_and_previews_are_not_indexed(self):
        self.assertContains(self.client.get("/missing/"), '<meta name="robots" content="noindex">', status_code=404)
        staff = get_user_model().objects.create_user("editor", password="x", is_staff=True, is_superuser=True)
        self.client.force_login(staff)
        self.assertContains(self.client.get(self.draft.get_preview_url()), '<meta name="robots" content="noindex">')

    def test_robots_and_sitemap(self):
        robots = self.client.get("/robots.txt").content.decode()
        self.assertIn("Disallow: /admin/", robots)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", robots)
        sitemap = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("<loc>http://testserver/</loc>", sitemap)
        self.assertIn("<loc>http://testserver/fa/contact/</loc>", sitemap)
        self.assertIn(f"<loc>http://testserver/de{self.project.get_absolute_url()}</loc>", sitemap)
        self.assertIn('hreflang="en" href="http://testserver/en/projects/', sitemap)
        self.assertNotIn(str(self.draft.public_id), sitemap)
        self.assertEqual(sitemap.count("<url>"), 4 * 5)

    def test_icons_and_manifest(self):
        self.assertRedirects(self.client.get("/favicon.ico"), "/static/favicon.ico", fetch_redirect_response=False)
        manifest = self.client.get("/site.webmanifest")
        self.assertEqual(manifest["Content-Type"], "application/manifest+json")
        self.assertEqual(manifest.json()["name"], "Ada Example")

    def test_capitalised_names_read_normally_in_titles(self):
        Profile.objects.update(full_name="ADA EXAMPLE")
        self.assertContains(self.client.get("/en/contact/"), "<title>Contact · Ada Example</title>")

    def test_content_security_policy_is_sent(self):
        policy = self.client.get("/")["Content-Security-Policy"]
        self.assertIn("script-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)


class PageViewTests(TestCase):
    def setUp(self):
        translation.activate(settings.LANGUAGE_CODE)

    def visit(self, path, agent=BROWSER, **headers):
        return self.client.get(path, HTTP_USER_AGENT=agent, **headers)

    def test_visits_are_counted_per_page_language_and_source(self):
        from .models import PageView
        self.visit("/")
        self.visit("/", HTTP_REFERER="https://www.linkedin.com/feed/")
        self.visit("/", HTTP_REFERER="http://testserver/about/")
        self.visit("/fa/about/")
        rows = {(row.path, row.language, row.referrer): row.views for row in PageView.objects.all()}
        self.assertEqual(rows, {("/", "fr", ""): 2, ("/", "fr", "linkedin.com"): 1, ("/fa/about/", "fa", ""): 1})

    def test_bots_owner_admin_errors_and_prefetch_are_not_counted(self):
        from .models import PageView
        self.visit("/", agent="Googlebot/2.1")
        self.visit("/", agent="")
        self.visit("/missing/")
        self.visit("/", HTTP_SEC_PURPOSE="prefetch")
        self.visit("/robots.txt")
        staff = get_user_model().objects.create_user("owner", password="x", is_staff=True, is_superuser=True)
        self.client.force_login(staff)
        self.visit("/")
        self.visit("/admin/")
        self.assertFalse(PageView.objects.exists())

    def test_dashboard_shows_the_totals(self):
        from .models import PageView
        PageView.objects.create(day=__import__("django.utils.timezone", fromlist=["x"]).localdate(), path="/about/", language="fr", referrer="github.com", views=7)
        staff = get_user_model().objects.create_user("owner", password="x", is_staff=True, is_superuser=True)
        self.client.force_login(staff)
        html = self.client.get("/admin/").content.decode()
        self.assertIn("30", html)
        self.assertIn("/about/", html)
        self.assertIn("github.com", html)
        self.assertEqual(self.client.get(reverse("admin:portfolio_pageview_add")).status_code, 403)
