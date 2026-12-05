"""Load StudyShare's original sample PDFs as demonstration notes.

    python manage.py load_sample_notes

Safe to run more than once: notes that already exist are skipped. The notes are
owned by a "studyshare_demo" account that has no usable password (it cannot
log in), so no student can edit or delete them.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand

from materials.models import Note
from materials.validators import validate_pdf

SAMPLE_NOTES = [
    ("calculus-limits-quick-notes.pdf", "Calculus I — Limits: Quick Notes", "mathematics", 1,
     "Six key ideas about limits, with the standard sin(x)/x limit and a worked practice question."),
    ("newtons-laws-summary.pdf", "Newton's Laws — One-Page Summary", "physics", 1,
     "All three laws of motion in plain words, plus units and a free-body-diagram tip."),
    ("periodic-trends-cheat-sheet.pdf", "Periodic Trends Cheat Sheet", "chemistry", 2,
     "Atomic radius, ionisation energy, electronegativity and metallic character at a glance."),
    ("data-structures-big-o.pdf", "Data Structures and Big-O", "computer-science", 3,
     "Time complexity of arrays, linked lists, hash tables, balanced BSTs and heaps."),
    ("ohms-law-and-circuits.pdf", "Ohm's Law and Simple Circuits", "electronics", 2,
     "Ohm's law, series and parallel resistance, power formulas and a worked example."),
    ("supply-and-demand-basics.pdf", "Supply and Demand Basics", "economics", 1,
     "The laws of supply and demand, equilibrium, curve shifts and price controls."),
]


class Command(BaseCommand):
    help = "Load the sample PDF notes from sample_pdfs/ for demonstration."

    def handle(self, *args, **options):
        User = get_user_model()
        demo, created = User.objects.get_or_create(
            username="studyshare_demo", defaults={"first_name": "StudyShare Samples"},
        )
        if created:
            demo.set_unusable_password()
            demo.save()

        sample_dir = settings.BASE_DIR / "sample_pdfs"
        added = 0
        for filename, title, subject, semester, description in SAMPLE_NOTES:
            if Note.objects.filter(uploaded_by=demo, title=title).exists():
                continue
            path = sample_dir / filename
            if not path.exists():
                self.stderr.write(f"Missing {path} — run: python sample_pdfs/generate_samples.py")
                continue
            with path.open("rb") as fh:
                django_file = File(fh, name=filename)
                validate_pdf(django_file)
                note = Note(
                    title=title, subject=subject, semester=semester, description=description,
                    uploaded_by=demo, original_filename=filename, file_size=path.stat().st_size,
                )
                note.pdf.save(filename, django_file, save=False)
                note.save()
            added += 1
        self.stdout.write(self.style.SUCCESS(f"Loaded {added} sample note(s)."))
