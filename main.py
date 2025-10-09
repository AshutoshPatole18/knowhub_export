"""
Knowhub Data Export Script

This script exports data from the Knowhuband saves it locally.
"""

import requests
from dotenv import load_dotenv
import os
import sys
import logging
import time
import smtplib
import socket
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

load_dotenv()

KNOWHUB_API_BASE_URL = os.getenv("KNOWHUB_API_BASE_URL")
KNOWHUB_API_KEY = os.getenv("KNOWHUB_API_KEY")
KNOWHUB_COLLECTION_URI = "collections.export_all"
KNOWHUB_FILE_OPERATIONS_INFO_URI = "fileOperations.info"
KNOWHUB_FILE_OPERATIONS_REDIRECT_URI = "fileOperations.redirect"

# SMTP Configuration
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.office365.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "noreply@mastechdigital.com")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER)
SMTP_TO = os.getenv("SMTP_TO", "ashutosh.p@mastechdigital.com")

LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%d-%b-%y %H:%M:%S"

API_TIMEOUT = 30
POLL_INTERVAL = 5
MAX_POLL_ATTEMPTS = 120


logging.basicConfig(level=logging.INFO, format=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)


def validate_environment_variables():
    required_vars = {
        "KNOWHUB_API_BASE_URL": KNOWHUB_API_BASE_URL,
        "KNOWHUB_API_KEY": KNOWHUB_API_KEY,
        "SMTP_HOST": SMTP_HOST,
        "SMTP_USER": SMTP_USER,
        "SMTP_PASSWORD": SMTP_PASSWORD,
        "SMTP_TO": SMTP_TO,
    }

    missing = [key for key, value in required_vars.items() if not value]
    if missing:
        logging.error(f"Missing required environment variables: {', '.join(missing)}")
        sys.exit(1)


def initiate_backup():
    """Initiate the backup export and return the file operation ID."""
    try:
        response = requests.post(
            f"{KNOWHUB_API_BASE_URL}/{KNOWHUB_COLLECTION_URI}",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {KNOWHUB_API_KEY}",
            },
            json={"format": "json"},
            timeout=API_TIMEOUT,
        )
        response.raise_for_status()

        logging.info("Backup initiated successfully.")
        file_operation_id = (
            response.json().get("data", {}).get("fileOperation", {}).get("id")
        )

        if not file_operation_id:
            raise ValueError("Failed to extract file operation ID from response.")

        logging.info(f"File operation ID: {file_operation_id}")
        return file_operation_id

    except Exception as e:
        logging.error(f"Failed to initiate backup: {str(e)}")
        sys.exit(1)


def check_export_status(file_operation_id):
    """Check the status of the export operation."""
    try:
        response = requests.post(
            f"{KNOWHUB_API_BASE_URL}/{KNOWHUB_FILE_OPERATIONS_INFO_URI}",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {KNOWHUB_API_KEY}",
            },
            json={"id": file_operation_id},
            timeout=API_TIMEOUT,
        )
        response.raise_for_status()
        return response.json().get("data", {})
    except Exception as e:
        logging.error(f"Failed to check export status: {str(e)}")
        return None


def wait_for_export_completion(file_operation_id):
    """Poll the export status until it's complete or fails."""
    logging.info("Waiting for export to complete...")

    for attempt in range(MAX_POLL_ATTEMPTS):
        status_data = check_export_status(file_operation_id)

        if status_data is None:
            logging.warning(
                f"Failed to get status on attempt {attempt + 1}. Retrying..."
            )
            time.sleep(POLL_INTERVAL)
            continue

        state = status_data.get("state")
        size = status_data.get("size", 0)
        error = status_data.get("error")

        logging.info(f"Export state: {state} | Size: {size} bytes")

        if state == "complete":
            logging.info(f"Export completed successfully!")
            return status_data
        elif state == "error" or error:
            logging.error(f"Export failed with error: {error}")
            return None

        time.sleep(POLL_INTERVAL)

    logging.error(
        f"Export timed out after {MAX_POLL_ATTEMPTS * POLL_INTERVAL} seconds."
    )
    return None


def download_export(file_operation_id, output_dir="exports"):
    """Download the completed export file."""
    try:
        response = requests.post(
            f"{KNOWHUB_API_BASE_URL}/{KNOWHUB_FILE_OPERATIONS_REDIRECT_URI}",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {KNOWHUB_API_KEY}",
            },
            json={"id": file_operation_id},
            timeout=API_TIMEOUT,
            allow_redirects=True,
            stream=True,
        )
        response.raise_for_status()

        os.makedirs(output_dir, exist_ok=True)

        # Use simple timestamped filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"knowhub_export_{timestamp}.json.zip"
        output_path = os.path.join(output_dir, filename)

        logging.info(f"Downloading export to: {output_path}")
        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        file_size = os.path.getsize(output_path)
        logging.info(f"Download completed! File size: {file_size} bytes")
        return output_path, file_size

    except Exception as e:
        logging.error(f"Failed to download export: {str(e)}")
        return None, 0


def send_email_notification(subject, body):
    """Send email notification via SMTP."""
    try:
        msg = MIMEMultipart()
        msg["From"] = SMTP_FROM
        msg["To"] = SMTP_TO
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "html"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)

        logging.info(f"Email notification sent to {SMTP_TO}")
        return True
    except Exception as e:
        logging.error(f"Failed to send email notification: {str(e)}")
        return False


def format_size(bytes_size):
    """Format bytes to human-readable size."""
    for unit in ["B", "KB", "MB", "GB"]:
        if bytes_size < 1024.0:
            return f"{bytes_size:.2f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.2f} TB"


def main():
    """Main execution flow."""
    start_time = datetime.now()
    validate_environment_variables()

    # Initiate backup
    file_operation_id = initiate_backup()

    # Wait for completion
    status_data = wait_for_export_completion(file_operation_id)
    if not status_data:
        send_email_notification(
            "❌ Knowhub Backup Failed",
            f"<h2>Backup Failed</h2>"
            f"<p><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>"
            f"<p><strong>Reason:</strong> Export process failed or timed out</p>",
        )
        sys.exit(1)

    # Download export
    output_path, file_size = download_export(file_operation_id)
    if not output_path:
        send_email_notification(
            "❌ Knowhub Backup Failed",
            f"<h2>Backup Failed</h2>"
            f"<p><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>"
            f"<p><strong>Reason:</strong> Failed to download export file</p>",
        )
        sys.exit(1)

    # Calculate duration
    duration = datetime.now() - start_time
    duration_str = str(duration).split(".")[0]  # Remove microseconds

    # Send success notification
    email_body = f"""
    <h2>✅ Knowhub Backup Completed Successfully</h2>
    <table style="border-collapse: collapse; width: 100%;">
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;"><strong>Backup Time:</strong></td>
            <td style="padding: 8px; border: 1px solid #ddd;">{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td>
        </tr>
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;"><strong>Duration:</strong></td>
            <td style="padding: 8px; border: 1px solid #ddd;">{duration_str}</td>
        </tr>
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;"><strong>File Name:</strong></td>
            <td style="padding: 8px; border: 1px solid #ddd;">{os.path.basename(output_path)}</td>
        </tr>
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;"><strong>File Size:</strong></td>
            <td style="padding: 8px; border: 1px solid #ddd;">{format_size(file_size)}</td>
        </tr>
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;"><strong>Host:</strong></td>
            <td style="padding: 8px; border: 1px solid #ddd;">{socket.gethostname()}</td>
        </tr>
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;"><strong>Location:</strong></td>
            <td style="padding: 8px; border: 1px solid #ddd;">{os.path.abspath(output_path)}</td>
        </tr>
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;"><strong>Operation ID:</strong></td>
            <td style="padding: 8px; border: 1px solid #ddd;">{file_operation_id}</td>
        </tr>
    </table>
    """

    send_email_notification("✅ Knowhub Backup Completed", email_body)
    logging.info("Backup process completed successfully!")


if __name__ == "__main__":
    main()
