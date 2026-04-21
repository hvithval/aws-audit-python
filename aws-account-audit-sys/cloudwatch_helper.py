import typer
import boto3
from collections import defaultdict
from tabulate import tabulate
from botocore.exceptions import ClientError


def audit_cloudwatch(session):
    """Audit CloudWatch metrics and alarms"""

    cw_client = session.client("cloudwatch")

    # Get all alarms first (to cross-reference)
    alarms_by_metric = _get_alarms_by_metric(cw_client)

    # Audit metrics
    audit_cloudwatch_metrics(cw_client, alarms_by_metric)

    print("\n")

    # Audit alarms summary
    audit_cloudwatch_alarms(cw_client)


def audit_cloudwatch_metrics(cw_client, alarms_by_metric):
    """Get CloudWatch metrics and check if alarms exist"""

    typer.echo("Auditing CloudWatch METRICS...")

    paginator = cw_client.get_paginator("list_metrics")

    # Group metrics by namespace
    metrics_by_namespace = defaultdict(list)

    for page in paginator.paginate():
        for metric in page["Metrics"]:
            namespace = metric["Namespace"]
            metric_name = metric["MetricName"]
            dimensions = metric.get("Dimensions", [])

            # Create a key to match with alarms
            metric_key = _create_metric_key(namespace, metric_name, dimensions)
            has_alarm = "✅ Yes" if metric_key in alarms_by_metric else "❌ No"

            # Format dimensions for display
            dim_str = ", ".join([f"{d['Name']}={d['Value']}" for d in dimensions]) or "N/A"

            metrics_by_namespace[namespace].append({
                "metric_name": metric_name,
                "dimensions": dim_str,
                "has_alarm": has_alarm,
                "alarm_names": alarms_by_metric.get(metric_key, [])
            })

    # Print grouped by namespace
    for namespace, metrics in sorted(metrics_by_namespace.items()):
        print(f"\n{'='*60}")
        print(f"📊 Namespace: {namespace}")
        print(f"{'='*60}")

        rows = []
        for m in metrics[:20]:  # Limit to 20 per namespace to avoid overwhelming output
            alarm_names = ", ".join(m["alarm_names"]) if m["alarm_names"] else "-"
            rows.append([
                m["metric_name"],
                m["dimensions"][:50],  # Truncate long dimensions
                m["has_alarm"],
            ])

        headers = ["Metric_Name", "Dimensions", "Has_Alarm"]
        print(tabulate(rows, headers=headers, tablefmt="simple"))

        if len(metrics) > 20:
            print(f"  ... and {len(metrics) - 20} more metrics in this namespace")


def audit_cloudwatch_alarms(cw_client):
    """Get CloudWatch alarms summary"""

    typer.echo("Auditing CloudWatch ALARMS...")

    paginator = cw_client.get_paginator("describe_alarms")

    rows = []
    alarm_states = {"OK": 0, "ALARM": 0, "INSUFFICIENT_DATA": 0}

    for page in paginator.paginate():
        for alarm in page.get("MetricAlarms", []):
            alarm_name = alarm["AlarmName"]
            namespace = alarm.get("Namespace", "N/A")
            metric_name = alarm.get("MetricName", "N/A")
            state = alarm["StateValue"]
            threshold = alarm.get("Threshold", "N/A")
            comparison = alarm.get("ComparisonOperator", "N/A")

            alarm_states[state] = alarm_states.get(state, 0) + 1

            # Status indicator
            if state == "ALARM":
                status = "🚨 ALARM"
            elif state == "OK":
                status = "✅ OK"
            else:
                status = "⚠️  INSUFFICIENT_DATA"

            rows.append([
                alarm_name[:40],
                namespace,
                metric_name,
                status,
                f"{comparison} {threshold}"
            ])

    # Summary
    print(f"\n📈 Alarm States Summary:")
    print(f"  ✅ OK:                {alarm_states['OK']}")
    print(f"  🚨 ALARM:             {alarm_states['ALARM']}")
    print(f"  ⚠️  INSUFFICIENT_DATA: {alarm_states['INSUFFICIENT_DATA']}")
    print()

    if rows:
        headers = ["Alarm_Name", "Namespace", "Metric", "State", "Condition"]
        print(tabulate(rows, headers=headers, tablefmt="simple"))
    else:
        print("⚠️  No CloudWatch alarms configured!")


def _get_alarms_by_metric(cw_client):
    """Build a lookup of metrics that have alarms"""

    alarms_by_metric = defaultdict(list)

    paginator = cw_client.get_paginator("describe_alarms")

    for page in paginator.paginate():
        for alarm in page.get("MetricAlarms", []):
            namespace = alarm.get("Namespace", "")
            metric_name = alarm.get("MetricName", "")
            dimensions = alarm.get("Dimensions", [])

            metric_key = _create_metric_key(namespace, metric_name, dimensions)
            alarms_by_metric[metric_key].append(alarm["AlarmName"])

    return alarms_by_metric


def _create_metric_key(namespace, metric_name, dimensions):
    """Create a unique key for a metric to match with alarms"""

    # Sort dimensions for consistent matching
    dim_str = "|".join(sorted([f"{d['Name']}:{d['Value']}" for d in dimensions]))
    return f"{namespace}|{metric_name}|{dim_str}"


def audit_cloudwatch_metrics_without_alarms(session, namespaces=None):
    """Find important metrics that don't have alarms - focused report"""

    typer.echo("Auditing METRICS WITHOUT ALARMS...")

    cw_client = session.client("cloudwatch")

    # Default to common important namespaces
    if namespaces is None:
        namespaces = [
            "AWS/EC2",
            "AWS/RDS",
            "AWS/ELB",
            "AWS/ApplicationELB",
            "AWS/Lambda",
            "AWS/SQS",
            "AWS/ECS",
        ]

    # Important metrics that should typically have alarms
    important_metrics = {
        "AWS/EC2": ["CPUUtilization", "StatusCheckFailed", "StatusCheckFailed_Instance", "StatusCheckFailed_System"],
        "AWS/RDS": ["CPUUtilization", "FreeStorageSpace", "DatabaseConnections", "FreeableMemory"],
        "AWS/ApplicationELB": ["TargetResponseTime", "HTTPCode_Target_5XX_Count", "UnHealthyHostCount"],
        "AWS/ELB": ["UnHealthyHostCount", "Latency", "HTTPCode_Backend_5XX"],
        "AWS/Lambda": ["Errors", "Throttles", "Duration"],
        "AWS/SQS": ["ApproximateNumberOfMessagesVisible", "ApproximateAgeOfOldestMessage"],
        "AWS/ECS": ["CPUUtilization", "MemoryUtilization"],
    }

    alarms_by_metric = _get_alarms_by_metric(cw_client)

    print(f"\n{'='*60}")
    print("⚠️  IMPORTANT METRICS WITHOUT ALARMS")
    print(f"{'='*60}\n")

    for namespace in namespaces:
        paginator = cw_client.get_paginator("list_metrics")
        
        missing_alarms = []

        try:
            for page in paginator.paginate(Namespace=namespace):
                for metric in page["Metrics"]:
                    metric_name = metric["MetricName"]
                    dimensions = metric.get("Dimensions", [])

                    # Check if this is an important metric
                    if metric_name in important_metrics.get(namespace, []):
                        metric_key = _create_metric_key(namespace, metric_name, dimensions)

                        if metric_key not in alarms_by_metric:
                            dim_str = ", ".join([f"{d['Name']}={d['Value']}" for d in dimensions]) or "N/A"
                            missing_alarms.append([metric_name, dim_str[:60]])

        except ClientError as e:
            print(f"  ❌ Error accessing {namespace}: {e}")
            continue

        if missing_alarms:
            print(f"📊 {namespace}:")
            for metric_name, dimensions in missing_alarms[:10]:
                print(f"  ⚠️  {metric_name} ({dimensions})")
            if len(missing_alarms) > 10:
                print(f"  ... and {len(missing_alarms) - 10} more")
            print()

    print("💡 Consider adding alarms for these metrics to improve monitoring coverage.")