"""Command-line interface for doppelskill."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import typer
from rich.console import Console
from rich.table import Table

from doppelskill import __version__
from doppelskill.analyzer import IntentDuplicateAnalyzer
from doppelskill.providers import create_provider, list_providers
from doppelskill.reporter import format_json_report, render_console_report, write_json_report
from doppelskill.scanner import scan_catalog

app = typer.Typer(
    name="doppelskill",
    help="Intent-level duplicate detection for AI agent skills (SKILL.md) powered by Decisions APIs.",
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"doppelskill {__version__}")
        raise typer.Exit(0)


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show doppelskill version and exit.",
    ),
) -> None:
    """doppelskill CLI."""


@app.command("check")
def check_command(
    skill_path: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        help="Path to the target SKILL.md file to evaluate.",
    ),
    catalog_dir: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
        help="Path to a marketplace, plugins, or skills directory to compare against.",
    ),
    provider: str = typer.Option(
        "gemini",
        "--provider",
        "-p",
        help="Decisions API provider ('gemini', 'openai', or a custom registered provider).",
    ),
    model: str | None = typer.Option(
        None,
        "--model",
        "-m",
        help="Override the provider's default Decisions model (e.g. 'gemini-decision-1').",
    ),
    threshold: float = typer.Option(
        0.70,
        "--threshold",
        "-t",
        min=0.0,
        max=1.0,
        help="Calibrated probability threshold for flagging an intent duplicate.",
    ),
    overlap_threshold: float = typer.Option(
        0.40,
        "--overlap-threshold",
        min=0.0,
        max=1.0,
        help="Calibrated probability threshold for flagging an intent overlap.",
    ),
    batch_size: int = typer.Option(
        50,
        "--batch-size",
        min=1,
        max=333,
        help="Candidate skills evaluated per Decisions API forward pass.",
    ),
    skill_filename: str = typer.Option(
        "SKILL.md",
        "--skill-filename",
        help="Filename to discover inside catalog_dir.",
    ),
    json_stdout: bool = typer.Option(
        False,
        "--json",
        help="Output the analysis report as JSON to stdout (CI-friendly).",
    ),
    json_out: Path | None = typer.Option(
        None,
        "--json-out",
        help="Write the structured JSON analysis report to a file path.",
    ),
    show_all: bool = typer.Option(
        False,
        "--all",
        help="Show all candidate skills in the table, including distinct ones.",
    ),
    top_k: int | None = typer.Option(
        None,
        "--top",
        min=1,
        help="Limit the number of rows displayed in the terminal table.",
    ),
    fail_on: Literal["none", "duplicate", "overlap", "any"] = typer.Option(
        "duplicate",
        "--fail-on",
        help="Exit with code 1 in CI when matching findings are detected.",
    ),
) -> None:
    """Check a SKILL.md for intent duplicates against a marketplace or plugin folder."""
    provider_kwargs: dict[str, object] = {}
    if model:
        provider_kwargs["model"] = model

    try:
        decisions_provider = create_provider(provider, **provider_kwargs)
    except Exception as exc:
        err_console.print(f"[bold red]Provider initialization error:[/bold red] {exc}")
        raise typer.Exit(2) from exc

    try:
        analyzer = IntentDuplicateAnalyzer(
            decisions_provider,
            duplicate_threshold=threshold,
            overlap_threshold=overlap_threshold,
            batch_size=batch_size,
        )
        report = analyzer.analyze_paths(
            skill_path,
            catalog_dir,
            skill_filename=skill_filename,
        )
    except Exception as exc:
        err_console.print(f"[bold red]Analysis error:[/bold red] {exc}")
        raise typer.Exit(2) from exc

    if json_out is not None:
        written = write_json_report(report, json_out)
        if not json_stdout:
            err_console.print(f"[dim]JSON report written to {written}[/dim]")

    if json_stdout:
        typer.echo(format_json_report(report))
    else:
        render_console_report(report, console=console, show_all=show_all, top_k=top_k)

    if fail_on != "none" and report.has_findings(fail_on=fail_on):
        raise typer.Exit(1)


@app.command("scan")
def scan_command(
    catalog_dir: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
        help="Path to a marketplace, plugins, or skills directory to inspect.",
    ),
    skill_filename: str = typer.Option(
        "SKILL.md",
        "--skill-filename",
        help="Filename to discover inside catalog_dir.",
    ),
) -> None:
    """List all SKILL.md files discovered in a marketplace or plugin folder (offline)."""
    skills = scan_catalog(catalog_dir, skill_filename=skill_filename)
    if not skills:
        console.print(f"[yellow]No {skill_filename} files found in {catalog_dir}.[/yellow]")
        raise typer.Exit(0)

    table = Table(title=f"Discovered Skills ({len(skills)})", expand=True)
    table.add_column("Name", style="bold cyan", ratio=1)
    table.add_column("Plugin", style="magenta", ratio=1)
    table.add_column("Description", ratio=3)

    for skill in skills:
        desc = skill.description
        if len(desc) > 120:
            desc = desc[:117].rstrip() + "..."
        table.add_row(skill.name, skill.plugin_name or "-", desc or "-")

    console.print(table)


@app.command("providers")
def providers_command() -> None:
    """List registered Decisions API providers."""
    table = Table(title="Registered Decisions API Providers")
    table.add_column("Provider", style="bold cyan")
    table.add_column("Default Model")
    table.add_column("Environment Variable")

    meta = {
        "gemini": ("gemini-decision-1", "GEMINI_API_KEY"),
        "openai": ("gpt-6-luna", "OPENAI_API_KEY"),
    }
    for name in list_providers():
        default_model, env_var = meta.get(name, ("custom", "custom"))
        table.add_row(name, default_model, env_var)

    console.print(table)


if __name__ == "__main__":
    app()
