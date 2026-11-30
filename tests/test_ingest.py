import copy
import os

import pytest

from skillgraph.ingest import ingest, validate_dataset


def test_supplied_dataset_is_valid(dataset):
    validate_dataset(dataset)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["skills"].append(copy.deepcopy(d["skills"][0])),
        lambda d: d["skills"][0]["track_ids"].append("TRK-404"),
        lambda d: d["courses"][0].update(duration_hours=-1),
        lambda d: d["skills"][0].update(sdfe_priority="false"),
        lambda d: d["edges"]["sector_has_track"][0].update(source="SEC-02"),
        lambda d: d["edges"]["skill_prerequisite_of"].append(
            {"source": "SKL-04", "target": "SKL-01"}
        ),
        lambda d: d["edges"]["skill_required_by_role"][0].update(target="ROL-404"),
        lambda d: d["sample_learner_profiles"][0]["current_skills"].append("SKL-404"),
    ],
)
def test_rejects_invalid_data_before_writing(dataset, change):
    change(dataset)
    with pytest.raises(ValueError):
        ingest(None, dataset)  # No driver call is possible for malformed input.


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("NEO4J_TEST") != "1",
    reason="Set NEO4J_TEST=1 for the dedicated exercise database",
)
def test_reimport_preserves_counts(dataset):
    from skillgraph.database import connect

    with connect() as driver:
        assert ingest(driver, dataset) == {"nodes": 120, "relationships": 255}
        assert ingest(driver, dataset) == {"nodes": 120, "relationships": 255}
