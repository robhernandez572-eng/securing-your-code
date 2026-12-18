import subprocess
import json
from typing import Any


class GitHubClient:
    """Thin wrapper around `gh api` for GitHub REST calls."""

    def __init__(self, token: str | None = None):
        self._token = token

    def _get(self, path: str, paginate: bool = False) -> Any:
        cmd = ["gh", "api", path, "--header", "Accept: application/vnd.github+json"]
        if paginate:
            cmd.append("--paginate")
        if self._token:
            cmd.extend(["--header", f"Authorization: Bearer {self._token}"])
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"gh api {path}: {result.stderr.strip()}")
        raw = result.stdout.strip()
        if not raw:
            return []
        # paginated output is newline-delimited JSON arrays; merge them
        if paginate:
            merged: list = []
            for line in raw.splitlines():
                chunk = json.loads(line)
                if isinstance(chunk, list):
                    merged.extend(chunk)
            return merged
        return json.loads(raw)

    # ── repo ──────────────────────────────────────────────────────────────────

    def get_repo(self, owner: str, repo: str) -> dict:
        return self._get(f"repos/{owner}/{repo}")

    def get_security_analysis(self, owner: str, repo: str) -> dict:
        """Returns the security_and_analysis block from the repo object."""
        return self.get_repo(owner, repo).get("security_and_analysis", {})

    # ── alerts ────────────────────────────────────────────────────────────────

    def get_code_scanning_alerts(self, owner: str, repo: str, state: str = "open") -> list:
        try:
            return self._get(
                f"repos/{owner}/{repo}/code-scanning/alerts?state={state}&per_page=100",
                paginate=True,
            )
        except RuntimeError:
            return []

    def get_dependabot_alerts(self, owner: str, repo: str, state: str = "open") -> list:
        try:
            return self._get(
                f"repos/{owner}/{repo}/dependabot/alerts?state={state}&per_page=100",
                paginate=True,
            )
        except RuntimeError:
            return []

    def get_secret_scanning_alerts(self, owner: str, repo: str, state: str = "open") -> list:
        try:
            return self._get(
                f"repos/{owner}/{repo}/secret-scanning/alerts?state={state}&per_page=100",
                paginate=True,
            )
        except RuntimeError:
            return []

    # ── branch protection ─────────────────────────────────────────────────────

    def get_branch_protection(self, owner: str, repo: str, branch: str = "main") -> dict:
        try:
            return self._get(f"repos/{owner}/{repo}/branches/{branch}/protection")
        except RuntimeError:
            return {}

    def list_rulesets(self, owner: str, repo: str) -> list:
        try:
            return self._get(f"repos/{owner}/{repo}/rulesets")
        except RuntimeError:
            return []

    # ── workflows ─────────────────────────────────────────────────────────────

    def list_workflows(self, owner: str, repo: str) -> list:
        try:
            data = self._get(f"repos/{owner}/{repo}/actions/workflows")
            return data.get("workflows", []) if isinstance(data, dict) else []
        except RuntimeError:
            return []

    def get_workflow_runs(self, owner: str, repo: str, workflow_id: str, branch: str = "main") -> list:
        try:
            data = self._get(
                f"repos/{owner}/{repo}/actions/workflows/{workflow_id}/runs"
                f"?branch={branch}&per_page=5"
            )
            return data.get("workflow_runs", []) if isinstance(data, dict) else []
        except RuntimeError:
            return []

    # ── pull requests ─────────────────────────────────────────────────────────

    def list_pull_requests(self, owner: str, repo: str, state: str = "open") -> list:
        try:
            return self._get(
                f"repos/{owner}/{repo}/pulls?state={state}&per_page=50",
                paginate=True,
            )
        except RuntimeError:
            return []

    # ── contents ──────────────────────────────────────────────────────────────

    def file_exists(self, owner: str, repo: str, path: str) -> bool:
        try:
            self._get(f"repos/{owner}/{repo}/contents/{path}")
            return True
        except RuntimeError:
            return False
