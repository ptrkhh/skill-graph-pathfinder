import pytest

from skillgraph.models import CourseRecord, Role, SkillRecord
from skillgraph.queries import learning_plan


def make_context(dataset, role_id):
    return {
        "role": Role.model_validate(
            next(r for r in dataset["job_roles"] if r["id"] == role_id)
        ),
        "skills": {s["id"]: SkillRecord.model_validate(s) for s in dataset["skills"]},
        "required": [
            e["source"]
            for e in dataset["edges"]["skill_required_by_role"]
            if e["target"] == role_id
        ],
        "prerequisites": [
            (e["source"], e["target"])
            for e in dataset["edges"]["skill_prerequisite_of"]
        ],
        "courses": {
            s["id"]: [
                CourseRecord.model_validate(c)
                for c in dataset["courses"]
                if s["id"] in c["skill_ids"]
            ]
            for s in dataset["skills"]
        },
    }


@pytest.mark.parametrize(
    "index, expected",
    [(0, {1, 3, 4, 52}), (1, {4, 5, 8, 10, 12, 52}), (2, {41, 42, 44, 48})],
)
def test_learner_paths_cover_only_missing_requirements_and_prerequisites(
    dataset, index, expected
):
    learner = dataset["sample_learner_profiles"][index]
    context = make_context(dataset, learner["target_role"])
    result = learning_plan(context, learner["current_skills"])
    ids = [s["id"] for s in result["steps"]]
    assert set(ids) == {f"SKL-{i:02d}" for i in expected}
    assert len(ids) == len(set(ids))
    positions = {id: i for i, id in enumerate(ids)}
    for before, after in context["prerequisites"]:
        if before in positions and after in positions:
            assert positions[before] < positions[after]
    assert result == learning_plan(context, learner["current_skills"] * 2)


def test_known_intermediate_skill_stops_prerequisite_expansion(dataset):
    context = make_context(dataset, "ROL-02")
    context["required"] = ["SKL-05"]
    result = learning_plan(context, ["SKL-04"])
    assert [s["id"] for s in result["steps"]] == ["SKL-05"]
    context["required"].append("SKL-01")
    assert {s["id"] for s in learning_plan(context, ["SKL-04"])["steps"]} == {
        "SKL-01",
        "SKL-05",
    }


def test_ready_priority_and_stable_ties(dataset):
    context = make_context(dataset, "ROL-02")
    assert [
        s["id"] for s in learning_plan(context, ["SKL-01", "SKL-03", "SKL-19"])["steps"]
    ] == [
        "SKL-10",
        "SKL-52",
        "SKL-04",
        "SKL-08",
        "SKL-05",
        "SKL-12",
    ]  # swapped 5 and 8 because we added difficulty
    assert learning_plan(context, list(context["skills"]))["status"] == "complete"


def test_empty_requirements_are_insufficient_data(dataset):
    context = make_context(dataset, "ROL-02")
    context["required"] = []
    assert learning_plan(context, [])["status"] == "no_requirements_recorded"


def test_unknown_skills_and_cycles_are_rejected(dataset):
    context = make_context(dataset, "ROL-02")
    with pytest.raises(ValueError, match="Unknown skill"):
        learning_plan(context, ["SKL-404"])
    context["prerequisites"].append(("SKL-04", "SKL-01"))
    with pytest.raises(ValueError, match="cycle"):
        learning_plan(context, [])


def test_missing_courses_and_prerequisite_classification(dataset):
    green = learning_plan(make_context(dataset, "ROL-16"), [])
    assert next(s for s in green["steps"] if s["id"] == "SKL-48")["courses"] == []
    ai = learning_plan(make_context(dataset, "ROL-02"), ["SKL-01", "SKL-19"])
    assert (
        next(s for s in ai["steps"] if s["id"] == "SKL-52")["requirement"]
        == "prerequisite"
    )
    for step in ai["steps"]:
        assert step["courses"] == sorted(
            step["courses"], key=lambda c: (c["duration_hours"], c["id"])
        )
