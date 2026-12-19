from __future__ import annotations

import os
import re
from typing import Any

import certifi
from neo4j import GraphDatabase

from .keys import entity_key
from .schemas import GraphFact, GraphResponse, SourceChunk

# Upper bound on expanded paths per seed entity so dense graphs cannot make a multi-hop query explode.
PATHS_PER_FACT = 10
ENTITY_FULLTEXT_INDEX = "graphrag_entity_name_text"
MAX_SEARCH_TERMS = 32


class Neo4jGraphStore:
    def __init__(self, uri: str, username: str, password: str, database: str = "neo4j") -> None:
        # Python.org builds on macOS can have no default CA file. Aura uses a
        # publicly trusted certificate, so point OpenSSL at certifi's CA bundle
        # while preserving an explicitly configured SSL_CERT_FILE.
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
        self._driver = GraphDatabase.driver(
            uri,
            auth=(username, password),
            # Fail fast when Neo4j is unreachable instead of holding a worker thread for a minute.
            connection_timeout=5.0,
            connection_acquisition_timeout=10.0,
            max_transaction_retry_time=15.0,
        )
        self._database = database

    def close(self) -> None:
        self._driver.close()

    def health(self) -> bool:
        try:
            self._driver.verify_connectivity()
            return True
        except Exception:
            return False

    def initialize_schema(self) -> None:
        statements = [
            (
                "CREATE CONSTRAINT graphrag_document IF NOT EXISTS "
                "FOR (d:Document) REQUIRE (d.dataset_id, d.document_id) IS UNIQUE"
            ),
            "CREATE CONSTRAINT graphrag_chunk IF NOT EXISTS FOR (c:Chunk) REQUIRE (c.dataset_id, c.chunk_id) IS UNIQUE",
            "CREATE CONSTRAINT graphrag_entity IF NOT EXISTS FOR (e:Entity) REQUIRE (e.dataset_id, e.key) IS UNIQUE",
            "CREATE INDEX graphrag_entity_name IF NOT EXISTS FOR (e:Entity) ON (e.dataset_id, e.name)",
            f"CREATE FULLTEXT INDEX {ENTITY_FULLTEXT_INDEX} IF NOT EXISTS FOR (e:Entity) ON EACH [e.name]",
        ]
        with self._driver.session(database=self._database) as session:
            for statement in statements:
                session.run(statement).consume()
            session.run("CALL db.awaitIndexes(300)").consume()

    def replace_document(
        self,
        *,
        dataset_id: str,
        document_id: str,
        title: str,
        chunks: list[dict[str, Any]],
    ) -> None:
        with self._driver.session(database=self._database) as session:
            session.execute_write(
                self._replace_document_tx,
                dataset_id,
                document_id,
                title,
                chunks,
            )

    @staticmethod
    def _replace_document_tx(
        tx: Any, dataset_id: str, document_id: str, title: str, chunks: list[dict[str, Any]]
    ) -> None:
        # Writing the document node first takes its lock, so two ingests of the same document run one
        # after the other instead of interleaving their deletes and inserts.
        previous_keys = tx.run(
            """
            MERGE (d:Document {dataset_id: $dataset_id, document_id: $document_id})
            SET d.title = $title, d.updated_at = datetime()
            WITH d
            OPTIONAL MATCH (d)-[:CONTAINS]->(:Chunk)-[:MENTIONS]->(e:Entity)
            RETURN collect(DISTINCT e.key) AS keys
            """,
            dataset_id=dataset_id,
            document_id=document_id,
            title=title,
        ).single()["keys"]
        # A RELATED edge always joins two entities mentioned by the chunk it came from, so walking from the
        # old chunks finds every edge to delete without scanning the whole relationship store.
        tx.run(
            """
            MATCH (:Document {dataset_id: $dataset_id, document_id: $document_id})-[:CONTAINS]->(old:Chunk)
            MATCH (old)-[:MENTIONS]->(:Entity)-[r:RELATED {dataset_id: $dataset_id}]-(:Entity)
            WHERE r.chunk_id = old.chunk_id
            WITH DISTINCT r
            DELETE r
            """,
            dataset_id=dataset_id,
            document_id=document_id,
        ).consume()
        tx.run(
            """
            MATCH (:Document {dataset_id: $dataset_id, document_id: $document_id})-[:CONTAINS]->(old:Chunk)
            DETACH DELETE old
            """,
            dataset_id=dataset_id,
            document_id=document_id,
        ).consume()

        for chunk in chunks:
            tx.run(
                """
                MATCH (d:Document {dataset_id: $dataset_id, document_id: $document_id})
                MERGE (c:Chunk {dataset_id: $dataset_id, chunk_id: $chunk_id})
                SET c.document_id = $document_id, c.title = $title,
                    c.text = $text, c.index = $index
                MERGE (d)-[:CONTAINS]->(c)
                WITH c
                UNWIND $entities AS entity
                MERGE (e:Entity {dataset_id: $dataset_id, key: entity.key})
                ON CREATE SET e.name = entity.name, e.type = entity.type,
                              e.description = entity.description
                ON MATCH SET e.description = CASE
                    WHEN size(entity.description) > size(coalesce(e.description, ''))
                    THEN entity.description ELSE e.description END,
                    e.type = coalesce(e.type, entity.type)
                MERGE (c)-[:MENTIONS]->(e)
                """,
                dataset_id=dataset_id,
                document_id=document_id,
                title=title,
                chunk_id=chunk["chunk_id"],
                text=chunk["text"],
                index=chunk["index"],
                entities=chunk["entities"],
            ).consume()
            tx.run(
                """
                UNWIND $relationships AS rel
                MATCH (source:Entity {dataset_id: $dataset_id, key: rel.source_key})
                MATCH (target:Entity {dataset_id: $dataset_id, key: rel.target_key})
                MERGE (source)-[r:RELATED {
                    dataset_id: $dataset_id, chunk_id: $chunk_id,
                    type: rel.type, source_key: rel.source_key, target_key: rel.target_key
                }]->(target)
                SET r.evidence = rel.evidence
                """,
                dataset_id=dataset_id,
                chunk_id=chunk["chunk_id"],
                relationships=chunk["relationships"],
            ).consume()

        # Only entities the old version mentioned can have become orphans. Writing each one first takes its
        # lock, so a concurrent ingest that is adding a mention to it commits before we decide to delete it.
        tx.run(
            """
            UNWIND $keys AS key
            MATCH (e:Entity {dataset_id: $dataset_id, key: key})
            SET e.checked_at = datetime()
            WITH e
            WHERE NOT (e)<-[:MENTIONS]-(:Chunk)
            DETACH DELETE e
            """,
            dataset_id=dataset_id,
            keys=previous_keys,
        ).consume()

    def entity_catalog(self, dataset_id: str, question: str | None = None, limit: int = 1_000) -> list[str]:
        """Entity names the model may pick as seeds.

        Small datasets send every name. Larger ones send the names that best match the question in the
        full-text index, so entities late in the alphabet are still reachable.
        """
        with self._driver.session(database=self._database) as session:
            total = session.run(
                "MATCH (e:Entity {dataset_id: $dataset_id}) RETURN count(e) AS total", dataset_id=dataset_id
            ).single()["total"]
            search = _fulltext_query(question or "")
            if total > limit and search:
                matches = [
                    record["name"]
                    for record in session.run(
                        """
                        CALL db.index.fulltext.queryNodes($index, $search) YIELD node, score
                        WHERE node.dataset_id = $dataset_id
                        RETURN node.name AS name ORDER BY score DESC LIMIT $limit
                        """,
                        index=ENTITY_FULLTEXT_INDEX,
                        search=search,
                        dataset_id=dataset_id,
                        limit=limit,
                    )
                ]
                if matches:
                    return matches
            result = session.run(
                """
                MATCH (e:Entity {dataset_id: $dataset_id})
                RETURN e.name AS name ORDER BY e.name LIMIT $limit
                """,
                dataset_id=dataset_id,
                limit=limit,
            )
            return [record["name"] for record in result]

    def retrieve(
        self,
        *,
        dataset_id: str,
        seed_names: list[str],
        max_hops: int,
        max_facts: int,
        max_chunks: int,
    ) -> tuple[list[GraphFact], list[SourceChunk]]:
        hop_count = min(max(int(max_hops), 1), 5)
        seed_keys = list(dict.fromkeys(entity_key(name) for name in seed_names if name.strip()))
        if not seed_keys:
            return [], []
        # Each seed gets its own path budget and its facts are ranked by distance. The final list takes
        # rank 0 of every seed, then rank 1, and so on, so one well-connected seed cannot crowd out the rest.
        query = f"""
            UNWIND $seed_keys AS seed_key
            CALL {{
                WITH seed_key
                MATCH (seed:Entity {{dataset_id: $dataset_id, key: seed_key}})
                MATCH path=(seed)-[:RELATED*1..{hop_count}]-(:Entity {{dataset_id: $dataset_id}})
                WITH path LIMIT $paths_per_seed
                UNWIND relationships(path) AS rel
                WITH rel, min(length(path)) AS distance
                ORDER BY distance, rel.chunk_id, rel.type
                LIMIT $max_facts
                WITH collect(rel) AS rels
                UNWIND range(0, size(rels) - 1) AS rank
                RETURN rels[rank] AS rel, rank
            }}
            WITH rel, min(rank) AS rank
            ORDER BY rank, rel.chunk_id, rel.type
            LIMIT $max_facts
            RETURN startNode(rel).name AS source, rel.type AS relationship,
                   endNode(rel).name AS target, rel.evidence AS evidence,
                   rel.chunk_id AS chunk_id
        """
        with self._driver.session(database=self._database) as session:
            facts = [
                GraphFact.model_validate(record.data())
                for record in session.run(
                    query,
                    dataset_id=dataset_id,
                    seed_keys=seed_keys,
                    max_facts=max_facts,
                    paths_per_seed=max_facts * PATHS_PER_FACT,
                )
            ]
            chunk_ids = list(dict.fromkeys(fact.chunk_id for fact in facts))[:max_chunks]
            if not chunk_ids:
                chunk_ids = [
                    record["chunk_id"]
                    for record in session.run(
                        """
                    UNWIND $seed_keys AS seed_key
                    MATCH (e:Entity {dataset_id: $dataset_id, key: seed_key})
                    MATCH (c:Chunk {dataset_id: $dataset_id})-[:MENTIONS]->(e)
                    RETURN DISTINCT c.chunk_id AS chunk_id ORDER BY chunk_id LIMIT $max_chunks
                    """,
                        dataset_id=dataset_id,
                        seed_keys=seed_keys,
                        max_chunks=max_chunks,
                    )
                ]
            sources = [
                SourceChunk.model_validate(record.data())
                for record in session.run(
                    """
                UNWIND $chunk_ids AS chunk_id
                MATCH (c:Chunk {dataset_id: $dataset_id, chunk_id: chunk_id})
                RETURN c.chunk_id AS chunk_id, c.document_id AS document_id,
                       c.title AS title, c.text AS text
                ORDER BY c.chunk_id
                """,
                    dataset_id=dataset_id,
                    chunk_ids=chunk_ids,
                )
            ]
        return facts, sources

    def graph(self, dataset_id: str, limit: int = 500) -> GraphResponse:
        with self._driver.session(database=self._database) as session:
            nodes = [
                record.data()
                for record in session.run(
                    """
                MATCH (e:Entity {dataset_id: $dataset_id})
                RETURN e.key AS id, e.name AS name, e.type AS type,
                       coalesce(e.description, '') AS description
                ORDER BY e.name LIMIT $limit
                """,
                    dataset_id=dataset_id,
                    limit=limit,
                )
            ]
            node_ids = [node["id"] for node in nodes]
            edges = [
                record.data()
                for record in session.run(
                    """
                MATCH (a:Entity {dataset_id: $dataset_id})-[r:RELATED]->(b:Entity {dataset_id: $dataset_id})
                WHERE a.key IN $node_ids AND b.key IN $node_ids
                RETURN a.key AS source, b.key AS target, r.type AS type,
                       r.evidence AS evidence, r.chunk_id AS chunk_id
                LIMIT $limit
                """,
                    dataset_id=dataset_id,
                    node_ids=node_ids,
                    limit=limit,
                )
            ]
        return GraphResponse(nodes=nodes, edges=edges)


def _fulltext_query(question: str) -> str:
    """Turn free text into a safe Lucene query: plain words joined with OR, no operators or syntax."""
    words = [word for word in re.findall(r"\w+", question.casefold()) if len(word) > 1]
    return " OR ".join(list(dict.fromkeys(words))[:MAX_SEARCH_TERMS])
