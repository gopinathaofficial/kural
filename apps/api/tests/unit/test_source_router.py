from kural.agents.research.nodes.source_router import RouterOut, _route_one
from kural.agents.research.state import SubQ
from kural.llm.fake import FakeLLM


def test_fake_llm_routing_limited_to_available_connectors() -> None:
    llm = FakeLLM(
        {"source_router": {"sources": ["web", "reddit", "not-a-connector", "hn", "github"]}}
    )
    subq = SubQ(
        id="q1",
        question="What changed in React 20?",
        perspective="latest changes and releases",
        search_queries=["react 20 release"],
    )
    available = ["web", "hn", "github", "rss"]
    picked = _route_one(llm, subq, available)
    assert 2 <= len(picked) <= 4
    assert set(picked) <= set(available)
    assert "reddit" not in picked
    assert "not-a-connector" not in picked
    RouterOut.model_validate({"sources": picked})
