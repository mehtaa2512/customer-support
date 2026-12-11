from pathlib import Path

from app import db

KNOWLEDGE_BASE_DIR = Path(__file__).resolve().parents[1] / "knowledge_base"


def parse(path: Path) -> list[tuple[str, str, str]]:
    """Split a Markdown section into (section, title, content) entries."""
    entries: list[tuple[str, str, str]] = []
    title: str | None = None
    content: list[str] = []

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if title is not None:
                entries.append((path.stem, title, "\n".join(content).strip()))
            title = line[3:].strip()
            content = []
        elif title is not None:
            content.append(line)

    if title is not None:
        entries.append((path.stem, title, "\n".join(content).strip()))
    return entries


def seed() -> None:
    with db.connect() as conn:
        for path in sorted(KNOWLEDGE_BASE_DIR.glob("*.md")):
            entries = parse(path)
            for section, title, content in entries:
                conn.execute(
                    """
                    insert into knowledge_base (section, title, content)
                    values (%s, %s, %s)
                    on conflict (section, title) do update
                      set content = excluded.content, updated_at = now()
                    """,
                    (section, title, content),
                )
            print(f"{path.stem}: {len(entries)} entries")


if __name__ == "__main__":
    seed()
