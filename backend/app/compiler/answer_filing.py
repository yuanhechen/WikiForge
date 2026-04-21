import re
from app.agent.llm_provider import LLMProvider, LLMMessage
from app.storage.wiki_store import WikiStore
from app.storage.log_store import LogStore
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel


class AnswerFiler:
    """Evaluate chat answers and write valuable ones back as Wiki pages."""

    def __init__(
        self,
        llm: LLMProvider | None = None,
        wiki_store: WikiStore | None = None,
        log_store: LogStore | None = None,
    ):
        self.llm = llm
        self.wiki_store = wiki_store
        self.log_store = log_store

    async def should_file(self, question: str, answer: str) -> bool:
        """Use LLM to determine if an answer is valuable enough to file as a Wiki page.

        An answer is worth filing if it:
        - Contains original synthesis or analysis
        - Compares or contrasts multiple sources
        - Provides a comprehensive overview
        NOT worth filing if it's a simple factual lookup or trivial.
        """
        if not self.llm:
            # Conservative: file if answer is substantial (>200 chars)
            return len(answer) > 200

        prompt = f"""Determine if this Q&A exchange is valuable enough to save as a wiki page.
Return ONLY "yes" or "no".

Valuable = contains synthesis, analysis, comparison, or comprehensive overview.
Not valuable = simple factual lookup, trivial, or already covered.

Question: {question[:500]}
Answer: {answer[:1000]}

Should this be filed?"""

        response = await self.llm.complete([LLMMessage(role="user", content=prompt)])
        return "yes" in response.content.lower()

    async def file_answer(self, category: str, question: str, answer: str) -> str | None:
        """File a valuable answer as a new Wiki page. Returns the page_id or None."""
        if not self.wiki_store:
            return None

        should = await self.should_file(question, answer)
        if not should:
            return None

        # Generate a page_id from the question
        page_id = re.sub(r'[^\w\s-]', '', question[:50]).strip().replace(' ', '-').lower()
        if not page_id:
            page_id = f"qa-{hash(question) % 10000}"

        # Create the wiki page content
        content = f"# {question}\n\n{answer}\n\n---\n*Generated from chat Q&A*"

        meta = WikiPageMeta(
            page_id=page_id,
            category=category,
            title=question[:100],
            context_level=ContextLevel.DETAIL,
            source_file="chat-qa",
        )

        self.wiki_store.write_page(WikiPage(meta=meta, content=content))

        # Generate L0 abstract
        if self.llm:
            l0_prompt = f"Generate a ~100 token abstract for this wiki page:\n\n{content[:2000]}"
            l0_response = await self.llm.complete([LLMMessage(role="user", content=l0_prompt)])
            l0_meta = WikiPageMeta(
                page_id=page_id,
                category=category,
                title=question[:100],
                context_level=ContextLevel.ABSTRACT,
                source_file="chat-qa",
            )
            self.wiki_store.write_page(WikiPage(meta=l0_meta, content=l0_response.content))

        # Log
        if self.log_store:
            self.log_store.append("answer-filed", f"{category}/{page_id}")

        return page_id
