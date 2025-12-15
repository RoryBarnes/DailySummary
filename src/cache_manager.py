"""
Cache manager for preventing reprocessing of papers
"""

import sqlite3
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict


class CacheManager:
    """Manages SQLite cache for processed papers"""

    def __init__(self, cache_dir: Path, expiry_days: int = 7):
        """
        Initialize cache with SQLite database

        Args:
            cache_dir: Directory for cache database
            expiry_days: Days before cache entries expire
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.db_path = self.cache_dir / "processed_papers.db"
        self.expiry_days = expiry_days
        self.logger = logging.getLogger("daily_summary")

        self._init_database()

    def _init_database(self):
        """Initialize database schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS processed_papers (
                arxiv_id TEXT PRIMARY KEY,
                processed_date TEXT NOT NULL,
                relevance_score REAL,
                summary TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()
        conn.close()

        self.logger.debug(f"Cache database initialized at {self.db_path}")

    def is_paper_processed(self, arxiv_id: str, date: str = None) -> bool:
        """
        Check if paper already processed today

        Args:
            arxiv_id: arXiv paper ID
            date: Date string (YYYY-MM-DD), defaults to today

        Returns:
            True if paper already processed today
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT 1 FROM processed_papers WHERE arxiv_id = ? AND processed_date = ?",
            (arxiv_id, date)
        )

        result = cursor.fetchone() is not None
        conn.close()

        return result

    def mark_paper_processed(self, arxiv_id: str, relevance_score: float,
                            summary: str = None, date: str = None):
        """
        Store processed paper in cache

        Args:
            arxiv_id: arXiv paper ID
            relevance_score: Relevance score (0-10)
            summary: Paper summary (optional)
            date: Date string (YYYY-MM-DD), defaults to today
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO processed_papers
            (arxiv_id, processed_date, relevance_score, summary, created_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (arxiv_id, date, relevance_score, summary))

        conn.commit()
        conn.close()

        self.logger.debug(f"Cached paper {arxiv_id} with score {relevance_score}")

    def get_cached_analysis(self, arxiv_id: str, date: str = None) -> Optional[Dict]:
        """
        Retrieve cached analysis if available

        Args:
            arxiv_id: arXiv paper ID
            date: Date string (YYYY-MM-DD), defaults to today

        Returns:
            Dict with cached data, or None if not found
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT relevance_score, summary, created_at
            FROM processed_papers
            WHERE arxiv_id = ? AND processed_date = ?
        """, (arxiv_id, date))

        result = cursor.fetchone()
        conn.close()

        if result:
            return {
                "relevance_score": result[0],
                "summary": result[1],
                "created_at": result[2]
            }

        return None

    def cleanup_old_entries(self):
        """Remove entries older than expiry_days"""
        cutoff_date = (datetime.now() - timedelta(days=self.expiry_days)).strftime("%Y-%m-%d")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "DELETE FROM processed_papers WHERE processed_date < ?",
            (cutoff_date,)
        )

        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()

        if deleted_count > 0:
            self.logger.info(f"Cleaned up {deleted_count} old cache entries")

    def get_stats(self) -> Dict:
        """Get cache statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM processed_papers")
        total_count = cursor.fetchone()[0]

        today = datetime.now().strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT COUNT(*) FROM processed_papers WHERE processed_date = ?",
            (today,)
        )
        today_count = cursor.fetchone()[0]

        conn.close()

        return {
            "total_cached": total_count,
            "cached_today": today_count
        }
