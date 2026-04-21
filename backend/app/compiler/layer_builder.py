from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
from datetime import date

class LayerBuilder:
    def __init__(self, llm, wiki_store):
        self.llm = llm
        self.wiki_store = wiki_store

    async def generate_l2(self, category: str, page_id: str, content: str, source_file: str = "") -> WikiPage:
        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.DETAIL,
                source_file=source_file,
                created=date.today().isoformat(),
            ),
            content=content,
        )
        self.wiki_store.write_page(page)
        return page

    async def generate_l1(self, category: str, page_id: str, l2_content: str) -> WikiPage:
        prompt = (
            f"Based on the following L2 wiki page content, generate a structured L1 overview (~2000 tokens max).\n"
            f"Include: key findings list, entity overview, cross-reference summary.\n\n"
            f"L2 Content:\n{l2_content[:4000]}"
        )
        overview_text = await self.llm.generate(prompt, max_tokens=2000)
        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.OVERVIEW,
                created=date.today().isoformat(),
            ),
            content=overview_text,
        )
        self.wiki_store.write_page(page)
        return page

    async def generate_l0(self, category: str, page_id: str, l1_content: str) -> WikiPage:
        prompt = (
            f"Based on the following L1 overview, generate a concise L0 abstract (~100 tokens max).\n"
            f"Format: one-sentence definition followed by 3-5 key tags.\n\n"
            f"L1 Overview:\n{l1_content[:2000]}"
        )
        abstract_text = await self.llm.generate(prompt, max_tokens=200)
        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.ABSTRACT,
                created=date.today().isoformat(),
            ),
            content=abstract_text,
        )
        self.wiki_store.write_page(page)
        return page

    async def build_all_layers(self, category: str, page_id: str, l2_content: str, source_file: str = "") -> tuple[WikiPage, WikiPage, WikiPage]:
        l2 = await self.generate_l2(category, page_id, l2_content, source_file)
        l1 = await self.generate_l1(category, page_id, l2_content)
        l0 = await self.generate_l0(category, page_id, l1.content)
        return l2, l1, l0
