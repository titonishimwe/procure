"""Shared file upload and security validators."""

import os
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png', '.doc', '.docx'}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DOCUMENT_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


def validate_image_file(file_obj):
    """Validate uploaded image extension, size, and integrity via Pillow."""
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f'Unsupported image format "{ext}". Allowed formats: JPG, JPEG, PNG, WEBP.'
        )
    if file_obj.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError('Image file size must not exceed 5 MB.')

    # Verify the uploaded bytes actually decode as a valid image
    pos = file_obj.tell() if hasattr(file_obj, 'tell') else None
    try:
        img = Image.open(file_obj)
        img.verify()
    except (UnidentifiedImageError, Exception) as exc:
        raise ValidationError('Uploaded file is not a valid image.') from exc
    finally:
        if pos is not None and hasattr(file_obj, 'seek'):
            file_obj.seek(pos)


def validate_document_file(file_obj):
    """Validate uploaded document extension and size."""
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValidationError(
            f'Unsupported document format "{ext}". Allowed: PDF, JPG, PNG, DOC, DOCX.'
        )
    if file_obj.size > MAX_DOCUMENT_SIZE_BYTES:
        raise ValidationError('Document file size must not exceed 10 MB.')
