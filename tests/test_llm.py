from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from skillgraph.llm import Intent, parse_question, validate_intent


@pytest.fixture
def catalog(dataset):
    return {"skills": dataset["skills"], "roles": dataset["job_roles"]}


@pytest.mark.parametrize(
    "fields",
    [
        {"action": "learning_path", "role_id": "ROL-01"},
        {"action": "role_skills"},
        {
            "action": "transferability",
            "source_economy": "Digital",
            "target_economy": "Digital",
        },
        {
            "action": "transferability",
            "source_economy": "Wrong",
            "target_economy": "Green",
        },
        {"action": "clarify"},
        {"action": "execute_cypher"},
    ],
)
def test_incomplete_or_unsupported_intent_schema_is_rejected(fields):
    with pytest.raises(ValueError):
        Intent(**fields)


def test_unknown_ids_rejected(catalog):
    for intent in [
        Intent(action="role_skills", role_id="ROL-404"),
        Intent(action="learning_path", role_id="ROL-01", current_skill_ids=["SKL-404"]),
    ]:
        with pytest.raises(ValueError, match="Unknown"):
            validate_intent(intent, catalog)


def test_missing_key_does_not_call_provider(monkeypatch, catalog):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        parse_question("What skills does a Data Scientist need?", catalog)


def test_structured_parse_and_invalid_response(monkeypatch, catalog, capsys):
    import skillgraph.llm as llm

    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-not-for-output")
    client = MagicMock()
    client.__enter__.return_value = client
    monkeypatch.setattr(llm.genai, "Client", lambda **kwargs: client)

    def response(**kwargs):
        assert "Gemini request..." in capsys.readouterr().err
        return SimpleNamespace(text='{"action":"role_skills","role_id":"ROL-01"}')

    client.models.generate_content.side_effect = response
    assert parse_question("Skills for a data scientist?", catalog).role_id == "ROL-01"
    assert "Gemini request: done" in capsys.readouterr().err
    assert (
        "response_json_schema"
        in client.models.generate_content.call_args.kwargs["config"]
    )
    client.models.generate_content.side_effect = None
    for bad in [None, "not JSON", '{"action":"role_skills","role_id":"ROL-404"}']:
        client.models.generate_content.return_value = SimpleNamespace(text=bad)
        with pytest.raises(ValueError):
            parse_question("Skills?", catalog)


def test_provider_failure_is_sanitised(monkeypatch, catalog):
    import httpx
    import skillgraph.llm as llm

    monkeypatch.setenv("GEMINI_API_KEY", "private-test-key")
    client = MagicMock()
    client.__enter__.return_value = client
    client.models.generate_content.side_effect = httpx.ConnectError("private-test-key")
    monkeypatch.setattr(llm.genai, "Client", lambda **kwargs: client)
    with pytest.raises(RuntimeError) as error:
        parse_question("Skills?", catalog)
    assert "private-test-key" not in str(error.value)
