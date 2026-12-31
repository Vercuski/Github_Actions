"""The guard must accept documentation edits and reject everything else."""
import pytest

from guard import only_documentation_changed

ACCEPTED = {
    "python": ("def f(a):\n    return a\n", 'def f(a):\n    """Doc.\n\n    :param a: A.\n    """\n    return a\n'),
    "c": ("#define N 1 // one\nint f(int a) { return a; }\n",
          "/** @file x.c */\n#define N 1 // one\n/** Doc. @param a A. */\nint f(int a) { return a; }\n"),
    "cpp": ("template <class T> struct S { T v; };\n",
            "/// Doc.\ntemplate <class T> struct S {\n    /// Value.\n    T v; };\n"),
    "java": ("class A { int f(int a) { return a; } }\n", "/** Doc. */\nclass A { /** F. */ int f(int a) { return a; } }\n"),
    "csharp": ('class A { string S => """\n  // text\n  """; }\n',
               '/// <summary>Doc.</summary>\nclass A { /// <summary>S.</summary>\n string S => """\n  // text\n  """; }\n'),
    "javascript": ("const f = (a) => `${a} // x`;\n", "/** Doc.\n * @param {string} a A. */\nconst f = (a) => `${a} // x`;\n"),
    "rust": ('pub fn f() -> &\'static str { "// x" }\n', '//! Mod.\n\n/// Doc.\npub fn f() -> &\'static str { "// x" }\n'),
}
REJECTED = {
    "python": [("x = 1\n", "x = 2\n"), ("x = 1\n", "x = (\n"), ("import a  # noqa\n", "import a\n")],
    "c": [("int a = 1;\n", "int a = 2;\n"), ("#define N 1\n", "#define N 2\n"), ("int a;\nint b;\n", "int a;\n// int b;\n")],
    "cpp": [("auto s = R\"(// a)\";\n", "auto s = R\"(// b)\";\n")],
    "java": [('String s = "// a";\n', 'String s = "// b";\n')],
    "csharp": [('var s = """\n  // a\n  """;\n', 'var s = """\n  // b\n  """;\n'), ("#if A\nint x;\n#endif\n", "#if B\nint x;\n#endif\n")],
    "javascript": [("const s = `// a`;\n", "const s = `// b`;\n"), ("function f() { return 1 }\n", "function f() { return /**\n */ 1 }\n"),
                   ("// eslint-disable-next-line\nf()\n", "f()\n")],
    "rust": [('let s = r#"// a"#;\n', 'let s = r#"// b"#;\n'), ("#[derive(Debug)]\nstruct A;\n", "struct A;\n")],
}


@pytest.mark.parametrize("language", ACCEPTED)
def test_accepts_documentation(language):
    before, after = ACCEPTED[language]
    assert only_documentation_changed(before.encode(), after.encode(), language)


@pytest.mark.parametrize("language,before,after", [(lang, *pair) for lang, pairs in REJECTED.items() for pair in pairs])
def test_rejects_code_changes(language, before, after):
    assert not only_documentation_changed(before.encode(), after.encode(), language)
