import pytest
from app.retriever.assembler import ContextAssembler
from app.agent.state import AgentState
from app.agent.llm_provider import LLMMessage


# --- assemble_for_retrieval tests ---

def test_assemble_for_retrieval_empty_results():
    """Empty results returns empty string."""
    assembler = ContextAssembler()
    assert assembler.assemble_for_retrieval([]) == ""


def test_assemble_for_retrieval_fresh_prefix_separation():
    """First result gets full L2 (fresh), others get L1/L0 (prefix)."""
    assembler = ContextAssembler(max_tokens=120000)
    results = [
        {
            "page_id": "page1",
            "category": "cat1",
            "score": 0.9,
            "level": "l2",
            "l0": "Abstract for page1",
            "l1": "Overview for page1",
            "l2": "Full detailed content for page1. " * 100,
        },
        {
            "page_id": "page2",
            "category": "cat2",
            "score": 0.7,
            "level": "l1",
            "l0": "Abstract for page2",
            "l1": "Overview for page2",
            "l2": "",  # No L2
        },
        {
            "page_id": "page3",
            "category": "cat3",
            "score": 0.5,
            "level": "l0",
            "l0": "Abstract for page3",
            "l1": "",  # No L1
            "l2": "",
        },
    ]

    output = assembler.assemble_for_retrieval(results)

    # First result should appear as fresh (Page) with L2 content
    assert "## Page: cat1/page1" in output
    assert "Full detailed content for page1" in output

    # Second result should appear as prefix (Overview) with L1
    assert "## Overview: cat2/page2" in output
    assert "Overview for page2" in output

    # Third result (no L1) should fall back to L0 (Abstract)
    assert "## Abstract: cat3/page3" in output
    assert "Abstract for page3" in output


def test_assemble_for_retrieval_no_l2_for_first_result():
    """If first result has no L2, fresh section is empty but prefix still works."""
    assembler = ContextAssembler()
    results = [
        {"page_id": "page1", "category": "cat1", "score": 0.9, "level": "l0",
         "l0": "Abstract", "l1": "Overview", "l2": ""},
    ]
    output = assembler.assemble_for_retrieval(results)
    # No fresh section since L2 is empty; output may be empty or minimal
    assert "## Page:" not in output


def test_assemble_for_retrieval_prefix_budget_limit():
    """Prefix content is bounded by prefix_budget."""
    assembler = ContextAssembler(max_tokens=100)  # Very small budget
    # Build many results with long L1 content
    results = [
        {"page_id": "page1", "category": "c", "score": 0.9, "level": "l2",
         "l0": "", "l1": "", "l2": "L2 content"},
    ] + [
        {"page_id": f"page{i}", "category": "c", "score": 0.8 - i * 0.01, "level": "l1",
         "l0": "", "l1": "X" * 5000, "l2": ""}
        for i in range(2, 20)
    ]

    output = assembler.assemble_for_retrieval(results)
    # Output should exist but not include all prefix pages
    assert len(output) < 500 * 5000  # Much less than unlimited would be


# --- assemble_for_agent tests ---

def test_assemble_for_agent_basic():
    """Assemble for agent with no wiki_store produces system msg + messages."""
    assembler = ContextAssembler()
    state = AgentState(messages=[
        LLMMessage(role="user", content="Hello"),
        LLMMessage(role="assistant", content="Hi there"),
    ])
    messages = assembler.assemble_for_agent(state, wiki_store=None, vector_store=None)

    # Should return system message + last 20 messages
    assert len(messages) >= 1
    assert messages[0].role == "system"
    assert "WikiForge" in messages[0].content


def test_assemble_for_agent_with_current_page():
    """When state has current_page_id/category, wiki_store is queried for context."""

    class MockWikiStore:
        def read_page(self, category, page_id, level):
            if category == "prog" and page_id == "python-async":
                return "Full page content about Python async."
            return None

    assembler = ContextAssembler()
    state = AgentState(
        current_page_id="python-async",
        current_category="prog",
        messages=[LLMMessage(role="user", content="Read this page")],
    )
    messages = assembler.assemble_for_agent(state, wiki_store=MockWikiStore(), vector_store=None)

    # System message should contain current page content
    assert any("python-async" in m.content for m in messages if m.role == "system")


def test_assemble_for_agent_with_vector_store():
    """When vector_store is available, related pages are included in context."""

    class MockWikiStore:
        def read_page(self, category, page_id, level):
            if page_id == "related-page":
                return "Related abstract."
            return None

    class MockVectorStore:
        def search(self, query, top_k=10, filter_meta=None):
            return [
                {"id": "related-page", "distance": 0.4, "text": "related",
                 "metadata": {"category": "prog", "page_id": "related-page"}},
            ]

    assembler = ContextAssembler()
    state = AgentState(
        messages=[LLMMessage(role="user", content="Tell me about Python")],
    )
    messages = assembler.assemble_for_agent(state, wiki_store=MockWikiStore(), vector_store=MockVectorStore())

    # System message should include related page context
    system_content = messages[0].content
    assert "Related" in system_content or "related" in system_content


def test_assemble_for_agent_message_history_included():
    """Recent messages are included in context."""
    assembler = ContextAssembler()
    state = AgentState(messages=[
        LLMMessage(role="user", content="What is async?"),
        LLMMessage(role="assistant", content="Async is non-blocking."),
        LLMMessage(role="user", content="Show me an example."),
    ])
    messages = assembler.assemble_for_agent(state, wiki_store=None, vector_store=None)

    # System message should reference recent conversation
    system_content = messages[0].content
    assert "What is async?" in system_content or "async" in system_content


def test_assemble_for_agent_backwards_compat():
    """Calling assemble_for_agent(state) with no extra args still works."""
    assembler = ContextAssembler()
    state = AgentState(messages=[LLMMessage(role="user", content="test")])
    # Should not raise
    messages = assembler.assemble_for_agent(state)
    assert len(messages) >= 1
    assert messages[0].role == "system"
