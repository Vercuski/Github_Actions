"""Find the source files of each supported language in the calling repository.

Run as a script, this writes the detected languages to GITHUB_OUTPUT and the list of
files Claude should document to a work file in the repository root.
"""
import json
import os
import re
import subprocess
from pathlib import Path

DOCS_DIR = "documents"
WORK_LIST = ".docs-update-files.txt"
COMMIT_SUBJECT = "docs: update inline documentation and generated docs"

EXTENSIONS = {
    "python": (".py",),
    "c": (".c",),
    "cpp": (".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx"),
    "java": (".java",),
    "csharp": (".cs",),
    "javascript": (".js", ".mjs", ".cjs", ".jsx"),
    "rust": (".rs",),
}
TITLES = {
    "python": "Python",
    "c": "C",
    "cpp": "C++",
    "java": "Java",
    "csharp": "C#",
    "javascript": "JavaScript",
    "rust": "Rust",
}

# Vendored, generated or build-configuration files that are never documented.
ALWAYS_EXCLUDE = [
    f"{DOCS_DIR}/**",
    "**/node_modules/**",
    "**/vendor/**",
    "**/third_party/**",
    "**/dist/**",
    "**/*.min.js",
    "**/*.g.cs",
    "**/*.Designer.cs",
    "**/setup.py",
    "**/conf.py",
]


def git(*args, cwd="."):
    """Run git and return its standard output."""
    return subprocess.run(["git", *args], cwd=cwd, check=True, text=True, capture_output=True).stdout


def tracked_files(exclude=(), cwd="."):
    """List the tracked regular files that no exclude glob matches."""
    specs = [f":(exclude,glob){glob}" for glob in [*ALWAYS_EXCLUDE, *exclude]]
    names = git("ls-files", "-z", "--", ".", *specs, cwd=cwd).split("\0")
    return [n for n in names if n and Path(cwd, n).is_file() and not Path(cwd, n).is_symlink()]


def is_cpp_header(path):
    """Tell a C++ .h file from a C one by its content, ignoring extern "C" guards."""
    return bool(re.search(rb"^\s*(?:class|namespace|template|using)\b|^\s*(?:public|private|protected)\s*:",
                          Path(path).read_bytes(), re.M))


def files_by_language(files, only=(), cwd="."):
    """Group files by language. Headers named .h go to C or C++, whichever the repository uses."""
    found = {lang: [f for f in files if f.lower().endswith(ext)] for lang, ext in EXTENSIONS.items()}
    headers = [f for f in files if f.lower().endswith(".h")]
    for header in headers:
        mixed = found["cpp"] and found["c"]
        cpp = is_cpp_header(Path(cwd, header)) if mixed or not (found["cpp"] or found["c"]) else bool(found["cpp"])
        found["cpp" if cpp else "c"].append(header)
    return {lang: sorted(names) for lang, names in found.items() if names and (not only or lang in only)}


def split_input(value):
    """Split a comma- or newline-separated workflow input."""
    return [part.strip() for part in re.split(r"[,\n]", value or "") if part.strip()]


def from_environment(cwd="."):
    """Apply the EXCLUDE and LANGUAGES workflow inputs to the repository in cwd."""
    only = split_input(os.environ.get("LANGUAGES"))
    unknown = set(only) - set(EXTENSIONS)
    if unknown:
        raise SystemExit(f"::error::Unknown languages: {', '.join(sorted(unknown))}. Use {', '.join(EXTENSIONS)}.")
    return files_by_language(tracked_files(split_input(os.environ.get("EXCLUDE")), cwd), only, cwd)


def changed_since_last_docs_commit():
    """Files changed since this workflow last committed, or None when it never has."""
    last = git("log", "-1", "--format=%H", "--fixed-strings", f"--grep={COMMIT_SUBJECT}").strip()
    return set(git("diff", "--name-only", "-z", last, "HEAD").split("\0")) if last else None


def main():
    """Write the detection outputs for the later workflow steps."""
    found = from_environment()
    changed = changed_since_last_docs_commit() if os.environ.get("SCOPE") == "changed" else None
    to_document = [f"{TITLES[lang]}\t{name}" for lang, names in found.items() for name in names
                   if changed is None or name in changed]
    if to_document:
        Path(WORK_LIST).write_text("\n".join(to_document) + "\n", encoding="utf-8")
    if not found:
        print("::notice::No supported source files found; there is nothing to document.")
    for lang, names in found.items():
        print(f"{TITLES[lang]}: {len(names)} files")
    print(f"{len(to_document)} files for Claude to review")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"languages={json.dumps(list(found))}\n")
        out.write(f"to-document={len(to_document)}\n")


if __name__ == "__main__":
    main()
