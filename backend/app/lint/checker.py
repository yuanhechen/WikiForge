from app.compiler.link_engine import LinkEngine


class LintChecker:
    def __init__(self, wiki_store, dag_store=None):
        self.wiki_store = wiki_store
        self.dag_store = dag_store
        self.link_engine = LinkEngine()

    def find_orphans(self, category: str) -> list[str]:
        all_pages = set(self.wiki_store.list_pages(category))
        linked_pages = set()
        for page_id in all_pages:
            content = self.wiki_store.read_page(category, page_id, 2) or ""
            links = self.link_engine.extract_wikilinks(content)
            for link in links:
                link_slug = link.lower().replace(" ", "-")
                linked_pages.add(link_slug)
        return [p for p in all_pages if p not in linked_pages and p not in ("index", "contradictions")]

    def find_missing_links(self, category: str) -> list[str]:
        all_pages = set(self.wiki_store.list_pages(category))
        missing = set()
        for page_id in all_pages:
            content = self.wiki_store.read_page(category, page_id, 2) or ""
            links = self.link_engine.extract_wikilinks(content)
            for link in links:
                link_slug = link.lower().replace(" ", "-")
                if link_slug not in all_pages:
                    missing.add(link_slug)
        return list(missing)
