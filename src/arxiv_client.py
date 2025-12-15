"""
arXiv client for fetching papers and PDFs
"""

import arxiv
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import List, Optional
from pathlib import Path

from .utils import RateLimiter


@dataclass
class Paper:
    """Data class for paper metadata"""
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    categories: List[str]
    primary_category: str
    published: datetime
    pdf_url: str
    arxiv_url: str
    updated: datetime


class ArxivClient:
    """Client for interacting with arXiv API"""

    def __init__(self, categories: List[str], rate_limit: float = 3.0):
        """
        Initialize arXiv client with rate limiting

        Args:
            categories: List of arXiv categories to query
            rate_limit: Minimum seconds between requests
        """
        self.categories = categories
        self.rate_limiter = RateLimiter(rate_limit)
        self.logger = logging.getLogger("daily_summary")
        self.client = arxiv.Client()

    async def fetch_daily_papers(self, hours_back: int = 24) -> List[Paper]:
        """
        Fetch papers from last N hours from all categories

        Args:
            hours_back: How many hours back to fetch papers

        Returns:
            List of Paper objects
        """
        cutoff_date = datetime.now() - timedelta(hours=hours_back)
        all_papers = []

        for category in self.categories:
            self.logger.info(f"Fetching papers from {category}...")

            # Wait for rate limit
            await self.rate_limiter.acquire()

            # Create search query
            search = arxiv.Search(
                query=f"cat:{category}",
                max_results=100,
                sort_by=arxiv.SortCriterion.SubmittedDate,
                sort_order=arxiv.SortOrder.Descending
            )

            # Fetch papers
            try:
                results = self.client.results(search)

                for result in results:
                    # Check if paper is recent enough
                    if result.published < cutoff_date:
                        # Papers are sorted by date, so we can break here
                        break

                    paper = Paper(
                        arxiv_id=result.get_short_id(),
                        title=result.title,
                        authors=[author.name for author in result.authors],
                        abstract=result.summary,
                        categories=result.categories,
                        primary_category=result.primary_category,
                        published=result.published,
                        pdf_url=result.pdf_url,
                        arxiv_url=result.entry_id,
                        updated=result.updated
                    )
                    all_papers.append(paper)

                self.logger.info(f"Found {len([p for p in all_papers if category in p.categories])} papers in {category}")

            except Exception as e:
                self.logger.error(f"Error fetching papers from {category}: {e}")
                continue

        # Deduplicate cross-listed papers
        deduplicated = self.deduplicate_papers(all_papers)
        self.logger.info(f"Total papers after deduplication: {len(deduplicated)}")

        return deduplicated

    def deduplicate_papers(self, papers: List[Paper]) -> List[Paper]:
        """
        Remove cross-listed duplicates, keeping papers where primary
        category matches our categories

        Args:
            papers: List of Paper objects

        Returns:
            Deduplicated list of papers
        """
        seen = {}

        for paper in papers:
            if paper.arxiv_id not in seen:
                seen[paper.arxiv_id] = paper
            else:
                # If current paper has primary category in our list, replace
                if paper.primary_category in self.categories:
                    seen[paper.arxiv_id] = paper

        return list(seen.values())

    async def download_pdf(self, paper: Paper, output_dir: Path) -> Optional[Path]:
        """
        Download PDF for a paper

        Args:
            paper: Paper object
            output_dir: Directory to save PDF

        Returns:
            Path to downloaded PDF, or None if failed
        """
        output_path = output_dir / f"{paper.arxiv_id.replace('/', '_')}.pdf"

        # Skip if already downloaded
        if output_path.exists():
            self.logger.debug(f"PDF already exists: {output_path}")
            return output_path

        try:
            # Wait for rate limit
            await self.rate_limiter.acquire()

            # Download using arxiv library
            search = arxiv.Search(id_list=[paper.arxiv_id])
            result = next(self.client.results(search))

            self.logger.info(f"Downloading PDF for {paper.arxiv_id}...")
            result.download_pdf(dirpath=str(output_dir), filename=f"{paper.arxiv_id.replace('/', '_')}.pdf")

            return output_path

        except Exception as e:
            self.logger.error(f"Failed to download PDF for {paper.arxiv_id}: {e}")
            return None
