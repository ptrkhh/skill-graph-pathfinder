import json
from pathlib import Path

import pytest


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integration: requires a dedicated running Neo4j database"
    )


@pytest.fixture
def dataset():
    return json.loads(
        (Path(__file__).parents[1] / "skillsfuture_dataset.json").read_text()
    )
