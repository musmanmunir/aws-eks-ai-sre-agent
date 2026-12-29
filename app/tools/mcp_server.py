
from mcp.server import MCPServer

from app.tools.kubernetes import (
    get_pod_health,
    get_deployment_health,
    get_node_health,
    get_pod_logs,
    get_pod_events,
)

from app.tools.aws import (
    get_aws_identity,
    get_ec2_health,
    get_cloudwatch_logs,
)


mcp = MCPServer(
    "AI SRE Investigation Tools",
    version="1.0.0",
)


# Kubernetes tools

@mcp.tool()
def inspect_pods(namespace: str = "default") -> list[dict]:
    """Inspect pod status, readiness and container restarts."""
    return get_pod_health(namespace)


@mcp.tool()
def inspect_deployments(namespace: str = "default") -> list[dict]:
    """Inspect deployment replica availability."""
    return get_deployment_health(namespace)


@mcp.tool()
def inspect_nodes() -> list[dict]:
    """Inspect Kubernetes node readiness."""
    return get_node_health()


@mcp.tool()
def inspect_pod_logs(
    pod_name: str,
    namespace: str = "default",
    tail_lines: int = 100,
) -> dict:
    """Retrieve recent logs from a Kubernetes pod."""
    return get_pod_logs(pod_name, namespace, tail_lines)


# AWS tools

@mcp.tool()
def inspect_aws_identity() -> dict:
    """Identify the AWS account and IAM identity in use."""
    return get_aws_identity()


@mcp.tool()
def inspect_ec2_instances(region: str = "us-east-1") -> list[dict]:
    """Inspect EC2 instances and their current states."""
    return get_ec2_health(region)


@mcp.tool()
def inspect_cloudwatch_logs(
    log_group: str,
    region: str = "us-east-1",
    minutes: int = 30,
    limit: int = 50,
) -> list[dict]:
    """Retrieve recent CloudWatch log events."""
    return get_cloudwatch_logs(log_group, region, minutes, limit)


if __name__ == "__main__":
    mcp.run(transport="stdio")

@mcp.tool()
def inspect_pod_events(
    pod_name: str,
    namespace: str = "default",
) -> list:
    """Inspect Kubernetes events for a specific pod."""

    return get_pod_events(pod_name, namespace)
