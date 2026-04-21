import typer
import boto3
import json
from botocore.exceptions import ClientError


# Text format functions
def bold(text):
    return typer.style(text, bold=True)


def bold_red(text):
    return typer.style(text, bold=True, fg=typer.colors.RED)


def bold_green(text):
    return typer.style(text, bold=True, fg=typer.colors.GREEN)


# Application
def audit_s3(session):
    """Get S3 buckets names, policies"""

    typer.echo("Auditing 🪣 S3 Buckets...")
    s3_client = session.client("s3")
    paginator = s3_client.get_paginator("list_buckets")
    page_iterator = paginator.paginate()
    for items in page_iterator:
        for buckets in items["Buckets"]:
            bucket_name = buckets["Name"]
            print(
                "============================================================================"
            )
            print("BPA and Policy settings for bucket: " + bucket_name)
            print(
                (
                    "============================================================================"
                )
            )
            _get_public_access_block(s3_client, bucket_name)
            _get_bucket_policy(s3_client, bucket_name)
            print("\n")


def _get_public_access_block(s3_client, bucket_name):
    """Helper function to get buckets policies"""

    try:
        response = s3_client.get_public_access_block(Bucket=bucket_name)
        config = response["PublicAccessBlockConfiguration"]

        print(
            f"✅  Block Public Access for '{bold_green(bucket_name)}' {bold("ENABLED")}"
        )
        print(f"  Settings:")
        print(f"  BlockPublicAcls:       {config.get('BlockPublicAcls', False)}")
        print(f"  IgnorePublicAcls:      {config.get('IgnorePublicAcls', False)}")
        print(f"  BlockPublicPolicy:     {config.get('BlockPublicPolicy', False)}")
        print(f"  RestrictPublicBuckets: {config.get('RestrictPublicBuckets', False)}")

    except ClientError as e:
        if e.response["Error"]["Code"] == "NoSuchPublicAccessBlockConfiguration":
            print(
                f"⚠️  NO Block Public Access configuration for '{bold_red(bucket_name)}'"
            )
        else:
            raise


def _get_bucket_policy(s3_client, bucket_name):
    """Get bucket policy for a bucket."""
    try:
        response = s3_client.get_bucket_policy(Bucket=bucket_name)
        policy = json.loads(response["Policy"])

        print(f"\n✅  Bucket POLICY attached to bucket '{bold_green(bucket_name)}':")
        #print(json.dumps(policy, indent=2))

    except ClientError as e:
        if e.response["Error"]["Code"] == "NoSuchBucketPolicy":
            print(f"⚠️  NO policy on bucket '{bold_red(bucket_name)}'")
        else:
            raise
