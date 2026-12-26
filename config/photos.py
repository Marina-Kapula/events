from io import BytesIO
from typing import Any, override

from django import forms
from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 10 * 1024 * 1024
MAX_SIDE = 1024
# A small file can unfold into gigabytes of memory, so the size is read from the header
# before the photo is decoded.
MAX_PIXELS = 25_000_000
FORMATS = ("JPEG", "PNG", "WEBP", "GIF")


class PhotoField(forms.ImageField):
    @override
    def to_python(self, data: File[Any] | None) -> File[Any] | None:
        if data and data.size > MAX_BYTES:
            raise ValidationError("The photo is bigger than 10 MB.", code="too_big")
        photo = super().to_python(data)
        if photo is None:
            return None
        try:
            image = Image.open(photo, formats=FORMATS)
        except UnidentifiedImageError:
            raise ValidationError(
                "Use a JPEG, PNG, WebP or GIF photo.", code="bad_format"
            ) from None
        with image:
            if image.width * image.height > MAX_PIXELS:
                raise ValidationError(
                    "The photo has too many pixels (25 million at most).",
                    code="too_many_pixels",
                )
            # Shrunk before it is turned: turning copies the whole photo.
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            upright = ImageOps.exif_transpose(image)
            output = BytesIO()
            upright.convert("RGB").save(output, format="JPEG", quality=85)
        return ContentFile(output.getvalue(), name="photo.jpg")
