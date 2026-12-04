"""Glob and grep helpers for virtual files follow the RagFS backend rules."""

import pytest

from openviking.storage.viking_fs._virtual_search import (
    compile_glob,
    compile_grep,
    decode_glob_token,
    encode_glob_token,
    grep_file,
    rel_path_key,
    text_lines,
)


@pytest.mark.parametrize(
    ("pattern", "rel_path", "expected"),
    [
        ("*.md", "a.md", True),
        ("*.md", "dir/a.md", False),  # "*" never crosses a separator
        ("**/*.md", "a.md", True),  # "**/" matches zero directories
        ("**/*.md", "x/y/a.md", True),
        ("x/**/a.md", "x/a.md", True),
        ("x/**/a.md", "x/y/z/a.md", True),
        ("x/**", "x/y/z", True),
        ("x/**", "x", False),
        ("**", "x/y", True),
        ("a?.md", "ab.md", True),
        ("a?.md", "a/.md", False),
        ("[ab].md", "b.md", True),
        ("[!ab].md", "c.md", True),
        ("[!ab].md", "a.md", False),
        ("{SKILL,README}.md", "README.md", True),
        ("{SKILL,README}.md", "OTHER.md", False),
        ("*/{a,b}/*.yaml", "m/b/c.yaml", True),
        ("a**b", "axxb", True),  # "**" inside a segment acts like "*"
        ("a**b", "ax/xb", False),
        ("./x/*.md", "x/a.md", True),  # "." and empty segments are ignored
        ("x//*.md", "x/a.md", True),
        (r"\*.md", "*.md", True),
        (r"\*.md", "a.md", False),
        ("a.md", "a.md", True),
        ("a.md", "xa.md", False),
        ("/", "a", False),
        ("[]]x", "]x", True),  # a "]" right after "[" is a member
        ("[!]]x", "ax", True),
        ("[!]]x", "]x", False),
    ],
)
def test_glob_matches_like_globset(pattern, rel_path, expected):
    assert compile_glob(pattern)(rel_path) is expected


def test_glob_python_cannot_compile_matches_nothing():
    assert compile_glob("[z-a]")("b") is False


def test_glob_tokens_are_tied_to_their_query():
    query = ("/local/acme", "**/*.md", False, None)

    assert decode_glob_token(encode_glob_token(4, query), query) == 4
    assert decode_glob_token(None, query) == 0
    with pytest.raises(ValueError):
        decode_glob_token(encode_glob_token(4, query), (*query[:2], True, None))
    with pytest.raises(ValueError):
        decode_glob_token("overlay:4", query)


def test_rel_path_key_orders_by_segment():
    paths = ["a/b", "a", "a-b", "a/a/z"]

    assert sorted(paths, key=rel_path_key) == ["a", "a/a/z", "a/b", "a-b"]


def test_text_lines_splits_like_rust_lines():
    assert text_lines(b"") == []
    assert text_lines(b"a\nb\n") == ["a", "b"]
    assert text_lines(b"a\r\nb") == ["a", "b"]
    assert text_lines(b"a\n\nb\n\n") == ["a", "", "b", ""]
    assert text_lines(b"a\r") == ["a\r"]
    assert text_lines(b"\xffok") == ["�ok"]


def test_grep_file_returns_binding_shaped_matches_with_context():
    data = b"one\ntwo match\nthree\nfour match\nfive\n"

    matches = grep_file(
        "dir/f.md",
        data,
        compile_grep("MATCH", case_insensitive=True),
        before_context=1,
        after_context=2,
        limit=None,
    )

    assert matches == [
        {
            "file": "dir/f.md",
            "line": 2,
            "content": "two match",
            "before_context": [{"line": 1, "content": "one"}],
            "after_context": [
                {"line": 3, "content": "three"},
                {"line": 4, "content": "four match"},
            ],
        },
        {
            "file": "dir/f.md",
            "line": 4,
            "content": "four match",
            "before_context": [{"line": 3, "content": "three"}],
            "after_context": [{"line": 5, "content": "five"}],
        },
    ]


def test_grep_file_honours_limit_and_omits_empty_context():
    matches = grep_file(
        "f", b"x\nx\nx\n", compile_grep("x", False), before_context=0, after_context=0, limit=2
    )

    assert matches == [
        {"file": "f", "line": 1, "content": "x"},
        {"file": "f", "line": 2, "content": "x"},
    ]


def test_compile_grep_returns_none_for_python_incompatible_patterns():
    assert compile_grep(r"\p{Han}", False) is None
    assert compile_grep("case", True).search("CASE")
