#!/usr/bin/env python3
"""
Daily Research Paper Summary Generator
Main orchestrator script
"""

import asyncio
import sys
from datetime import datetime
from pathlib import Path

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent))

from src.config_loader import Config
from src.arxiv_client import ArxivClient
from src.cache_manager import CacheManager
from src.claude_analyzer import ClaudeAnalyzer
from src.pdf_processor import PDFProcessor
from src.latex_generator import LatexGenerator
from src.email_sender import EmailSender
from src.utils import setup_logging, format_error_message


async def main():
    """Main orchestration function"""

    # Get base directory
    base_dir = Path(__file__).parent

    # Initialize logging first
    logger = setup_logging(str(base_dir / "logs"), "INFO")
    logger.info("=" * 60)
    logger.info("Starting Daily Research Digest Generation")
    logger.info("=" * 60)

    try:
        # Load configuration
        logger.info("Loading configuration...")
        config = Config(base_dir=str(base_dir))

        # Initialize cache and cleanup old entries
        cache = CacheManager(config.cache_dir, config.cache_expiry_days)
        cache.cleanup_old_entries()

        cache_stats = cache.get_stats()
        logger.info(
            f"Cache stats: {cache_stats['total_cached']} total, "
            f"{cache_stats['cached_today']} processed today"
        )

        # Initialize clients
        logger.info("Initializing clients...")
        arxiv_client = ArxivClient(
            categories=config.arxiv_categories,
            rate_limit=config.arxiv_rate_limit
        )

        claude = ClaudeAnalyzer(
            api_key=config.anthropic_api_key,
            model=config.claude_model,
            temperature=config.claude_temperature,
            max_tokens_abstract=config.max_tokens_abstract,
            max_tokens_full_paper=config.max_tokens_full_paper
        )

        pdf_processor = PDFProcessor(config.output_dir)
        latex_gen = LatexGenerator(config.output_dir)
        email_sender = EmailSender(config.email_to, config.mail_command)

        # Fetch papers from arXiv
        logger.info("Fetching papers from arXiv...")
        all_papers = await arxiv_client.fetch_daily_papers(hours_back=24)
        logger.info(f"Found {len(all_papers)} total papers")

        if not all_papers:
            logger.warning("No papers found. Exiting.")
            return

        # Filter out cached papers (if enabled)
        if config.cache_enabled:
            today = datetime.now().strftime("%Y-%m-%d")
            uncached_papers = [
                p for p in all_papers
                if not cache.is_paper_processed(p.arxiv_id, today)
            ]
            logger.info(f"Processing {len(uncached_papers)} new papers (rest are cached)")
        else:
            uncached_papers = all_papers

        if not uncached_papers:
            logger.info("All papers already processed today. Nothing to do.")
            return

        # STAGE 1: Abstract screening
        logger.info("=" * 60)
        logger.info("STAGE 1: Analyzing abstracts")
        logger.info("=" * 60)

        relevance_scores = await claude.batch_analyze_abstracts(
            uncached_papers,
            config.research_interests
        )

        # Cache Stage 1 results
        today = datetime.now().strftime("%Y-%m-%d")
        for paper, score in zip(uncached_papers, relevance_scores):
            cache.mark_paper_processed(paper.arxiv_id, score.relevance, date=today)

        # Select papers for Stage 2
        candidate_papers = [
            (uncached_papers[i], relevance_scores[i])
            for i in range(len(uncached_papers))
            if relevance_scores[i].relevance >= config.stage1_threshold
        ]

        logger.info(
            f"Stage 1 complete: {len(candidate_papers)} papers passed threshold "
            f"(>= {config.stage1_threshold})"
        )

        if not candidate_papers:
            logger.warning("No papers passed relevance threshold. No digest to generate.")
            return

        # Download PDFs
        logger.info("=" * 60)
        logger.info("Downloading PDFs")
        logger.info("=" * 60)

        download_tasks = [
            arxiv_client.download_pdf(paper, config.output_dir)
            for paper, _ in candidate_papers
        ]
        pdf_paths = await asyncio.gather(*download_tasks)

        # Validate PDFs
        valid_papers = []
        valid_paths = []

        for (paper, score), pdf_path in zip(candidate_papers, pdf_paths):
            if pdf_path is None:
                logger.warning(f"Failed to download PDF for {paper.arxiv_id}, skipping")
                continue

            is_valid, msg = pdf_processor.validate_pdf_for_claude(pdf_path)
            if is_valid:
                valid_papers.append(paper)
                valid_paths.append(pdf_path)
            else:
                logger.warning(f"Skipping {paper.arxiv_id}: {msg}")

        logger.info(f"{len(valid_papers)} PDFs ready for analysis")

        if not valid_papers:
            logger.error("No valid PDFs to analyze. Exiting.")
            return

        # STAGE 2: Parallel full PDF analysis
        logger.info("=" * 60)
        logger.info("STAGE 2: Analyzing full PDFs in parallel")
        logger.info("=" * 60)

        analyses = await claude.parallel_analyze_papers(
            valid_papers,
            valid_paths,
            config.research_interests,
            max_concurrent=config.claude_max_concurrent
        )

        if not analyses:
            logger.error("No papers successfully analyzed. Exiting.")
            return

        # Sort by final relevance score
        analyses.sort(key=lambda a: a.relevance, reverse=True)

        # Split into top papers and others
        top_papers = analyses[:config.top_papers_count]
        other_papers = analyses[config.top_papers_count:]

        logger.info(
            f"Selected top {len(top_papers)} papers for detailed summaries, "
            f"{len(other_papers)} others for brief listings"
        )

        # Extract figures for top papers
        if config.include_figures:
            logger.info("=" * 60)
            logger.info("Extracting figures")
            logger.info("=" * 60)

            for analysis in top_papers:
                if analysis.suggested_figure_page:
                    paper = next(p for p in valid_papers if p.arxiv_id == analysis.arxiv_id)
                    pdf_path = next(
                        path for path, p in zip(valid_paths, valid_papers)
                        if p.arxiv_id == analysis.arxiv_id
                    )

                    figure_path = config.output_dir / f"{paper.arxiv_id.replace('/', '_')}_fig.png"
                    pdf_processor.extract_figure(
                        pdf_path,
                        analysis.suggested_figure_page,
                        figure_path
                    )
                else:
                    logger.info(f"No figure suggested for {analysis.arxiv_id}")

        # Prepare data for LaTeX generation
        top_paper_data = []
        for analysis in top_papers:
            figure_path = None
            if config.include_figures and analysis.suggested_figure_page:
                arxiv_id_safe = analysis.arxiv_id.replace('/', '_')
                fig_path = config.output_dir / f"{arxiv_id_safe}_fig.png"
                if fig_path.exists():
                    figure_path = fig_path
            top_paper_data.append((analysis, figure_path))

        other_paper_data = [(analysis, None) for analysis in other_papers]

        # Create paper map for LaTeX generation
        paper_map = {p.arxiv_id: p for p in valid_papers}

        # Generate LaTeX and compile PDF
        logger.info("=" * 60)
        logger.info("Generating LaTeX document")
        logger.info("=" * 60)

        date_str = datetime.now().strftime("%Y-%m-%d")
        final_pdf = latex_gen.create_document(
            top_paper_data,
            other_paper_data,
            date_str,
            paper_map
        )

        if not final_pdf:
            logger.error("Failed to generate PDF digest")
            raise Exception("PDF generation failed")

        logger.info(f"PDF digest generated: {final_pdf}")

        # Send email
        logger.info("=" * 60)
        logger.info("Sending email")
        logger.info("=" * 60)

        email_sent = email_sender.send_digest(
            final_pdf,
            date_str,
            len(analyses)
        )

        if email_sent:
            logger.info("Daily digest sent successfully!")
        else:
            logger.warning("Failed to send email, but digest PDF was generated")

        logger.info("=" * 60)
        logger.info("Daily digest generation completed successfully")
        logger.info(f"Summary: {len(all_papers)} papers fetched, "
                   f"{len(analyses)} relevant papers, "
                   f"{len(top_papers)} detailed summaries")
        logger.info("=" * 60)

    except Exception as e:
        error_msg = format_error_message(e)
        logger.error(f"Pipeline failed: {error_msg}")

        # Try to send error notification
        try:
            date_str = datetime.now().strftime("%Y-%m-%d")
            log_file = Path(__file__).parent / "logs" / f"summary_{date_str}.log"

            # Initialize email sender with default config if possible
            try:
                config = Config(base_dir=str(Path(__file__).parent))
                email_sender = EmailSender(config.email_to, config.mail_command)
            except:
                # If config failed, can't send email
                raise

            email_sender.send_error_notification(
                str(e),
                error_msg,
                date_str,
                log_file
            )
            logger.info("Error notification email sent")

        except:
            logger.error("Failed to send error notification email")

        # Re-raise exception
        raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
        sys.exit(0)
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\nFatal error: {e}", file=sys.stderr)
        sys.exit(1)
