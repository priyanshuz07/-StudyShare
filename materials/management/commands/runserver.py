"""StudyShare's runserver: defaults to http://127.0.0.1:8006/ (static files still served)."""

from django.contrib.staticfiles.management.commands.runserver import (
    Command as StaticRunserverCommand,
)


class Command(StaticRunserverCommand):
    default_addr = "127.0.0.1"
    default_port = "8006"
