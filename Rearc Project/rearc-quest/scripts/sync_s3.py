#!/usr/bin/env python3
"""
Sync remote dataset files into an S3 bucket.

Behavior:
- Reads SOURCE_INDEX_URL which should be either:
  - JSON array of file URLs
  - An HTML page with <a href="..."> links (will pick links ending in common data extensions)
- Maintains a manifest.json in S3 (default key: manifest.json) containing metadata for each file:
  { "files": { "<s3_key>": { "url": "...", "etag": "...", "size": 123, "s3_key": "..." } } }
- Downloads new or changed files (by ETag or Content-Length) and uploads to S3 under the same filename (can be changed).
- Deletes S3 objects that were present in the manifest but are no longer in the remote index.
- Avoids uploading duplicates.

Env vars:
- SOURCE_INDEX_URL (required)
- S3_BUCKET (required)
- MANIFEST_KEY (optional) default: manifest.json
- AWS_REGION (optional) default: us-east-1
- S3_PREFIX (optional) prefix inside bucket
"""

import os
import json
import logging
import hashlib
import tempfile
import boto3
import requests
from urllib.parse import urlparse, unquote
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sync_s3")

SOURCE_INDEX_URL = os.environ.get("SOURCE_INDEX_URL")
S3_BUCKET = os.environ.get("S3_BUCKET")
MANIFEST_KEY = os.environ.get("MANIFEST_KEY", "manifest.json")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
S3_PREFIX = os.environ.get("S3_PREFIX", "")

if not SOURCE_INDEX_URL or not S3_BUCKET:
    logger.error("SOURCE_INDEX_URL and S3_BUCKET environment variables are required.")
    raise SystemExit(1)

s3 = boto3.client("s3", region_name=AWS_REGION)


def load_manifest():
    try:
        resp = s3.get_object(Bucket=S3_BUCKET, Key=MANIFEST_KEY)
        data = resp["Body"].read()
        manifest = json.loads(data)
        logger.info("Loaded manifest with %d entries", len(manifest.get("files", {})))
        return manifest
    except s3.exceptions.NoSuchKey:
        logger.info("Manifest not found in S3, starting fresh.")
        return {"files": {}}
    except Exception as e:
        logger.warning("Could not load manifest: %s", e)
        return {"files": {}}


def save_manifest(manifest):
    s3.put_object(Bucket=S3_BUCKET, Key=MANIFEST_KEY, Body=json.dumps(manifest, indent=2).encode("utf-8"))
    logger.info("Saved manifest to s3://%s/%s", S3_BUCKET, MANIFEST_KEY)


def list_remote_files():
    logger.info("Fetching index: %s", SOURCE_INDEX_URL)
    resp = requests.get(SOURCE_INDEX_URL, timeout=30)
    resp.raise_for_status()
    content_type = resp.headers.get("Content-Type", "")
    files = []
    if "application/json" in content_type:
        arr = resp.json()
        if isinstance(arr, list):
            files = arr
        elif isinstance(arr, dict) and "files" in arr:
            files = arr["files"]
    else:
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href in ["../", "/"]:
                continue
            parsed = urlparse(href)
            if parsed.scheme:
                file_url = href
            else:
                base = SOURCE_INDEX_URL.rstrip("/")
                file_url = base + "/" + href.lstrip("/")
            files.append(file_url)

    canonical = []
    seen = set()
    for f in files:
        f2 = unquote(f)
        if f2 not in seen:
            seen.add(f2)
            canonical.append(f2)

    logger.info("Remote index contains %d files", len(canonical))
    return canonical


def head_remote(url):
    try:
        r = requests.head(url, allow_redirects=True, timeout=30)
        return {
            "etag": r.headers.get("ETag"),
            "size": int(r.headers.get("Content-Length")) if r.headers.get("Content-Length") else None,
            "last_modified": r.headers.get("Last-Modified"),
        }
    except Exception:
        return {}


def download_to_temp(url):
    resp = requests.get(url, stream=True, timeout=60)
    resp.raise_for_status()
    fd, path = tempfile.mkstemp()
    with os.fdopen(fd, "wb") as f:
        for chunk in resp.iter_content(8192):
            f.write(chunk)
    return path


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def s3_key_for_url(url):
    p = urlparse(url).path
    fname = os.path.basename(p)
    if not fname:
        fname = hashlib.md5(url.encode("utf-8")).hexdigest()
    key = (S3_PREFIX.rstrip("/") + "/" + fname).lstrip("/")
    return key


def upload_file_to_s3(local_path, s3_key):
    s3.upload_file(local_path, S3_BUCKET, s3_key)
    logger.info("Uploaded to s3://%s/%s", S3_BUCKET, s3_key)


def delete_s3_key(s3_key):
    s3.delete_object(Bucket=S3_BUCKET, Key=s3_key)
    logger.info("Deleted s3://%s/%s", S3_BUCKET, s3_key)


def main():
    manifest = load_manifest()
    remote_urls = list_remote_files()
    remote_map = {}
    for url in remote_urls:
        remote_map[url] = head_remote(url)

    to_upload = []

    for url, meta in remote_map.items():
        s3_key = s3_key_for_url(url)
        existing = None
        for key, info in manifest.get("files", {}).items():
            if info.get("url") == url:
                existing = info
                break
        need_upload = False

        if existing is None:
            logger.info("New remote file: %s", url)
            need_upload = True
        else:
            if meta.get("etag") and existing.get("etag"):
                if meta["etag"] != existing.get("etag"):
                    logger.info("ETag changed for %s", url)
                    need_upload = True
            elif meta.get("size") and existing.get("size"):
                if meta["size"] != existing.get("size"):
                    logger.info("Size changed for %s", url)
                    need_upload = True

        if need_upload:
            to_upload.append((url, s3_key, meta))
        else:
            manifest["files"][s3_key] = existing

    for url, s3_key, meta in to_upload:
        local = download_to_temp(url)
        checksum = md5_file(local)
        upload_file_to_s3(local, s3_key)
        manifest["files"][s3_key] = {
            "url": url,
            "etag": meta.get("etag"),
            "size": meta.get("size"),
            "last_modified": meta.get("last_modified"),
            "md5": checksum,
            "s3_key": s3_key,
        }
        try:
            os.remove(local)
        except Exception:
            pass

    known_keys = list(manifest.get("files", {}).keys())
    for s3_key in known_keys:
        url = manifest["files"][s3_key].get("url")
        if url not in remote_map:
            logger.info("Remote file removed: %s -> deleting %s", url, s3_key)
            try:
                delete_s3_key(s3_key)
            except Exception as e:
                logger.warning("Failed to delete %s: %s", s3_key, e)
            manifest["files"].pop(s3_key, None)

    save_manifest(manifest)
    logger.info("Sync complete.")


if __name__ == "__main__":
    main()