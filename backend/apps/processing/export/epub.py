"""
EPUB generation for processed Farsi documents.
"""

import io
import logging
import uuid

from ebooklib import epub

from apps.files.storage import get_s3_client
from apps.jobs.models import ExportAsset, Job

from django.conf import settings

logger = logging.getLogger(__name__)

RTL_CSS = """
body {
    direction: rtl;
    text-align: right;
    font-family: "Vazir", "B Nazanin", "Tahoma", "Arial", sans-serif;
    line-height: 1.8;
    margin: 1em;
    padding: 0;
}

p {
    direction: rtl;
    text-align: right;
    margin: 0.5em 0;
}

h1, h2, h3, h4, h5, h6 {
    direction: rtl;
    text-align: right;
}
"""


def generate_epub(job_id: str) -> ExportAsset:
    """
    Generate an EPUB file from processed page results.

    Args:
        job_id: UUID string of the job.

    Returns:
        The created ExportAsset record.
    """
    job = Job.objects.get(id=job_id)
    pages = job.pages.filter(status="succeeded").order_by("page_number")

    # Create EPUB book
    book = epub.EpubBook()

    # Set metadata
    book_id = str(uuid.uuid4())
    book.set_identifier(book_id)
    book.set_title(job.file.original_filename or "Farsi Document")
    book.set_language("fa")
    book.set_direction("rtl")

    # Add CSS
    style = epub.EpubItem(
        uid="style_rtl",
        file_name="style/rtl.css",
        media_type="text/css",
        content=RTL_CSS.encode("utf-8"),
    )
    book.add_item(style)

    # Create chapters from pages
    chapters = []
    spine = ["nav"]

    for page in pages:
        text = page.cleaned_text or page.normalized_text or page.raw_text or ""

        # Convert plain text to HTML paragraphs
        if text.strip():
            paragraphs = text.split("\n\n")
            html_paragraphs = "\n".join(
                f"<p>{_escape_html(p.strip())}</p>" for p in paragraphs if p.strip()
            )
        else:
            html_paragraphs = "<p></p>"

        chapter = epub.EpubHtml(
            title=f"Page {page.page_number}",
            file_name=f"page_{page.page_number:04d}.xhtml",
            lang="fa",
        )
        chapter.content = (
            f'<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="fa" lang="fa" dir="rtl">'
            f"<head><title>Page {page.page_number}</title></head>"
            f"<body>{html_paragraphs}</body></html>"
        ).encode("utf-8")
        chapter.add_item(style)

        book.add_item(chapter)
        chapters.append(chapter)
        spine.append(chapter)

    # Define table of contents
    book.toc = chapters

    # Add navigation files
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    # Set spine
    book.spine = spine

    # Write EPUB to bytes
    epub_buffer = io.BytesIO()
    epub.write_epub(epub_buffer, book, {})
    epub_bytes = epub_buffer.getvalue()

    # Upload to S3
    storage_key = f"exports/{job.user_id}/{job.id}/output.epub"

    client = get_s3_client()
    client.put_object(
        Bucket=settings.S3_BUCKET_NAME,
        Key=storage_key,
        Body=epub_bytes,
        ContentType="application/epub+zip",
    )

    # Create ExportAsset record
    export = ExportAsset.objects.create(
        job=job,
        format="epub",
        storage_key=storage_key,
        size_bytes=len(epub_bytes),
    )

    logger.info(
        "Generated EPUB for job %s: %d bytes, %d pages",
        job_id,
        len(epub_bytes),
        len(chapters),
    )

    return export


def _escape_html(text: str) -> str:
    """Escape HTML special characters."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
