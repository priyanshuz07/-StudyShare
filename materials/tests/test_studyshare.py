import io
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, load_command_class
from django.test import TestCase, override_settings
from django.urls import reverse

from materials.models import Note
from materials.validators import validate_pdf

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp(prefix="studyshare-test-media-")
PASSWORD = "Lavender-Notes-2026"


def pdf_bytes(text="Test notes"):
    """A tiny but genuine PDF document."""
    return (
        b"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
        b"2 0 obj<< /Type /Pages /Kids [] /Count 0 >>endobj\n"
        b"% " + text.encode() + b"\ntrailer<< /Root 1 0 R >>\n%%EOF\n"
    )


def make_pdf(name="notes.pdf", text="Test notes", content=None, content_type="application/pdf"):
    return SimpleUploadedFile(name, content if content is not None else pdf_bytes(text), content_type=content_type)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class StudyShareTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", password=PASSWORD, first_name="Alice")
        cls.bob = User.objects.create_user("bob", password=PASSWORD, first_name="Bob")

    def login(self, user):
        self.client.login(username=user.username, password=PASSWORD)

    def upload(self, **overrides):
        data = {
            "title": "Thermodynamics Unit 1", "subject": "physics", "semester": 2,
            "description": "Laws of thermodynamics.", "pdf": make_pdf(),
        }
        data.update(overrides)
        return self.client.post(reverse("materials:note_upload"), data)

    def create_note(self, owner, title="Linear Algebra Basics", subject="mathematics", semester=1):
        note = Note(title=title, subject=subject, semester=semester, uploaded_by=owner,
                    original_filename="la.pdf", file_size=len(pdf_bytes()))
        note.pdf.save("la.pdf", make_pdf(), save=False)
        note.save()
        return note


class SettingsIsolationTests(TestCase):
    def test_isolated_settings(self):
        self.assertEqual(settings.SESSION_COOKIE_NAME, "studyshare_session")
        self.assertEqual(settings.CSRF_COOKIE_NAME, "studyshare_csrf")
        self.assertIsNone(settings.SESSION_COOKIE_DOMAIN)
        self.assertIsNone(settings.CSRF_COOKIE_DOMAIN)
        self.assertEqual(settings.SESSION_ENGINE, "django.contrib.sessions.backends.db")
        self.assertEqual(settings.MEDIA_ROOT, settings.BASE_DIR / "media")
        self.assertGreaterEqual(len(settings.SECRET_KEY), 50)
        self.assertNotIn("insecure", settings.SECRET_KEY)
        self.assertEqual(settings.STUDYSHARE_MAX_UPLOAD_BYTES, 10 * 1024 * 1024)
        # The test runner swaps in an in-memory DB, so check the configured source value.
        source = (settings.BASE_DIR / "study_config" / "settings.py").read_text(encoding="utf-8")
        self.assertIn('"NAME": BASE_DIR / "db.sqlite3"', source)

    def test_runserver_defaults_to_8006(self):
        cmd = load_command_class("materials", "runserver")
        self.assertEqual((cmd.default_addr, cmd.default_port), ("127.0.0.1", "8006"))


class PdfValidatorTests(TestCase):
    def test_accepts_real_pdf(self):
        validate_pdf(make_pdf())  # no exception

    def test_rejects_wrong_extension(self):
        with self.assertRaisesMessage(ValidationError, "Only .pdf"):
            validate_pdf(make_pdf(name="notes.docx"))

    def test_rejects_renamed_non_pdf(self):
        with self.assertRaisesMessage(ValidationError, "not a valid PDF"):
            validate_pdf(make_pdf(content=b"MZ\x90\x00 definitely not a pdf"))

    def test_rejects_wrong_content_type(self):
        with self.assertRaisesMessage(ValidationError, "does not look like a PDF"):
            validate_pdf(make_pdf(content_type="text/html"))

    def test_rejects_empty(self):
        with self.assertRaisesMessage(ValidationError, "empty"):
            validate_pdf(make_pdf(content=b""))

    def test_size_limit_is_10_mb(self):
        limit = 10 * 1024 * 1024
        exact = make_pdf(content=b"%PDF-1.4\n" + b"0" * (limit - 9))
        self.assertEqual(exact.size, limit)
        validate_pdf(exact)  # exactly 10 MB is allowed
        over = make_pdf(content=b"%PDF-1.4\n" + b"0" * (limit - 8))
        with self.assertRaisesMessage(ValidationError, "maximum size is 10.0"):
            validate_pdf(over)


class AccountTests(StudyShareTestCase):
    def test_register_logs_student_in(self):
        resp = self.client.post(reverse("materials:register"), {
            "username": "chitra", "first_name": "Chitra", "email": "",
            "password1": "Quiet-Library-88", "password2": "Quiet-Library-88",
        })
        self.assertRedirects(resp, reverse("materials:home"))
        self.assertTrue(User.objects.filter(username="chitra").exists())
        self.assertIn("studyshare_session", self.client.cookies)
        self.assertEqual(self.client.get(reverse("materials:my_notes")).status_code, 200)

    def test_register_rejects_mismatched_passwords(self):
        resp = self.client.post(reverse("materials:register"), {
            "username": "dev", "password1": "Quiet-Library-88", "password2": "Other-Pass-99",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="dev").exists())

    def test_login_and_logout(self):
        resp = self.client.post(reverse("materials:login"), {"username": "alice", "password": PASSWORD})
        self.assertRedirects(resp, reverse("materials:home"))
        self.assertIn("studyshare_session", self.client.cookies)
        resp = self.client.post(reverse("materials:logout"))
        self.assertRedirects(resp, reverse("materials:home"))
        resp = self.client.get(reverse("materials:my_notes"))
        self.assertEqual(resp.status_code, 302)

    def test_logout_requires_post(self):
        self.login(self.alice)
        self.assertEqual(self.client.get(reverse("materials:logout")).status_code, 405)


class UploadTests(StudyShareTestCase):
    def test_upload_requires_login(self):
        resp = self.upload()
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("materials:login"), resp.url)
        self.assertFalse(Note.objects.exists())

    def test_upload_valid_pdf(self):
        self.login(self.alice)
        resp = self.upload()
        note = Note.objects.get()
        self.assertRedirects(resp, note.get_absolute_url())
        self.assertEqual(note.uploaded_by, self.alice)
        self.assertEqual((note.subject, note.semester), ("physics", 2))
        self.assertEqual(note.original_filename, "notes.pdf")
        self.assertEqual(note.file_size, len(pdf_bytes()))
        stored = Path(TEMP_MEDIA) / note.pdf.name
        self.assertTrue(stored.exists())
        self.assertEqual(stored.read_bytes(), pdf_bytes())
        self.assertTrue(note.pdf.name.startswith("notes/") and note.pdf.name.endswith(".pdf"))

    def test_uploaded_filename_is_not_trusted(self):
        self.login(self.alice)
        self.upload(pdf=make_pdf(name="../../evil name.pdf"))
        note = Note.objects.get()
        self.assertNotIn("..", note.pdf.name)
        self.assertRegex(note.pdf.name, r"^notes/[0-9a-f]{32}\.pdf$")

    def test_upload_rejects_non_pdf(self):
        self.login(self.alice)
        resp = self.upload(pdf=make_pdf(name="notes.txt", content=b"hello", content_type="text/plain"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("pdf", resp.context["form"].errors)
        resp = self.upload(pdf=make_pdf(name="fake.pdf", content=b"<html>not a pdf</html>"))
        self.assertIn("not a valid PDF", str(resp.context["form"].errors["pdf"]))
        self.assertFalse(Note.objects.exists())

    def test_upload_rejects_file_over_10_mb(self):
        self.login(self.alice)
        big = make_pdf(content=b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024))
        resp = self.upload(pdf=big)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("maximum size", str(resp.context["form"].errors["pdf"]))
        self.assertFalse(Note.objects.exists())

    @override_settings(STUDYSHARE_MAX_UPLOAD_BYTES=1024)
    def test_oversized_request_refused_before_processing(self):
        self.login(self.alice)
        big = make_pdf(content=b"%PDF-1.4\n" + b"0" * (600 * 1024))
        resp = self.upload(pdf=big)
        self.assertEqual(resp.status_code, 413)
        self.assertFalse(Note.objects.exists())

    def test_upload_requires_all_details(self):
        self.login(self.alice)
        resp = self.upload(title="", subject="", semester="")
        form = resp.context["form"]
        for field in ("title", "subject", "semester"):
            self.assertIn(field, form.errors)
        resp = self.upload(semester=9)
        self.assertIn("semester", resp.context["form"].errors)
        resp = self.client.post(reverse("materials:note_upload"), {
            "title": "No file", "subject": "physics", "semester": 1,
        })
        self.assertIn("pdf", resp.context["form"].errors)
        self.assertFalse(Note.objects.exists())


class DownloadTests(StudyShareTestCase):
    def test_download_requires_login(self):
        note = self.create_note(self.alice)
        resp = self.client.get(reverse("materials:note_download", args=[note.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("materials:login"), resp.url)

    def test_any_student_can_download(self):
        note = self.create_note(self.alice)
        self.login(self.bob)
        resp = self.client.get(reverse("materials:note_download", args=[note.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertIn('attachment; filename="linear-algebra-basics.pdf"', resp["Content-Disposition"])
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(b"".join(resp.streaming_content), pdf_bytes())
        note.refresh_from_db()
        self.assertEqual(note.download_count, 1)

    def test_missing_file_gives_404(self):
        note = self.create_note(self.alice)
        note.pdf.storage.delete(note.pdf.name)
        self.login(self.bob)
        self.assertEqual(self.client.get(reverse("materials:note_download", args=[note.pk])).status_code, 404)

    def test_media_folder_is_not_publicly_served(self):
        note = self.create_note(self.alice)
        self.assertEqual(self.client.get("/media/" + note.pdf.name).status_code, 404)


class BrowseAndSearchTests(StudyShareTestCase):
    def setUp(self):
        self.algebra = self.create_note(self.alice, "Linear Algebra Basics", "mathematics", 1)
        self.circuits = self.create_note(self.bob, "Digital Circuits", "electronics", 3)
        self.sorting = self.create_note(self.bob, "Sorting Algorithms", "computer-science", 3)

    def results(self, **params):
        resp = self.client.get(reverse("materials:note_list"), params)
        self.assertEqual(resp.status_code, 200)
        return {n.pk for n in resp.context["page"].object_list}

    def test_browse_is_public(self):
        self.assertEqual(self.results(), {self.algebra.pk, self.circuits.pk, self.sorting.pk})
        self.assertEqual(self.client.get(reverse("materials:home")).status_code, 200)
        self.assertEqual(self.client.get(self.algebra.get_absolute_url()).status_code, 200)

    def test_search_by_title(self):
        self.assertEqual(self.results(q="algebra"), {self.algebra.pk})
        self.assertEqual(self.results(q="CIRCUITS"), {self.circuits.pk})

    def test_search_by_subject(self):
        self.assertEqual(self.results(q="Electronics"), {self.circuits.pk})
        self.assertEqual(self.results(q="computer science"), {self.sorting.pk})
        self.assertEqual(self.results(q="math"), {self.algebra.pk})
        self.assertEqual(self.results(q="no-such-thing"), set())

    def test_subject_and_semester_filters(self):
        self.assertEqual(self.results(subject="electronics"), {self.circuits.pk})
        self.assertEqual(self.results(semester="3"), {self.circuits.pk, self.sorting.pk})
        self.assertEqual(self.results(q="sorting", semester="3"), {self.sorting.pk})
        # Unknown values are ignored instead of erroring.
        self.assertEqual(len(self.results(subject="bogus", semester="99")), 3)

    def test_home_subject_cards_count_notes(self):
        resp = self.client.get(reverse("materials:home"))
        counts = {s["key"]: s["count"] for s in resp.context["subjects"]}
        self.assertEqual(counts["electronics"], 1)
        self.assertEqual(counts["history"], 0)

    def test_my_notes_shows_only_own_uploads(self):
        self.login(self.bob)
        resp = self.client.get(reverse("materials:my_notes"))
        self.assertEqual({n.pk for n in resp.context["notes"]}, {self.circuits.pk, self.sorting.pk})


class OwnershipTests(StudyShareTestCase):
    def setUp(self):
        self.note = self.create_note(self.alice)
        self.path = Path(TEMP_MEDIA) / self.note.pdf.name

    def test_owner_can_delete_and_file_is_removed(self):
        self.login(self.alice)
        url = reverse("materials:note_delete", args=[self.note.pk])
        self.assertEqual(self.client.get(url).status_code, 200)  # confirmation page
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())
        resp = self.client.post(url)
        self.assertRedirects(resp, reverse("materials:my_notes"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())
        self.assertFalse(self.path.exists())

    def test_other_student_cannot_delete(self):
        self.login(self.bob)
        url = reverse("materials:note_delete", args=[self.note.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())
        self.assertTrue(self.path.exists())

    def test_anonymous_cannot_delete(self):
        resp = self.client.post(reverse("materials:note_delete", args=[self.note.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_only_owner_can_edit(self):
        url = reverse("materials:note_edit", args=[self.note.pk])
        data = {"title": "Hijacked", "subject": "history", "semester": 8, "description": ""}
        self.login(self.bob)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Linear Algebra Basics")

        self.client.logout()
        self.login(self.alice)
        resp = self.client.post(url, {"title": "Linear Algebra — Revised", "subject": "mathematics",
                                      "semester": 2, "description": "Updated"})
        self.assertRedirects(resp, self.note.get_absolute_url())
        self.note.refresh_from_db()
        self.assertEqual((self.note.title, self.note.semester), ("Linear Algebra — Revised", 2))

    def test_detail_shows_owner_controls_only_to_owner(self):
        delete_url = reverse("materials:note_delete", args=[self.note.pk])
        self.login(self.bob)
        self.assertNotContains(self.client.get(self.note.get_absolute_url()), delete_url)
        self.client.logout()
        self.login(self.alice)
        self.assertContains(self.client.get(self.note.get_absolute_url()), delete_url)

    def test_forms_are_csrf_protected(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.login(username="alice", password=PASSWORD)
        resp = client.post(reverse("materials:note_delete", args=[self.note.pk]))
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())


class SampleNotesTests(StudyShareTestCase):
    def test_load_sample_notes_is_idempotent(self):
        call_command("load_sample_notes", stdout=io.StringIO())
        self.assertEqual(Note.objects.count(), 6)
        call_command("load_sample_notes", stdout=io.StringIO())
        self.assertEqual(Note.objects.count(), 6)
        demo = User.objects.get(username="studyshare_demo")
        self.assertFalse(demo.has_usable_password())
        for note in Note.objects.all():
            with note.pdf.open("rb") as fh:
                self.assertTrue(fh.read(5) == b"%PDF-")

    def test_sample_pdfs_ship_with_project(self):
        files = sorted((settings.BASE_DIR / "sample_pdfs").glob("*.pdf"))
        self.assertEqual(len(files), 6)
        for f in files:
            self.assertLess(f.stat().st_size, 10 * 1024)  # small demo files
            validate_pdf(SimpleUploadedFile(f.name, f.read_bytes(), content_type="application/pdf"))
