from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class AgentOutput:
    agent_name: str
    stage_order: int
    status: str = "completed"
    started_at: datetime = field(default_factory=utcnow)
    completed_at: datetime = field(default_factory=utcnow)
    duration_ms: int = 0
    input_summary: Dict[str, Any] = field(default_factory=dict)
    output_summary: Dict[str, Any] = field(default_factory=dict)
    findings: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    logs: List[str] = field(default_factory=list)


class BaseAgent(ABC):
    agent_name: str = "BaseAgent"
    stage_order: int = 0

    def execute(self, payload: Dict[str, Any]) -> AgentOutput:
        started = utcnow()
        logs = [f"[{started.isoformat()}] {self.agent_name} started."]
        try:
            out = self._run(payload, logs)
            completed = utcnow()
            out.started_at = started
            out.completed_at = completed
            out.duration_ms = max(1, int((completed - started).total_seconds() * 1000))
            out.logs.append(
                f"[{completed.isoformat()}] {self.agent_name} finished with status={out.status} in {out.duration_ms}ms."
            )
            return out
        except Exception as exc:
            completed = utcnow()
            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="failed",
                started_at=started,
                completed_at=completed,
                duration_ms=max(1, int((completed - started).total_seconds() * 1000)),
                input_summary={"error_context": str(list(payload.keys()))},
                output_summary={},
                findings=[],
                evidence=[],
                errors=[f"{type(exc).__name__}: {exc}"],
                recommendations=["Verify input payload and media integrity before re-running."],
                logs=logs + [f"[{completed.isoformat()}] ERROR: {exc}"],
            )

    @abstractmethod
    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        pass
