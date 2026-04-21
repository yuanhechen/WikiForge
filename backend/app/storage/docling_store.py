import json
from pathlib import Path

class DoclingStore:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)

    def store(self, doc_id: str, docling_json: dict) -> str:
        dest = self.base_path / f"{doc_id}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(docling_json, ensure_ascii=False, indent=2))
        return str(dest)

    def load(self, doc_id: str) -> dict | None:
        path = self.base_path / f"{doc_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text())

    def exists(self, doc_id: str) -> bool:
        return (self.base_path / f"{doc_id}.json").exists()
