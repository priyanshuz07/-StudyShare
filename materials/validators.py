"""PDF upload validation for StudyShare."""

from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.template.defaultfilters import filesizeformat

PDF_MAGIC = b"%PDF-"
ALLOWED_CONTENT_TYPES = {"application/pdf", "application/x-pdf", "application/octet-stream"}


def max_upload_bytes() -> int:
    return getattr(settings, "STUDYSHARE_MAX_UPLOAD_BYTES", 10 * 1024 * 1024)


def validate_pdf(upload):
    """Accept only real PDF files up to the size limit.

    Checks, in order: the file is not empty, its size, the .pdf extension, the
    browser-reported content type (when present) and the file's own signature
    (%PDF- near the start), so a renamed non-PDF file is refused.
    """
    if upload is None:
        raise ValidationError("Please choose a PDF file.", code="required")

    size = getattr(upload, "size", 0) or 0
    if size == 0:
        raise ValidationError("The file is empty.", code="empty")
    limit = max_upload_bytes()
    if size > limit:
        raise ValidationError(
            f"The file is {filesizeformat(size)}. The maximum size is {filesizeformat(limit)}.",
            code="too_large",
        )

    if Path(upload.name or "").suffix.lower() != ".pdf":
        raise ValidationError("Only .pdf files can be uploaded.", code="bad_extension")

    content_type = getattr(upload, "content_type", None)
    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise ValidationError("This file does not look like a PDF.", code="bad_content_type")

    position = upload.tell() if hasattr(upload, "tell") else 0
    upload.seek(0)
    head = upload.read(1024)
    upload.seek(position)
    if PDF_MAGIC not in head:
        raise ValidationError("This file is not a valid PDF document.", code="bad_signature")
