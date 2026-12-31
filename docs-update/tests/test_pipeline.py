"""Run the scripts against throwaway repositories, in the order the workflow does."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import readme

SCRIPTS = Path(__file__).resolve().parent.parent
SAMPLE = Path(__file__).resolve().parent / "sample"
LANGUAGES = ["python", "c", "cpp", "java", "csharp", "javascript", "rust"]


def git(cwd, *args):
    """Run git with a test identity."""
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          cwd=cwd, check=True, text=True, capture_output=True).stdout


def script(name, cwd, **env):
    """Run one of the workflow's scripts and return the completed process."""
    command = ["bash"] if name.endswith(".sh") else [sys.executable]
    defaults = {"EXCLUDE": "**/*.Tests/**", "GITHUB_OUTPUT": str(cwd.parent / "output"), "BRANCH": "main",
                "GITHUB_REPOSITORY": "acme/sample"}
    return subprocess.run([*command, str(SCRIPTS / name)], cwd=cwd, env={**os.environ, **defaults, **env},
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


@pytest.fixture
def repo(tmp_path):
    """The sample committed to a clone of a bare origin."""
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git")
    git(tmp_path, "clone", "-q", "origin.git", "work")
    work = tmp_path / "work"
    shutil.copytree(SAMPLE, work, dirs_exist_ok=True)
    git(work, "add", "-A")
    git(work, "commit", "-qm", "init")
    git(work, "push", "-q", "origin", "HEAD:main")
    return work


def test_detects_languages_and_leaves_out_excluded_files(repo):
    result = script("languages.py", repo)
    assert result.returncode == 0, result.stdout
    listed = (repo / ".docs-update-files.txt").read_text()
    assert "C\tc/include/ring.h" in listed and "C++\tcpp/shape.hpp" in listed
    assert "CartTests" not in listed


def test_changed_scope_lists_only_files_changed_since_the_last_docs_commit(repo):
    git(repo, "commit", "-q", "--allow-empty", "-m", "docs: update inline documentation and generated docs [skip ci]")
    (repo / "js/lib/format.js").write_text("export const a = 1;\n")
    git(repo, "commit", "-qam", "change")
    script("languages.py", repo, SCOPE="changed")
    assert (repo / ".docs-update-files.txt").read_text() == "JavaScript\tjs/lib/format.js\n"


def test_guard_keeps_documentation_and_restores_the_rest(repo):
    header, code = repo / "cpp/shape.cpp", repo / "c/src/ring.c"
    header.write_text("/// @file shape.cpp\n" + header.read_text())
    code.write_text(code.read_text().replace("return -1", "return -2"))
    (repo / "README.md").write_text("gone")
    (repo / "new.txt").write_text("new")
    result = script("guard.py", repo)
    assert result.returncode == 0, result.stdout
    assert git(repo, "status", "--porcelain").split() == ["M", "cpp/shape.cpp"]


def test_guard_fails_when_claude_failed_without_edits(repo):
    assert script("guard.py", repo, CLAUDE_OUTCOME="failure").returncode == 1


def test_readme_block_is_replaced_in_place():
    once = readme.update("# Title\n\nText\n", f"{readme.START}\nold\n{readme.END}")
    twice = readme.update(once + "\nAfter\n", f"{readme.START}\nnew\n{readme.END}")
    assert twice == f"# Title\n\nText\n\n{readme.START}\nnew\n{readme.END}\n\nAfter\n"


def test_commit_rebases_when_the_branch_moved(repo, tmp_path):
    git(tmp_path, "clone", "-q", "origin.git", "other")
    other = tmp_path / "other"
    (other / "VERSION").write_text("1.0.1\n")
    git(other, "add", "-A")
    git(other, "commit", "-qm", "chore(release): v1.0.1 [skip ci]")
    git(other, "push", "-q", "origin", "HEAD:main")
    (repo / "documents").mkdir()
    (repo / "documents/index.md").write_text("docs\n")
    result = script("commit.sh", repo)
    assert result.returncode == 0, result.stdout
    log = git(tmp_path / "origin.git", "log", "--format=%s", "main").splitlines()
    assert log[0] == "docs: update inline documentation and generated docs [skip ci]"
    assert log[1] == "chore(release): v1.0.1 [skip ci]"


@pytest.mark.parametrize("language", LANGUAGES)
def test_generates_documentation(repo, language):
    has_pdf = language in ("python", "c", "cpp", "csharp")
    result = script("generate.py", repo, LANGUAGES=language)
    assert result.returncode == 0, result.stdout
    assert script("readme.py", repo).returncode == 0
    if "RUNNER_TEMP" in os.environ:
        shutil.copytree(repo / "documents", Path(os.environ["RUNNER_TEMP"], "sample-documents"), dirs_exist_ok=True)

    folder = repo / "documents" / language
    assert f"(documents/{language}/index.md)" in (repo / "README.md").read_text()
    assert (folder / "documentation.pdf").is_file() == has_pdf, result.stdout
    pages = {p: p.read_text() for p in folder.rglob("*.md")}
    text = "\n".join(pages.values())
    for expected in {"python": ["Divisor.", "Entry point."], "c": ["Push a value."], "cpp": ["Compute the area."],
                     "java": ["Deposit money."], "csharp": ["Adds an item."], "javascript": ["The item.", "Format a price."],
                     "rust": ["Push a value.", "The stack was empty."]}[language]:
        assert expected in text
    assert "docs-" not in text.replace("docs-update", ""), "a temporary path leaked into the documentation"
    for page, content in pages.items():
        for target in re.findall(r"\]\((?!https?:|#)([^)#]+)", content):
            assert (page.parent / target.replace("\\", "")).is_file(), f"{page.name} links to missing {target}"

    # A second run without source changes must leave nothing to commit, PDFs included.
    git(repo, "add", "-A", "-f")
    git(repo, "commit", "-qm", "docs")
    assert script("generate.py", repo, LANGUAGES=language).returncode == 0
    assert git(repo, "status", "--porcelain") == ""


def test_csharp_falls_back_to_sources_when_restore_fails(repo):
    project = repo / "csharp/Shop/Shop.csproj"
    reference = '<ItemGroup><PackageReference Include="Acme.Private.Missing" Version="1.0.0" /></ItemGroup></Project>'
    project.write_text(project.read_text().replace("</Project>", reference))
    git(repo, "commit", "-qam", "private package")
    result = script("generate.py", repo, LANGUAGES="csharp")
    assert result.returncode == 0, result.stdout
    assert "could not load the C# projects" in result.stdout
    page = (repo / "documents/csharp/Shop.ICartStore.md").read_text()
    assert "Saves a cart." in page and "[CancellationToken]" in page
