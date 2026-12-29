
from pydantic import BaseModel, Field
from typing import Literal


class InvestigationRequest(BaseModel):
    incident: str = Field(min_length=10)
    namespace: str = Field(default="default", min_length=1)
    severity: Literal["low", "medium", "high", "critical"] = "medium"


class InvestigationResponse(BaseModel):
    incident: str
    status: str
    symptoms: list[str] = Field(default_factory=list)
    likely_causes: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    tools_called: list[str] = Field(default_factory=list)
    tool_failures: list[str] = Field(default_factory=list)
    raw_report: str = ""
