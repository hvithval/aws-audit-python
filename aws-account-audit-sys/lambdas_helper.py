import boto3
import requests
import typer
from datetime import datetime


# Text format functions
def bold(text):
    return typer.style(text, bold=True)


def bold_red(text):
    return typer.style(text, bold=True, fg=typer.colors.RED)


def bold_green(text):
    return typer.style(text, bold=True, fg=typer.colors.GREEN)


def audit_lambdas(session):
    """Check all Lambda functions for deprecated runtimes"""
    typer.echo(typer.style("Auditing Lambda runtimes...", bold=True))

    lambda_client = session.client("lambda")
    iam_client = session.client("iam")
    paginator = lambda_client.get_paginator("list_functions")

    for page in paginator.paginate():
        for fn in page["Functions"]:
            name = fn["FunctionName"]
            role_arn = fn.get("Role")
            _check_deprecated_runtimes_lambdas(name, fn)
            _get_permissions(iam_client, name, role_arn)


def _get_deprecated_runtimes():
    """Fetch runtime deprecation info from endoflife.date API"""
    response = requests.get("https://endoflife.date/api/aws-lambda.json")
    response.raise_for_status()

    deprecated = {}
    today = datetime.now().date()

    for runtime in response.json():
        eol_date = runtime.get("eol")

        # Skip if eol is False/None or not a string
        if not eol_date or not isinstance(eol_date, str):
            continue

        try:
            eol = datetime.strptime(eol_date, "%Y-%m-%d").date()
            runtime_id = runtime.get("cycle")  # e.g., "python3.8", "nodejs16.x"

            if eol <= today:
                deprecated[runtime_id] = {"status": "DEPRECATED", "eol": eol_date}
            elif (eol - today).days <= 180:
                deprecated[runtime_id] = {"status": "APPROACHING_EOL", "eol": eol_date}
        except ValueError:
            # Skip if date parsing fails for any reason
            continue

    return deprecated


def _check_deprecated_runtimes_lambdas(name, fn):
    """d"""
    deprecated_runtimes = _get_deprecated_runtimes()

    runtime = fn.get("Runtime", "N/A")

    typer.echo("\n" + "=" * 30)
    typer.echo(typer.style("🔍 RUNTIME CHECK", bold=True, fg=typer.colors.CYAN))
    typer.echo("=" * 30)

    if runtime in deprecated_runtimes:
        info = deprecated_runtimes[runtime]
        print(
            f"⚠️  FUNCTION '{name}' has {info['status']} runtime '{runtime}' (EOL: {info['eol']}) - NEEDS UPGRADE!"
        )
        print("\n")
    else:
        print(f"⚡ FUNCTION '{name}'")
        print(f"   └─ RUNTIME '{bold(runtime)}' is '{bold_green('SUPPORTED')} ✅ '")
        print()


def _get_permissions(iam_client, function_name, role_arn):
    """Get permissions for a Lambda's execution role"""

    # Extract role name from ARN
    # ARN format: arn:aws:iam::123456789012:role/role-name
    role_name = role_arn.split("/")[-1]

    print("====================")
    print("Permissions Check !")
    print("====================")
    print(f"\n📋 Permissions for '{function_name}'")
    print(f"   └─ ROLE: {role_name}:")

    # 1. Get inline policies
    try:
        inline_policies = iam_client.list_role_policies(RoleName=role_name)
        for policy_name in inline_policies.get("PolicyNames", []):
            policy = iam_client.get_role_policy(
                RoleName=role_name, PolicyName=policy_name
            )
            print(f"   └── INLINE POLICY: {policy_name}")
            _print_policy_permissions(policy["PolicyDocument"])
    except Exception as e:
        print(f"  ❌ Error getting inline policies: {e}")

    # 2. Get attached managed policies
    try:
        attached_policies = iam_client.list_attached_role_policies(RoleName=role_name)
        for policy in attached_policies.get("AttachedPolicies", []):
            policy_name = policy["PolicyName"]
            policy_arn = policy["PolicyArn"]

            # Get the policy document
            policy_version = iam_client.get_policy(PolicyArn=policy_arn)
            version_id = policy_version["Policy"]["DefaultVersionId"]

            policy_doc = iam_client.get_policy_version(
                PolicyArn=policy_arn, VersionId=version_id
            )

            print(f"   └── MANAGED POLICY: {policy_name}")
            _print_policy_permissions(policy_doc["PolicyVersion"]["Document"])
    except Exception as e:
        print(f"  ❌ Error getting managed policies: {e}")

    print("-" * 60)


def _print_policy_permissions(policy_document):
    """Pretty print the actions and resources from a policy document"""
    for statement in policy_document.get("Statement", []):
        effect = statement.get("Effect", "N/A")
        actions = statement.get("Action", [])
        resources = statement.get("Resource", [])

        # Normalize to list
        if isinstance(actions, str):
            actions = [actions]
        if isinstance(resources, str):
            resources = [resources]

        # print(f"    Effect: {effect}")
        # print(f"    Actions:")
        for action in actions:
            # Flag overly permissive actions
            if action == "*" or action.endswith(":*"):
                print(f"      ⚠️  {action}  <- OVERLY PERMISSIVE!")
            else:
                print(f"      - {action}")

        print(f"    Resources:")
        for resource in resources:
            if resource == "*":
                print(f"      ⚠️  {resource}  <- ALL RESOURCES!")
            else:
                print(f"      - {resource}")
        print()
