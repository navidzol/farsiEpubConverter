import io
import logging
import mimetypes

import fitz  # PyMuPDF

from apps.files.storage import get_s3_client

from django.conf import settings

logger = logging.getLogger(__name__)

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "image/webp",
}


def validate_file(storage_key: str) -> dict:
    """
    Download a file from S3, validate its type, and extract metadata.

    Returns a dict with:
      - mime_type: detected MIME type
      - page_count: number of pages (1 for images)
      - size_bytes: file size
    """
    client = get_s3_client()

    # Download the file into memory
    response = client.get_object(
        Bucket=settings.AWS_STORAGE_BUCKET_NAME,
        Key=storage_key,
    )
    file_bytes = response["Body"].read()
    size_bytes = len(file_bytes)

    # Detect MIME type
    guessed_type, _ = mimetypes.guess_type(storage_key)
    mime_type = guessed_type or "application/octet-stream"

    if mime_type not in ALLOWED_MIME_TYPES:
        raise ValueError(f"Unsupported file type: {mime_type}")

    # Determine page count
    page_count = 1
    if mime_type == "application/pdf":
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            page_count = len(doc)
            doc.close()
        except Exception as exc:
            raise ValueError(f"Failed to read PDF: {exc}") from exc

    logger.info(
        "Validated file %s: mime=%s, pages=%d, size=%d bytes",
        storage_key,
        mime_type,
        page_count,
        size_bytes,
    )

    return {
        "mime_type": mime_type,
        "page_count": page_count,
        "size_bytes": size_bytes,
    }
