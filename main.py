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

load_dotenv()

KNOWHUB_API_BASE_URL = os.getenv("KNOWHUB_API_BASE_URL")
KNOWHUB_API_KEY = os.getenv("KNOWHUB_API_KEY")
KNOWHUB_COLLECTION_URI = "collections.export_all"
KNOWHUB_FILE_OPERATIONS_INFO_URI = "fileOperations.info"
KNOWHUB_FILE_OPERATIONS_REDIRECT_URI = "fileOperations.redirect"

LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%d-%b-%y %H:%M:%S"

API_TIMEOUT=30
POLL_INTERVAL=5
MAX_POLL_ATTEMPTS=120


logging.basicConfig(level=logging.INFO,
                    format=LOG_FORMAT,
                    datefmt=LOG_DATE_FORMAT)

def validate_environment_variables():
    if KNOWHUB_API_BASE_URL is None:
        logging.error("Knowhub base API url is missing. Please check your environment variables.")
        sys.exit(1)

    if KNOWHUB_API_KEY is None:
        logging.error("API key not found in env. Please check your environment variables.")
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
    except requests.exceptions.RequestException as e:
        logging.error(f"Failed to initiate backup: {str(e)}")
        sys.exit(1)

    if response.status_code == 200:
        logging.info("Backup initiated successfully.")
        response_data = response.json()
        file_operation_id = response_data.get("data", {}).get("fileOperation", {}).get("id")
        
        if not file_operation_id:
            logging.error("Failed to extract file operation ID from response.")
            sys.exit(1)
        
        logging.info(f"File operation ID: {file_operation_id}")
        return file_operation_id
    else:
        logging.error(f"Failed to initiate backup. Status code: {response.status_code}")
        logging.error(response.text)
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
    except requests.exceptions.RequestException as e:
        logging.error(f"Failed to check export status: {str(e)}")
        return None

    if response.status_code == 200:
        response_data = response.json()
        return response_data.get("data", {})
    else:
        logging.error(f"Failed to check export status. Status code: {response.status_code}")
        return None


def wait_for_export_completion(file_operation_id):
    """Poll the export status until it's complete or fails."""
    logging.info("Waiting for export to complete...")
    
    for attempt in range(MAX_POLL_ATTEMPTS):
        status_data = check_export_status(file_operation_id)
        
        if status_data is None:
            logging.warning(f"Failed to get status on attempt {attempt + 1}. Retrying...")
            time.sleep(POLL_INTERVAL)
            continue
        
        state = status_data.get("state")
        file_name = status_data.get("name")
        size = status_data.get("size")
        error = status_data.get("error")
        
        logging.info(f"Export state: {state} | Size: {size} bytes")
        
        if state == "complete":
            logging.info(f"Export completed successfully! File: {file_name}")
            return True
        elif state == "error" or error:
            logging.error(f"Export failed with error: {error}")
            return False
        
        # Still processing, wait before next poll
        time.sleep(POLL_INTERVAL)
    
    logging.error(f"Export did not complete within the maximum time limit ({MAX_POLL_ATTEMPTS * POLL_INTERVAL} seconds).")
    return False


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
    except requests.exceptions.RequestException as e:
        logging.error(f"Failed to download export: {str(e)}")
        return False

    if response.status_code == 200:
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        # Extract filename from Content-Disposition header or use a default
        filename = "export.json.zip"
        if "Content-Disposition" in response.headers:
            content_disposition = response.headers["Content-Disposition"]
            if "filename=" in content_disposition:
                filename = content_disposition.split("filename=")[1].strip('"')
        
        timestamp = int(time.time())
        output_path = os.path.join(output_dir, f"{timestamp}_{filename}")
        # Download the file
        logging.info(f"Downloading export to: {output_path}")
        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
        
        file_size = os.path.getsize(output_path)
        logging.info(f"Download completed! File size: {file_size} bytes")
        return True
    else:
        logging.error(f"Failed to download export. Status code: {response.status_code}")
        logging.error(response.text)
        return False


def main():
    """Main execution flow."""
    validate_environment_variables()
    
    file_operation_id = initiate_backup()
    
    if not wait_for_export_completion(file_operation_id):
        logging.error("Export process failed or timed out.")
        sys.exit(1)
    
    if download_export(file_operation_id):
        logging.info("Backup process completed successfully!")
    else:
        logging.error("Failed to download the export file.")
        sys.exit(1)


if __name__ == "__main__":
    main()
