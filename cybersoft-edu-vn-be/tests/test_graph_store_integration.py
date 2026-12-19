"""Runs the real Cypher against Neo4j. Skipped unless NEO4J_TEST_URI is set (CI starts a Neo4j service)."""

import os
import uuid

import pytest

from app.graph_store import Neo4jGraphStore
from app.keys import entity_key
from app.seed import seed_course_catalog

NEO4J_TEST_URI = os.getenv("NEO4J_TEST_URI")

pytestmark = pytest.mark.skipif(not NEO4J_TEST_URI, reason="NEO4J_TEST_URI is not set")


@pytest.fixture
def datasets():
    """Hands out unique dataset ids and deletes everything written to them afterwards."""
    created: list[str] = []

    def new_dataset() -> str:
        created.append(f"test-{uuid.uuid4().hex[:8]}")
        return created[-1]

    yield new_dataset
    cleanup = _connect()
    with cleanup._driver.session(database=cleanup._database) as session:
        session.run("MATCH (n) WHERE n.dataset_id IN $ids DETACH DELETE n", ids=created).consume()
    cleanup.close()


@pytest.fixture
def store():
    graph = _connect()
    graph.initialize_schema()
    yield graph
    graph.close()


def _connect() -> Neo4jGraphStore:
    # CI runs Neo4j with authentication disabled, so the credentials only matter on a local database.
    user = os.getenv("NEO4J_TEST_USERNAME") or "neo4j"
    credential = os.getenv("NEO4J_TEST_PASSWORD") or ""
    database = os.getenv("NEO4J_TEST_DATABASE") or "neo4j"
    return Neo4jGraphStore(NEO4J_TEST_URI or "", user, credential, database)


def _entity(name: str, type_: str = "Thing") -> dict:
    return {"name": name, "type": type_, "description": f"{name} description", "key": entity_key(name)}


def _rel(source: str, type_: str, target: str) -> dict:
    return {
        "source": source,
        "type": type_,
        "target": target,
        "evidence": f"{source} {type_} {target}",
        "source_key": entity_key(source),
        "target_key": entity_key(target),
    }


def _chunk(chunk_id: str, index: int, text: str, entities: list[dict], relationships: list[dict]) -> dict:
    return {"chunk_id": chunk_id, "index": index, "text": text, "entities": entities, "relationships": relationships}


def test_store_round_trip_multi_hop_retrieval(store, datasets) -> None:
    dataset = datasets()
    store.replace_document(
        dataset_id=dataset,
        document_id="supply",
        title="Supply chain",
        chunks=[
            _chunk(
                "supply:chunk:0001",
                1,
                "Mekong supplies EcoFoam to Prismatic.",
                [_entity("Mekong"), _entity("EcoFoam"), _entity("Prismatic")],
                [_rel("Mekong", "SUPPLIES", "EcoFoam"), _rel("EcoFoam", "USED_BY", "Prismatic")],
            ),
            _chunk(
                "supply:chunk:0002",
                2,
                "RiverPort transports EcoFoam.",
                [_entity("RiverPort"), _entity("EcoFoam")],
                [_rel("RiverPort", "TRANSPORTS", "EcoFoam")],
            ),
        ],
    )

    assert store.entity_catalog(dataset) == ["EcoFoam", "Mekong", "Prismatic", "RiverPort"]

    one_hop, _ = store.retrieve(dataset_id=dataset, seed_names=["mekong"], max_hops=1, max_facts=10, max_chunks=5)
    facts, sources = store.retrieve(dataset_id=dataset, seed_names=["MEKONG"], max_hops=3, max_facts=10, max_chunks=5)

    assert {(fact.source, fact.relationship, fact.target) for fact in one_hop} == {("Mekong", "SUPPLIES", "EcoFoam")}
    assert ("RiverPort", "TRANSPORTS", "EcoFoam") in {(f.source, f.relationship, f.target) for f in facts}
    assert {source.chunk_id for source in sources} == {"supply:chunk:0001", "supply:chunk:0002"}

    graph = store.graph(dataset, limit=100)
    assert {node.name for node in graph.nodes} == {"EcoFoam", "Mekong", "Prismatic", "RiverPort"}
    assert len(graph.edges) == 3


def test_replacing_a_document_removes_old_facts_and_orphans(store, datasets) -> None:
    dataset = datasets()
    first = [_chunk("doc:chunk:0001", 1, "A knows B.", [_entity("A"), _entity("B")], [_rel("A", "KNOWS", "B")])]
    second = [_chunk("doc:chunk:0001", 1, "A knows C.", [_entity("A"), _entity("C")], [_rel("A", "KNOWS", "C")])]

    store.replace_document(dataset_id=dataset, document_id="doc", title="v1", chunks=first)
    store.replace_document(dataset_id=dataset, document_id="doc", title="v2", chunks=second)

    facts, sources = store.retrieve(dataset_id=dataset, seed_names=["A"], max_hops=2, max_facts=10, max_chunks=5)
    assert store.entity_catalog(dataset) == ["A", "C"]
    assert [(fact.source, fact.target) for fact in facts] == [("A", "C")]
    assert [(source.title, source.text) for source in sources] == [("v2", "A knows C.")]


def test_datasets_are_isolated_and_chunk_fallback_works(store, datasets) -> None:
    left, right = datasets(), datasets()
    lonely = [_chunk("solo:chunk:0001", 1, "Solo stands alone.", [_entity("Solo")], [])]
    store.replace_document(dataset_id=left, document_id="solo", title="Solo", chunks=lonely)

    facts, sources = store.retrieve(dataset_id=left, seed_names=["Solo"], max_hops=2, max_facts=5, max_chunks=5)

    assert facts == []
    assert [source.chunk_id for source in sources] == ["solo:chunk:0001"]
    assert store.entity_catalog(right) == []
    assert store.retrieve(dataset_id=right, seed_names=["Solo"], max_hops=2, max_facts=5, max_chunks=5) == ([], [])


def test_seeded_course_catalog_can_be_retrieved_by_course_title(store, datasets) -> None:
    dataset = datasets()

    assert seed_course_catalog(store, dataset) == 4
    assert seed_course_catalog(store, dataset) == 4  # idempotent

    facts, sources = store.retrieve(
        dataset_id=dataset,
        seed_names=["Bootcamp Back-End Java Spring, Cloud & Microservice"],
        max_hops=1,
        max_facts=40,
        max_chunks=8,
    )
    assert {"Spring Boot", "Docker"} <= {fact.target for fact in facts if fact.relationship == "TEACHES"}
    assert [source.document_id for source in sources] == ["course-java-backend-cloud"]
    assert store.health() is True


def test_large_catalog_uses_full_text_search_for_the_question(store, datasets) -> None:
    dataset = datasets()
    names = ["Alpha Corp", "Beta Labs", "Gamma Freight", "Zeta Logistics"]
    chunk = _chunk("cat:chunk:0001", 1, "Several companies.", [_entity(name) for name in names], [])
    store.replace_document(dataset_id=dataset, document_id="cat", title="Catalog", chunks=[chunk])

    small = store.entity_catalog(dataset, question="Who ships with Zeta?", limit=10)
    searched = store.entity_catalog(dataset, question="Who ships with Zeta?", limit=2)
    no_match = store.entity_catalog(dataset, question="nothing relevant here", limit=2)

    assert small == sorted(names)
    assert searched == ["Zeta Logistics"]
    assert no_match == ["Alpha Corp", "Beta Labs"]


def test_each_seed_gets_facts_before_distant_ones(store, datasets) -> None:
    dataset = datasets()
    hubs = {
        "Hub One": [f"One-{index}" for index in range(8)],
        "Hub Two": [f"Two-{index}" for index in range(8)],
    }
    chunks = []
    for number, (hub, leaves) in enumerate(hubs.items(), 1):
        chunk_id = f"hubs:chunk:{number:04d}"
        entities = [_entity(hub), *(_entity(leaf) for leaf in leaves)]
        relationships = [_rel(hub, "HAS", leaf) for leaf in leaves]
        chunks.append(_chunk(chunk_id, number, hub, entities, relationships))
    store.replace_document(dataset_id=dataset, document_id="hubs", title="Hubs", chunks=chunks)

    facts, _ = store.retrieve(
        dataset_id=dataset, seed_names=["Hub One", "Hub Two"], max_hops=3, max_facts=6, max_chunks=4
    )

    sources = {fact.source for fact in facts}
    assert sources == {"Hub One", "Hub Two"}
    assert len(facts) == 6


def test_reingesting_one_document_keeps_entities_shared_with_another(store, datasets) -> None:
    dataset = datasets()
    shared = [
        _chunk("a:chunk:0001", 1, "A uses Docker.", [_entity("A"), _entity("Docker")], [_rel("A", "USES", "Docker")])
    ]
    other = [
        _chunk("b:chunk:0001", 1, "B uses Docker.", [_entity("B"), _entity("Docker")], [_rel("B", "USES", "Docker")])
    ]
    store.replace_document(dataset_id=dataset, document_id="a", title="A", chunks=shared)
    store.replace_document(dataset_id=dataset, document_id="b", title="B", chunks=other)

    store.replace_document(
        dataset_id=dataset, document_id="b", title="B", chunks=[_chunk("b:chunk:0001", 1, "B.", [_entity("B")], [])]
    )

    facts, _ = store.retrieve(dataset_id=dataset, seed_names=["Docker"], max_hops=1, max_facts=10, max_chunks=5)
    assert store.entity_catalog(dataset) == ["A", "B", "Docker"]
    assert [(fact.source, fact.target) for fact in facts] == [("A", "Docker")]
