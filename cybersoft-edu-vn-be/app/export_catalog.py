"""Print the course catalog as JSON for the frontend's offline fallback.

    python -m app.export_catalog > ../cybersoft-edu-vn-fe/src/lib/catalog.json

CI fails when the committed file differs from this output, so the two never drift apart.
"""

from __future__ import annotations

import json

from .course_catalog import get_courses


def catalog_json() -> str:
    return json.dumps([course.model_dump() for course in get_courses()], ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    print(catalog_json(), end="")
