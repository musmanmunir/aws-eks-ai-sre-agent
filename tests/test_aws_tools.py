
from unittest.mock import MagicMock, patch

from app.tools.aws import (
    get_aws_identity,
    get_ec2_health,
    get_cloudwatch_logs,
)


@patch("app.tools.aws.get_aws_session")
def test_get_aws_identity(mock_session):
    mock_sts = MagicMock()

    mock_session.return_value.client.return_value = mock_sts

    mock_sts.get_caller_identity.return_value = {
        "Account": "123456789012",
        "Arn": "arn:aws:iam::123456789012:user/test-user",
        "UserId": "AIDATESTUSER",
    }

    result = get_aws_identity()

    assert result["account"] == "123456789012"
    assert result["arn"].endswith("user/test-user")
    assert result["user_id"] == "AIDATESTUSER"


@patch("app.tools.aws.get_aws_session")
def test_get_ec2_health(mock_session):
    mock_ec2 = MagicMock()

    mock_session.return_value.client.return_value = mock_ec2

    mock_ec2.describe_instances.return_value = {
        "Reservations": [
            {
                "Instances": [
                    {
                        "InstanceId": "i-123456789",
                        "InstanceType": "t3.medium",
                        "State": {"Name": "running"},
                        "Placement": {
                            "AvailabilityZone": "us-east-1a"
                        },
                    }
                ]
            }
        ]
    }

    result = get_ec2_health()

    assert len(result) == 1
    assert result[0]["instance_id"] == "i-123456789"
    assert result[0]["state"] == "running"
    assert result[0]["instance_type"] == "t3.medium"
    assert result[0]["availability_zone"] == "us-east-1a"


@patch("app.tools.aws.get_aws_session")
def test_get_cloudwatch_logs(mock_session):
    mock_logs = MagicMock()

    mock_session.return_value.client.return_value = mock_logs

    mock_logs.filter_log_events.return_value = {
        "events": [
            {
                "timestamp": 1760000000000,
                "message": "Application returned HTTP 500",
            },
            {
                "timestamp": 1760000001000,
                "message": "Database connection failed",
            },
        ]
    }

    result = get_cloudwatch_logs(
        log_group="/application/production",
        region="us-east-1",
        minutes=30,
        limit=50,
    )

    assert len(result) == 2
    assert "HTTP 500" in result[0]["message"]
    assert "Database connection failed" in result[1]["message"]

    mock_logs.filter_log_events.assert_called_once()
