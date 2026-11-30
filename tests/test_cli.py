import os

import pytest

from skillgraph.cli import main, render
from skillgraph.database import connect
from skillgraph.ingest import ingest


def test_help(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--help"])
    assert error.value.code == 0
    assert "ask" in capsys.readouterr().out


def test_role_requires_explicit_current_skills():
    with pytest.raises(SystemExit) as error:
        main(["path", "--role", "ROL-01"])
    assert error.value.code == 2


def test_empty_requirements_and_missing_courses_render_honestly():
    assert (
        "insufficient"
        in render(
            {
                "role": {"name": "Example"},
                "status": "no_requirements_recorded",
                "steps": [],
            }
        ).lower()
    )
    text = render(
        {
            "role": {"name": "Example"},
            "status": "gaps",
            "steps": [
                {
                    "rank": 1,
                    "id": "SKL-48",
                    "name": "Sustainable Engineering",
                    "requirement": "role",
                    "prerequisite_ids": [],
                    "priority_reason": "Ready",
                    "courses": [],
                }
            ],
        }
    )
    assert "No course" in text


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("NEO4J_TEST") != "1", reason="Set NEO4J_TEST=1")
def test_real_cli_text_and_json(capsys, dataset):
    import json

    with connect() as driver:
        ingest(driver, dataset)
    assert main(["path", "--profile", "LP-02"]) == 0
    assert "Statistical Analysis" in capsys.readouterr().out
    assert main(["--json", "gaps", "--profile", "LP-03"]) == 0
    output = capsys.readouterr()
    result = json.loads(output.out)
    assert "Loading role requirements from Neo4j..." in output.err
    assert "Loading courses from Neo4j: done" in output.err
    assert len(result["steps"]) == 4
    assert main(["gaps", "--profile", "LP-404"]) == 1
    assert "Unknown learner" in capsys.readouterr().err
