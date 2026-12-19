from types import SimpleNamespace

import pytest

from app.course_catalog import get_courses
from app.gateway_errors import AIResponseError
from app.openai_gateway import OpenAIGateway
from app.schemas import CourseSelection, EntitySelection, GraphExtraction, GraphFact, SourceChunk


class FakeResponses:
    def __init__(self, parsed=None, text: str = "") -> None:
        self.parsed = parsed
        self.text = text
        self.calls: list[dict] = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_parsed=self.parsed)

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=self.text)


def gateway(responses: FakeResponses, **kwargs) -> OpenAIGateway:
    return OpenAIGateway("key", "gpt-test", client=SimpleNamespace(responses=responses), **kwargs)


def test_select_entities_keeps_only_catalog_names_in_catalog_spelling() -> None:
    responses = FakeResponses(EntitySelection(entity_names=["java", "Invented", "Java", "Spring Boot"]))

    result = gateway(responses).select_entities("Học Java?", ["Java", "Spring Boot", "Docker"])

    assert result == ["Java", "Spring Boot"]
    assert responses.calls[0]["reasoning"] == {"effort": "low"}
    assert responses.calls[0]["model"] == "gpt-test"


def test_select_entities_skips_the_model_for_an_empty_catalog() -> None:
    responses = FakeResponses()

    assert gateway(responses).select_entities("?", []) == []
    assert responses.calls == []


def test_select_course_ids_filters_unknown_ids_and_caps_at_two() -> None:
    responses = FakeResponses(
        CourseSelection(course_ids=["nope", "mlops-cloud-ai", "java-backend-cloud", "fullstack-javascript"])
    )

    result = gateway(responses).select_course_ids("?", ["user: hi"], get_courses())

    assert result == ["mlops-cloud-ai", "java-backend-cloud"]
    assert "user: hi" in responses.calls[0]["input"][1]["content"]


def test_reasoning_option_can_be_disabled_for_non_reasoning_models() -> None:
    responses = FakeResponses(text="Trả lời [c1]")
    facts = [GraphFact(source="A", relationship="R", target="B", evidence="e", chunk_id="c1")]
    sources = [SourceChunk(chunk_id="c1", document_id="d", title="T", text="A R B")]

    answer = gateway(responses, reasoning_effort="").answer("?", facts, sources)

    assert answer == "Trả lời [c1]"
    assert "reasoning" not in responses.calls[0]
    assert "A --R--> B" in responses.calls[0]["input"][1]["content"]


@pytest.mark.parametrize(
    "call",
    [
        lambda g: g.extract_graph(title="T", chunk_id="c", text="x"),
        lambda g: g.select_entities("?", ["A"]),
        lambda g: g.select_course_ids("?", [], get_courses()),
    ],
)
def test_missing_structured_output_raises(call) -> None:
    with pytest.raises(AIResponseError, match="no parsed"):
        call(gateway(FakeResponses(parsed=None)))


def test_extract_graph_returns_parsed_output() -> None:
    extraction = GraphExtraction(entities=[], relationships=[])

    assert gateway(FakeResponses(extraction)).extract_graph(title="T", chunk_id="c", text="x") is extraction


class RaisingResponses(FakeResponses):
    def parse(self, **kwargs):
        GraphExtraction.model_validate({"entities": "not a list", "relationships": []})


def test_invalid_structured_output_becomes_ai_response_error() -> None:
    with pytest.raises(AIResponseError, match="did not match GraphExtraction"):
        gateway(RaisingResponses()).extract_graph(title="T", chunk_id="c", text="x")


def test_every_call_caps_output_tokens() -> None:
    responses = FakeResponses(EntitySelection(entity_names=[]), text="ok")
    g = gateway(responses)

    g.select_entities("?", ["A"])
    g.answer("?", [], [])

    assert all(call["max_output_tokens"] > 0 for call in responses.calls)


def test_answer_can_omit_chunk_citations_and_rejects_empty_text() -> None:
    responses = FakeResponses(text="Trả lời")
    gateway(responses).answer("?", [], [], cite_sources=False)

    assert "Do not mention chunk ids" in responses.calls[0]["input"][0]["content"]
    with pytest.raises(AIResponseError, match="empty answer"):
        gateway(FakeResponses(text="  ")).answer("?", [], [])
