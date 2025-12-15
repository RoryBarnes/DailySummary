"""
PDF download and figure extraction using PyMuPDF
"""

import logging
from pathlib import Path
from typing import Optional, Tuple
import fitz  # PyMuPDF


class PDFProcessor:
    """Handles PDF downloading and figure extraction"""

    # Claude's PDF limits
    MAX_PAGES = 100
    MAX_SIZE_MB = 32

    def __init__(self, output_dir: Path):
        """
        Initialize PDF processor

        Args:
            output_dir: Directory for PDFs and extracted figures
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("daily_summary")

    def extract_figure(self, pdf_path: Path, page_number: int,
                      output_path: Path) -> Optional[Path]:
        """
        Extract figure from specific page as image

        Args:
            pdf_path: Path to PDF file
            page_number: Page number (1-indexed)
            output_path: Where to save the extracted figure

        Returns:
            Path to extracted figure, or None if failed
        """
        try:
            doc = fitz.open(pdf_path)

            if page_number < 1 or page_number > len(doc):
                self.logger.error(
                    f"Invalid page number {page_number} for PDF with {len(doc)} pages"
                )
                return None

            # Get page (0-indexed)
            page = doc[page_number - 1]

            # Render at high resolution (2x zoom)
            mat = fitz.Matrix(2.0, 2.0)
            pix = page.get_pixmap(matrix=mat)

            # Save as PNG
            pix.save(str(output_path))
            doc.close()

            self.logger.info(f"Extracted figure from page {page_number}: {output_path}")
            return output_path

        except Exception as e:
            self.logger.error(f"Failed to extract figure from {pdf_path}: {e}")
            return None

    def get_pdf_page_count(self, pdf_path: Path) -> int:
        """
        Get total pages in PDF

        Args:
            pdf_path: Path to PDF file

        Returns:
            Number of pages
        """
        try:
            doc = fitz.open(pdf_path)
            count = len(doc)
            doc.close()
            return count
        except Exception as e:
            self.logger.error(f"Failed to get page count for {pdf_path}: {e}")
            return 0

    def get_pdf_size_mb(self, pdf_path: Path) -> float:
        """
        Get file size in MB

        Args:
            pdf_path: Path to PDF file

        Returns:
            Size in megabytes
        """
        try:
            size_bytes = pdf_path.stat().st_size
            return size_bytes / (1024 * 1024)
        except Exception as e:
            self.logger.error(f"Failed to get size for {pdf_path}: {e}")
            return 0.0

    def validate_pdf_for_claude(self, pdf_path: Path) -> Tuple[bool, str]:
        """
        Check if PDF meets Claude's limits

        Args:
            pdf_path: Path to PDF file

        Returns:
            Tuple of (is_valid, message)
        """
        page_count = self.get_pdf_page_count(pdf_path)
        size_mb = self.get_pdf_size_mb(pdf_path)

        if page_count > self.MAX_PAGES:
            return False, f"PDF exceeds {self.MAX_PAGES} page limit ({page_count} pages)"

        if size_mb > self.MAX_SIZE_MB:
            return False, f"PDF exceeds {self.MAX_SIZE_MB}MB size limit ({size_mb:.1f}MB)"

        return True, "PDF is valid"

    def extract_text_from_page(self, pdf_path: Path, page_number: int) -> Optional[str]:
        """
        Extract text from a specific page

        Args:
            pdf_path: Path to PDF file
            page_number: Page number (1-indexed)

        Returns:
            Extracted text or None if failed
        """
        try:
            doc = fitz.open(pdf_path)

            if page_number < 1 or page_number > len(doc):
                return None

            page = doc[page_number - 1]
            text = page.get_text()
            doc.close()

            return text

        except Exception as e:
            self.logger.error(f"Failed to extract text from {pdf_path}: {e}")
            return None
