import pytest
from app.compiler.ingest import IngestPipeline, FormatRouter

def test_format_router_pdf():
    router = FormatRouter()
    assert router.route("report.pdf") == "pdf"

def test_format_router_docx():
    router = FormatRouter()
    assert router.route("doc.docx") == "docx"

def test_format_router_html():
    router = FormatRouter()
    assert router.route("page.html") == "html"

def test_format_router_markdown():
    router = FormatRouter()
    assert router.route("notes.md") == "md"

def test_format_router_image():
    router = FormatRouter()
    assert router.route("photo.png") == "image"

def test_format_router_audio():
    router = FormatRouter()
    assert router.route("recording.mp3") == "audio"

def test_format_router_unknown():
    router = FormatRouter()
    assert router.route("data.xyz") == "unknown"
