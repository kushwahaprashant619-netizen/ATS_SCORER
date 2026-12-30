
import io
import logging

from weasyprint import HTML
from pypdf import PdfReader, PdfWriter

logger = logging.getLogger("ats_resume_scorer")


def generate_combined_pdf(html_docs: dict[str, str]) -> bytes:
    """
    Generate individual PDFs from HTML documents
    and merge them into one combined PDF.
    """

    if not html_docs:
        raise ValueError("No HTML documents provided for PDF generation.")

    writer = PdfWriter()

    try:
        for name, html_str in html_docs.items():

            logger.info("Generating PDF for: %s", name)

            # Convert HTML into PDF bytes
            pdf_bytes = HTML(string=html_str).write_pdf()

            # Read generated PDF
            pdf_reader = PdfReader(io.BytesIO(pdf_bytes))

            # Append pages to combined PDF
            writer.append(pdf_reader)

        # Write combined PDF into memory
        output = io.BytesIO()
        writer.write(output)

        logger.info("Combined PDF generated successfully.")

        return output.getvalue()

    except Exception:
        logger.exception("Failed to generate combined PDF.")
        raise

    finally:
        writer.close()
