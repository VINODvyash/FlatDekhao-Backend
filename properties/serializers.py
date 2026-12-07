import os

from rest_framework import serializers

from .models import Property, PropertyImage
from .utils import ALLOWED_IMAGE_EXTENSIONS, ALLOWED_IMAGE_FORMATS

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGE_PIXELS_PER_SIDE = 8000


# FIX W14: this serializer used to be defined three times in a row, and only the
# last definition (without a 'property' field) was ever used.
class PropertyImageSerializer(serializers.ModelSerializer):
    """Read-only shape used inside a property: {id, image}."""

    class Meta:
        model = PropertyImage
        fields = ['id', 'image']


class PropertyImageUploadSerializer(serializers.ModelSerializer):
    """Used by the upload endpoint.

    FIX W6: the upload endpoint reused the nested serializer, which has no
    'property' field, so saving raised IntegrityError (property_id NOT NULL)
    and the API answered 500 for every valid upload.
    """

    class Meta:
        model = PropertyImage
        fields = ['id', 'property', 'image']

    def validate_image(self, value):
        # FIX W12: no size limit -> a single request could fill the disk.
        if value.size > MAX_IMAGE_BYTES:
            raise serializers.ValidationError('Image must be 5 MB or smaller.')

        # FIX S5: only JPEG / PNG / WebP. Checks both the extension and the real
        # decoded format, so "shell.php" or a GIF renamed to .png is refused.
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise serializers.ValidationError('Only .jpg, .jpeg, .png and .webp images are allowed.')

        image = getattr(value, 'image', None)
        if image is not None:
            if image.format not in ALLOWED_IMAGE_FORMATS:
                raise serializers.ValidationError('Only JPEG, PNG and WebP images are allowed.')
            # FIX S5: a tiny file can decode into a gigantic bitmap ("decompression
            # bomb") and exhaust server memory; cap the dimensions.
            width, height = image.size
            if width > MAX_IMAGE_PIXELS_PER_SIDE or height > MAX_IMAGE_PIXELS_PER_SIDE:
                raise serializers.ValidationError(
                    f'Image dimensions must be at most {MAX_IMAGE_PIXELS_PER_SIDE}px per side.'
                )
        return value


class PropertySerializer(serializers.ModelSerializer):
    images = PropertyImageSerializer(many=True, read_only=True)

    class Meta:
        model = Property
        fields = '__all__'
        read_only_fields = ['owner', 'created_at', 'updated_at']

    # FIX W12: negative / zero prices and negative room counts were accepted.
    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError('Price must be greater than zero.')
        return value

    def validate_bedrooms(self, value):
        if value < 0:
            raise serializers.ValidationError('Bedrooms cannot be negative.')
        return value

    def validate_bathrooms(self, value):
        if value < 0:
            raise serializers.ValidationError('Bathrooms cannot be negative.')
        return value
