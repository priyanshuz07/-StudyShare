from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import SEMESTER_CHOICES, SUBJECT_CHOICES, Note
from .validators import max_upload_bytes, validate_pdf


class StudentRegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=150, required=False, label="Your name")
    email = forms.EmailField(required=False, help_text="Optional.")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "first_name", "email")


class NoteUploadForm(forms.ModelForm):
    pdf = forms.FileField(
        label="PDF file",
        widget=forms.ClearableFileInput(attrs={"accept": "application/pdf,.pdf"}),
    )

    class Meta:
        model = Note
        fields = ["title", "subject", "semester", "description", "pdf"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g. Unit 3 — Laplace Transforms"}),
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "What do these notes cover?"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].choices = [("", "Choose a subject")] + SUBJECT_CHOICES
        self.fields["semester"].choices = [("", "Choose a semester")] + SEMESTER_CHOICES
        limit_mb = max_upload_bytes() // (1024 * 1024)
        self.fields["pdf"].help_text = f"PDF only, up to {limit_mb} MB."
        self.fields["pdf"].widget.attrs["data-max-bytes"] = str(max_upload_bytes())

    def clean_pdf(self):
        upload = self.cleaned_data.get("pdf")
        validate_pdf(upload)
        return upload

    def save(self, commit=True):
        note = super().save(commit=False)
        upload = self.cleaned_data["pdf"]
        note.original_filename = Note.clean_original_name(upload.name)
        note.file_size = upload.size
        if commit:
            note.save()
        return note


class NoteEditForm(forms.ModelForm):
    """Owners may correct the details of a note; the PDF itself is not replaced."""

    class Meta:
        model = Note
        fields = ["title", "subject", "semester", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}
