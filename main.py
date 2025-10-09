"""
Knowhub Data Export Script

This script exports data from the Knowhuband saves it locally.
"""

import requests
from dotenv import load_dotenv
import os
import sys
import logging

load_dotenv()

KNOWHUB_API_BASE_URL = os.getenv("KNOWHUB_API_BASE_URL")
KNOWHUB_API_KEY = os.getenv("KNOWHUB_API_KEY")
KNOWHUB_COLLECTION_URI = "collections.export_all"

LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%d-%b-%y %H:%M:%S"

API_TIMEOUT=30


logging.basicConfig(level=logging.INFO,
                    format=LOG_FORMAT,
                    datefmt=LOG_DATE_FORMAT)

def initiate_backup():
    if KNOWHUB_API_BASE_URL is None:
        logging.error("Error: Knowhub base API url is missing")
        sys.exit(1)
    if KNOWHUB_API_KEY is None:
        logging.error("Error: API key not found in env")
        sys.exit(1)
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
        logging.error(str(e))
        sys.exit(1)

    if response.status_code == 200:
        logging.info("Success")
    else:
        logging.error("Failure")
        logging.error(response.json())
        sys.exit(1)

initiate_backup()
