import json
from pathlib import Path

class DoclingStore:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)

    def _validate_doc_id(self, doc_id: str) -> None:
        if "/" in doc_id or "\\" in doc_id or ".." in doc_id:
            raise ValueError(f"Invalid doc_id (path traversal): {doc_id}")

    def store(self, doc_id: str, docling_json: dict) -> str:
        self._validate_doc_id(doc_id)
        dest = self.base_path / f"{doc_id}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(docling_json, ensure_ascii=False, indent=2))
        return str(dest)

    def load(self, doc_id: str) -> dict | None:
        self._validate_doc_id(doc_id)
        path = self.base_path / f"{doc_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text())

    def exists(self, doc_id: str) -> bool:
        self._validate_doc_id(doc_id)
        return (self.base_path / f"{doc_id}.json").exists()
