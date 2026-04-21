import typer
import boto3
import json
from botocore.exceptions import ClientError


def audit_contact(session):
    """Get EC2 AMIs"""

    typer.echo("Auditing Account Contact information...")

    # Get account ID automatically

    sts_client = session.client("sts")
    account_id = sts_client.get_caller_identity()["Account"]

    account_client = session.client("account")

    try:
        # account_data = client.describe_budgets(AccountId=account_id)
        account_data = account_client.get_contact_information(AccountId=account_id)

        print(account_data)

        # if account_data.get('Budgets'):
        #    for budget_info in billing_data['Budgets']:
        #        print(f" ✅ Account {account_id} has a Buget setup:")
        #        print(f"    BudgetName: {budget_info.get('BudgetName')}")
        # else:
        #    print(f" ⚠️  NO BUDGET set in account {account_id} !")

    except ClientError as e:
        print(f" ❌  Error fetching budgets: {e}")
