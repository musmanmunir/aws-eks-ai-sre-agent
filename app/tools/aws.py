
import boto3
from datetime import datetime, timedelta, timezone


def get_aws_session():
    """
    Create an AWS session.

    Locally: uses the configured AWS profile.
    In EKS: uses the pod's assigned AWS IAM role.
    """
    return boto3.Session()


def get_aws_identity():
    session = get_aws_session()
    sts = session.client("sts")

    identity = sts.get_caller_identity()

    return {
        "account": identity["Account"],
        "arn": identity["Arn"],
        "user_id": identity["UserId"],
    }


def get_ec2_health(region: str = "us-east-1"):
    session = get_aws_session()
    ec2 = session.client("ec2", region_name=region)

    response = ec2.describe_instances()

    instances = []

    for reservation in response["Reservations"]:
        for instance in reservation["Instances"]:
            instances.append({
                "instance_id": instance["InstanceId"],
                "instance_type": instance["InstanceType"],
                "state": instance["State"]["Name"],
                "availability_zone": instance["Placement"][
                    "AvailabilityZone"
                ],
            })

    return instances


def get_cloudwatch_logs(
    log_group: str,
    region: str = "us-east-1",
    minutes: int = 30,
    limit: int = 50,
):
    session = get_aws_session()
    logs = session.client("logs", region_name=region)

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(minutes=minutes)

    response = logs.filter_log_events(
        logGroupName=log_group,
        startTime=int(start_time.timestamp() * 1000),
        endTime=int(end_time.timestamp() * 1000),
        limit=limit,
    )

    return [
        {
            "timestamp": event["timestamp"],
            "message": event["message"],
        }
        for event in response.get("events", [])
    ]
