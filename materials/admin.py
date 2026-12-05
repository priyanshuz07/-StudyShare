from django.contrib import admin

from .models import Note


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "semester", "uploaded_by", "uploaded_at", "download_count")
    list_filter = ("subject", "semester")
    search_fields = ("title", "description")
    readonly_fields = ("pdf", "original_filename", "file_size", "uploaded_at", "download_count")
