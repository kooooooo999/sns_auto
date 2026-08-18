import json

from typer.testing import CliRunner

from policy_pipeline.cli import app


runner = CliRunner()


def test_demo_command_reports_verified_fact(tmp_path):
    result = runner.invoke(
        app,
        ["demo", "--database", str(tmp_path / "demo.db")],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["verification_status"] == "verified"
    assert payload["amount_max"] == 3_000_000
