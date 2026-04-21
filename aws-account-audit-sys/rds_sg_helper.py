import typer
import boto3
from tabulate import tabulate


def audit_sg_rds(session):
    """get security groups from RDSs"""

    typer.echo("Auditing RDS Security-Groups...")
    rds_client = session.client("rds")
    paginator = rds_client.get_paginator("describe_db_instances")
    page_iterator = paginator.paginate()

    rows = []
    for items in page_iterator:
        for db in items["DBInstances"]:
            # Extract just the security group IDs for cleaner display
            vpc_sgs = [
                sg["VpcSecurityGroupId"] for sg in db.get("VpcSecurityGroups", [])
            ]

            rows.append(
                [
                    db.get("DBInstanceIdentifier", "N/A"),
                    db.get("DBInstanceClass"),
                    db.get("DBSecurityGroups") or "—",
                    ", ".join(vpc_sgs) or "—",
                    db.get("BackupRetentionPeriod"),
                ]
            )

    headers = [
        "Instance ID",
        "Instance Class",
        "Security Groups",
        "VPC Security Groups",
        "Backup Retention (Days)",
    ]
    print(tabulate(rows, headers=headers, tablefmt="tsv"))
