import app.api.routes as routes
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import parse_report

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_readiness_endpoint():
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_investigation_validation():
    response = client.post(
        "/investigate",
        json={
            "incident": "Short",
            "namespace": "default",
            "severity": "high",
        },
    )

    assert response.status_code == 422


def test_parse_report():
    report = """
    ## SYMPTOMS
    - Two pods are pending.

    ## LIKELY CAUSES
    - Image pull failure.

    ## EVIDENCE
    - Docker Hub DNS lookup failed.

    ## RECOMMENDATIONS
    - Investigate cluster DNS connectivity.
    """

    result = parse_report(report)

    assert result["SYMPTOMS"] == ["Two pods are pending."]
    assert result["LIKELY CAUSES"] == ["Image pull failure."]
    assert result["EVIDENCE"] == ["Docker Hub DNS lookup failed."]
    assert result["RECOMMENDATIONS"] == [
        "Investigate cluster DNS connectivity."
    ]


def test_investigation_success(monkeypatch):
    async def fake_investigate_incident(**kwargs):
        return {
            "status": "completed",
            "report": """
            ## SYMPTOMS
            - Two nginx pods are pending.

            ## LIKELY CAUSES
            - Image pull failure.

            ## EVIDENCE
            - Docker Hub DNS lookup failed.

            ## RECOMMENDATIONS
            - Investigate cluster DNS connectivity.
            """,
            "tools_called": ["inspect_pods", "inspect_pod_events"],
            "failures": [],
        }

    monkeypatch.setattr(
        routes,
        "investigate_incident",
        fake_investigate_incident,
    )

    response = client.post(
        "/investigate",
        json={
            "incident": "Two nginx pods are stuck in Pending state",
            "namespace": "default",
            "severity": "high",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "completed"
    assert data["symptoms"] == ["Two nginx pods are pending."]
    assert data["likely_causes"] == ["Image pull failure."]
    assert data["evidence"] == ["Docker Hub DNS lookup failed."]
    assert data["recommendations"] == [
        "Investigate cluster DNS connectivity."
    ]
    assert data["tools_called"] == [
        "inspect_pods",
        "inspect_pod_events",
    ]
    assert data["tool_failures"] == []
