import os
import uuid

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP'}


def property_image_path(instance, filename):
    """Store uploads under a random name.

    FIX S5: the client-supplied file name was used as-is, so names could collide
    (silently overwriting or renaming files), contain odd characters, and made
    uploaded files guessable. A random UUID name plus a whitelisted extension
    avoids all three.
    """
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = '.jpg'
    return f'property_images/{uuid.uuid4().hex}{ext}'
