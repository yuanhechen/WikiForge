from fastapi import APIRouter, Depends, Request
from app.lint.checker import LintChecker, LintReport
from app.storage.wiki_store import WikiStore
from app.dependencies import get_wiki_store, create_llm_provider

router = APIRouter(prefix="/lint", tags=["lint"])


@router.post("/{category}")
async def run_lint(
    category: str,
    request: Request,
    wiki_store: WikiStore = Depends(get_wiki_store),
) -> LintReport:
    dag_store = getattr(request.app.state, "dag_store", None)
    llm = create_llm_provider()
    checker = LintChecker(wiki_store=wiki_store, dag_store=dag_store, llm=llm)
    return await checker.run_all(category)
