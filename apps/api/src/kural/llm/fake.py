"""Deterministic LLM stand-in keyed by graph node name.

Responses are looked up with ``current_node()``. A node value may be a string,
a JSON-serialisable object, or a list of those consumed in order. The last
item repeats so reflection loops can call the same node more than once.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Mapping
from typing import Any

from langchain_core.messages import AIMessage

from kural.llm.client import current_node

Response = str | Mapping[str, Any] | list[Any]


class FakeLLM:
    """Drop-in for ``ChatDeepSeek`` in unit tests. Never touches the network."""

    def __init__(self, responses: Mapping[str, Response], *, default_node: str = "default") -> None:
        self._queues: dict[str, list[Response]] = {}
        for key, value in responses.items():
            if isinstance(value, list):
                if not value:
                    raise ValueError(f"FakeLLM response list for {key!r} is empty")
                self._queues[key] = list(value)
            else:
                self._queues[key] = [value]
        self.default_node = default_node
        self.model_name = "fake"
        self.calls = 0
        self.nodes: list[str] = []
        self._lock = threading.Lock()

    def bind(self, **kwargs: Any) -> FakeLLM:
        return self

    def invoke(self, messages: Any, config: Any = None, **kwargs: Any) -> AIMessage:
        node = current_node()
        with self._lock:
            self.calls += 1
            self.nodes.append(node)
            queue = self._queues.get(node)
            if queue is None:
                queue = self._queues.get(self.default_node)
            if not queue:
                known = ", ".join(sorted(self._queues)) or "(none)"
                raise KeyError(f"FakeLLM has no response for node {node!r}; known: {known}")
            payload = queue.pop(0) if len(queue) > 1 else queue[0]
        text = payload if isinstance(payload, str) else json.dumps(payload)
        completion = max(1, len(text) // 4)
        return AIMessage(
            content=text,
            usage_metadata={
                "input_tokens": 8,
                "output_tokens": completion,
                "total_tokens": 8 + completion,
            },
            response_metadata={"model_name": self.model_name},
        )
