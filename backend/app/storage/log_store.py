from datetime import date
from pathlib import Path

class LogStore:
    def __init__(self, path: str):
        self.path = Path(path)

    def append(self, operation: str, title: str, detail: str = "") -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        today = date.today().isoformat()
        entry = f"## [{today}] {operation} | {title}\n{detail}\n\n"
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(entry)

    def get_recent(self, n: int = 5) -> list[str]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        entries = [l for l in lines if l.startswith("## [")]
        return entries[-n:]
