from app.course_catalog import get_courses
from app.schemas import AdvisorRequest, GraphFact, QueryResponse, SourceChunk
from app.service import CourseAdvisorService


class FakeAI:
    def select_course_ids(self, question, history, courses):
        return ["java-backend-cloud"]


class FakeGraphRAG:
    def answer_from_entities(self, **kwargs):
        return QueryResponse(
            answer="Java Spring là lộ trình phù hợp [course-java-backend-cloud:catalog:0001].",
            seed_entities=kwargs["seed_names"],
            facts=[
                GraphFact(
                    source="Bootcamp Back-End Java Spring, Cloud & Microservice",
                    relationship="TEACHES",
                    target="Spring Boot",
                    evidence="Kỹ năng đào tạo gồm Spring Boot.",
                    chunk_id="course-java-backend-cloud:catalog:0001",
                )
            ],
            sources=[
                SourceChunk(
                    chunk_id="course-java-backend-cloud:catalog:0001",
                    document_id="course-java-backend-cloud",
                    title="Java",
                    text="Java, Spring Boot, Docker",
                )
            ],
        )


def test_advisor_returns_course_and_graph_answer() -> None:
    result = CourseAdvisorService(FakeGraphRAG(), FakeAI()).chat(AdvisorRequest(message="Tôi muốn theo Java backend"))

    assert result.recommendations[0].course.id == "java-backend-cloud"
    assert result.sources[0].chunk_id.endswith("catalog:0001")


def test_catalog_has_four_course_paths() -> None:
    assert {course.id for course in get_courses()} == {
        "data-analytics-prediction",
        "java-backend-cloud",
        "fullstack-javascript",
        "mlops-cloud-ai",
    }
