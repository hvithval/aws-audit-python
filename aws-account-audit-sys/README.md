# AWS Account Audit Script

A Python CLI tool for auditing AWS accounts. Performs security and cost-related checks across multiple AWS services.

## Features

| Check | Description |
|-------|-------------|
| **Billing & Budgets** | Verify budgets exist, check month-to-date spend, cost forecasts, top services |
| **S3 Security** | Block Public Access settings, bucket policies, public access detection |
| **Security Groups** | List all rules, flag SSH (port 22) open to the world |
| **EC2 Instances** | Instance inventory with types, families, state, and volume settings |
| **IAM** | Unused roles, user activity, access key usage, MFA status |
| **CloudWatch** | Metrics inventory, alarm coverage, alarm states |

## Audit Output Explained

### Billing

Shows cost and budget information:

| Check | Description |
|-------|-------------|
| Budgets | Configured AWS budgets and their limits |
| Month-to-Date Spend | Current spend for the billing period |
| Cost Forecast | Predicted end-of-month costs |
| Top Services | Highest cost services in the account |

**Things to watch for:**
- ⚠️ No budgets configured - you won't get cost alerts
- 🚨 Forecast exceeding budget - action may be needed

### RDS (rds)

Shows RDS instances and clusters:

| Field | Description |
|-------|-------------|
| Instance/Cluster ID | Unique identifier |
| Engine | Database engine (mysql, postgres, aurora-mysql, etc.) |
| Engine Version | Current version running |
| Instance Class | Instance size (e.g., db.t3.medium) |
| Status | available, stopped, etc. |

**Things to watch for:**
- ⚠️ Old engine versions - may need upgrading for security/support
- ⚠️ Stopped instances - still incur storage costs

### RDS Security Groups (rds-sg)

Shows security groups attached to RDS instances/clusters:

| Field | Description |
|-------|-------------|
| Instance/Cluster ID | The RDS resource |
| Security Group ID | Attached security group (sg-xxxxxxxx) |
| Security Group Name | Name of the security group |

**Why this matters:** Helps identify which security groups control database access. Cross-reference with the `sg` audit to check for overly permissive rules (e.g., 0.0.0.0/0 access to database ports).

### Lambda

Shows Lambda functions and their configuration:

| Field | Description |
|-------|-------------|
| Function Name | Name of the Lambda function |
| Runtime | Language runtime (e.g., python3.12, nodejs20.x) |
| Memory | Allocated memory in MB |
| Timeout | Maximum execution time |

**Things to watch for:**
- ⚠️ Deprecated runtimes - security risk, needs updating
- ⚠️ Overly permissive IAM roles attached to functions

### EC2 Instances

Shows instance inventory including:

| Field | Description |
|-------|-------------|
| Instance ID | Unique identifier (i-xxxxxxxx) |
| State | running, stopped, terminated, etc. |
| Type | Instance type (e.g., t3a.small) |
| Family | Instance family (e.g., t3a) - useful for identifying old generations |
| Delete on Term | Whether EBS volumes auto-delete when instance terminates |

**Delete on Term** values:
- `True` = Volume deleted with instance (recommended for root volumes)
- `False` = Volume persists after termination ⚠️

> **Why this matters:** When `DeleteOnTermination = False`, volumes become orphaned after instance termination. You keep paying for them, and they're often forgotten—one of the most common sources of unexpected AWS charges.


### S3 Buckets

| Field | Description |
|-------|-------------|
| Block Public Access | Safety guard preventing public access (should be ON) |
| Bucket Policy | IAM policy attached to bucket, checked for `Principal: *` |

**Block Public Access = OFF** doesn't mean the bucket IS public—it means it CAN be made public. The actual access depends on bucket policies and ACLs.

### Security Groups

| Field | Description |
|-------|-------------|
| Direction | Inbound or Outbound |
| Protocol | tcp, udp, icmp, or -1 (all) |
| Port Range | Port or range (e.g., 22-22, 443-443, 0-65535) |
| Source/Dest | CIDR block or referenced security group |

**Flags raised:**
- 🚨 `CRITICAL` - SSH (port 22) open to 0.0.0.0/0 (the world)
- ⚠️ `Warning` - Any port open to 0.0.0.0/0

### IAM Roles (iam)

Shows IAM roles that may need attention:

| Field | Description |
|-------|-------------|
| Role_Name | Name of the IAM role |
| Message | `NEVER-USED` or `1-year-or-more` |
| Last_Used | Date role was last used |

> **Note:** Only shows roles that are unused or inactive for 1+ year. Active roles are not listed.

### IAM Users (iam)

Shows all IAM users and their activity:

| Field | Description |
|-------|-------------|
| User_Name | IAM username |
| Status | `✅ Active` or `⚠️ INACTIVE` (no activity in 1+ year) |
| Password_Last_Used | Last console login date |
| Access_Key_Last_Used | Last API/CLI usage date |
| MFA_Enabled | Whether MFA is configured |

**Security concerns to watch for:**
- ⚠️ INACTIVE users - consider removing
- ❌ No MFA - security risk, especially for console users
- Users with both console access and access keys

### CloudWatch Metrics (cloudwatch)

Shows metrics grouped by namespace:

| Field | Description |
|-------|-------------|
| Metric_Name | Name of the metric (e.g., CPUUtilization) |
| Dimensions | Resource identifiers (e.g., InstanceId=i-xxx) |
| Has_Alarm | Whether an alarm is configured for this metric |

**Important:** Metrics without alarms (❌ No) may indicate monitoring gaps.

### CloudWatch Alarms (cloudwatch)

Shows all configured alarms:

| Field | Description |
|-------|-------------|
| Alarm_Name | Name of the alarm |
| Namespace | AWS service (e.g., AWS/EC2, AWS/RDS) |
| Metric | Metric being monitored |
| State | Current alarm state |
| Condition | Threshold condition |

**Alarm states:**
- ✅ `OK` - Metric is within normal range
- 🚨 `ALARM` - Threshold breached, needs attention!
- ⚠️ `INSUFFICIENT_DATA` - Not enough data, check metric is reporting

## Prerequisites

- Python 3.12+
- AWS credentials configured (via `~/.aws/credentials`, environment variables, or IAM role)
- Appropriate IAM permissions (see [Required Permissions](#required-permissions))

## Installation

1. Clone or download the script:
   ```bash
   git clone <repository-url>
   cd aws-audit
   ```

2. Install dependencies:

### Option A: Global Install

```bash
pip install boto3 typer tabulate
```

### Option B: Virtual Environment (Recommended)

If you don't want to install packages globally on your machine, use a Python virtual environment:

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
# On Linux/macOS:
source venv/bin/activate

# On Windows:
venv\Scripts\activate

# Install dependencies inside the venv
pip install boto3 typer tabulate

# Run the script (while venv is activated)
python3 ./aws_system_audit.py -p <profile>

# When finished, deactivate the venv
deactivate
```

### Option C: Using pipx (for CLI tools)

If you package this as a CLI tool:

```bash
# Install pipx if you don't have it
pip install pipx

# Install your tool in isolated environment
pipx install .
```

### Quick Reference: Virtual Environment Commands

| Action | Command |
|--------|---------|
| Create venv | `python3 -m venv venv` |
| Activate (Linux/macOS) | `source venv/bin/activate` |
| Activate (Windows) | `venv\Scripts\activate` |
| Install packages | `pip install boto3 typer tabulate` |
| Freeze dependencies | `pip freeze > requirements.txt` |
| Install from requirements | `pip install -r requirements.txt` |
| Deactivate | `deactivate` |
| Delete venv | `rm -rf venv/` |

### requirements.txt

For convenience, create a `requirements.txt` file:

```txt
boto3>=1.28.0
typer>=0.9.0
tabulate>=0.9.0
```

Then install with:
```bash
pip install -r requirements.txt
```

## Usage

### Command Syntax

```bash
python3 ./aws_system_audit.py -p <profile> -a <audit_type>
```

| Flag | Description | Required |
|------|-------------|----------|
| `-p` | AWS profile or account to audit | Yes |
| `-a` | What to audit (see options below) | Optional |

### Examples

```bash
# Audit a specific AWS profile
python3 ./aws_system_audit.py -p wilsons-auctions-staging

# Audit with specific check
python3 ./aws_system_audit.py -p wilsons-auctions-staging -a billing

# Audit S3 only
python3 ./aws_system_audit.py -p my-client-prod -a s3

# Audit security groups only
python3 ./aws_system_audit.py -p my-client-prod -a sg

# Run all checks
python3 ./aws_system_audit.py -p my-client-prod -a all
```

### Audit Options (`-a`)

| Option | Description |
|--------|-------------|
| `billing` | Budgets, month-to-date spend, forecasts, top services |
| `s3` | S3 bucket policies and Block Public Access settings |
| `sg` | Security group rules, flags open SSH |
| `ec2` | EC2 instance inventory |
| `iam` | IAM roles and users, activity, MFA status |
| `cloudwatch` | CloudWatch metrics and alarms |
| `rds` | RDS instances/cluster versions |
| `rds-sg` | RDS security grouos attached to the instances/clusters |
| `lambda` | Runtime version information and permissions |

## Required Permissions

### Minimum IAM Policy

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "AuditReadOnly",
            "Effect": "Allow",
            "Action": [
                "budgets:DescribeBudgets",
                "ce:GetCostAndUsage",
                "ce:GetCostForecast",
                "s3:ListAllMyBuckets",
                "s3:GetBucketPolicy",
                "s3:GetPublicAccessBlock",
                "ec2:DescribeInstances",
                "ec2:DescribeSecurityGroupRules",
                "ec2:DescribeVolumes",
                "ec2:DescribeAddresses",
                "ec2:DescribeImages",
                "ec2:DescribeImageAttribute",
                "iam:ListRoles",
                "iam:GetRole",
                "iam:ListUsers",
                "iam:ListAccessKeys",
                "iam:GetAccessKeyLastUsed",
                "iam:ListMFADevices",
                "cloudwatch:ListMetrics",
                "cloudwatch:DescribeAlarms",
                "sts:GetCallerIdentity"
            ],
            "Resource": "*"
        }
    ]
}
```

### Optional: Account Contact Permissions

> **Note:** Account contact checks are disabled by default to protect client account privacy in multi-tenant/MSP environments. If you need this check for internal accounts, add:

```json
{
    "Effect": "Allow",
    "Action": [
        "account:GetContactInformation",
        "account:GetAlternateContact"
    ],
    "Resource": "*"
}
```

Additionally, AWS Account Management trusted access must be enabled at the organization level.

## Example Output

```
==================================================
  AWS Billing Audit - Account: 123456789012
==================================================

📊 BUDGETS
----------------------------------------
  ✅ Monthly-Budget: 1000.00 USD

💰 MONTH-TO-DATE SPEND
----------------------------------------
  Current spend: $432.15 USD

🔮 COST FORECAST (End of Month)
----------------------------------------
  Forecasted total: $892.50

📈 TOP 5 SERVICES BY COST
----------------------------------------
  $    210.00  Amazon Elastic Compute Cloud - Compute
  $    150.00  Amazon Relational Database Service
  $     45.00  Amazon Simple Storage Service
  $     20.00  AWS Lambda
  $      7.15  Amazon CloudWatch

🪣 S3 BUCKETS
#####################################################
Public_access and Bucket policy settings for bucket: my-bucket
#####################################################
✅ Block Public Access FULLY enabled for 'my-bucket'
  BlockPublicAcls:       ✅ True
  IgnorePublicAcls:      ✅ True
  BlockPublicPolicy:     ✅ True
  RestrictPublicBuckets: ✅ True

✅ No bucket policy on 'my-bucket'

🔒 SECURITY GROUPS
============================================================
🔒 Security Group: sg-0abc123def456
============================================================
  🚨 CRITICAL: SSH open to the world!
      Direction:   Inbound
      Protocol:    tcp
      Port Range:  22 - 22
      Source/Dest: 0.0.0.0/0

💾 UNATTACHED EBS VOLUMES
----------------------------------------
  ⚠️  vol-0abc123: 100 GB
  Total unattached: 100 GB

🌐 IDLE ELASTIC IPs
----------------------------------------
  ✅ No idle Elastic IPs

👤 ACCOUNT CONTACTS
----------------------------------------
  ⏭️  Automated check disabled (client privacy protection)
  📋 Manual check required via AWS Console → Account Settings

Auditing IAM ROLES Usage...
Role_Name              Message         Last_Used
old-lambda-role        NEVER-USED      N/A
legacy-ec2-role        1-year-or-more  2023-01-15

Auditing IAM USERS Usage...
User_Name    Status        Password_Last_Used         Access_Key_Last_Used    MFA_Enabled
admin        ✅ Active     2024-04-15                 2024-04-18              ✅ Yes
deploy-bot   ✅ Active     Never / No console access  2024-04-19              ❌ No
old-user     ⚠️  INACTIVE  2022-06-01                 Never used              ❌ No

Auditing CloudWatch METRICS...

============================================================
📊 Namespace: AWS/EC2
============================================================
Metric_Name              Dimensions                            Has_Alarm
CPUUtilization           InstanceId=i-0abc123                  ✅ Yes
StatusCheckFailed        InstanceId=i-0abc123                  ❌ No

Auditing CloudWatch ALARMS...

📈 Alarm States Summary:
  ✅ OK:                12
  🚨 ALARM:             1
  ⚠️  INSUFFICIENT_DATA: 3

Alarm_Name                    Namespace    Metric            State    Condition
high-cpu-web-server           AWS/EC2      CPUUtilization    ✅ OK    GreaterThanThreshold 80.0
rds-low-storage               AWS/RDS      FreeStorageSpace  🚨 ALARM LessThanThreshold 10000000000.0
```

## Configuration

### Environment Variables

| Variable | Description |
|----------|-------------|
| `AWS_PROFILE` | AWS CLI profile to use |
| `AWS_REGION` | AWS region (default: uses profile/config default) |
| `AWS_DEFAULT_REGION` | Fallback region setting |


## Notes

### Account Contacts Check

The account contacts check is intentionally disabled because:

- We manage client accounts and must protect their contact privacy
- Enabling AWS Account Management trusted access would expose client details
- Security posture > automation convenience

**Manual check required:**
1. Log into each account via AWS Console
2. Go to Account Settings → Alternate Contacts
3. Verify Primary, Billing, Operations, and Security contacts are set

### S3 Public Access

"Block Public Access = Off" does **not** mean a bucket is public. It means:
- The safety guard is disabled
- Actual access depends on bucket policies and ACLs
- The script checks both BPA settings AND policies

### Cross-Account Access

For multi-account setups, ensure:
1. Trust relationship allows your user/role to assume the target role
2. Target role has the required permissions
3. MFA may be required (check trust policy conditions)

## Troubleshooting

### AccessDeniedException

```
An error occurred (AccessDeniedException) when calling the GetContactInformation operation
```

**Cause:** AWS Account Management trusted access not enabled or blocked by SCP.
**Solution:** This check is skipped by design. Use AWS Console for manual verification.

### NoSuchBucketPolicy

This is expected for buckets without policies—the script handles this gracefully.

### Rate Limiting

For accounts with many resources, you may hit API rate limits. The script uses paginators but consider adding delays for very large accounts:

```python
import time
time.sleep(0.1)  # Add between API calls if needed
```

## License

Internal use only - GCDTech

## Contributing

1. Test changes against a non-production account first
2. Ensure new checks handle permission errors gracefully
3. Update this README when adding new audit functions