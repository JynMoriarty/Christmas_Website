import os
from tempfile import TemporaryFile

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def require_persistent_storage(data_dir, *, prepare_media=False):
    try:
        if not data_dir.is_dir() or not data_dir.is_mount():
            raise ImproperlyConfigured(f"Le disque persistant est indisponible sur {data_dir}.")

        media = data_dir / "media"
        if prepare_media:
            media.mkdir(exist_ok=True)
        if media.is_symlink() or media.resolve().parent != data_dir.resolve():
            raise ImproperlyConfigured("Le répertoire des médias doit rester sur le disque persistant.")
        for directory in (data_dir, media):
            with TemporaryFile(dir=directory) as probe:
                probe.write(b"storage check")
                probe.flush()

        database = data_dir / "db.sqlite3"
        if database.is_symlink():
            raise ImproperlyConfigured("La base SQLite doit rester sur le disque persistant.")
        if database.exists():
            with database.open("r+b"):
                pass
    except OSError as error:
        raise ImproperlyConfigured(f"Le stockage persistant {data_dir} est inutilisable : {error}") from error


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        if not settings.PRODUCTION:
            raise ImproperlyConfigured("La préparation du disque est réservée à la production.")
        require_persistent_storage(settings.DATA_DIR, prepare_media=True)
    except ImproperlyConfigured as error:
        raise SystemExit(str(error)) from error
