"""Optional Cloudinary storage backend compatible with Django 5 STORAGES."""
import cloudinary.uploader
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class CloudinaryMediaStorage(Storage):
    """Minimal Django Storage wrapper around cloudinary.uploader."""

    def _save(self, name, content):
        result = cloudinary.uploader.upload(
            content,
            folder="kalia_dori",
            public_id=name.rsplit(".", 1)[0],
            overwrite=True,
            resource_type="auto",
        )
        return result.get("secure_url") or result.get("url") or name

    def exists(self, name):
        return False

    def url(self, name):
        if name and (name.startswith("http://") or name.startswith("https://")):
            return name
        return f"/media/{name}"
