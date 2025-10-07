import requests
from dotenv import load_dotenv
import os
import sys

load_dotenv()

KNOWHUB_API_BASE_URL = os.getenv("KNOWHUB_API_BASE_URL")
KNOWHUB_API_KEY = os.getenv("KNOWHUB_API_KEY")
KNOWHUB_COLLECTION_URI = "collections.export_all"


def initiate_backup():
    if KNOWHUB_API_BASE_URL is None:
        print("Error: Knowhub base API url is missing")
        sys.exit(1)
    if KNOWHUB_API_KEY is None:
        print("Error: API key not found in env")
        sys.exit(1)

    response = requests.post(
        f"{KNOWHUB_API_BASE_URL}/{KNOWHUB_COLLECTION_URI}",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {KNOWHUB_API_KEY}",
        },
        json={"format": "json"},

        timeout=30,
    )

    if response.status_code == 200:
        print("Success")
    else:
        print("Failure")
        print(response.json())
        sys.exit(1)

initiate_backup()
