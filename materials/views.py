from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.template.defaultfilters import filesizeformat
from django.views.decorators.http import require_http_methods

from .forms import NoteEditForm, NoteUploadForm, StudentRegistrationForm
from .models import SEMESTER_CHOICES, SUBJECT_CHOICES, SUBJECT_GLYPHS, SUBJECT_LABELS, Note
from .validators import max_upload_bytes

# Allow a little room for the form fields that travel with the file.
UPLOAD_REQUEST_OVERHEAD = 512 * 1024


def _get_owned_note(request, pk):
    """Return the note only if the signed-in student uploaded it."""
    note = get_object_or_404(Note, pk=pk)
    if not note.is_owned_by(request.user):
        raise PermissionDenied("You can only change notes you uploaded.")
    return note


def _search(queryset, query):
    """Match the title, or the subject's key or display name."""
    if not query:
        return queryset
    q_lower = query.lower()
    subject_keys = [k for k, label in SUBJECT_CHOICES if q_lower in label.lower() or q_lower in k]
    return queryset.filter(Q(title__icontains=query) | Q(subject__in=subject_keys))


# --- Public pages ----------------------------------------------------------------

def home(request):
    counts = dict(Note.objects.values_list("subject").annotate(n=Count("id")))
    subjects = [
        {"key": key, "label": label, "glyph": SUBJECT_GLYPHS.get(key, "✦"), "count": counts.get(key, 0)}
        for key, label in SUBJECT_CHOICES
    ]
    # Subjects with notes first, then alphabetical.
    subjects.sort(key=lambda s: (s["count"] == 0, s["label"]))
    context = {
        "subjects": subjects,
        "recent": Note.objects.select_related("uploaded_by")[:6],
        "total_notes": Note.objects.count(),
    }
    return render(request, "materials/home.html", context)


def note_list(request):
    query = request.GET.get("q", "").strip()[:100]
    subject = request.GET.get("subject", "")
    semester = request.GET.get("semester", "")

    notes = _search(Note.objects.select_related("uploaded_by"), query)
    if subject in SUBJECT_LABELS:
        notes = notes.filter(subject=subject)
    else:
        subject = ""
    if semester.isdigit() and 1 <= int(semester) <= 8:
        notes = notes.filter(semester=int(semester))
    else:
        semester = ""

    page = Paginator(notes, 15).get_page(request.GET.get("page"))
    context = {
        "page": page,
        "query": query,
        "subject": subject,
        "subject_label": SUBJECT_LABELS.get(subject, ""),
        "semester": semester,
        "subjects": SUBJECT_CHOICES,
        "semesters": SEMESTER_CHOICES,
        "filtered": bool(query or subject or semester),
    }
    return render(request, "materials/note_list.html", context)


def note_detail(request, pk):
    note = get_object_or_404(Note.objects.select_related("uploaded_by"), pk=pk)
    return render(request, "materials/note_detail.html", {
        "note": note, "is_owner": note.is_owned_by(request.user),
    })


@login_required
def note_download(request, pk):
    note = get_object_or_404(Note, pk=pk)
    storage = note.pdf.storage
    if not note.pdf.name or not storage.exists(note.pdf.name):
        raise Http404("This file is no longer available.")
    Note.objects.filter(pk=note.pk).update(download_count=F("download_count") + 1)
    response = FileResponse(
        storage.open(note.pdf.name, "rb"),
        as_attachment=True,
        filename=note.download_filename(),
        content_type="application/pdf",
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response


# --- Accounts --------------------------------------------------------------------

def register(request):
    if request.user.is_authenticated:
        return redirect("materials:home")
    form = StudentRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, f"Welcome to StudyShare, {user.first_name or user.username}!")
        return redirect("materials:home")
    return render(request, "registration/register.html", {"form": form})


# --- Student-only pages -------------------------------------------------------------

@login_required
def note_upload(request):
    if request.method == "POST":
        try:
            content_length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            content_length = 0
        limit = max_upload_bytes()
        if content_length > limit + UPLOAD_REQUEST_OVERHEAD:
            # Refuse before Django reads the oversized body into a temp file.
            form = NoteUploadForm()
            messages.error(
                request,
                f"That upload is too large. PDFs can be at most {filesizeformat(limit)}.",
            )
            return render(request, "materials/note_upload.html", {"form": form}, status=413)

        form = NoteUploadForm(request.POST, request.FILES)
        if form.is_valid():
            note = form.save(commit=False)
            note.uploaded_by = request.user
            note.save()
            messages.success(request, f"“{note.title}” has been shared.")
            return redirect(note)
    else:
        form = NoteUploadForm()
    return render(request, "materials/note_upload.html", {"form": form})


@login_required
def my_notes(request):
    notes = request.user.notes.all()
    return render(request, "materials/my_notes.html", {"notes": notes})


@login_required
def note_edit(request, pk):
    note = _get_owned_note(request, pk)
    form = NoteEditForm(request.POST or None, instance=note)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your note details have been updated.")
        return redirect(note)
    return render(request, "materials/note_edit.html", {"form": form, "note": note})


@login_required
@require_http_methods(["GET", "POST"])
def note_delete(request, pk):
    note = _get_owned_note(request, pk)
    if request.method == "POST":
        title = note.title
        note.delete()
        messages.success(request, f"“{title}” has been deleted.")
        return redirect("materials:my_notes")
    return render(request, "materials/note_confirm_delete.html", {"note": note})
