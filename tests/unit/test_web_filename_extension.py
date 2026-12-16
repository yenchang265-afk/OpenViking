from openviking.parse.accessors.web_feed_accessor import _sanitize_filename
from openviking.parse.accessors.web_importer import _download_relpath


def test_long_download_filename_keeps_extension():
    name = "a" * 200 + ".md"
    rel = _download_relpath("https://example.com/files/x.md", {"original_filename": name})
    filename = rel.rsplit("/", 1)[-1]
    assert filename.endswith(".md")
    assert len(filename) <= 120


def test_preserve_extension_cjk_name():
    name = "長" * 150 + ".pdf"
    out = _sanitize_filename(name, preserve_extension=True)
    assert out.endswith(".pdf")
    assert len(out) <= 120


def test_title_truncation_unchanged_by_default():
    name = "a" * 200 + ".md"
    assert _sanitize_filename(name) == "a" * 120


def test_short_name_untouched():
    assert _sanitize_filename("notes.md", preserve_extension=True) == "notes.md"
