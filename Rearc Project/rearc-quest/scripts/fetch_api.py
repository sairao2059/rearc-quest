#!/usr/bin/env python3
"""
Fetch an API endpoint and save its JSON payload to S3.

Env vars:
- API_URL (required)
- S3_BUCKET (required)
- API_S3_KEY (required) e.g. data/population.json
- METHOD (optional, default GET)
- HEADERS_JSON (optional) JSON string of headers
- PARAMS_JSON (optional) JSON string of query params
"""

import os
import json
import logging
import boto3
import requests

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fetch_api")

API_URL = os.environ.get("API_URL")
S3_BUCKET = os.environ.get("S3_BUCKET")
API_S3_KEY = os.environ.get("API_S3_KEY")
METHOD = os.environ.get("METHOD", "GET").upper()
HEADERS_JSON = os.environ.get("HEADERS_JSON")
PARAMS_JSON = os.environ.get("PARAMS_JSON")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

if not API_URL or not S3_BUCKET or not API_S3_KEY:
    logger.error("API_URL, S3_BUCKET and API_S3_KEY must be set.")
    raise SystemExit(1)

s3 = boto3.client("s3", region_name=AWS_REGION)


def main():
    headers = json.loads(HEADERS_JSON) if HEADERS_JSON else {}
    params = json.loads(PARAMS_JSON) if PARAMS_JSON else {}
    logger.info("Calling API %s", API_URL)

    resp = requests.request(METHOD, API_URL, headers=headers, params=params, timeout=30)
    resp.raise_for_status()

    try:
        payload = resp.json()
    except ValueError:
        payload = resp.text

    body = json.dumps(payload, indent=2) if isinstance(payload, (dict, list)) else str(payload)

    s3.put_object(Bucket=S3_BUCKET, Key=API_S3_KEY, Body=body.encode("utf-8"))
    logger.info("Saved API result to s3://%s/%s", S3_BUCKET, API_S3_KEY)


if __name__ == "__main__":
    main()