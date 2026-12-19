from pathlib import Path

import pytest

from app.export_catalog import catalog_json

FRONTEND_CATALOG = Path(__file__).resolve().parents[2] / "cybersoft-edu-vn-fe" / "src" / "lib" / "catalog.json"


@pytest.mark.skipif(not FRONTEND_CATALOG.exists(), reason="frontend checkout not present")
def test_frontend_fallback_catalog_matches_backend() -> None:
    assert FRONTEND_CATALOG.read_text(encoding="utf-8") == catalog_json(), (
        "Run: python -m app.export_catalog > ../cybersoft-edu-vn-fe/src/lib/catalog.json"
    )
