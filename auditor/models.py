from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Status(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


@dataclass
class LabResult:
    lab_number: int
    name: str
    status: Status
    checks: dict[str, bool] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass
class GHASStatus:
    dependabot_alerts: bool = False
    dependabot_security_updates: bool = False
    code_scanning_enabled: bool = False
    secret_scanning_enabled: bool = False
    secret_scanning_push_protection: bool = False
    dependency_graph: bool = False


@dataclass
class InstanceReport:
    repo: str
    owner: str
    name: str
    ghas: GHASStatus = field(default_factory=GHASStatus)
    lab_results: list[LabResult] = field(default_factory=list)
    open_code_scanning_alerts: int = 0
    open_dependabot_alerts: int = 0
    open_secret_alerts: int = 0
    branch_protection_rules: list[str] = field(default_factory=list)
    has_dependency_review_workflow: bool = False
    llm_summary: Optional[str] = None
    error: Optional[str] = None

    @property
    def labs_passed(self) -> int:
        return sum(1 for r in self.lab_results if r.status == Status.PASS)

    @property
    def total_labs(self) -> int:
        return len(self.lab_results)
