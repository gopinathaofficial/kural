"""Request tracing (OpenTelemetry) and the add-only audit history."""

from kural.telemetry.trace import annotate, configure_tracing, span, traced

__all__ = ["annotate", "configure_tracing", "span", "traced"]
