"""Generate documents/<language>/ for every language in the calling repository.

Generators run on a throwaway copy, so build output never reaches the commit. Markdown
failures stop the run. A PDF failure is only a warning.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

import html2md
from languages import DOCS_DIR, TITLES, from_environment, git, split_input, tracked_files

HERE = Path(__file__).resolve().parent
NODE_TOOLS = Path(os.environ.get("NODE_TOOLS", HERE))
PDF_NAME = "documentation.pdf"


def run(*command, cwd, check=True, env=None):
    """Run a generator with its output in the job log."""
    print("$", " ".join(map(str, command))[:300], flush=True)
    return subprocess.run([str(c) for c in command], cwd=cwd, check=check, env={**os.environ, **(env or {})})


def latex_pdf(engine, folder, stem, pdf):
    """Compile a LaTeX folder. LaTeX can write a garbled PDF and still go on, so any error counts."""
    run("latexmk", f"-{engine}", "-interaction=nonstopmode", "-quiet", f"{stem}.tex", cwd=folder)
    shutil.copy(folder / f"{stem}.pdf", pdf)


# --- Python: Sphinx + autodoc ------------------------------------------------------------------

def python_modules(files, repo, work):
    """Map each file to an importable module name, and collect the import roots.

    Scripts whose name is not an identifier, or is already taken, are copied under a unique one.
    """
    modules, roots = [], []
    renamed = work / "renamed"
    renamed.mkdir()
    for name in files:
        path = Path(name)
        root = path.parent
        while (repo / root / "__init__.py").is_file() and root != Path("."):
            root = root.parent
        parts = list(path.relative_to(root).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        if not parts or parts[-1] == "__main__":
            continue
        module = ".".join(parts)
        if module in modules or not all(part.isidentifier() for part in parts):
            module = re.sub(r"\W", "_", str(path.with_suffix("")))
            shutil.copy(repo / name, renamed / f"{module}.py")
        modules.append(module)
        roots.append(str(repo / root))
    return sorted(modules), [*dict.fromkeys(roots), str(renamed)]


def missing_imports(files, repo, roots):
    """Top-level packages the code imports that are not installed; autodoc mocks them."""
    imported = set()
    for name in files:
        try:
            tree = ast.parse((repo / name).read_bytes())
        except (SyntaxError, ValueError):
            print(f"::warning file={name}::Not valid Python, so it is left out of the documentation.")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                imported.add(node.module.split(".")[0])
    # The project may have just been installed, so look with a fresh interpreter.
    probe = ("import importlib.util, json, sys; sys.path[:0] = json.loads(sys.argv[1]); "
             "print(json.dumps([n for n in json.loads(sys.argv[2]) if n not in sys.modules "
             "and importlib.util.find_spec(n) is None]))")
    result = subprocess.run([sys.executable, "-c", probe, json.dumps(roots), json.dumps(sorted(imported))],
                            check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def python_docs(files, repo, work, out):
    """Render autodoc pages with sphinx-markdown-builder."""
    for name in tracked_files(split_input(os.environ.get("EXCLUDE")), repo):
        if Path(name).name == "requirements.txt":
            run(sys.executable, "-m", "pip", "install", "-q", "-r", name, cwd=repo, check=False)
    modules, roots = python_modules(files, repo, work)
    source = work / "sphinx"
    source.mkdir()
    (source / "conf.py").write_text(
        f"import sys\nsys.path[:0] = {roots!r}\n"
        f"project = {repo.name!r}\nauthor = ''\ncopyright = ''\n"
        "extensions = ['sphinx.ext.autodoc', 'sphinx.ext.napoleon']\n"
        f"autodoc_mock_imports = {missing_imports(files, repo, roots)!r}\n"
        "autodoc_default_options = {'members': True, 'undoc-members': True, 'show-inheritance': True}\n"
        "markdown_anchor_sections = True\nmarkdown_anchor_signatures = True\n"
        "latex_engine = 'xelatex'\nlatex_use_xindy = False\nlatex_documents = [('index', 'docs.tex', project, '', 'manual')]\n",
        encoding="utf-8")
    title = f"{repo.name} Python documentation"
    (source / "index.rst").write_text(
        f"{title}\n{'=' * len(title)}\n\n.. toctree::\n   :maxdepth: 2\n\n"
        + "".join(f"   {m}\n" for m in modules), encoding="utf-8")
    for module in modules:
        heading = module.replace("_", "\\_")
        (source / f"{module}.rst").write_text(
            f"{heading}\n{'=' * len(heading)}\n\n.. automodule:: {module}\n", encoding="utf-8")
    run(sys.executable, "-m", "sphinx", "-q", "-b", "markdown", source, out, cwd=source)
    shutil.rmtree(out / ".doctrees", ignore_errors=True)

    def pdf(target):
        run(sys.executable, "-m", "sphinx", "-q", "-b", "latex", source, work / "latex", cwd=source)
        latex_pdf("xelatex", work / "latex", "docs", target)
    return pdf


# --- C and C++: Doxygen ------------------------------------------------------------------------

def drop_repeated_members(xml):
    """Remove functions from the page of the .c/.cpp file when their header already lists them."""
    for path in xml.glob("*.xml"):
        tree = ElementTree.parse(path)
        compound = tree.find("compounddef")
        if compound is None or compound.get("kind") != "file":
            continue
        for section in compound.findall("sectiondef"):
            for member in section.findall("memberdef"):
                if not member.get("id").startswith(f"{compound.get('id')}_1"):
                    section.remove(member)
        tree.write(path, encoding="utf-8", xml_declaration=True)


def doxygen_docs(files, repo, work, out, language):
    """Run Doxygen once for XML (converted by moxygen) and LaTeX."""
    inputs = " ".join(f'"{repo / name}"' for name in files)
    (work / "Doxyfile").write_text(
        f'PROJECT_NAME = "{repo.name}"\nINPUT = {inputs}\nOUTPUT_DIRECTORY = "{work}"\n'
        f'STRIP_FROM_PATH = "{repo}"\nSTRIP_FROM_INC_PATH = "{repo}"\n'
        f"OPTIMIZE_OUTPUT_FOR_C = {'YES' if language == 'c' else 'NO'}\n"
        "EXTRACT_ALL = YES\nJAVADOC_AUTOBRIEF = YES\nHAVE_DOT = NO\nQUIET = YES\nWARN_IF_UNDOCUMENTED = NO\n"
        "GENERATE_HTML = NO\nGENERATE_XML = YES\nXML_PROGRAMLISTING = NO\n"
        "GENERATE_LATEX = YES\nLATEX_BATCHMODE = YES\n", encoding="utf-8")
    run("doxygen", "Doxyfile", cwd=work)
    drop_repeated_members(work / "xml")
    # moxygen refuses to split by class when there are none, as in plain C code.
    has_classes = any((work / "xml").glob("class*.xml")) or any((work / "xml").glob("struct*.xml"))
    layout = ["--classes", "--output", out / "api-%s.md"] if has_classes else ["--output", out / "api.md"]
    run(NODE_TOOLS / "node_modules/.bin/moxygen", "--html-anchors", "--quiet", "--source-root", repo,
        *layout, work / "xml", cwd=work)
    (out / "api.md").rename(out / "index.md")
    for page in out.glob("*.md"):
        text = page.read_text(encoding="utf-8").replace(str(repo) + "/", "")
        page.write_text(re.sub(r"\]\(api\.md(?=[)#])", "](index.md", text), encoding="utf-8")
    return lambda target: latex_pdf("pdf", work / "latex", "refman", target)


# --- C#: DocFX ---------------------------------------------------------------------------------

def csharp_docs(files, repo, work, out):
    """Use DocFX's own Markdown output for the pages, and its site build for the PDF."""
    # A pinned SDK version would only stop DocFX from loading the projects.
    for pinned in repo.rglob("global.json"):
        pinned.unlink()
    env = {"EnableWindowsTargeting": "true", "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"}
    exclude = split_input(os.environ.get("EXCLUDE"))
    projects = [f for f in tracked_files(exclude, repo) if f.endswith(".csproj")]

    def configure(sources, tolerate_errors=False):
        common = {"allowCompilationErrors": tolerate_errors}
        src = [{"src": str(repo), "files": sources}]
        (work / "docfx.json").write_text(json.dumps({
            "metadata": [{"src": src, "output": "markdown", "outputFormat": "markdown", **common},
                         {"src": src, "output": "api", **common}],
            "build": {
                "content": [{"files": ["api/**.yml"]}],
                "output": "_site",
                "template": ["default", "modern"],
                "globalMetadata": {"_appTitle": repo.name, "pdf": True, "pdfTocPage": True},
            },
        }), encoding="utf-8")
        run("docfx", "metadata", "docfx.json", cwd=work, check=False, env=env)
        return list((work / "markdown").glob("*.md"))

    if not (projects and configure(projects)):
        print("::warning::DocFX could not load the C# projects, so it reads the .cs files directly. "
              "Types from NuGet packages will not be linked.")
        # Without a project there are no implicit usings, so declare the SDK's defaults.
        usings = ("System", "System.Collections.Generic", "System.IO", "System.Linq", "System.Net.Http",
                  "System.Threading", "System.Threading.Tasks")
        (repo / "DocsUpdateUsings.cs").write_text("".join(f"global using {n};\n" for n in usings), encoding="utf-8")
        if not configure([*files, "DocsUpdateUsings.cs"], tolerate_errors=True):
            raise SystemExit("::error::DocFX produced no C# documentation. See its log above.")

    pages = {p.name for p in (work / "markdown").glob("*.md")}

    def link(match):
        uid = match[1]
        page = uid.replace("`", "-") + ".md"
        label = re.sub(r"`+\d+", "", uid).split("(")[0].rsplit(".", 1)[-1]
        return f"[{label}]({page})" if page in pages else f"`{label}`"

    for page in (work / "markdown").glob("*.md"):
        text = page.read_text(encoding="utf-8")
        text = re.sub(r'<xref href="([^"]+)"[^>]*></xref>', link, text)
        (out / page.name).write_text(text, encoding="utf-8")
    namespaces = sorted(p[:-3] for p in pages if "# <a id=" in (out / p).read_text(encoding="utf-8").split("\n")[0]
                        and "</a> Namespace " in (out / p).read_text(encoding="utf-8").split("\n")[0])
    (out / "index.md").write_text(
        f"# {repo.name} C# documentation\n\n## Namespaces\n\n"
        + "".join(f"- [{n}]({n}.md)\n" for n in namespaces), encoding="utf-8")

    def pdf(target):
        run("docfx", "build", "docfx.json", cwd=work, env=env)
        run("docfx", "pdf", "docfx.json", cwd=work, env=env)
        shutil.copy(work / "_site/api/toc.pdf", target)
    return pdf


# --- Java, JavaScript and Rust: tools without a PDF option ---------------------------------------

def java_docs(files, repo, work, out):
    """Run the standard doclet, then convert its HTML. Missing dependencies are tolerated."""
    sources = [f for f in files if Path(f).name != "module-info.java"]
    (work / "sources").write_text("".join(f'"{repo / f}"\n' for f in sources), encoding="utf-8")
    run("javadoc", "-quiet", "-Xdoclint:none", "--ignore-source-errors", "-notimestamp", "-encoding", "UTF-8",
        "-doctitle", f"{repo.name} Java documentation", "-d", work / "html", f"@{work / 'sources'}", cwd=work)
    skip = {"search.html", "help-doc.html", "index-all.html", "overview-tree.html", "package-tree.html"}
    html2md.convert(work / "html", out, "java", lambda name: Path(name).name in skip)
    if not (out / "index.md").exists():   # javadoc only writes a real first page for several packages
        packages = sorted(out.rglob("package-summary.md"))
        (out / "index.md").write_text(
            f"# {repo.name} Java documentation\n\n## Packages\n\n"
            + "".join(f"- [{'.'.join(p.parent.relative_to(out).parts) or 'unnamed package'}]"
                      f"({p.relative_to(out).as_posix()})\n" for p in packages), encoding="utf-8")


def javascript_docs(files, repo, work, out):
    """Render JSDoc's data with jsdoc-to-markdown."""
    (work / "sources.json").write_text(json.dumps(files), encoding="utf-8")
    run("node", HERE / "jsdoc.cjs", out, work / "sources.json", cwd=repo, env={"NODE_TOOLS": str(NODE_TOOLS)})


def rust_docs(files, repo, work, out):
    """Run cargo doc for each workspace or standalone package, then convert its HTML."""
    manifests = [Path(f).parent for f in tracked_files(split_input(os.environ.get("EXCLUDE")), repo)
                 if Path(f).name == "Cargo.toml"]
    if not manifests:
        raise SystemExit("::error::Rust sources were found without a Cargo.toml, so rustdoc cannot run.")
    workspaces = set()
    for folder in manifests:
        located = subprocess.run(["cargo", "locate-project", "--workspace", "--message-format", "plain"],
                                 cwd=repo / folder, check=True, text=True, capture_output=True)
        workspaces.add(Path(located.stdout.strip()).parent)
    for folder in sorted(workspaces):
        run("cargo", "doc", "--no-deps", "--workspace", cwd=folder, env={"CARGO_TARGET_DIR": str(work / "target")})
    html = work / "target/doc"
    html2md.convert(html, out, "rust", lambda name: name.startswith("src/") or "/" not in name)
    crates = sorted(p.parent.name for p in out.glob("*/index.md"))
    (out / "index.md").write_text(
        f"# {repo.name} Rust documentation\n\n## Crates\n\n"
        + "".join(f"- [{c}]({c}/index.md)\n" for c in crates), encoding="utf-8")


GENERATORS = {
    "python": python_docs,
    "c": lambda *args: doxygen_docs(*args, "c"),
    "cpp": lambda *args: doxygen_docs(*args, "cpp"),
    "java": java_docs,
    "csharp": csharp_docs,
    "javascript": javascript_docs,
    "rust": rust_docs,
}


def markdown_tree(folder):
    """Map relative paths to content for everything but the PDF."""
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file() and p.name != PDF_NAME}


def main():
    """Regenerate each language's folder, leaving the rest of documents/ alone."""
    repo_name = os.environ.get("GITHUB_REPOSITORY", Path.cwd().name).rsplit("/", 1)[-1]
    for language, files in from_environment().items():
        print(f"::group::{TITLES[language]} documentation", flush=True)
        with tempfile.TemporaryDirectory(prefix="docs-") as temp:
            temp = Path(temp)
            repo, work, out = temp / repo_name, temp / "work", temp / "out"
            git("clone", "-q", "--no-hardlinks", ".", str(repo))
            for name in filter(None, git("diff", "--name-only", "-z", "HEAD").split("\0")):
                shutil.copy(name, repo / name)
            work.mkdir()
            out.mkdir()
            make_pdf = GENERATORS[language](files, repo, work, out)
            if not (out / "index.md").is_file():
                raise SystemExit(f"::error::The {TITLES[language]} generator produced no first page.")

            target = Path(DOCS_DIR, language)
            old_pdf = target / PDF_NAME
            unchanged = target.is_dir() and markdown_tree(target) == markdown_tree(out)
            if make_pdf and unchanged and old_pdf.is_file():
                # PDFs embed timestamps, so a rebuild would commit a new binary for no reason.
                print("The documentation is unchanged; keeping the existing PDF.")
                shutil.copy(old_pdf, out / PDF_NAME)
            elif make_pdf:
                try:
                    make_pdf(out / PDF_NAME)
                except (subprocess.CalledProcessError, OSError) as error:
                    print(f"::warning::No {TITLES[language]} PDF this time: {error}")
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(out, target)
        print("::endgroup::", flush=True)


if __name__ == "__main__":
    main()
