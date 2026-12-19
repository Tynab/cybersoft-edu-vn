from __future__ import annotations

import argparse
import unicodedata
from typing import Any

from .config import Settings
from .course_catalog import course_seed_documents
from .graph_store import Neo4jGraphStore


def seed_course_catalog(store: Any, dataset_id: str) -> int:
    documents = course_seed_documents()
    for document in documents:
        entities = [{**entity, "key": _entity_key(entity["name"])} for entity in document["entities"]]
        relationships = [
            {
                **relationship,
                "source_key": _entity_key(relationship["source"]),
                "target_key": _entity_key(relationship["target"]),
            }
            for relationship in document["relationships"]
        ]
        store.replace_document(
            dataset_id=dataset_id,
            document_id=document["document_id"],
            title=document["title"],
            chunks=[
                {
                    "chunk_id": f"{document['document_id']}:catalog:0001",
                    "index": 1,
                    "text": document["text"],
                    "entities": entities,
                    "relationships": relationships,
                }
            ],
        )
    return len(documents)


def _entity_key(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the curated course catalog into Neo4j.")
    parser.add_argument("--dataset-id", default="cybersoft-courses")
    args = parser.parse_args()
    settings = Settings.from_env()
    settings.validate_neo4j()
    store = Neo4jGraphStore(
        settings.neo4j_uri,
        settings.neo4j_username,
        settings.neo4j_password,
        settings.neo4j_database,
    )
    try:
        store.initialize_schema()
        count = seed_course_catalog(store, args.dataset_id)
        print(f"Seeded {count} courses into dataset '{args.dataset_id}'.")
    finally:
        store.close()


if __name__ == "__main__":
    main()
