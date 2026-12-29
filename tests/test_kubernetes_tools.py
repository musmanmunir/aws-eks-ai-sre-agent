from datetime import datetime, timezone
from types import SimpleNamespace

from unittest.mock import MagicMock, patch

from app.tools.kubernetes import (
    get_pod_health,
    get_deployment_health,
    get_node_health,
    get_pod_logs,
    get_pod_events,
)


@patch("app.tools.kubernetes.get_kubernetes_client")
def test_get_pod_health(mock_client):
    mock_core = MagicMock()
    mock_apps = MagicMock()
    mock_client.return_value = (mock_core, mock_apps)

    mock_pod = MagicMock()
    mock_pod.metadata.name = "api-pod"
    mock_pod.spec.node_name = "worker-1"
    mock_pod.status.phase = "Running"

    mock_container = MagicMock()
    mock_container.restart_count = 2
    mock_container.ready = True

    mock_pod.status.container_statuses = [mock_container]
    mock_core.list_namespaced_pod.return_value.items = [mock_pod]

    result = get_pod_health("production")

    assert len(result) == 1
    assert result[0]["name"] == "api-pod"
    assert result[0]["phase"] == "Running"
    assert result[0]["restarts"] == 2
    assert result[0]["ready"] is True


@patch("app.tools.kubernetes.get_kubernetes_client")
def test_get_deployment_health(mock_client):
    mock_core = MagicMock()
    mock_apps = MagicMock()
    mock_client.return_value = (mock_core, mock_apps)

    deployment = MagicMock()
    deployment.metadata.name = "api"
    deployment.spec.replicas = 3
    deployment.status.available_replicas = 2

    mock_apps.list_namespaced_deployment.return_value.items = [
        deployment
    ]

    result = get_deployment_health("production")

    assert len(result) == 1
    assert result[0]["name"] == "api"
    assert result[0]["desired_replicas"] == 3
    assert result[0]["available_replicas"] == 2
    assert result[0]["healthy"] is False


@patch("app.tools.kubernetes.get_kubernetes_client")
def test_get_node_health(mock_client):
    mock_core = MagicMock()
    mock_apps = MagicMock()
    mock_client.return_value = (mock_core, mock_apps)

    node = MagicMock()
    node.metadata.name = "worker-1"

    condition = MagicMock()
    condition.type = "Ready"
    condition.status = "True"

    node.status.conditions = [condition]
    mock_core.list_node.return_value.items = [node]

    result = get_node_health()

    assert len(result) == 1
    assert result[0]["name"] == "worker-1"
    assert result[0]["status"] == "Ready"
    assert result[0]["healthy"] is True


@patch("app.tools.kubernetes.get_kubernetes_client")
def test_get_pod_logs(mock_client):
    mock_core = MagicMock()
    mock_apps = MagicMock()
    mock_client.return_value = (mock_core, mock_apps)

    mock_core.read_namespaced_pod_log.return_value = (
        "Application started successfully"
    )

    result = get_pod_logs(
        pod_name="api-pod",
        namespace="production",
        tail_lines=50
    )

    assert result["pod"] == "api-pod"
    assert result["namespace"] == "production"
    assert "Application started" in result["logs"]
    mock_core.read_namespaced_pod_log.assert_called_once_with(
        name="api-pod",
        namespace="production",
        tail_lines=50
    )



def test_get_pod_events(monkeypatch):
    timestamp = datetime.now(timezone.utc)

    mock_event = SimpleNamespace(
        type="Warning",
        reason="Failed",
        message="Failed to pull image: DNS lookup failed",
        count=5,
        source=SimpleNamespace(component="kubelet"),
        last_timestamp=timestamp,
    )

    class MockCoreV1:
        def list_namespaced_event(self, namespace, field_selector):
            assert namespace == "default"
            assert field_selector == (
                "involvedObject.kind=Pod,"
                "involvedObject.name=nginx-test"
            )

            return SimpleNamespace(items=[mock_event])

    monkeypatch.setattr(
        "app.tools.kubernetes.get_kubernetes_client",
        lambda: (MockCoreV1(), None),
    )

    result = get_pod_events("nginx-test", "default")

    assert len(result) == 1
    assert result[0]["type"] == "Warning"
    assert result[0]["reason"] == "Failed"
    assert "DNS lookup failed" in result[0]["message"]
    assert result[0]["count"] == 5
    assert result[0]["source"] == "kubelet"
    assert result[0]["last_seen"] == timestamp.isoformat()


def test_get_pod_events_empty(monkeypatch):
    class MockCoreV1:
        def list_namespaced_event(self, namespace, field_selector):
            return SimpleNamespace(items=[])

    monkeypatch.setattr(
        "app.tools.kubernetes.get_kubernetes_client",
        lambda: (MockCoreV1(), None),
    )

    result = get_pod_events("nginx-test", "default")

    assert result == []
