import re
from datetime import date
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
from app.agent.llm_provider import LLMMessage
import logging

logger = logging.getLogger(__name__)

# Regex to strip YAML frontmatter (--- delimited block at the start of text)
_FRONTMATTER_RE = re.compile(r'^---\s*\n.*?\n---\s*\n', re.DOTALL)


def _strip_frontmatter(text: str) -> str:
    """Strip YAML frontmatter (--- delimited) from text."""
    return _FRONTMATTER_RE.sub('', text).strip()


class LayerBuilder:
    def __init__(self, llm, wiki_store):
        self.llm = llm
        self.wiki_store = wiki_store

    async def generate_l2(self, category: str, page_id: str, content: str, source_file: str = "") -> WikiPage:
        """Generate L2 (detail) wiki page from raw content.

        Uses LLM to create a structured page with frontmatter and wikilinks.
        Falls back to raw content wrapping if LLM is not available.
        """
        if self.llm is not None:
            raw_llm_output = await self._llm_generate_l2(category, page_id, content, source_file)
            # Extract tags from LLM output BEFORE stripping frontmatter
            tags = self._extract_tags(raw_llm_output)
            # Strip frontmatter for stored content (tags are stored separately in meta)
            wiki_content = _strip_frontmatter(raw_llm_output)
        else:
            # Fallback: wrap raw content with basic frontmatter
            wiki_content = f"# {page_id.replace('-', ' ').title()}\n\n{content}"
            tags = []

        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.DETAIL,
                tags=tags,
                source_file=source_file,
                created=date.today().isoformat(),
            ),
            content=wiki_content,
        )
        self.wiki_store.write_page(page)
        return page

    async def _llm_generate_l2(self, category: str, page_id: str, content: str, source_file: str) -> str:
        """Use LLM to generate a structured L2 wiki page with frontmatter and wikilinks."""
        prompt = f"""Convert the following document content into a structured wiki page.
Include:
1. YAML frontmatter with title, source, and tags
2. Markdown body with headers, sections, and [[wikilinks]] to key concepts
3. A summary section at the top

IMPORTANT: The source content may contain OCR artifacts from PDF decorative borders and patterns
(random symbols like ¨ ∷ ∶ ⼍ ˉ Ⅱ etc., decorative lines, page numbers embedded in borders).
You MUST clean all of these — remove decorative garble, keep only the actual text content.
Reconstruct readable sentences from any fragmented OCR output.

Source file: {source_file}
Category: {category}

Content:
{content[:8000]}

Generate the wiki page in Markdown format:"""

        try:
            response = await self.llm.complete(
                [LLMMessage(role="user", content=prompt)]
            )
            return response.content
        except Exception as e:
            logger.warning(f"LLM L2 generation failed, using fallback: {e}")
            return f"# {page_id.replace('-', ' ').title()}\n\n{content}"

    async def generate_l1(self, category: str, page_id: str, l2_content: str) -> WikiPage:
        """Generate L1 (overview) wiki page from L2 content."""
        # Strip any frontmatter from L2 content before passing to L1
        clean_l2 = _strip_frontmatter(l2_content)
        if self.llm is not None:
            overview_text = await self._llm_generate_l1(category, page_id, clean_l2)
            # Enforce hard limit: LLM may ignore the token limit
            if len(overview_text) > 8000:
                logger.warning(f"L1 output too long ({len(overview_text)} chars), truncating to 8000")
                overview_text = overview_text[:8000]
        else:
            overview_text = f"# {page_id.replace('-', ' ').title()} Overview\n\n{clean_l2[:2000]}"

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

    async def _llm_generate_l1(self, category: str, page_id: str, l2_content: str) -> str:
        """Use LLM to generate L1 overview from L2 content."""
        prompt = (
            f"Based on the following L2 wiki page content, generate a structured L1 overview.\n"
            f"STRICT LENGTH LIMIT: The overview must be approximately 2000 tokens (about 3000 Chinese characters or 4000 English characters). Do NOT exceed this limit.\n"
            f"Include: key findings list, entity overview, cross-reference summary.\n\n"
            f"L2 Content:\n{l2_content[:4000]}"
        )
        try:
            response = await self.llm.complete(
                [LLMMessage(role="user", content=prompt)]
            )
            return response.content
        except Exception as e:
            logger.warning(f"LLM L1 generation failed, using fallback: {e}")
            return f"# {page_id.replace('-', ' ').title()} Overview\n\n{l2_content[:2000]}"

    async def generate_l0(self, category: str, page_id: str, l1_content: str) -> WikiPage:
        """Generate L0 (abstract) wiki page from L1 content."""
        # Strip any frontmatter from L1 content before passing to L0
        clean_l1 = _strip_frontmatter(l1_content)
        if self.llm is not None:
            abstract_text = await self._llm_generate_l0(category, page_id, clean_l1)
        else:
            abstract_text = clean_l1[:200]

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

    async def _llm_generate_l0(self, category: str, page_id: str, l1_content: str) -> str:
        """Use LLM to generate L0 abstract from L1 content."""
        prompt = (
            f"Based on the following L1 overview, generate a concise L0 abstract (~100 tokens max).\n"
            f"Format: one-sentence definition followed by 3-5 key tags.\n\n"
            f"L1 Overview:\n{l1_content[:2000]}"
        )
        try:
            response = await self.llm.complete(
                [LLMMessage(role="user", content=prompt)]
            )
            return response.content
        except Exception as e:
            logger.warning(f"LLM L0 generation failed, using fallback: {e}")
            return l1_content[:200]

    async def generate_l1_for_category(self, category: str, wiki_store) -> WikiPage | None:
        """Generate L1 overview from ALL L2 pages in the category (per-directory, not per-page).

        This is the bottom-up strategy: synthesize all L2 detail pages into
        a single category-level overview.
        """
        page_ids = wiki_store.list_pages(category)
        if not page_ids:
            return None

        # Read all L2 pages, excluding the _overview page itself
        l2_contents: list[str] = []
        for pid in page_ids:
            if pid == "_overview":
                continue
            content = wiki_store.read_page(category, pid, ContextLevel.DETAIL)
            if content:
                l2_contents.append(f"## {pid}\n{content[:2000]}")  # Truncate each for budget

        if not l2_contents:
            return None

        combined = "\n---\n".join(l2_contents)

        if self.llm is not None:
            overview_text = await self._llm_generate_category_overview(category, combined)
        else:
            overview_text = f"# {category} Overview\n\n{combined[:3000]}"

        page = WikiPage(
            meta=WikiPageMeta(
                page_id="_overview",
                category=category,
                title=f"{category} overview",
                context_level=ContextLevel.OVERVIEW,
                created=date.today().isoformat(),
            ),
            content=overview_text,
        )
        # Write as category-level overview (page_id = "_overview")
        wiki_store.write_page(page)
        return page

    async def _llm_generate_category_overview(self, category: str, combined_l2: str) -> str:
        """Use LLM to generate a category-level L1 overview."""
        prompt = f"""Generate a structured overview (~2000 tokens) for the category '{category}'.
Include: key findings list, entity overview, cross-reference summary.
The overview should synthesize information from all pages below.

Pages:
{combined_l2[:12000]}

Generate the category overview in Markdown format:"""

        try:
            response = await self.llm.complete(
                [LLMMessage(role="user", content=prompt)]
            )
            return response.content
        except Exception as e:
            logger.warning(f"LLM category overview generation failed, using fallback: {e}")
            return f"# {category} Overview\n\n{combined_l2[:3000]}"

    async def build_all_layers(self, category: str, page_id: str, l2_content: str, source_file: str = "") -> tuple[WikiPage, WikiPage, WikiPage]:
        l2 = await self.generate_l2(category, page_id, l2_content, source_file)
        l1 = await self.generate_l1(category, page_id, l2.content)
        l0 = await self.generate_l0(category, page_id, l1.content)
        return l2, l1, l0

    def _extract_tags(self, content: str) -> list[str]:
        """Extract tags from LLM-generated wiki content.

        Looks for tags in YAML frontmatter (tags: [tag1, tag2] or tags: tag1, tag2)
        or a dedicated tags section.
        """
        tags: list[str] = []

        # Try YAML frontmatter tags: [tag1, tag2, tag3]
        bracket_match = re.search(r'^tags:\s*\[([^\]]+)\]', content, re.MULTILINE)
        if bracket_match:
            tag_str = bracket_match.group(1)
            tags = [t.strip().strip('"\'') for t in tag_str.split(",") if t.strip()]
            return tags

        # Try YAML frontmatter tags as list (tags:\n  - tag1\n  - tag2)
        # Must be checked before plain match since "tags:\n  - x" would match plain as well
        list_match = re.search(r'^tags:\s*\n((?:\s+-\s+.+\n?)+)', content, re.MULTILINE)
        if list_match:
            list_str = list_match.group(1)
            raw_tags = re.findall(r'-\s+(.+)', list_str)
            tags = [t.strip().strip('"\'') for t in raw_tags if t.strip()]
            if tags:
                return tags

        # Try YAML frontmatter tags: tag1, tag2, tag3 (no brackets, inline)
        plain_match = re.search(r'^tags:\s*(.+)$', content, re.MULTILINE)
        if plain_match:
            tag_str = plain_match.group(1).strip()
            # Skip if it looks like a YAML list indicator
            if not tag_str.startswith("-"):
                tags = [t.strip().strip('"\'') for t in tag_str.split(",") if t.strip()]
                return tags

        # Try "Tags:" in body text
        body_match = re.search(r'(?:^|\n)Tags?:\s*(.+?)(?:\n|$)', content, re.IGNORECASE)
        if body_match:
            tag_str = body_match.group(1)
            tags = [t.strip().strip('"\'') for t in tag_str.split(",") if t.strip()]
            return tags

        return tags
