from __future__ import annotations

from typing import Any

from .schemas import Course

COURSES: tuple[Course, ...] = (
    Course(
        id="data-analytics-prediction",
        title="Chuyên gia phân tích & dự đoán dữ liệu",
        short_description="Lộ trình Data Analyst/Data Science từ nền tảng Python đến phân tích và dự đoán dữ liệu.",
        duration="6–8 tháng",
        level="Từ cơ bản",
        accent="violet",
        skills=["Python", "SQL", "Power BI", "ETL", "Pandas", "Machine Learning"],
        careers=["Data Analyst", "Data Scientist", "ML Engineer"],
    ),
    Course(
        id="java-backend-cloud",
        title="Bootcamp Back-End Java Spring, Cloud & Microservice",
        short_description="Lộ trình Java backend thực chiến, đi từ tư duy lập trình đến Spring, Cloud và Microservice.",
        duration="6,5 tháng",
        level="Từ con số 0",
        accent="orange",
        skills=["Java", "Spring Boot", "REST API", "Docker", "Microservice", "Cloud"],
        careers=["Java Back-End Developer", "Java Spring Developer", "API Developer"],
    ),
    Course(
        id="fullstack-javascript",
        title="Bootcamp Full-Stack Website JavaScript",
        short_description="Lộ trình xây website hoàn chỉnh từ Front-End đến Back-End, DevOps và dự án thực tế.",
        duration="7,5 tháng",
        level="Từ con số 0",
        accent="blue",
        skills=["HTML/CSS", "JavaScript", "ReactJS", "Node.js", "REST API", "DevOps"],
        careers=["Front-End Developer", "Full-Stack Developer", "Web Developer"],
    ),
    Course(
        id="mlops-cloud-ai",
        title="MLOps/Cloud – Triển khai AI",
        short_description="Thực hành triển khai, vận hành và giám sát mô hình AI/ML trên môi trường Cloud.",
        duration="2,5 tháng",
        level="Định hướng triển khai AI",
        accent="emerald",
        skills=["MLOps", "Docker", "CI/CD", "MLflow", "Airflow", "DVC", "Cloud"],
        careers=["MLOps Engineer", "ML Engineer", "AI Deployment Engineer"],
    ),
)


def get_courses() -> list[Course]:
    return list(COURSES)


def course_by_id(course_id: str) -> Course | None:
    return next((course for course in COURSES if course.id == course_id), None)


def course_seed_documents() -> list[dict[str, Any]]:
    """Curated, source-grounded facts from the supplied course brochures."""
    documents: list[dict[str, Any]] = []
    for course in COURSES:
        facts = [
            f"{course.title} có thời lượng {course.duration} và dành cho {course.level.lower()}.",
            f"Kỹ năng đào tạo gồm: {', '.join(course.skills)}.",
            f"Định hướng nghề nghiệp gồm: {', '.join(course.careers)}.",
        ]
        entities = [
            {"name": course.title, "type": "Course", "description": course.short_description},
            {"name": course.duration, "type": "Duration", "description": f"Thời lượng {course.duration}"},
            {"name": course.level, "type": "Audience", "description": f"Đối tượng: {course.level}"},
            *({"name": skill, "type": "Skill", "description": f"Kỹ năng {skill}"} for skill in course.skills),
            *({"name": career, "type": "Career", "description": f"Vai trò {career}"} for career in course.careers),
        ]
        relationships = [
            {"source": course.title, "type": "HAS_DURATION", "target": course.duration, "evidence": facts[0]},
            {"source": course.title, "type": "FOR_AUDIENCE", "target": course.level, "evidence": facts[0]},
            *(
                {"source": course.title, "type": "TEACHES", "target": skill, "evidence": facts[1]}
                for skill in course.skills
            ),
            *(
                {"source": course.title, "type": "PREPARES_FOR", "target": career, "evidence": facts[2]}
                for career in course.careers
            ),
        ]
        documents.append(
            {
                "document_id": f"course-{course.id}",
                "title": course.title,
                "text": "\n".join(facts),
                "entities": entities,
                "relationships": relationships,
            }
        )
    return documents
