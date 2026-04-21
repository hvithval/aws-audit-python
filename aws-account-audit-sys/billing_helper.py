import typer
import boto3
import json
from botocore.exceptions import ClientError


def audit_billing(session):
    """Get EC2 AMIs"""

    typer.echo("Auditing Billing...")

    # Get account ID automatically
    sts_client = session.client("sts")
    account_id = sts_client.get_caller_identity()["Account"]

    billing_client = session.client("budgets")

    try:
        billing_data = billing_client.describe_budgets(AccountId=account_id)

        if billing_data.get("Budgets"):
            for budget_info in billing_data["Budgets"]:
                print(f" ✅ Account {account_id} has a Buget setup:")
                print(f"    BudgetName: {budget_info.get('BudgetName')}")
        else:
            print(f" ⚠️  NO BUDGET set in account {account_id} !")

    except ClientError as e:
        print(f" ❌  Error fetching budgets: {e}")
