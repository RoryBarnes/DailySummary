"""
LaTeX document generation and PDF compilation
"""

import logging
import subprocess
from pathlib import Path
from typing import List, Optional, Dict
from datetime import datetime

from .claude_analyzer import PaperAnalysis
from .arxiv_client import Paper


class LatexGenerator:
    """Generates LaTeX documents and compiles to PDF"""

    def __init__(self, output_dir: Path):
        """
        Initialize LaTeX generator

        Args:
            output_dir: Directory for output files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("daily_summary")

    def escape_latex(self, text: str) -> str:
        """
        Escape special LaTeX characters

        Args:
            text: Text to escape

        Returns:
            Escaped text
        """
        replacements = {
            '&': r'\&',
            '%': r'\%',
            '$': r'\$',
            '#': r'\#',
            '_': r'\_',
            '{': r'\{',
            '}': r'\}',
            '~': r'\textasciitilde{}',
            '^': r'\^{}',
            '\\': r'\textbackslash{}',
        }

        for old, new in replacements.items():
            text = text.replace(old, new)

        return text

    def create_document(self, top_papers: List[tuple], other_papers: List[tuple],
                       date: str, paper_map: Dict[str, Paper]) -> Optional[Path]:
        """
        Create complete LaTeX document

        Args:
            top_papers: List of (PaperAnalysis, figure_path) tuples for detailed summaries
            other_papers: List of (PaperAnalysis, None) tuples for brief listings
            date: Date string for the digest
            paper_map: Dict mapping arxiv_id to Paper object

        Returns:
            Path to compiled PDF, or None if failed
        """
        tex_filename = f"digest_{date}.tex"
        tex_path = self.output_dir / tex_filename
        pdf_path = self.output_dir / f"digest_{date}.pdf"

        # Generate LaTeX content
        latex_content = self._generate_latex(top_papers, other_papers, date, paper_map)

        # Write to file
        with open(tex_path, 'w', encoding='utf-8') as f:
            f.write(latex_content)

        self.logger.info(f"Generated LaTeX file: {tex_path}")

        # Compile to PDF
        compiled_pdf = self.compile_pdf(tex_path)

        if compiled_pdf:
            self.logger.info(f"Successfully compiled PDF: {compiled_pdf}")
            return compiled_pdf
        else:
            self.logger.error("PDF compilation failed")
            return None

    def _generate_latex(self, top_papers: List[tuple], other_papers: List[tuple],
                       date: str, paper_map: Dict[str, Paper]) -> str:
        """Generate complete LaTeX document content"""

        latex = r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=0.75in]{geometry}
\usepackage{graphicx}
\usepackage{hyperref}
\usepackage{enumitem}
\usepackage[utf8]{inputenc}

\title{Daily Exoplanet \& Planetary Habitability Research Digest}
\date{""" + self.escape_latex(date) + r"""}

\begin{document}
\maketitle

"""

        # Add top papers section
        if top_papers:
            latex += r"\section{Top Papers of the Day}" + "\n\n"

            for analysis, figure_path in top_papers:
                paper = paper_map.get(analysis.arxiv_id)
                if not paper:
                    continue

                latex += self._format_paper_section(paper, analysis, figure_path)

        # Add other relevant papers section
        if other_papers:
            latex += r"\section{Other Relevant Papers}" + "\n\n"
            latex += r"\begin{enumerate}[leftmargin=*]" + "\n"

            for analysis, _ in other_papers:
                paper = paper_map.get(analysis.arxiv_id)
                if not paper:
                    continue

                latex += self._format_brief_listing(paper, analysis)

            latex += r"\end{enumerate}" + "\n\n"

        latex += r"\end{document}"

        return latex

    def _format_paper_section(self, paper: Paper, analysis: PaperAnalysis,
                             figure_path: Optional[Path]) -> str:
        """Format a detailed paper section with summary and figure"""

        # Shorten author list if too long
        authors = ", ".join(paper.authors[:10])
        if len(paper.authors) > 10:
            authors += " et al."

        section = r"\subsection{" + self.escape_latex(paper.title) + "}\n\n"

        section += r"\textit{Authors: " + self.escape_latex(authors) + r"} \\" + "\n"
        section += r"\textit{arXiv: \href{" + paper.arxiv_url + "}{" + self.escape_latex(paper.arxiv_id) + r"}} \\" + "\n"
        section += r"\textit{Relevance Score: " + f"{analysis.relevance:.1f}/10" + r"} \\" + "\n\n"

        # Summary
        section += self.escape_latex(analysis.summary) + "\n\n"

        # Key findings
        if analysis.key_findings:
            section += r"\textbf{Key Findings:}" + "\n"
            section += r"\begin{itemize}[noitemsep,topsep=0pt]" + "\n"
            for finding in analysis.key_findings:
                section += r"  \item " + self.escape_latex(finding) + "\n"
            section += r"\end{itemize}" + "\n\n"

        # Figure if available
        if figure_path and figure_path.exists():
            section += r"\begin{figure}[h]" + "\n"
            section += r"  \centering" + "\n"
            section += r"  \includegraphics[width=0.8\textwidth]{" + str(figure_path) + "}\n"
            section += r"  \caption{Key figure from " + self.escape_latex(paper.arxiv_id) + "}\n"
            section += r"\end{figure}" + "\n\n"

        section += r"\vspace{0.3cm}" + "\n\n"

        return section

    def _format_brief_listing(self, paper: Paper, analysis: PaperAnalysis) -> str:
        """Format a brief one-line paper listing"""

        authors = paper.authors[0] if paper.authors else "Unknown"
        if len(paper.authors) > 1:
            authors += " et al."

        listing = r"  \item \textbf{" + self.escape_latex(paper.title) + r"} "
        listing += r"(" + self.escape_latex(authors) + r", "
        listing += r"\href{" + paper.arxiv_url + "}{" + self.escape_latex(paper.arxiv_id) + r"}) - "
        listing += self.escape_latex(analysis.one_sentence_summary)
        listing += r" (Score: " + f"{analysis.relevance:.1f}/10" + r")" + "\n"

        return listing

    def compile_pdf(self, tex_path: Path) -> Optional[Path]:
        """
        Compile LaTeX to PDF using pdflatex

        Args:
            tex_path: Path to .tex file

        Returns:
            Path to compiled PDF, or None if failed
        """
        pdf_path = tex_path.with_suffix('.pdf')

        try:
            # Run pdflatex twice (for references)
            for run in range(2):
                result = subprocess.run(
                    ['pdflatex', '-interaction=nonstopmode',
                     '-output-directory', str(self.output_dir),
                     str(tex_path)],
                    capture_output=True,
                    text=True,
                    timeout=60
                )

                if result.returncode != 0:
                    self.logger.error(f"pdflatex failed (run {run+1}):")
                    self.logger.error(result.stdout)
                    return None

            # Clean up auxiliary files
            for ext in ['.aux', '.log', '.out']:
                aux_file = tex_path.with_suffix(ext)
                if aux_file.exists():
                    aux_file.unlink()

            return pdf_path

        except subprocess.TimeoutExpired:
            self.logger.error("pdflatex compilation timed out")
            return None
        except FileNotFoundError:
            self.logger.error(
                "pdflatex not found. Please install LaTeX (MacTeX on macOS, TeX Live on Linux)"
            )
            return None
        except Exception as e:
            self.logger.error(f"Unexpected error during PDF compilation: {e}")
            return None
