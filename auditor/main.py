#!/usr/bin/env python3
"""
GHAS Workshop Security Auditor
--------------------------------
Checks the GitHub Advanced Security feature status and lab completion
for one or more participant repository instances.

Usage:
  python -m auditor.main owner/repo [owner/repo ...]
  python -m auditor.main --repos-file repos.txt
  python -m auditor.main --discover-org my-org --repo-prefix my-ghas-workshop

Options:
  --llm-provider   openai | anthropic (default: none)
  --llm-model      model id (default: claude-sonnet-4-5 / gpt-4o-mini)
  --api-key        LLM API key (overrides config)
  --output-dir     where to save JSON reports (default: audit-reports/)
  --config         path to config.yaml (default: audit-config.yaml)
  --no-llm         skip AI summaries
"""

import argparse
import sys
from pathlib import Path

import yaml
from rich.console import Console

from .github_client import GitHubClient
from .lab_checks import run_all_checks
from .reporter import print_instance_report, print_summary_table, save_json_report

console = Console()


def _load_config(path: str) -> dict:
    p = Path(path)
    if p.exists():
        with p.open() as f:
            return yaml.safe_load(f) or {}
    return {}


def _discover_repos(client: GitHubClient, org: str, prefix: str) -> list[str]:
    """Find org repos whose name starts with `prefix`."""
    import subprocess, json
    result = subprocess.run(
        ["gh", "api", f"orgs/{org}/repos?per_page=100&type=public", "--paginate"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        console.print(f"[red]Could not list repos for org {org}[/red]")
        return []
    merged: list = []
    for line in result.stdout.strip().splitlines():
        chunk = json.loads(line)
        if isinstance(chunk, list):
            merged.extend(chunk)
    return [
        f"{org}/{r['name']}"
        for r in merged
        if r.get("name", "").startswith(prefix)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="GHAS Workshop Security Auditor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("repos", nargs="*", metavar="owner/repo",
                        help="Repositories to audit")
    parser.add_argument("--repos-file", metavar="FILE",
                        help="File with one owner/repo per line")
    parser.add_argument("--discover-org", metavar="ORG",
                        help="Discover repos in this org")
    parser.add_argument("--repo-prefix", default="my-ghas-workshop",
                        help="Prefix filter when using --discover-org")
    parser.add_argument("--llm-provider", choices=["openai", "anthropic"],
                        help="LLM provider for AI summaries")
    parser.add_argument("--llm-model", help="LLM model ID")
    parser.add_argument("--api-key", help="LLM API key")
    parser.add_argument("--output-dir", default="audit-reports",
                        help="Directory for JSON reports")
    parser.add_argument("--config", default="audit-config.yaml",
                        help="Path to config YAML")
    parser.add_argument("--no-llm", action="store_true",
                        help="Skip AI summaries")
    args = parser.parse_args()

    cfg = _load_config(args.config)

    # Build repo list
    repo_list: list[str] = list(args.repos)
    if args.repos_file:
        lines = Path(args.repos_file).read_text().splitlines()
        repo_list.extend(l.strip() for l in lines if l.strip() and not l.startswith("#"))

    client = GitHubClient()

    if args.discover_org:
        discovered = _discover_repos(client, args.discover_org, args.repo_prefix)
        console.print(f"[dim]Discovered {len(discovered)} repos in {args.discover_org}[/dim]")
        repo_list.extend(discovered)

    if not repo_list:
        console.print("[red]No repositories specified. Use positional args, --repos-file, or --discover-org.[/red]")
        sys.exit(1)

    # Deduplicate, preserve order
    seen: set[str] = set()
    unique_repos: list[str] = []
    for r in repo_list:
        if r not in seen:
            seen.add(r)
            unique_repos.append(r)

    # LLM config
    llm_provider = args.llm_provider or cfg.get("llm_provider")
    llm_model = args.llm_model or cfg.get("llm_model", "claude-sonnet-4-5")
    api_key = args.api_key or cfg.get("api_key", "")
    use_llm = bool(llm_provider and not args.no_llm and api_key)

    if use_llm:
        from .agent import summarise_with_llm
        console.print(f"[dim]AI summaries: {llm_provider} / {llm_model}[/dim]")
    else:
        console.print("[dim]AI summaries: disabled[/dim]")

    console.print(f"\n[bold]Auditing {len(unique_repos)} instance(s)...[/bold]\n")

    reports = []
    for repo_slug in unique_repos:
        parts = repo_slug.split("/", 1)
        if len(parts) != 2:
            console.print(f"[yellow]Skipping malformed repo: {repo_slug}[/yellow]")
            continue
        owner, name = parts
        console.rule(f"[cyan]{repo_slug}[/cyan]")

        report = run_all_checks(client, owner, name)

        if use_llm and not report.error:
            report.llm_summary = summarise_with_llm(report, llm_provider, llm_model, api_key)

        print_instance_report(report)
        reports.append(report)

    if len(reports) > 1:
        console.rule("Summary")
        print_summary_table(reports)

    save_json_report(reports, Path(args.output_dir))


if __name__ == "__main__":
    main()
