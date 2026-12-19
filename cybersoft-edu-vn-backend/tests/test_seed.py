from app.seed import seed_course_catalog


class FakeStore:
    def __init__(self) -> None:
        self.documents = []

    def replace_document(self, **kwargs) -> None:
        self.documents.append(kwargs)


def test_seed_writes_a_document_for_each_course() -> None:
    store = FakeStore()

    count = seed_course_catalog(store, "cybersoft-courses")

    assert count == 4
    assert {document["dataset_id"] for document in store.documents} == {"cybersoft-courses"}
    java = next(document for document in store.documents if document["document_id"] == "course-java-backend-cloud")
    relationship_types = {relationship["type"] for relationship in java["chunks"][0]["relationships"]}
    assert {"HAS_DURATION", "FOR_AUDIENCE", "TEACHES", "PREPARES_FOR"} <= relationship_types
