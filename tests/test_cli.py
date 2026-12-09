"""Tests for the doppelskill Typer CLI and CI exit codes."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from doppelskill.cli import app
from doppelskill.models import (
    DecisionAnswer,
    DecisionBatchResult,
    DecisionQuestion,
    UsageStats,
)
from doppelskill.providers import DecisionsProvider, register_provider

runner = CliRunner()


class StubCLIProvider(DecisionsProvider):
    name = "stub-cli"
    model = "stub-decision-1"

    def evaluate(
        self,
        shared_input: str,
        questions: dict[str, DecisionQuestion],
    ) -> DecisionBatchResult:
        answers: dict[str, DecisionAnswer] = {}
        for key, q in questions.items():
            is_dup = "dup-skill" in q.instructions
            if q.type == "noul":
                answers[key] = DecisionAnswer(type="noul", noul=0.91 if is_dup else 0.08, confidence=0.9)
            elif q.type == "choice":
                answers[key] = DecisionAnswer(
                    type="choice",
                    choice="exact_duplicate" if is_dup else "distinct",
                    probabilities={"exact_duplicate": 0.91, "distinct": 0.09}
                    if is_dup
                    else {"distinct": 0.95},
                    confidence=0.91,
                )
            elif q.type == "score":
                answers[key] = DecisionAnswer(
                    type="score",
                    score=2.9 if is_dup else 0.1,
                    confidence=0.9,
                )
        return DecisionBatchResult(
            answers=answers,
            usage=UsageStats(total_input_tokens=200, total_output_tokens=0, total_tokens=200, api_calls=1),
            provider=self.name,
            model=self.model,
        )


def test_cli_providers_and_scan(tmp_path: Path) -> None:
    res = runner.invoke(app, ["providers"])
    assert res.exit_code == 0
    assert "gemini" in res.stdout
    assert "openai" in res.stdout

    skill_file = tmp_path / "acme" / "skills" / "hello" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    skill_file.write_text("---\nname: hello\ndescription: Greets users.\n---\nHi", encoding="utf-8")

    scan_res = runner.invoke(app, ["scan", str(tmp_path)])
    assert scan_res.exit_code == 0
    assert "hello" in scan_res.stdout
    assert "acme" in scan_res.stdout


def test_cli_check_json_and_ci_exit_codes(tmp_path: Path) -> None:
    register_provider("stub-cli", StubCLIProvider)

    target = tmp_path / "target" / "SKILL.md"
    target.parent.mkdir(parents=True)
    target.write_text("---\nname: my-skill\ndescription: Deploys apps.\n---\nDeploy.", encoding="utf-8")

    catalog = tmp_path / "marketplace"
    dup = catalog / "plug" / "skills" / "dup-skill" / "SKILL.md"
    dup.parent.mkdir(parents=True)
    dup.write_text("---\nname: dup-skill\ndescription: Ships apps.\n---\nShip.", encoding="utf-8")

    other = catalog / "plug" / "skills" / "other-skill" / "SKILL.md"
    other.parent.mkdir(parents=True)
    other.write_text("---\nname: other-skill\ndescription: Edits CSS.\n---\nCSS.", encoding="utf-8")

    json_out = tmp_path / "report.json"
    res = runner.invoke(
        app,
        [
            "check",
            str(target),
            str(catalog),
            "--provider",
            "stub-cli",
            "--json",
            "--json-out",
            str(json_out),
            "--fail-on",
            "duplicate",
        ],
    )
    # Duplicate found -> CI exit code 1
    assert res.exit_code == 1
    payload = json.loads(res.stdout)
    assert payload["duplicates_found"] == 1
    assert payload["usage"]["total_output_tokens"] == 0
    assert json_out.is_file()

    # With --fail-on none -> exit code 0
    res_ok = runner.invoke(
        app,
        [
            "check",
            str(target),
            str(catalog),
            "--provider",
            "stub-cli",
            "--fail-on",
            "none",
        ],
    )
    assert res_ok.exit_code == 0
    assert "dup-skill" in res_ok.stdout
