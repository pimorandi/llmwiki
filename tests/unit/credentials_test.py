import asyncio, os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../..", ".env"))

import aioboto3
from botocore.config import Config

async def test():
    session = aioboto3.Session(
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        region_name=os.environ.get("AWS_REGION", "auto"),
    )
    endpoint = os.environ.get("S3_ENDPOINT_URL") or None
    client_config = Config(
        s3={"addressing_style": "path"},
        request_checksum_calculation="when_required",
        response_checksum_validation="when_required",
    ) if endpoint else None
    async with session.client("s3", endpoint_url=endpoint, config=client_config) as s3:
        # 1. list bucket contents (proves auth works)
        resp = await s3.list_objects_v2(Bucket=os.environ["S3_BUCKET"], MaxKeys=5)
        print("Auth OK — objects found:", resp.get("KeyCount", 0))
        # 2. round-trip a tiny file
        await s3.put_object(Bucket=os.environ["S3_BUCKET"], Key="_test_probe", Body=b"ok")
        body = await (await s3.get_object(Bucket=os.environ["S3_BUCKET"], Key="_test_probe"))["Body"].read()
        await s3.delete_object(Bucket=os.environ["S3_BUCKET"], Key="_test_probe")
        print("Read/write OK:", body)

asyncio.run(test())
