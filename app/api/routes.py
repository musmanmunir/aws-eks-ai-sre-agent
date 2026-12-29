
import re

from fastapi import APIRouter, HTTPException

from app.agent.engine import investigate_incident
from app.models.schemas import (
    InvestigationRequest,
    InvestigationResponse,
)

router = APIRouter()

SECTION_NAMES = {
    "SYMPTOMS",
    "LIKELY CAUSES",
    "EVIDENCE",
    "RECOMMENDATIONS",
}


def parse_report(report: str) -> dict:
    sections = {name: [] for name in SECTION_NAMES}
    current_section = None

    for line in report.splitlines():
        line = line.strip()

        # Remove Markdown heading markers and bold formatting.
        normalized = re.sub(r"^#+\s*", "", line)
        normalized = normalized.replace("**", "").replace("__", "")
        normalized = normalized.rstrip(":").strip().upper()

        if normalized in SECTION_NAMES:
            current_section = normalized
            continue

        if current_section and line:
            cleaned = re.sub(r"^[-*•\s]+", "", line).strip()

            if cleaned:
                sections[current_section].append(cleaned)

    return sections


@router.get("/health")
async def health():
    return {"status": "healthy", "service": "ai-sre-agent"}


@router.get("/ready")
async def readiness():
    return {"status": "ready"}


@router.post(
    "/investigate",
    response_model=InvestigationResponse,
)
async def investigate(request: InvestigationRequest):
    try:
        result = await investigate_incident(
            incident=request.incident,
            namespace=request.namespace,
            severity=request.severity,
        )

        sections = parse_report(result["report"])

        return InvestigationResponse(
            incident=request.incident,
            status=result["status"],
            symptoms=sections["SYMPTOMS"],
            likely_causes=sections["LIKELY CAUSES"],
            evidence=sections["EVIDENCE"],
            recommendations=sections["RECOMMENDATIONS"],
            tools_called=result["tools_called"],
            tool_failures=result["failures"],
            raw_report=result["report"],
        )

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Incident investigation failed: {type(exc).__name__}",
        ) from exc
