"""Terminal and JSON reporting for doppelskill analysis results."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from doppelskill.models import AnalysisReport, Verdict

_VERDICT_STYLE = {
    Verdict.DUPLICATE: "bold red",
    Verdict.OVERLAP: "bold yellow",
    Verdict.DISTINCT: "dim green",
}


def format_json_report(report: AnalysisReport) -> str:
    """Serialize an AnalysisReport to pretty-printed JSON."""
    return report.model_dump_json(indent=2)


def write_json_report(report: AnalysisReport, output_path: str | Path) -> Path:
    """Write an AnalysisReport JSON file to disk."""
    dest = Path(output_path).expanduser().resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(format_json_report(report) + "\n", encoding="utf-8")
    return dest


def render_console_report(
    report: AnalysisReport,
    console: Console | None = None,
    *,
    show_all: bool = False,
    top_k: int | None = None,
) -> None:
    """Render a rich human-readable report to the terminal."""
    out = console or Console()

    status_color = (
        "red"
        if report.duplicates_found > 0
        else ("yellow" if report.overlaps_found > 0 else "green")
    )
    summary_lines = [
        f"[bold]Target Skill:[/bold] {report.target_name} ({report.target_path})",
        f"[bold]Catalog:[/bold] {report.catalog_path} ({report.total_candidates} candidate skills)",
        f"[bold]Engine:[/bold] {report.provider} / {report.model}",
        (
            f"[bold]Findings:[/bold] "
            f"[bold red]{report.duplicates_found} duplicate(s)[/bold red], "
            f"[bold yellow]{report.overlaps_found} overlap(s)[/bold yellow], "
            f"[green]{report.total_candidates - report.duplicates_found - report.overlaps_found} distinct[/green] "
            f"(dup >= {report.duplicate_threshold:.2f}, overlap >= {report.overlap_threshold:.2f})"
        ),
        (
            f"[bold]Usage:[/bold] {report.usage.api_calls} API call(s) | "
            f"{report.usage.total_input_tokens} input tokens | "
            f"[bold cyan]{report.usage.total_output_tokens} output tokens[/bold cyan]"
        ),
    ]
    out.print(
        Panel(
            "\n".join(summary_lines),
            title="doppelskill Intent Duplicate Analysis",
            border_style=status_color,
        )
    )

    rows = report.matches if show_all else [m for m in report.matches if m.verdict != Verdict.DISTINCT]
    if top_k is not None and top_k > 0:
        rows = rows[:top_k]

    if not rows:
        out.print(
            "[green]No intent duplicates or overlaps detected.[/green] "
            "(Pass [bold]--all[/bold] to display distinct skills.)"
        )
        return

    table = Table(show_header=True, header_style="bold magenta", expand=True)
    table.add_column("Verdict", width=11, no_wrap=True)
    table.add_column("P(dup)", justify="right", width=8, no_wrap=True)
    table.add_column("Score", justify="right", width=7, no_wrap=True)
    table.add_column("Relationship", width=20, no_wrap=True)
    table.add_column("Candidate Skill", ratio=2)
    table.add_column("Plugin", ratio=1)

    for match in rows:
        verdict_text = Text(match.verdict.value.upper(), style=_VERDICT_STYLE[match.verdict])
        table.add_row(
            verdict_text,
            f"{match.duplicate_probability:.2f}",
            f"{match.overlap_score:.2f}/3",
            match.relationship.value,
            match.candidate_name,
            match.candidate_plugin or "-",
        )

    out.print(table)
