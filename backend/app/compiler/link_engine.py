import re
from collections import defaultdict

class LinkEngine:
    WIKILINK_PATTERN = re.compile(r"\[\[([^\]]+)\]\]")

    def extract_wikilinks(self, content: str) -> list[str]:
        return self.WIKILINK_PATTERN.findall(content)

    def find_cooccurrences(self, pages: dict[str, str]) -> list[tuple[str, list[str]]]:
        entity_pages = defaultdict(list)
        for page_id, content in pages.items():
            links = self.extract_wikilinks(content)
            for link in links:
                entity_pages[link].append(page_id)
        return [(entity, page_ids) for entity, page_ids in entity_pages.items() if len(page_ids) >= 2]
