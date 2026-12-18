"""LLM agent that reasons over audit results and produces natural-language summaries."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import InstanceReport


def _build_prompt(report: "InstanceReport") -> str:
    ghas = report.ghas
    labs_summary = "\n".join(
        f"  Lab {r.lab_number} ({r.name}): {r.status.value.upper()}"
        + (f"\n    Notes: {'; '.join(r.notes)}" if r.notes else "")
        for r in report.lab_results
    )
    return f"""You are a GitHub Advanced Security workshop instructor reviewing a participant's repository.

Repository: {report.repo}

GHAS Feature Status:
- Dependency Graph: {'enabled' if ghas.dependency_graph else 'DISABLED'}
- Dependabot Alerts: {'enabled' if ghas.dependabot_alerts else 'DISABLED'}
- Dependabot Security Updates: {'enabled' if ghas.dependabot_security_updates else 'DISABLED'}
- Code Scanning: {'enabled' if ghas.code_scanning_enabled else 'DISABLED'}
- Secret Scanning: {'enabled' if ghas.secret_scanning_enabled else 'DISABLED'}
- Secret Scanning Push Protection: {'enabled' if ghas.secret_scanning_push_protection else 'DISABLED'}

Open Alerts: Code Scanning={report.open_code_scanning_alerts}, Dependabot={report.open_dependabot_alerts}, Secrets={report.open_secret_alerts}

Lab Results:
{labs_summary}

Overall: {report.labs_passed}/{report.total_labs} labs passed

Write a concise (3-5 sentences) instructor note for this participant. Focus on:
1. What they completed well
2. The most important next step if they have failing labs
3. Any security concern worth flagging

Be direct and specific. No markdown headers."""


def summarise_with_llm(
    report: "InstanceReport",
    provider: str,
    model: str,
    api_key: str,
) -> str | None:
    prompt = _build_prompt(report)
    messages = [{"role": "user", "content": prompt}]

    try:
        if provider == "anthropic":
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
            resp = client.messages.create(
                model=model,
                max_tokens=256,
                messages=messages,
            )
            return resp.content[0].text.strip()

        if provider == "openai":
            import openai
            client = openai.OpenAI(api_key=api_key)
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "system", "content": "You are a helpful security instructor."}, *messages],
                max_tokens=256,
            )
            return resp.choices[0].message.content.strip()

    except Exception as exc:
        return f"[LLM unavailable: {exc}]"

    return None
