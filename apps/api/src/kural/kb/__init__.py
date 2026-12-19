"""Knowledge base ingest, search, and persona."""

from kural.kb.persona import DEFAULT_PERSONA, load_persona
from kural.kb.search import kb_search

__all__ = ["DEFAULT_PERSONA", "kb_search", "load_persona"]
