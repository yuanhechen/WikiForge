class ContextAssembler:
    def __init__(self, max_tokens: int = 120000):
        self.max_tokens = max_tokens
        self.fresh_budget = int(max_tokens * 0.5)
        self.prefix_budget = int(max_tokens * 0.3)

    def assemble(self, retrieval_results: list[dict]) -> str:
        parts = []
        remaining = self.max_tokens
        for result in retrieval_results:
            l2 = result.get("l2", "")
            if l2 and remaining > 0:
                chunk = l2[:self.fresh_budget * 4]
                parts.append(f"## Page: {result['page_id']}\n\n{chunk}")
                remaining -= len(chunk) // 4
            l1 = result.get("l1", "")
            if l1 and remaining > 0:
                chunk = l1[:2000]
                parts.append(f"## Overview: {result['page_id']}\n\n{chunk}")
                remaining -= len(chunk) // 4
        return "\n\n---\n\n".join(parts)
