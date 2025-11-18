"""
Lambda handler that runs Part 1 and Part 2.

Set environment variables on the Lambda:
- SOURCE_INDEX_URL
- S3_BUCKET
- MANIFEST_KEY (optional)
- API_URL
- API_S3_KEY
"""
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("lambda_handler")

def handler(event, context):
    logger.info("Lambda triggered with event: %s", event)

    # run sync (Part 1)
    try:
        import scripts.sync_s3 as sync_s3
        sync_s3.main()
    except Exception as e:
        logger.exception("Error running sync: %s", e)

    # run API fetch (Part 2)
    try:
        import scripts.fetch_api as fetch_api
        fetch_api.main()
    except Exception as e:
        logger.exception("Error fetching API: %s", e)

    return {"status": "complete"}