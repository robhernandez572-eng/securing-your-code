"""Per-lab completion checks for the GHAS workshop."""

from .github_client import GitHubClient
from .models import GHASStatus, InstanceReport, LabResult, Status


def _build_ghas_status(client: GitHubClient, owner: str, repo: str) -> GHASStatus:
    sa = client.get_security_analysis(owner, repo)

    def _enabled(block: dict, key: str) -> bool:
        return sa.get(key, {}).get("status") == "enabled"

    return GHASStatus(
        dependency_graph=_enabled(sa, "dependency_graph"),
        dependabot_alerts=_enabled(sa, "dependabot_alerts"),
        dependabot_security_updates=_enabled(sa, "dependabot_security_updates"),
        code_scanning_enabled=_enabled(sa, "code_scanning"),
        secret_scanning_enabled=_enabled(sa, "secret_scanning"),
        secret_scanning_push_protection=_enabled(sa, "secret_scanning_push_protection"),
    )


def _lab1(report: InstanceReport) -> LabResult:
    """Lab 1 — Enable Dependabot, Code Scanning, Secret Scanning."""
    g = report.ghas
    checks = {
        "Dependency graph enabled": g.dependency_graph,
        "Dependabot alerts enabled": g.dependabot_alerts,
        "Dependabot security updates enabled": g.dependabot_security_updates,
        "Code scanning enabled": g.code_scanning_enabled,
        "Secret scanning enabled": g.secret_scanning_enabled,
    }
    notes = [k for k, v in checks.items() if not v]
    return LabResult(
        lab_number=1,
        name="GHAS Feature Introduction",
        status=Status.PASS if all(checks.values()) else Status.FAIL,
        checks=checks,
        notes=[f"Not yet enabled: {n}" for n in notes],
    )


def _lab2(report: InstanceReport) -> LabResult:
    """Lab 2 — Reviewing & Managing Alerts (expects active alerts to exist)."""
    has_alerts = (
        report.open_code_scanning_alerts > 0
        or report.open_dependabot_alerts > 0
        or report.open_secret_alerts > 0
    )
    checks = {
        "Security alerts exist for review": has_alerts,
        "Code scanning enabled": report.ghas.code_scanning_enabled,
        "Dependabot alerts enabled": report.ghas.dependabot_alerts,
    }
    return LabResult(
        lab_number=2,
        name="Reviewing and Managing Security Alerts",
        status=Status.PASS if all(checks.values()) else Status.FAIL,
        checks=checks,
        notes=(
            []
            if has_alerts
            else ["No open alerts found — ensure GHAS features are enabled and have run"]
        ),
    )


def _lab3(report: InstanceReport, client: GitHubClient, owner: str, repo: str) -> LabResult:
    """Lab 3 — Code scanning blocks PRs (branch protection / rulesets)."""
    rulesets = client.list_rulesets(owner, repo)
    protection = client.get_branch_protection(owner, repo, "main")

    ruleset_blocks_scan = any(
        any(
            r.get("type") in ("code_scanning", "required_status_checks")
            for r in rs.get("rules", [])
        )
        for rs in rulesets
    )

    bp_blocks_scan = bool(
        protection.get("required_status_checks", {}).get("contexts")
    )

    prs = client.list_pull_requests(owner, repo, state="open")
    has_failing_scan_pr = any(
        "patch" in (pr.get("head", {}).get("ref") or "").lower() for pr in prs
    )

    checks = {
        "Branch protection / ruleset requires code scanning": ruleset_blocks_scan or bp_blocks_scan,
        "Code scanning enabled": report.ghas.code_scanning_enabled,
        "Open PR with code scanning check (expected failing)": has_failing_scan_pr,
    }
    notes = []
    if not (ruleset_blocks_scan or bp_blocks_scan):
        notes.append("No branch protection or ruleset requiring code scanning found on main")
    return LabResult(
        lab_number=3,
        name="Code Scanning — Block Vulnerable PRs",
        status=Status.PASS if checks["Branch protection / ruleset requires code scanning"] and checks["Code scanning enabled"] else Status.FAIL,
        checks=checks,
        notes=notes,
    )


def _lab4(report: InstanceReport, client: GitHubClient, owner: str, repo: str) -> LabResult:
    """Lab 4 — Dependency Review workflow present."""
    workflows = client.list_workflows(owner, repo)
    dep_review = any(
        "dependency" in (w.get("name") or "").lower()
        or "dependency-review" in (w.get("path") or "").lower()
        for w in workflows
    )
    if not dep_review:
        dep_review = client.file_exists(
            owner, repo, ".github/workflows/dependency-review.yml"
        ) or client.file_exists(
            owner, repo, ".github/workflows/dependency_review.yml"
        )

    checks = {
        "Dependency Review workflow present": dep_review,
        "Dependency graph enabled": report.ghas.dependency_graph,
    }
    return LabResult(
        lab_number=4,
        name="Dependency Review — Block Vulnerable Deps",
        status=Status.PASS if dep_review else Status.FAIL,
        checks=checks,
        notes=(
            []
            if dep_review
            else ["Add .github/workflows/dependency-review.yml to block vulnerable deps in PRs"]
        ),
    )


def _lab5(report: InstanceReport) -> LabResult:
    """Lab 5 — Secret Scanning with Push Protection."""
    checks = {
        "Secret scanning enabled": report.ghas.secret_scanning_enabled,
        "Secret scanning push protection enabled": report.ghas.secret_scanning_push_protection,
    }
    return LabResult(
        lab_number=5,
        name="Secret Scanning — Push Protection",
        status=Status.PASS if all(checks.values()) else Status.FAIL,
        checks=checks,
        notes=[k for k, v in checks.items() if not v],
    )


def _lab6_ec(report: InstanceReport, client: GitHubClient, owner: str, repo: str) -> LabResult:
    """Lab 6 EC — Advanced CodeQL (custom queries workflow)."""
    workflows = client.list_workflows(owner, repo)
    has_codeql = any(
        "codeql" in (w.get("name") or "").lower()
        or "codeql" in (w.get("path") or "").lower()
        for w in workflows
    )
    checks = {
        "CodeQL workflow present": has_codeql,
        "Code scanning enabled": report.ghas.code_scanning_enabled,
    }
    return LabResult(
        lab_number=6,
        name="Extra Credit — Advanced CodeQL",
        status=Status.PASS if has_codeql else Status.FAIL,
        checks=checks,
        notes=([] if has_codeql else ["CodeQL workflow not found"]),
    )


def run_all_checks(
    client: GitHubClient, owner: str, repo: str
) -> InstanceReport:
    report = InstanceReport(repo=f"{owner}/{repo}", owner=owner, name=repo)

    try:
        report.ghas = _build_ghas_status(client, owner, repo)
        report.open_code_scanning_alerts = len(client.get_code_scanning_alerts(owner, repo))
        report.open_dependabot_alerts = len(client.get_dependabot_alerts(owner, repo))
        report.open_secret_alerts = len(client.get_secret_scanning_alerts(owner, repo))

        report.lab_results = [
            _lab1(report),
            _lab2(report),
            _lab3(report, client, owner, repo),
            _lab4(report, client, owner, repo),
            _lab5(report),
            _lab6_ec(report, client, owner, repo),
        ]
    except Exception as exc:
        report.error = str(exc)

    return report
