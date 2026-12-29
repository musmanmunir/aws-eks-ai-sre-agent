from kubernetes.client.exceptions import ApiException
from kubernetes import client, config
from kubernetes.config.config_exception import ConfigException


def get_kubernetes_client():
    """
    Load Kubernetes configuration.

    Locally: use ~/.kube/config
    In EKS: use the pod's service account.
    """
    try:
        config.load_incluster_config()
    except ConfigException:
        config.load_kube_config()

    return client.CoreV1Api(), client.AppsV1Api()


def get_pod_health(namespace: str = "default"):
    core_v1, _ = get_kubernetes_client()

    pods = core_v1.list_namespaced_pod(namespace)

    results = []

    for pod in pods.items:
        results.append({
            "name": pod.metadata.name,
            "namespace": namespace,
            "phase": pod.status.phase,
            "node": pod.spec.node_name,
            "restarts": sum(
                container.restart_count
                for container in (pod.status.container_statuses or [])
            ),
            "ready": all(
                container.ready
                for container in (pod.status.container_statuses or [])
            ) if pod.status.container_statuses else False
        })

    return results


def get_deployment_health(namespace: str = "default"):
    _, apps_v1 = get_kubernetes_client()

    deployments = apps_v1.list_namespaced_deployment(namespace)

    results = []

    for deployment in deployments.items:
        desired = deployment.spec.replicas or 0
        available = deployment.status.available_replicas or 0

        results.append({
            "name": deployment.metadata.name,
            "namespace": namespace,
            "desired_replicas": desired,
            "available_replicas": available,
            "healthy": available >= desired
        })

    return results


def get_node_health():
    core_v1, _ = get_kubernetes_client()

    nodes = core_v1.list_node()

    results = []

    for node in nodes.items:
        conditions = node.status.conditions or []

        ready_condition = next(
            (
                condition.status
                for condition in conditions
                if condition.type == "Ready"
            ),
            "Unknown"
        )

        results.append({
            "name": node.metadata.name,
            "status": "Ready" if ready_condition == "True" else "NotReady",
            "healthy": ready_condition == "True"
        })

    return results



def get_pod_logs(
    pod_name: str,
    namespace: str = "default",
    tail_lines: int = 100
):
    core_v1, _ = get_kubernetes_client()

    try:
        logs = core_v1.read_namespaced_pod_log(
            name=pod_name,
            namespace=namespace,
            tail_lines=tail_lines
        )

        return {
            "pod": pod_name,
            "namespace": namespace,
            "status": "available",
            "logs": logs
        }

    except ApiException as exc:
        if exc.status == 400:
            return {
                "pod": pod_name,
                "namespace": namespace,
                "status": "unavailable",
                "reason": "Container has not started or is not ready for log retrieval."
            }

        return {
            "pod": pod_name,
            "namespace": namespace,
            "status": "error",
            "reason": f"Kubernetes API error: {exc.status}"
        }


def get_pod_events(pod_name: str, namespace: str = "default"):
    """Retrieve Kubernetes events associated with a specific pod."""

    core_v1, _ = get_kubernetes_client()

    response = core_v1.list_namespaced_event(
        namespace=namespace,
        field_selector=(
            f"involvedObject.kind=Pod,"
            f"involvedObject.name={pod_name}"
        ),
    )

    events = []

    for event in response.items:
        events.append({
            "type": event.type,
            "reason": event.reason,
            "message": event.message,
            "count": event.count,
            "source": event.source.component if event.source else None,
            "last_seen": (
                event.last_timestamp.isoformat()
                if event.last_timestamp else None
            ),
        })

    return events
