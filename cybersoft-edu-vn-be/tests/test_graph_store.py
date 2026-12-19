import os

import certifi

from app import graph_store


class FakeDriver:
    def close(self):
        pass


def test_graph_store_supplies_ca_bundle_when_system_ca_is_missing(monkeypatch) -> None:
    captured = {}

    def fake_driver(uri, auth):
        captured.update(uri=uri, auth=auth, ssl_cert_file=os.environ.get("SSL_CERT_FILE"))
        return FakeDriver()

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.setattr(graph_store.GraphDatabase, "driver", fake_driver)

    store = graph_store.Neo4jGraphStore("neo4j+s://example.test", "neo4j", "secret")

    assert captured["ssl_cert_file"] == certifi.where()
    store.close()


def test_graph_store_preserves_explicit_ca_bundle(monkeypatch) -> None:
    captured = {}

    def fake_driver(uri, auth):
        captured["ssl_cert_file"] = os.environ.get("SSL_CERT_FILE")
        return FakeDriver()

    monkeypatch.setenv("SSL_CERT_FILE", "/custom/ca.pem")
    monkeypatch.setattr(graph_store.GraphDatabase, "driver", fake_driver)

    graph_store.Neo4jGraphStore("neo4j+s://example.test", "neo4j", "secret")

    assert captured["ssl_cert_file"] == "/custom/ca.pem"
