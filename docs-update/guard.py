"""Keep only documentation changes from Claude's edit.

Every changed file is parsed before and after the edit. If anything other than comments (or
Python docstrings) differs, the file is restored. Files Claude was not asked to edit are
restored too, and new files are deleted.
"""
import ast
import os
import re
import subprocess
from collections import Counter
from pathlib import Path

import tree_sitter
import tree_sitter_c
import tree_sitter_c_sharp
import tree_sitter_cpp
import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_rust

from languages import WORK_LIST, from_environment, git

GRAMMARS = {
    "c": tree_sitter_c,
    "cpp": tree_sitter_cpp,
    "java": tree_sitter_java,
    "csharp": tree_sitter_c_sharp,
    "javascript": tree_sitter_javascript,
    "rust": tree_sitter_rust,
}
COMMENTS = {"comment", "line_comment", "block_comment", "documentation_comment", "html_comment"}
# Literals are compared as raw text, so an edit inside a string can never pass as a comment edit.
LITERAL = re.compile(r"string|char_literal|character|template_substitution|text_block|regex|preproc_arg")

# Comments that tools or licences rely on. They must survive the edit.
DIRECTIVE = re.compile(
    rb"^#!|coding[:=]|eslint|prettier|istanbul|c8 ignore|@ts-|webpack|NOLINT|clang-format|clang-tidy|noqa"
    rb"|type:\s*ignore|pragma|pylint|fmt:\s*(?:on|off)|ReSharper|CHECKSTYLE|NOSONAR|SPDX|Copyright", re.I)


def syntax(source, language):
    """Flatten the syntax tree to a list that is the same for sources differing only in comments."""
    parser = tree_sitter.Parser(tree_sitter.Language(GRAMMARS[language].language()))
    nodes = []
    stack = [(parser.parse(source).root_node, 0)]
    while stack:
        node, depth = stack.pop()
        if node.type in COMMENTS:
            continue
        atomic = node.child_count == 0 or LITERAL.search(node.type)
        nodes.append((depth, node.type, node.is_missing, source[node.start_byte:node.end_byte] if atomic else b""))
        if not atomic:
            stack.extend((child, depth + 1) for child in reversed(node.children))
    return nodes


def python_syntax(source):
    """Dump the Python AST without docstrings."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                node.body.pop(0)
    return ast.dump(tree)


def only_documentation_changed(before, after, language):
    """Return whether two versions of a source file have identical code and tool directives."""
    def directives(source):
        return Counter(line.strip() for line in source.splitlines() if DIRECTIVE.search(line))

    if directives(before) - directives(after):
        return False
    if language != "python":
        return syntax(before, language) == syntax(after, language)
    try:
        return python_syntax(before) == python_syntax(after)
    except (SyntaxError, ValueError):
        return False


def committed(name):
    """Return the committed content of a file."""
    return subprocess.run(["git", "cat-file", "blob", f"HEAD:{name}"], check=True, capture_output=True).stdout


def main():
    """Restore everything in the working tree that is not a documentation change."""
    language_of = {name: lang for lang, names in from_environment().items() for name in names}
    Path(WORK_LIST).unlink(missing_ok=True)

    kept, restored = [], []
    for name in filter(None, git("diff", "--name-only", "-z", "HEAD").split("\0")):
        language = language_of.get(name)
        before = committed(name)
        if language and only_documentation_changed(before, Path(name).read_bytes(), language):
            kept.append(name)
        else:
            git("checkout", "HEAD", "--", name)
            restored.append(name)
    git("clean", "-fdq")

    for name in restored:
        print(f"::warning file={name}::Claude's edit changed more than documentation, so it was discarded.")
    print(f"Documentation updated in {len(kept)} files, {len(restored)} edits discarded.")
    if os.environ.get("CLAUDE_OUTCOME") == "failure":
        if not kept:
            raise SystemExit("::error::The Claude step failed without documenting anything. See its log above.")
        print("::warning::Claude stopped early (often the max-turns limit). The files it finished are kept.")


if __name__ == "__main__":
    main()
