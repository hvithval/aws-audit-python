import typer
import boto3
import json
from botocore.exceptions import ClientError
from tabulate import tabulate


def audit_ec2(session):
    """Get EC2 AMIs"""

    typer.echo("Auditing EC2...")
    ec2_client = session.client("ec2")
    
    # --- AMIs ---
    paginator = ec2_client.get_paginator("describe_images")
    operation_parameters = {"Owners": ["self"], "IncludeDeprecated": True}
    page_iterator = paginator.paginate(**operation_parameters)

    ami_rows = []
    for amis_data in page_iterator:
        ami_rows.extend(_get_ami_info(amis_data))

    if ami_rows:
        print("\n📀 AMI Images")
        ami_headers = ['AMI-Name', 'Platform', 'Volume-Size', 'Volume-Type', 'Encrypted', 'Delete-on-Termination']
        print(tabulate(ami_rows, headers=ami_headers, tablefmt='tsv'))
    else:
        print("No images to analyze.")

    # --- Instances ---
    print("\n🖥️  EC2 Instances")
    instance_rows = []
    paginator_instances = ec2_client.get_paginator("describe_instances")
    
    for page in paginator_instances.paginate():
        for reservation in page["Reservations"]:
            for instance in reservation["Instances"]:
                instance_family = instance["InstanceType"].split(".")[0]
                
                # Get instance name from tags
                instance_name = "—"
                for tag in instance.get("Tags", []):
                    if tag["Key"] == "Name":
                        instance_name = tag["Value"]
                        break
                
                # Color state based on running/stopped
                state = instance['State']['Name']
                
                instance_rows.append([
                    instance_name,
                    instance['InstanceId'],
                    instance_family,
                    instance['InstanceType'],
                    state,
                    instance['Placement']['AvailabilityZone'],
                ])

    instance_headers = ['Name', 'Instance-ID', 'Family', 'Type', 'State', 'AZ']
    print(tabulate(instance_rows, headers=instance_headers, tablefmt='tsv'))


def _get_ami_info(amis_data):
    """get info from the AMI, returns rows for tabulate"""
    rows = []
    
    for ami_info in amis_data["Images"]:
        for block_device in ami_info["BlockDeviceMappings"]:
            ebs = block_device.get("Ebs")
            if ebs:
                rows.append([
                    ami_info["Name"],
                    ami_info["PlatformDetails"],
                    ebs.get('VolumeSize', '—'),
                    ebs.get('VolumeType', '—'),
                    '❌' if not ebs.get('Encrypted') else '✅',
                    '✅' if ebs.get('DeleteOnTermination') else '❌',
                ])
    
    return rows
