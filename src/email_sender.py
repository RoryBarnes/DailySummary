"""
Email sender using system mail command
"""

import logging
import subprocess
from pathlib import Path
from typing import Optional


class EmailSender:
    """Sends emails using system mail/mutt command"""

    def __init__(self, to_address: str, mail_command: str = "mutt"):
        """
        Initialize email sender

        Args:
            to_address: Recipient email address
            mail_command: Mail command to use ('mutt' or 'mail')
        """
        self.to_address = to_address
        self.mail_command = mail_command
        self.logger = logging.getLogger("daily_summary")

    def send_digest(self, pdf_path: Path, date: str, paper_count: int) -> bool:
        """
        Send daily digest with PDF attachment

        Args:
            pdf_path: Path to PDF digest
            date: Date string
            paper_count: Number of papers in digest

        Returns:
            True if sent successfully
        """
        subject = f"Daily Research Digest - {date} ({paper_count} papers)"
        body = f"""Please find attached your daily research digest for {date}.

This digest contains summaries of {paper_count} relevant papers from arXiv
in the areas of planetary habitability, exoplanets, and related fields.

Generated automatically by the Daily Summary system.
"""

        return self._send_email(subject, body, pdf_path)

    def send_error_notification(self, error_msg: str, traceback_str: str,
                               date: str, log_file: Optional[Path] = None) -> bool:
        """
        Send error notification email

        Args:
            error_msg: Short error message
            traceback_str: Full traceback
            date: Date string
            log_file: Path to log file (optional)

        Returns:
            True if sent successfully
        """
        subject = f"[ERROR] Daily Research Digest Failed - {date}"

        body = f"""The daily research paper summary pipeline encountered an error on {date}.

Error: {error_msg}

Traceback:
{traceback_str}

"""
        if log_file:
            body += f"\nFull logs available at: {log_file}"

        return self._send_email(subject, body, attachment=None)

    def _send_email(self, subject: str, body: str,
                   attachment: Optional[Path] = None) -> bool:
        """
        Send email using system mail command

        Args:
            subject: Email subject
            body: Email body
            attachment: Optional file to attach

        Returns:
            True if sent successfully
        """
        try:
            if self.mail_command == "mutt":
                return self._send_with_mutt(subject, body, attachment)
            else:
                return self._send_with_mail(subject, body, attachment)

        except Exception as e:
            self.logger.error(f"Failed to send email: {e}")
            return False

    def _send_with_mutt(self, subject: str, body: str,
                       attachment: Optional[Path] = None) -> bool:
        """Send email using mutt command"""

        cmd = ['mutt', '-s', subject]

        if attachment:
            cmd.extend(['-a', str(attachment)])

        cmd.extend(['--', self.to_address])

        try:
            result = subprocess.run(
                cmd,
                input=body.encode('utf-8'),
                capture_output=True,
                timeout=30
            )

            if result.returncode == 0:
                self.logger.info(f"Email sent successfully to {self.to_address}")
                return True
            else:
                self.logger.error(f"mutt failed: {result.stderr.decode()}")
                return False

        except subprocess.TimeoutExpired:
            self.logger.error("Email sending timed out")
            return False
        except FileNotFoundError:
            self.logger.error(
                "mutt command not found. Install mutt or change mail_command to 'mail'"
            )
            return False

    def _send_with_mail(self, subject: str, body: str,
                       attachment: Optional[Path] = None) -> bool:
        """Send email using mail command"""

        cmd = ['mail', '-s', subject]

        # Note: attachment support varies by mail implementation
        # macOS mail uses -A, Linux mail uses -a
        if attachment:
            # Try macOS format first
            cmd.extend(['-A', str(attachment)])

        cmd.append(self.to_address)

        try:
            result = subprocess.run(
                cmd,
                input=body.encode('utf-8'),
                capture_output=True,
                timeout=30
            )

            if result.returncode == 0:
                self.logger.info(f"Email sent successfully to {self.to_address}")
                return True
            else:
                # If macOS format failed, try Linux format
                if attachment and '-A' in cmd:
                    self.logger.warning("Retrying with Linux mail format...")
                    cmd[cmd.index('-A')] = '-a'
                    result = subprocess.run(
                        cmd,
                        input=body.encode('utf-8'),
                        capture_output=True,
                        timeout=30
                    )
                    if result.returncode == 0:
                        self.logger.info(f"Email sent successfully to {self.to_address}")
                        return True

                self.logger.error(f"mail command failed: {result.stderr.decode()}")
                return False

        except subprocess.TimeoutExpired:
            self.logger.error("Email sending timed out")
            return False
        except FileNotFoundError:
            self.logger.error("mail command not found. Please install mail utilities")
            return False

    def test_connection(self) -> bool:
        """
        Test if mail system is working

        Returns:
            True if test email sent successfully
        """
        self.logger.info("Testing mail configuration...")

        subject = "Test Email from Daily Summary System"
        body = "This is a test email to verify mail configuration is working."

        return self._send_email(subject, body, attachment=None)
