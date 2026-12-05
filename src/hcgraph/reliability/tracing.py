"""OpenTelemetry spans with GenAI semantic-convention attributes. The exporter is off by default.

``HCGRAPH_OTEL_EXPORTER``: ``none`` (default: the API's no-op tracer, no cost),
``console`` (spans printed to stdout) or ``otlp`` (OTLP over HTTP to
``HCGRAPH_OTEL_ENDPOINT``, e.g. a local OpenTelemetry Collector, Jaeger or
Tempo on ``http://127.0.0.1:4318/v1/traces``).

Spans: one ``hcgraph.query`` per request, one ``hcgraph.node <name>`` per
query-graph node, ``chat <model>`` per model call (``gen_ai.*`` attributes:
operation, provider, request and response model, max tokens, input and output
tokens, error type) and ``execute_tool <tool>`` per MCP tool call. Prompt and
completion content is never recorded: the attributes are IDs, models, counts
and timings only (no query text, no PHI).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import Span, SpanKind, Status, StatusCode, Tracer

from hcgraph import __version__

_provider: Any = None

GEN_AI_PROVIDER = "anthropic"


def configure_tracing(
    exporter: str = "none",
    *,
    endpoint: str = "http://127.0.0.1:4318/v1/traces",
    service_name: str = "hcgraph",
    span_exporter: Any = None,
) -> bool:
    """Install a tracer provider for this process. Returns whether spans are exported."""
    global _provider
    if exporter == "none" and span_exporter is None:
        return False
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor

    provider = TracerProvider(
        resource=Resource.create({"service.name": service_name, "service.version": __version__})
    )
    if span_exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(span_exporter))
    elif exporter == "console":
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    elif exporter == "otlp":
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=5)))
    else:
        raise ValueError(f"unknown OpenTelemetry exporter {exporter!r}")
    if _provider is not None:
        _provider.shutdown()
    _provider = provider
    return True


def shutdown_tracing() -> None:
    global _provider
    if _provider is not None:
        _provider.shutdown()
        _provider = None


def enabled() -> bool:
    return _provider is not None


def tracer() -> Tracer:
    if _provider is not None:
        result: Tracer = _provider.get_tracer("hcgraph", __version__)
        return result
    return trace.get_tracer("hcgraph", __version__)


@contextmanager
def span(
    name: str, attributes: dict[str, Any] | None = None, kind: SpanKind = SpanKind.INTERNAL
) -> Iterator[Span]:
    with tracer().start_as_current_span(name, kind=kind, record_exception=False) as current:
        if attributes and current.is_recording():
            current.set_attributes({k: v for k, v in attributes.items() if v is not None})
        yield current


@contextmanager
def llm_span(model: str, *, max_tokens: int | None = None, operation: str = "chat") -> Iterator[Span]:
    attributes = {
        "gen_ai.operation.name": operation,
        "gen_ai.provider.name": GEN_AI_PROVIDER,
        "gen_ai.request.model": model,
        "gen_ai.request.max_tokens": max_tokens,
    }
    with span(f"{operation} {model}", attributes, kind=SpanKind.CLIENT) as current:
        yield current


def record_usage(current: Span, *, response_model: str, usage: dict[str, int]) -> None:
    if not current.is_recording():
        return
    current.set_attributes(
        {
            "gen_ai.response.model": response_model,
            "gen_ai.usage.input_tokens": int(usage.get("input", 0)),
            "gen_ai.usage.output_tokens": int(usage.get("output", 0)),
        }
    )


def record_error(current: Span, error: BaseException | str) -> None:
    if not current.is_recording():
        return
    kind = error if isinstance(error, str) else type(error).__name__
    current.set_attribute("error.type", kind)
    current.set_status(Status(StatusCode.ERROR, kind))


@contextmanager
def tool_span(tool: str, server: str, *, model_initiated: bool = False) -> Iterator[Span]:
    attributes = {
        "gen_ai.operation.name": "execute_tool",
        "gen_ai.tool.name": tool,
        "gen_ai.tool.type": "function",
        "mcp.server.name": server,
        "hcgraph.model_initiated": model_initiated,
    }
    with span(f"execute_tool {tool}", attributes) as current:
        yield current
