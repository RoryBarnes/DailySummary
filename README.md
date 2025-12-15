# Daily Research Paper Summary System

Automated system for generating daily PDF digests of relevant research papers from arXiv, using Claude AI for intelligent filtering and summarization.

## Overview

This system:
1. Queries arXiv daily for new papers in astro-ph.EP (Earth and Planetary Astrophysics) and astro-ph.SR (Solar and Stellar Astrophysics)
2. Uses Claude AI to analyze abstracts and filter by relevance to planetary habitability research
3. Performs deep analysis of the most relevant papers, reading full PDFs
4. Generates detailed summaries with key figures
5. Compiles a professional LaTeX-based PDF digest (max 10 pages)
6. Emails the digest automatically

## Features

- **Two-stage AI filtering**: Fast abstract screening followed by deep PDF analysis
- **Parallel processing**: Analyzes multiple papers concurrently for efficiency
- **Intelligent caching**: Avoids reprocessing papers on reruns
- **Figure extraction**: Automatically includes the most important figure from each paper
- **Professional output**: LaTeX-generated PDF with proper formatting
- **Simple email delivery**: Uses system mail command (no SMTP configuration needed)
- **Cross-platform**: Works on macOS and Linux

## Installation

### Prerequisites

1. **Python 3.10 or higher**
   ```bash
   python3 --version
   ```

2. **LaTeX distribution**
   - macOS: Install MacTeX
     ```bash
     brew install --cask mactex
     ```
   - Linux: Install TeX Live
     ```bash
     sudo apt-get install texlive-full  # Ubuntu/Debian
     sudo yum install texlive-scheme-full  # RHEL/CentOS
     ```

3. **Mail command** (usually pre-installed)
   - Test with: `which mutt` or `which mail`
   - Install mutt if needed:
     ```bash
     brew install mutt  # macOS
     sudo apt-get install mutt  # Ubuntu/Debian
     ```

### Setup

1. **Clone or download this repository**

2. **Install Python dependencies**
   ```bash
   cd /Users/rory/src/DailySummary
   pip install -r requirements.txt
   ```

3. **Create environment file**
   ```bash
   cat > .env << EOF
   ANTHROPIC_API_KEY=your-api-key-here
   EOF
   ```

4. **Get your Anthropic API key**
   - Go to https://console.anthropic.com/
   - Sign up or log in
   - Navigate to API Keys section
   - Create a new API key
   - Copy the key and paste it in `.env` file

5. **Test your mail setup**
   ```bash
   echo "Test message" | mutt -s "Test" rkb9@uw.edu
   # Or with mail command:
   echo "Test message" | mail -s "Test" rkb9@uw.edu
   ```

## Configuration

### config.json

Main configuration file with all system settings:

- **arxiv.categories**: List of arXiv categories to monitor
- **arxiv.rate_limit_seconds**: Delay between arXiv API calls (default: 3)
- **claude.model**: Claude model to use (default: claude-opus-4-5-20251101)
- **claude.stage1_threshold**: Relevance score threshold for Stage 2 analysis (default: 7.0)
- **claude.max_concurrent_sessions**: Max parallel PDF analyses (default: 5)
- **output.top_papers_count**: Number of detailed summaries (default: 10)
- **email.to_address**: Recipient email address
- **email.mail_command**: Mail program to use ("mutt" or "mail")

### research_interests.txt

Description of your research interests. The AI uses this to determine paper relevance.
Edit this file to match your specific research focus.

### journals.txt

arXiv categories to monitor, one per line. Current setup:
```
astro-ph.EP
astro-ph.SR
```

Add more categories as needed (e.g., astro-ph.GA, physics.ao-ph).

## Usage

### Manual Execution

Run the script manually:
```bash
cd /Users/rory/src/DailySummary
python3 summary.py
```

The script will:
1. Fetch papers from the last 24 hours
2. Analyze abstracts
3. Download and analyze full PDFs for relevant papers
4. Generate LaTeX PDF
5. Email the digest to rkb9@uw.edu

### Automated Daily Execution

Set up a cron job to run automatically:

1. Edit your crontab:
   ```bash
   crontab -e
   ```

2. Add a line to run daily at your preferred time:
   ```bash
   # Run at 8:00 AM every day
   0 8 * * * cd /Users/rory/src/DailySummary && /usr/bin/python3 summary.py >> logs/cron.log 2>&1

   # Run at midnight
   0 0 * * * cd /Users/rory/src/DailySummary && /usr/bin/python3 summary.py >> logs/cron.log 2>&1
   ```

3. Save and exit

**macOS Note**: You may need to grant cron Full Disk Access:
- System Preferences > Security & Privacy > Privacy > Full Disk Access
- Add `/usr/sbin/cron`

### Cron Time Examples

```bash
# Minute Hour Day Month DayOfWeek

0 8 * * *        # 8:00 AM daily
0 0 * * *        # Midnight daily
30 7 * * 1-5     # 7:30 AM Monday-Friday
0 9 * * 1        # 9:00 AM every Monday
```

## Output

The system generates:

- **Digest PDF**: `output/digest_YYYY-MM-DD.pdf`
  - Top 10 papers with ~1 page summaries and figures
  - Additional relevant papers with one-sentence summaries
  - Clickable arXiv links

- **Logs**: `logs/summary_YYYY-MM-DD.log`
  - Detailed execution logs
  - Error messages and stack traces

- **Cache**: `cache/processed_papers.db`
  - SQLite database of processed papers
  - Prevents reprocessing on reruns

## Cost Estimates

Using Claude Opus 4.5 (as of January 2025):

- **Daily cost**: ~$8.50/day (~$250/month)
  - Stage 1 (50 abstracts): ~$0.53
  - Stage 2 (15 PDFs): ~$7.88

**Cost optimization options**:

1. Use Claude Sonnet 3.5 instead (change in config.json):
   - ~$3.50/day (~$105/month)
   - Still excellent quality, 60% cheaper

2. Increase Stage 1 threshold to 8.0:
   - Reduces papers going to Stage 2
   - Fewer but more relevant summaries

3. Reduce max PDFs analyzed:
   - Set `top_papers_count: 5` in config.json

## Troubleshooting

### "ANTHROPIC_API_KEY not set"
- Check that `.env` file exists and contains your API key
- Make sure there are no spaces around the `=` sign
- Verify the key starts with `sk-ant-`

### "pdflatex not found"
- Install LaTeX distribution (MacTeX or TeX Live)
- Ensure `pdflatex` is in your PATH: `which pdflatex`

### "mutt command not found"
- Change `mail_command` to `"mail"` in config.json
- Or install mutt: `brew install mutt` (macOS) or `apt-get install mutt` (Linux)

### Email not sending
- Test your mail setup: `echo "test" | mutt -s "Test" your-email@domain.com`
- Check that your system mail is configured
- Try switching between `"mutt"` and `"mail"` in config.json

### No papers found
- Check that arXiv categories are correct in config.json
- Verify network connection
- Check logs for API errors

### Papers not relevant enough
- Edit research_interests.txt to be more specific
- Lower the stage1_threshold in config.json (try 6.0)
- Check logs to see what scores papers are getting

### Too many API errors
- Check your Anthropic API key is valid
- Verify you have sufficient API credits
- Check logs for specific error messages

## File Structure

```
/Users/rory/src/DailySummary/
├── summary.py                 # Main orchestrator
├── config.json               # Configuration
├── research_interests.txt    # Research focus
├── journals.txt              # arXiv categories
├── .env                      # API keys (not in git)
├── .gitignore
├── requirements.txt
├── README.md
├── src/
│   ├── __init__.py
│   ├── config_loader.py      # Configuration management
│   ├── arxiv_client.py       # arXiv API client
│   ├── cache_manager.py      # SQLite cache
│   ├── claude_analyzer.py    # AI analysis (2 stages)
│   ├── pdf_processor.py      # PDF operations
│   ├── latex_generator.py    # LaTeX generation
│   ├── email_sender.py       # Email delivery
│   └── utils.py              # Logging, rate limiting
├── cache/                    # SQLite database
├── output/                   # Generated PDFs
└── logs/                     # Execution logs
```

## Customization

### Adding More arXiv Categories

Edit `journals.txt` and add categories one per line:
```
astro-ph.EP
astro-ph.SR
astro-ph.GA
physics.ao-ph
```

### Changing Relevance Threshold

Edit `config.json`:
```json
{
  "claude": {
    "stage1_threshold": 8.0  // Higher = more selective
  }
}
```

### Changing Number of Detailed Summaries

Edit `config.json`:
```json
{
  "output": {
    "top_papers_count": 5  // Number of papers with full summaries
  }
}
```

### Using Different Claude Model

Edit `config.json`:
```json
{
  "claude": {
    "model": "claude-sonnet-4-5-20250514"  // Cheaper alternative
  }
}
```

## Support

For issues with:
- **arXiv API**: See https://info.arxiv.org/help/api/
- **Claude API**: See https://docs.anthropic.com/
- **This script**: Check logs in `logs/` directory

## License

This is personal research software. Modify as needed for your research workflow.

## Acknowledgments

- arXiv for the excellent open-access repository
- Anthropic for Claude AI
- PyMuPDF for PDF processing
