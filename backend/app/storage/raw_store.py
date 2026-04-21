import os
from pathlib import Path

class RawStore:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)

    def store(self, upload_id: str, original_path: str, content: bytes) -> str:
        dest = self.base_path / upload_id / original_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return str(dest)

    def get_path(self, upload_id: str, original_path: str) -> str:
        return str(self.base_path / upload_id / original_path)

    def list_files(self, upload_id: str) -> list[str]:
        upload_dir = self.base_path / upload_id
        if not upload_dir.exists():
            return []
        return [str(p.relative_to(upload_dir)) for p in upload_dir.rglob("*") if p.is_file()]
