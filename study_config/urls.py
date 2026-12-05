from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("materials.urls")),
]
# Media files are intentionally not exposed under /media/; see materials.views.note_download.
