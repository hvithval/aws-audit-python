import boto3
import typer
from collections import defaultdict
from tabulate import tabulate


def audit_sg(session):
    """Audit Security Groups"""
    ec2_client = session.client("ec2")
    paginator = ec2_client.get_paginator("describe_security_group_rules")

    # Group rules by SG ID
    sg_rules = defaultdict(list)

    for page in paginator.paginate():
        for rule in page["SecurityGroupRules"]:
            sg_rules[rule["GroupId"]].append(rule)

    # Print grouped by SG
    for group_id, rules in sg_rules.items():
        print(f"\n🔒 Security Group: {group_id}")
        
        rows = []
        for rule in rules:
            rows.append(_format_rule(rule))

        headers = ['Status', 'Direction', 'Protocol', 'Port Range', 'Source/Dest']
        print(tabulate(rows, headers=headers, tablefmt='itv'))


def _format_rule(rule):
    """Format a single rule as a table row."""
    direction = "Inbound" if rule["IsEgress"] == False else "Outbound"
    
    # Clean up protocol display
    protocol = rule["IpProtocol"]
    if protocol == "-1":
        protocol = "All"
    
    # Clean up port range display
    from_port = rule.get("FromPort", -1)
    to_port = rule.get("ToPort", -1)
    
    if from_port == -1 and to_port == -1:
        port_range = "All"
    elif from_port == to_port:
        port_range = str(from_port)
    else:
        port_range = f"{from_port}-{to_port}"
    
    source_dest = (
        rule.get("CidrIpv4")
        or rule.get("CidrIpv6")
        or rule.get("ReferencedGroupInfo", {}).get("GroupId", "N/A")
    )

    # Check for risky rules
    is_port_22 = from_port == 22
    is_open_to_world = source_dest in ["0.0.0.0/0", "::/0"]

    if is_port_22 and is_open_to_world and direction == "Inbound":
        status = "🚨 CRITICAL"
    elif is_port_22:
        status = "⚠️  SSH"
    elif is_open_to_world and direction == "Inbound":
        status = "⚠️  Open"
    else:
        status = "✅"

    return [status, direction, protocol, port_range, source_dest]
