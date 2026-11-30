import subprocess
import sys

import pytest

from skillgraph.progress import progress


def test_progress_brackets_work_on_stderr(monkeypatch, capsys):
    monkeypatch.setattr("skillgraph.progress.perf_counter", iter([10.0, 10.6]).__next__)
    with progress("Gemini request"):
        output = capsys.readouterr()
        assert output.err == "Gemini request...\n"
        assert output.out == ""
    output = capsys.readouterr()
    assert output.err == "Gemini request: done (0.60s)\n"
    assert output.out == ""


def test_progress_marks_failure_without_exposing_error(monkeypatch, capsys):
    monkeypatch.setattr("skillgraph.progress.perf_counter", iter([10.0, 11.0]).__next__)
    error = RuntimeError("private-provider-details")
    with pytest.raises(RuntimeError) as caught:
        with progress("Gemini request"):
            raise error
    assert caught.value is error
    output = capsys.readouterr()
    assert "Gemini request: failed (1.00s)" in output.err
    assert "done" not in output.err
    assert "private-provider-details" not in output.err
    assert output.out == ""


def test_cli_can_report_startup_before_loading_heavy_dependencies():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import skillgraph.cli; "
            "assert 'neo4j' not in sys.modules; assert 'google.genai' not in sys.modules",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == result.stderr == ""
