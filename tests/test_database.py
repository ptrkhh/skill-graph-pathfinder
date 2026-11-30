import os

import pytest

from skillgraph.database import GraphStore, connect
from skillgraph.ingest import ingest
from skillgraph.queries import learning_plan

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.getenv("NEO4J_TEST") != "1", reason="Set NEO4J_TEST=1"),
]


def test_graph_reads_and_cross_economy_evidence(dataset):
    with connect() as driver:
        ingest(driver, dataset)
        graph = GraphStore(driver)
        assert len(graph.catalog()["skills"]) == 52
        for learner in dataset["sample_learner_profiles"]:
            result = learning_plan(
                graph.learning_context(learner["target_role"]),
                learner["current_skills"],
            )
            assert result["steps"]
        assert [
            s["id"] for s in graph.transferability("Green", "Digital")["skills"]
        ] == ["SKL-44"]
        assert graph.transferability("Digital", "Green")["skills"] == []
        care = graph.transferability("Digital", "Care")["skills"]
        assert "SKL-02" in {s["id"] for s in care}
        assert all(s["evidence"] for s in care)
        with pytest.raises(ValueError, match="Unknown role"):
            graph.learning_context("ROL-404")
        with pytest.raises(ValueError, match="econom"):
            graph.transferability("Care", "Care")
