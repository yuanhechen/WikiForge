from pathlib import Path
from app.models.wiki import WikiPage, ContextLevel

_CONTEXT_LEVEL_FILE = {
    ContextLevel.ABSTRACT: ".abstract.md",
    ContextLevel.OVERVIEW: ".overview.md",
    ContextLevel.DETAIL: "content.md",
}

class WikiStore:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)

    def _safe_path(self, *parts: str) -> Path:
        resolved = (self.base_path / Path(*parts)).resolve()
        if not str(resolved).startswith(str(self.base_path.resolve())):
            raise ValueError(f"Path traversal detected: {parts}")
        return resolved

    def _page_dir(self, category: str, page_id: str) -> Path:
        return self._safe_path("topics", category, page_id)

    def write_page(self, page: WikiPage) -> str:
        page_dir = self._page_dir(page.meta.category, page.meta.page_id)
        page_dir.mkdir(parents=True, exist_ok=True)
        filename = _CONTEXT_LEVEL_FILE[page.meta.context_level]
        dest = page_dir / filename

        frontmatter = (
            f"---\n"
            f"page_id: {page.meta.page_id}\n"
            f"category: {page.meta.category}\n"
            f"title: {page.meta.title}\n"
            f"level: {page.meta.context_level.value}\n"
            f"tags: {page.meta.tags}\n"
            f"created: {page.meta.created}\n"
            f"source: {page.meta.source_file or ''}\n"
            f"---\n"
        )
        dest.write_text(frontmatter + page.content, encoding="utf-8")
        return str(dest)

    def read_page(self, category: str, page_id: str, level: ContextLevel) -> str | None:
        filename = _CONTEXT_LEVEL_FILE[level]
        path = self._page_dir(category, page_id) / filename
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8")

    def read_page_fallback(self, category: str, page_id: str, levels: tuple[ContextLevel, ...] = (ContextLevel.DETAIL, ContextLevel.OVERVIEW, ContextLevel.ABSTRACT)) -> str | None:
        """Try reading a page at each level in order, returning the first match.

        Useful for pages like _overview that may only have an OVERVIEW file
        but no DETAIL content.md.
        """
        for level in levels:
            content = self.read_page(category, page_id, level)
            if content is not None:
                return content
        return None

    def list_categories(self) -> list[str]:
        topics_dir = self._safe_path("topics")
        if not topics_dir.exists():
            return []
        return [d.name for d in topics_dir.iterdir() if d.is_dir()]

    def list_pages(self, category: str) -> list[str]:
        cat_dir = self._safe_path("topics", category)
        if not cat_dir.exists():
            return []
        return [p.name for p in cat_dir.iterdir() if p.is_dir()]

    def get_index_path(self) -> str:
        return str(self.base_path / "index.md")

    def get_contradictions_path(self) -> str:
        return str(self.base_path / "contradictions.md")
