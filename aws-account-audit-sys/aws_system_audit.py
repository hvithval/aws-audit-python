import typer
import boto3
from enum import Enum
from s3_helper import *
from ec2_helper import *
from rds_helper import *
from rds_sg_helper import *
from sg_rules_helper import *
from lambdas_helper import *
from billing_helper import *
from iam_helper import *
from cloudwatch_helper import *

# from contact_helper import *


# Define allowed audit targets
class AuditTarget(str, Enum):
    rds = "rds"
    rdssg = "rds-sg"
    ec2 = "ec2"
    lambdas = "lambda"
    s3 = "s3"
    iam = "iam"
    sg = "sg"
    billing = "billing"
    cloudwatch = "cloudwatch"
    # contact = "contact"


app = typer.Typer(help="AWS Resource Auditor")


@app.command()
def audit(
    aws_profile: str = typer.Option(..., "--profile", "-p", help="AWS profile to use"),
    audit_on: AuditTarget = typer.Option(
        ..., "--audit", "-a", help="Resource type to audit"
    ),
):
    """Run an audit on AWS resources."""

    # Validate profile exists
    session = boto3.Session()
    if aws_profile not in session.available_profiles:
        typer.echo(f"Error: Profile '{aws_profile}' not found.", err=True)
        typer.echo(f"Available: {', '.join(session.available_profiles)}", err=True)
        raise typer.Exit(1)

    # Create session with selected profile
    session = boto3.Session(profile_name=aws_profile)
    print(f"Region from session: {session.region_name}")
    sts = session.client("sts")
    account_id = sts.get_caller_identity()["Account"]

    typer.echo(
        f"Running {audit_on.value} audit on account {account_id} ({aws_profile})"
    )

    # Route to appropriate audit function
    if audit_on == AuditTarget.s3:
        audit_s3(session)
    elif audit_on == AuditTarget.ec2:
        audit_ec2(session)
    elif audit_on == AuditTarget.sg:
        audit_sg(session)
    elif audit_on == AuditTarget.rds:
        audit_rds(session)
    elif audit_on == AuditTarget.rdssg:
        audit_sg_rds(session)
    elif audit_on == AuditTarget.lambdas:
        audit_lambdas(session)
    elif audit_on == AuditTarget.billing:
        audit_billing(session)
    elif audit_on == AuditTarget.iam:
        audit_iam(session)
    elif audit_on == AuditTarget.cloudwatch:
        audit_cloudwatch(session)
    # Leaving contact helper out, because we might need to enable
    # AWS-ACCOUNt-MANAGMENT on the Root accounts to be able to see
    # Contact info programmatically. Check manually in UI.
    # elif audit_on == AuditTarget.contact:
    #    audit_contact(session)
    # ... etc


if __name__ == "__main__":
    app()
