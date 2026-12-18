"""Rich console + JSON report output."""

import json
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich import box
from rich.panel import Panel
from rich.text import Text

from .models import InstanceReport, Status

console = Console()


def _status_symbol(status: Status) -> Text:
    if status == Status.PASS:
        return Text("✓ PASS", style="bold green")
    if status == Status.FAIL:
        return Text("✗ FAIL", style="bold red")
    return Text("? UNKNOWN", style="bold yellow")


def print_instance_report(report: InstanceReport) -> None:
    title = f"[bold cyan]{report.repo}[/bold cyan]"

    if report.error:
        console.print(Panel(f"[red]Error:[/red] {report.error}", title=title))
        return

    # GHAS feature table
    ghas = report.ghas
    feat_table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    feat_table.add_column("Feature", style="dim")
    feat_table.add_column("Status")

    rows = [
        ("Dependency Graph", ghas.dependency_graph),
        ("Dependabot Alerts", ghas.dependabot_alerts),
        ("Dependabot Security Updates", ghas.dependabot_security_updates),
        ("Code Scanning", ghas.code_scanning_enabled),
        ("Secret Scanning", ghas.secret_scanning_enabled),
        ("Secret Scanning Push Protection", ghas.secret_scanning_push_protection),
    ]
    for name, enabled in rows:
        feat_table.add_row(
            name,
            "[green]Enabled[/green]" if enabled else "[red]Disabled[/red]",
        )

    # Alert counts
    alert_line = (
        f"Open alerts — "
        f"Code Scanning: [yellow]{report.open_code_scanning_alerts}[/yellow]  "
        f"Dependabot: [yellow]{report.open_dependabot_alerts}[/yellow]  "
        f"Secrets: [yellow]{report.open_secret_alerts}[/yellow]"
    )

    # Lab results table
    lab_table = Table(title="Lab Results", box=box.ROUNDED, show_lines=True)
    lab_table.add_column("Lab", style="bold", width=4)
    lab_table.add_column("Name")
    lab_table.add_column("Status", width=10)
    lab_table.add_column("Notes")

    for r in report.lab_results:
        notes = "\n".join(r.notes) if r.notes else "—"
        lab_table.add_row(
            str(r.lab_number),
            r.name,
            _status_symbol(r.status),
            notes,
        )

    console.print(Panel(feat_table, title=title, subtitle=alert_line))
    console.print(lab_table)

    if report.llm_summary:
        console.print(Panel(report.llm_summary, title="[bold magenta]AI Analysis[/bold magenta]"))

    score = f"{report.labs_passed}/{report.total_labs} labs passed"
    console.print(f"  [bold]{score}[/bold]\n")


def print_summary_table(reports: list[InstanceReport]) -> None:
    table = Table(title="Audit Summary", box=box.DOUBLE_EDGE)
    table.add_column("Repository", style="cyan")
    table.add_column("Labs", justify="center")
    table.add_column("Code Scan", justify="center")
    table.add_column("Dependabot", justify="center")
    table.add_column("Secrets", justify="center")
    table.add_column("CS Alerts", justify="right")
    table.add_column("Dep Alerts", justify="right")
    table.add_column("Status")

    for r in reports:
        if r.error:
            table.add_row(r.repo, "—", "—", "—", "—", "—", "—", f"[red]Error: {r.error[:40]}[/red]")
            continue
        g = r.ghas
        overall = Status.PASS if r.labs_passed == r.total_labs else Status.FAIL
        table.add_row(
            r.repo,
            f"{r.labs_passed}/{r.total_labs}",
            "[green]✓[/green]" if g.code_scanning_enabled else "[red]✗[/red]",
            "[green]✓[/green]" if g.dependabot_alerts else "[red]✗[/red]",
            "[green]✓[/green]" if g.secret_scanning_enabled else "[red]✗[/red]",
            str(r.open_code_scanning_alerts),
            str(r.open_dependabot_alerts),
            _status_symbol(overall),
        )

    console.print(table)


def save_json_report(reports: list[InstanceReport], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = output_dir / f"audit-{ts}.json"

    data = {
        "generated_at": ts,
        "instances": [
            {
                "repo": r.repo,
                "error": r.error,
                "ghas": {
                    "dependency_graph": r.ghas.dependency_graph,
                    "dependabot_alerts": r.ghas.dependabot_alerts,
                    "dependabot_security_updates": r.ghas.dependabot_security_updates,
                    "code_scanning": r.ghas.code_scanning_enabled,
                    "secret_scanning": r.ghas.secret_scanning_enabled,
                    "secret_scanning_push_protection": r.ghas.secret_scanning_push_protection,
                },
                "open_alerts": {
                    "code_scanning": r.open_code_scanning_alerts,
                    "dependabot": r.open_dependabot_alerts,
                    "secrets": r.open_secret_alerts,
                },
                "labs": [
                    {
                        "number": lr.lab_number,
                        "name": lr.name,
                        "status": lr.status.value,
                        "checks": lr.checks,
                        "notes": lr.notes,
                    }
                    for lr in r.lab_results
                ],
                "labs_passed": r.labs_passed,
                "total_labs": r.total_labs,
                "llm_summary": r.llm_summary,
            }
            for r in reports
        ],
    }

    path.write_text(json.dumps(data, indent=2))
    console.print(f"\n[dim]Report saved → {path}[/dim]")
    return path
