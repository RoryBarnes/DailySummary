"""
Configuration loader for the daily summary system
"""

import json
import os
from pathlib import Path
from typing import List, Dict, Any
from dotenv import load_dotenv


class Config:
    """Main configuration class"""

    def __init__(self, config_path: str = "config.json",
                 base_dir: str = "."):
        """
        Load and validate all configuration

        Args:
            config_path: Path to config.json
            base_dir: Base directory for relative paths
        """
        self.base_dir = Path(base_dir)
        self.config_path = self.base_dir / config_path

        # Load environment variables
        load_dotenv(self.base_dir / ".env")

        # Load JSON configuration
        self.config = self.load_json_config()

        # Load text files
        self.research_interests = self.load_research_interests()
        self.arxiv_categories = self.load_arxiv_categories()

        # Validate configuration
        self.validate_config()

    def load_json_config(self) -> Dict[str, Any]:
        """Load config.json file"""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")

        with open(self.config_path, 'r') as f:
            return json.load(f)

    def load_research_interests(self) -> str:
        """Load research interests from text file"""
        interests_path = self.base_dir / "research_interests.txt"

        if not interests_path.exists():
            raise FileNotFoundError(f"Research interests file not found: {interests_path}")

        with open(interests_path, 'r') as f:
            return f.read().strip()

    def load_arxiv_categories(self) -> List[str]:
        """Load arXiv categories from journals.txt"""
        journals_path = self.base_dir / "journals.txt"

        if not journals_path.exists():
            # Fall back to config.json
            return self.config.get("arxiv", {}).get("categories", [])

        with open(journals_path, 'r') as f:
            categories = [line.strip() for line in f if line.strip()]
            return categories

    def validate_config(self) -> bool:
        """Validate all configuration settings"""
        # Check required sections
        required_sections = ["arxiv", "claude", "output", "email", "cache"]
        for section in required_sections:
            if section not in self.config:
                raise ValueError(f"Missing required config section: {section}")

        # Validate Anthropic API key
        if not self.anthropic_api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY environment variable not set. "
                "Please set it in .env file or environment."
            )

        # Validate arXiv categories
        if not self.arxiv_categories:
            raise ValueError("No arXiv categories specified")

        # Validate directories exist
        for dir_name in ["cache", "output", "logs"]:
            dir_path = self.base_dir / dir_name
            dir_path.mkdir(parents=True, exist_ok=True)

        return True

    # API Keys and credentials
    @property
    def anthropic_api_key(self) -> str:
        """Get Anthropic API key from environment"""
        return os.getenv("ANTHROPIC_API_KEY", "")

    # arXiv configuration
    @property
    def arxiv_rate_limit(self) -> float:
        """Get arXiv rate limit in seconds"""
        return self.config["arxiv"].get("rate_limit_seconds", 3.0)

    # Claude configuration
    @property
    def claude_model(self) -> str:
        """Get Claude model name"""
        return self.config["claude"].get("model", "claude-opus-4-5-20251101")

    @property
    def claude_temperature(self) -> float:
        """Get Claude temperature setting"""
        return self.config["claude"].get("temperature", 0.3)

    @property
    def claude_max_concurrent(self) -> int:
        """Get max concurrent Claude sessions"""
        return self.config["claude"].get("max_concurrent_sessions", 5)

    @property
    def stage1_threshold(self) -> float:
        """Get relevance threshold for Stage 1"""
        return self.config["claude"].get("stage1_threshold", 7.0)

    @property
    def max_tokens_abstract(self) -> int:
        """Get max tokens for abstract analysis"""
        return self.config["claude"].get("max_tokens_abstract", 1000)

    @property
    def max_tokens_full_paper(self) -> int:
        """Get max tokens for full paper analysis"""
        return self.config["claude"].get("max_tokens_full_paper", 4000)

    # Output configuration
    @property
    def top_papers_count(self) -> int:
        """Get number of top papers to include"""
        return self.config["output"].get("top_papers_count", 10)

    @property
    def max_pdf_pages(self) -> int:
        """Get maximum PDF pages"""
        return self.config["output"].get("max_pdf_pages", 10)

    @property
    def include_figures(self) -> bool:
        """Whether to include figures"""
        return self.config["output"].get("include_figures", True)

    @property
    def output_dir(self) -> Path:
        """Get output directory path"""
        output_dir = self.base_dir / self.config["output"].get("output_dir", "./output")
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir

    # Email configuration
    @property
    def email_to(self) -> str:
        """Get recipient email address"""
        return self.config["email"]["to_address"]

    @property
    def mail_command(self) -> str:
        """Get mail command to use (mutt or mail)"""
        return self.config["email"].get("mail_command", "mutt")

    # Cache configuration
    @property
    def cache_enabled(self) -> bool:
        """Whether caching is enabled"""
        return self.config["cache"].get("enabled", True)

    @property
    def cache_dir(self) -> Path:
        """Get cache directory path"""
        cache_dir = self.base_dir / self.config["cache"].get("cache_dir", "./cache")
        cache_dir.mkdir(parents=True, exist_ok=True)
        return cache_dir

    @property
    def cache_expiry_days(self) -> int:
        """Get cache expiry in days"""
        return self.config["cache"].get("expiry_days", 7)

    # Logging configuration
    @property
    def log_dir(self) -> Path:
        """Get log directory path"""
        log_dir = self.base_dir / self.config.get("logging", {}).get("log_dir", "./logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        return log_dir

    @property
    def log_level(self) -> str:
        """Get logging level"""
        return self.config.get("logging", {}).get("log_level", "INFO")
