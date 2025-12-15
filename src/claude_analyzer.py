"""
Claude API analyzer for two-stage paper relevance filtering
"""

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import List, Optional
from pathlib import Path

import anthropic

from .arxiv_client import Paper


@dataclass
class RelevanceScore:
    """Stage 1 relevance analysis result"""
    arxiv_id: str
    relevance: float  # 0-10 scale
    reasoning: str
    key_topics: List[str]
    is_highly_relevant: bool  # True if score >= threshold


@dataclass
class PaperAnalysis:
    """Stage 2 full paper analysis result"""
    arxiv_id: str
    relevance: float
    summary: str  # ~1 page summary
    key_findings: List[str]
    methodology: str
    relevance_to_research: str
    suggested_figure_page: Optional[int]  # Which figure to extract
    one_sentence_summary: str


class ClaudeAnalyzer:
    """Handles all Claude API interactions"""

    ABSTRACT_SCREENING_PROMPT = """You are a research assistant for a planetary habitability researcher.

Research Interests:
{research_interests}

Paper to Analyze:
Title: {title}
Authors: {authors}
Abstract: {abstract}

Task: Evaluate this paper's relevance to the researcher's interests on a scale of 0-10.

Provide your response in the following JSON format:
{{
  "relevance_score": <float 0-10>,
  "reasoning": "<2-3 sentence explanation>",
  "key_topics": ["<topic1>", "<topic2>", ...],
  "is_highly_relevant": <boolean>
}}

Guidelines:
- Score 8-10: Directly addresses core research interests
- Score 5-7: Related but tangential or methodological contribution
- Score 0-4: Minimal or no relevance
- Be conservative but not overly strict
"""

    FULL_PAPER_ANALYSIS_PROMPT = """You are analyzing a research paper in detail for a planetary habitability researcher.

Research Interests:
{research_interests}

Task: Provide a comprehensive analysis of this paper including:
1. A detailed ~1 page summary suitable for a daily digest (300-500 words)
2. Key findings and their significance
3. Methodology overview
4. Direct relevance to the researcher's work
5. The single most important figure (by page number) to include in the digest
6. A one-sentence summary

Format your response as JSON:
{{
  "summary": "<detailed summary, ~300-500 words>",
  "key_findings": ["<finding1>", "<finding2>", ...],
  "methodology": "<brief methodology overview>",
  "relevance_to_research": "<explain specific relevance>",
  "suggested_figure_page": <page number or null>,
  "one_sentence_summary": "<concise summary>",
  "final_relevance_score": <float 0-10>
}}

Focus on scientific rigor and practical insights relevant to planetary habitability research.
"""

    def __init__(self, api_key: str, model: str, temperature: float = 0.3,
                 max_tokens_abstract: int = 1000, max_tokens_full_paper: int = 4000):
        """
        Initialize Anthropic client

        Args:
            api_key: Anthropic API key
            model: Claude model name
            temperature: Temperature for generation
            max_tokens_abstract: Max tokens for abstract analysis
            max_tokens_full_paper: Max tokens for full paper analysis
        """
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens_abstract = max_tokens_abstract
        self.max_tokens_full_paper = max_tokens_full_paper
        self.logger = logging.getLogger("daily_summary")

    async def analyze_abstract(self, paper: Paper, research_interests: str) -> RelevanceScore:
        """
        Stage 1: Analyze abstract for relevance

        Args:
            paper: Paper object with metadata
            research_interests: Researcher's interests

        Returns:
            RelevanceScore object
        """
        prompt = self.ABSTRACT_SCREENING_PROMPT.format(
            research_interests=research_interests,
            title=paper.title,
            authors=", ".join(paper.authors[:5]),  # Limit to first 5 authors
            abstract=paper.abstract
        )

        try:
            # Run in executor to avoid blocking
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens_abstract,
                    temperature=self.temperature,
                    messages=[{"role": "user", "content": prompt}]
                )
            )

            # Parse JSON response
            content = response.content[0].text
            result = json.loads(content)

            return RelevanceScore(
                arxiv_id=paper.arxiv_id,
                relevance=float(result["relevance_score"]),
                reasoning=result["reasoning"],
                key_topics=result["key_topics"],
                is_highly_relevant=result["is_highly_relevant"]
            )

        except Exception as e:
            self.logger.error(f"Failed to analyze abstract for {paper.arxiv_id}: {e}")
            # Return low relevance on failure
            return RelevanceScore(
                arxiv_id=paper.arxiv_id,
                relevance=0.0,
                reasoning=f"Analysis failed: {str(e)}",
                key_topics=[],
                is_highly_relevant=False
            )

    async def analyze_full_paper(self, paper: Paper, pdf_path: Path,
                                research_interests: str) -> Optional[PaperAnalysis]:
        """
        Stage 2: Deep analysis of full PDF

        Args:
            paper: Paper object
            pdf_path: Path to downloaded PDF
            research_interests: Researcher's interests

        Returns:
            PaperAnalysis object or None if failed
        """
        prompt = self.FULL_PAPER_ANALYSIS_PROMPT.format(
            research_interests=research_interests
        )

        try:
            # Read PDF and encode as base64
            import base64
            with open(pdf_path, 'rb') as f:
                pdf_data = base64.standard_b64encode(f.read()).decode("utf-8")

            # Run in executor to avoid blocking
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens_full_paper,
                    temperature=self.temperature,
                    betas=["pdfs-2024-09-25"],  # Enable PDF support
                    messages=[{
                        "role": "user",
                        "content": [
                            {
                                "type": "document",
                                "source": {
                                    "type": "base64",
                                    "media_type": "application/pdf",
                                    "data": pdf_data
                                }
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ]
                    }]
                )
            )

            # Parse JSON response
            content = response.content[0].text
            result = json.loads(content)

            return PaperAnalysis(
                arxiv_id=paper.arxiv_id,
                relevance=float(result["final_relevance_score"]),
                summary=result["summary"],
                key_findings=result["key_findings"],
                methodology=result["methodology"],
                relevance_to_research=result["relevance_to_research"],
                suggested_figure_page=result["suggested_figure_page"],
                one_sentence_summary=result["one_sentence_summary"]
            )

        except Exception as e:
            self.logger.error(f"Failed to analyze PDF for {paper.arxiv_id}: {e}")
            return None

    async def batch_analyze_abstracts(self, papers: List[Paper],
                                     research_interests: str) -> List[RelevanceScore]:
        """
        Process multiple abstracts sequentially (Stage 1)

        Args:
            papers: List of Paper objects
            research_interests: Researcher's interests

        Returns:
            List of RelevanceScore objects
        """
        self.logger.info(f"Analyzing {len(papers)} abstracts...")
        scores = []

        for i, paper in enumerate(papers):
            self.logger.info(f"Analyzing abstract {i+1}/{len(papers)}: {paper.arxiv_id}")

            score = await self.analyze_abstract(paper, research_interests)
            scores.append(score)

            # Log result
            self.logger.info(
                f"  Score: {score.relevance:.1f}/10 - "
                f"{'RELEVANT' if score.is_highly_relevant else 'Not relevant'}"
            )

        return scores

    async def parallel_analyze_papers(self, papers: List[Paper], pdf_paths: List[Path],
                                     research_interests: str,
                                     max_concurrent: int = 5) -> List[PaperAnalysis]:
        """
        Process multiple PDFs in parallel (Stage 2)

        Args:
            papers: List of Paper objects
            pdf_paths: List of PDF file paths
            research_interests: Researcher's interests
            max_concurrent: Maximum concurrent Claude sessions

        Returns:
            List of PaperAnalysis objects (excluding failures)
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def analyze_with_limit(paper: Paper, pdf_path: Path):
            async with semaphore:
                self.logger.info(f"Analyzing full PDF for {paper.arxiv_id}...")
                return await self.analyze_full_paper(paper, pdf_path, research_interests)

        self.logger.info(
            f"Analyzing {len(papers)} PDFs in parallel (max {max_concurrent} concurrent)..."
        )

        tasks = [analyze_with_limit(paper, pdf_path)
                for paper, pdf_path in zip(papers, pdf_paths)]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out None and exceptions
        analyses = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.logger.error(f"Paper {papers[i].arxiv_id} analysis raised exception: {result}")
            elif result is not None:
                analyses.append(result)
                self.logger.info(
                    f"  {result.arxiv_id}: Final score {result.relevance:.1f}/10"
                )

        self.logger.info(f"Successfully analyzed {len(analyses)}/{len(papers)} papers")
        return analyses
