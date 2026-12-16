from openviking_cli.utils.uri import VikingURI


def test_long_segment_keeps_extension():
    name = "a" * 80 + ".md"
    out = VikingURI.sanitize_segment(name)
    assert out.endswith(".md")
    assert len(out) <= 50


def test_long_cjk_segment_keeps_extension():
    out = VikingURI.sanitize_segment("報告" * 40 + ".pdf")
    assert out.endswith(".pdf")
    assert len(out) <= 50


def test_long_segment_without_extension_truncated():
    assert VikingURI.sanitize_segment("b" * 80) == "b" * 50


def test_short_segment_unchanged():
    assert VikingURI.sanitize_segment("notes.md") == "notes.md"
