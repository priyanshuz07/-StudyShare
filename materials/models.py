import uuid
from pathlib import Path

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

SUBJECT_CHOICES = [
    ("mathematics", "Mathematics"),
    ("physics", "Physics"),
    ("chemistry", "Chemistry"),
    ("biology", "Biology"),
    ("computer-science", "Computer Science"),
    ("electronics", "Electronics"),
    ("mechanical", "Mechanical Engineering"),
    ("economics", "Economics"),
    ("english", "English"),
    ("history", "History"),
    ("other", "Other"),
]
SUBJECT_LABELS = dict(SUBJECT_CHOICES)

# Small symbol shown on each subject card (plain text glyphs, no icon library).
SUBJECT_GLYPHS = {
    "mathematics": "∑", "physics": "⚛", "chemistry": "⚗", "biology": "❦",
    "computer-science": "</>", "electronics": "Ω", "mechanical": "⚙",
    "economics": "₹", "english": "Aa", "history": "⌛", "other": "✦",
}

SEMESTER_CHOICES = [(n, f"Semester {n}") for n in range(1, 9)]


def note_upload_path(instance, filename):
    """Store each PDF under a random name so uploads never collide or overwrite."""
    return f"notes/{uuid.uuid4().hex}.pdf"


class Note(models.Model):
    title = models.CharField(max_length=160)
    subject = models.CharField(max_length=40, choices=SUBJECT_CHOICES)
    semester = models.PositiveSmallIntegerField(
        choices=SEMESTER_CHOICES, validators=[MinValueValidator(1), MaxValueValidator(8)],
    )
    description = models.TextField(max_length=2000, blank=True)
    pdf = models.FileField(upload_to=note_upload_path)
    original_filename = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    download_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-uploaded_at"]
        indexes = [models.Index(fields=["subject", "semester"])]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("materials:note_detail", args=[self.pk])

    @property
    def subject_label(self):
        return SUBJECT_LABELS.get(self.subject, self.subject)

    @property
    def glyph(self):
        return SUBJECT_GLYPHS.get(self.subject, "✦")

    def download_filename(self):
        """A tidy, safe filename for the browser's Save dialog."""
        stem = slugify(self.title)[:80] or "notes"
        return f"{stem}.pdf"

    def is_owned_by(self, user):
        return user.is_authenticated and user.pk == self.uploaded_by_id

    def delete(self, *args, **kwargs):
        storage, name = self.pdf.storage, self.pdf.name
        result = super().delete(*args, **kwargs)
        if name and storage.exists(name):
            storage.delete(name)
        return result

    @staticmethod
    def clean_original_name(name):
        return Path(name or "").name[:255]
