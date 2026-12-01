from django.db import models
from django.db.models.fields.files import ImageFieldFile
from django.urls import reverse


class AdventImageFile(ImageFieldFile):
    @property
    def url(self):
        self._require_file()
        return reverse(
            "games:day_image",
            args=[self.instance.calendar.year, self.instance.day_number],
        )


class AdventImageField(models.ImageField):
    attr_class = AdventImageFile
