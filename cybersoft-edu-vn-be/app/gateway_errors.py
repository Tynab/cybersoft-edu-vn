from __future__ import annotations


class AIResponseError(Exception):
    """The model answered, but not with something the app can use (refusal, malformed or truncated output)."""
