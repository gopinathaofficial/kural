"""Multi-source research connectors for the Research Hub."""

from kural.connectors.base import SourceConnector, SourceDoc
from kural.connectors.registry import get_connectors

__all__ = ["SourceConnector", "SourceDoc", "get_connectors"]
