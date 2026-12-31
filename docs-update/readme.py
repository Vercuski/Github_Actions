"""Link the first page of each language's documentation from the repository's README."""
from pathlib import Path

from languages import DOCS_DIR, TITLES

START = "<!-- docs-update:start -->"
END = "<!-- docs-update:end -->"


def section():
    """Build the README block for the folders that exist under documents/."""
    lines = [START, "## Documentation", ""]
    for language, title in TITLES.items():
        folder = Path(DOCS_DIR, language)
        if not (folder / "index.md").is_file():
            continue
        line = f"- [{title} documentation]({folder.as_posix()}/index.md)"
        if (folder / "documentation.pdf").is_file():
            line += f" ([PDF]({folder.as_posix()}/documentation.pdf))"
        lines.append(line)
    return "\n".join([*lines, END])


def update(text, block):
    """Replace the marked block, or append it when the README does not have one yet."""
    if START in text and END in text.split(START, 1)[1]:
        head, rest = text.split(START, 1)
        return head + block + rest.split(END, 1)[1]
    return (text.rstrip("\n") + "\n\n" if text.strip() else "") + block + "\n"


def main():
    """Update the README in place, creating README.md when the repository has none."""
    if not any(Path(DOCS_DIR).glob("*/index.md")):
        return
    readme = next((p for p in sorted(Path(".").iterdir()) if p.name.lower() == "readme.md"), Path("README.md"))
    raw = readme.read_bytes().decode("utf-8") if readme.exists() else ""
    newline = "\r\n" if "\r\n" in raw else "\n"
    readme.write_bytes(update(raw.replace("\r\n", "\n"), section()).replace("\n", newline).encode("utf-8"))


if __name__ == "__main__":
    main()
