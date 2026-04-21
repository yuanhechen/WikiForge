import pytest
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
from app.models.dag import SummaryNode, SummaryEdge, CompactionLevel
from app.models.job import IngestJob, JobStatus

def test_context_level_enum():
    assert ContextLevel.ABSTRACT.value == 0
    assert ContextLevel.OVERVIEW.value == 1
    assert ContextLevel.DETAIL.value == 2

def test_wiki_page_meta():
    meta = WikiPageMeta(
        page_id="python-async",
        category="programming",
        title="Python Async Patterns",
        context_level=ContextLevel.DETAIL,
        tags=["python", "async", "asyncio"],
        created="2026-04-21",
        source_file="report.pdf",
    )
    assert meta.page_id == "python-async"
    assert meta.context_level == ContextLevel.DETAIL

def test_wiki_page():
    page = WikiPage(
        meta=WikiPageMeta(
            page_id="python-async",
            category="programming",
            title="Python Async Patterns",
            context_level=ContextLevel.DETAIL,
        ),
        content="# Python Async Patterns\n\nContent here.",
    )
    assert "# Python Async Patterns" in page.content

def test_summary_node():
    node = SummaryNode(
        summary_id="sum-001",
        kind="leaf",
        depth=0,
        content="Summary text",
        token_count=50,
        source_ids=["page-001", "page-002"],
    )
    assert node.kind == "leaf"
    assert node.depth == 0

def test_summary_edge():
    edge = SummaryEdge(parent_id="sum-010", child_id="sum-001")
    assert edge.parent_id == "sum-010"

def test_compaction_level():
    assert CompactionLevel.NORMAL.value == 0
    assert CompactionLevel.AGGRESSIVE.value == 1
    assert CompactionLevel.FALLBACK.value == 2

def test_ingest_job():
    job = IngestJob(upload_id="up-001", total_files=10)
    assert job.status == JobStatus.PENDING
    assert job.processed_files == 0
    assert job.failed_files == 0
