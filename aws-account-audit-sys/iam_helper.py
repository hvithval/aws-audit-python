import typer
import boto3
from datetime import datetime, timezone, timedelta
from tabulate import tabulate


def audit_iam(session):
    """Audit IAM roles and users usage"""

    iam_client = session.client("iam")

    # Audit roles
    audit_iam_roles(iam_client)

    print("\n")

    # Audit users
    audit_iam_users(iam_client)


def audit_iam_roles(iam_client):
    """Get IAM roles and last used time"""

    typer.echo("Auditing IAM ROLES Usage...")
    paginator = iam_client.get_paginator("list_roles")
    page_iterator = paginator.paginate()

    rows = []
    for items in page_iterator:
        for roles in items["Roles"]:
            role_name = roles["RoleName"]
            row = _get_role_last_used(role_name, iam_client)
            if row:
                rows.append(row)

    if rows:
        headers = ["Role_Name", "Message", "Last_Used"]
        print(tabulate(rows, headers=headers, tablefmt="tsv"))
    else:
        print("✅ All roles have been used within the last year")


def audit_iam_users(iam_client):
    """Get IAM users and last activity"""

    typer.echo("Auditing IAM USERS Usage...")
    paginator = iam_client.get_paginator("list_users")
    page_iterator = paginator.paginate()

    rows = []
    for items in page_iterator:
        for user in items["Users"]:
            user_name = user["UserName"]
            row = _get_user_last_used(user, iam_client)
            rows.append(row)

    if rows:
        headers = ["User_Name", "Status", "Password_Last_Used", "Access_Key_Last_Used", "MFA_Enabled"]
        print(tabulate(rows, headers=headers, tablefmt="tsv"))
    else:
        print("✅ No IAM users found")


def _get_role_last_used(role_name, iam_client):
    """Get each role configuration"""

    one_year_ago = datetime.now(timezone.utc) - timedelta(days=365)

    response = iam_client.get_role(RoleName=role_name)

    role = response["Role"]
    role_last_use = role.get("RoleLastUsed", {})
    last_used_date = role_last_use.get("LastUsedDate")

    if last_used_date is None:
        return [role_name, "NEVER-USED", "N/A"]
    else:
        if isinstance(last_used_date, str):
            last_used_date = datetime.fromisoformat(last_used_date)

        if last_used_date < one_year_ago:
            return [role_name, "1-year-or-more", last_used_date.strftime('%Y-%m-%d')]

    return None


def _get_user_last_used(user, iam_client):
    """Get user last activity including password and access keys"""

    one_year_ago = datetime.now(timezone.utc) - timedelta(days=365)
    user_name = user["UserName"]

    # Password last used
    password_last_used = user.get("PasswordLastUsed")
    if password_last_used:
        password_last_str = password_last_used.strftime('%Y-%m-%d')
    else:
        password_last_str = "Never / No console access"

    # Access key last used
    access_key_last_str = _get_access_key_last_used(user_name, iam_client)

    # MFA enabled check
    mfa_enabled = _check_mfa_enabled(user_name, iam_client)

    # Determine status
    status = _determine_user_status(password_last_used, access_key_last_str, one_year_ago)

    return [user_name, status, password_last_str, access_key_last_str, mfa_enabled]


def _get_access_key_last_used(user_name, iam_client):
    """Get the most recent access key usage for a user"""

    try:
        response = iam_client.list_access_keys(UserName=user_name)
        access_keys = response.get("AccessKeyMetadata", [])

        if not access_keys:
            return "No access keys"

        last_used_dates = []
        for key in access_keys:
            key_id = key["AccessKeyId"]
            key_status = key["Status"]

            try:
                usage = iam_client.get_access_key_last_used(AccessKeyId=key_id)
                last_used = usage.get("AccessKeyLastUsed", {}).get("LastUsedDate")

                if last_used:
                    last_used_dates.append((last_used, key_status))
            except Exception:
                continue

        if not last_used_dates:
            return "Never used"

        # Return most recent usage
        most_recent = max(last_used_dates, key=lambda x: x[0])
        return most_recent[0].strftime('%Y-%m-%d')

    except Exception as e:
        return f"Error: {e}"


def _check_mfa_enabled(user_name, iam_client):
    """Check if user has MFA enabled"""

    try:
        response = iam_client.list_mfa_devices(UserName=user_name)
        mfa_devices = response.get("MFADevices", [])
        return "✅ Yes" if mfa_devices else "❌ No"
    except Exception:
        return "Unknown"


def _determine_user_status(password_last_used, access_key_last_str, one_year_ago):
    """Determine user status based on activity"""

    # Check password activity
    password_inactive = False
    if password_last_used is None:
        password_inactive = True
    elif password_last_used < one_year_ago:
        password_inactive = True

    # Check access key activity
    access_key_inactive = False
    if access_key_last_str in ["No access keys", "Never used"]:
        access_key_inactive = True
    elif access_key_last_str.startswith("Error"):
        access_key_inactive = True
    else:
        try:
            key_date = datetime.strptime(access_key_last_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
            if key_date < one_year_ago:
                access_key_inactive = True
        except ValueError:
            pass

    # Determine overall status
    if password_inactive and access_key_inactive:
        return "⚠️  INACTIVE"
    else:
        return "✅ Active"