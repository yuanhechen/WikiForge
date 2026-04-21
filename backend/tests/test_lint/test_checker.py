import pytest
from app.lint.checker import LintChecker, LintReport
from app.models.wiki import ContextLevel


class MockWikiStore:
    def __init__(self, pages=None, page_ids=None):
        self.pages = pages or {
            "prog/orphan-page": "# Orphan Page\n\nNo one links here.",
            "prog/linked-page": "# Linked Page\n\nSee also: [[orphan-page]] and [[missing-page]].",
        }
        self._page_ids = page_ids

    def list_pages(self, category):
        if self._page_ids is not None:
            return self._page_ids
        return ["orphan-page", "linked-page"]

    def read_page(self, category, page_id, level):
        return self.pages.get(f"{category}/{page_id}")

    def write_page(self, page):
        key = f"{page.meta.category}/{page.meta.page_id}"
        self.pages[key] = page.content


class MockDagStore:
    pass


def test_find_orphans():
    checker = LintChecker(wiki_store=MockWikiStore(), dag_store=MockDagStore())
    orphans = checker.find_orphans("prog")
    assert "linked-page" in orphans


def test_find_missing_links():
    checker = LintChecker(wiki_store=MockWikiStore(), dag_store=MockDagStore())
    missing = checker.find_missing_links("prog")
    assert "missing-page" in missing


def test_no_orphans_when_all_linked():
    store = MockWikiStore(
        pages={
            "prog/a": "# A\n\nSee [[b]].",
            "prog/b": "# B\n\nSee [[a]].",
        },
        page_ids=["a", "b"],
    )
    checker = LintChecker(wiki_store=store, dag_store=MockDagStore())
    orphans = checker.find_orphans("prog")
    assert len(orphans) == 0
