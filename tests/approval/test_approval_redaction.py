# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Approval records must never keep secrets or uploaded text."""

import pytest

from openviking.approval.redaction import display_source, scalar_meta


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            "https://bucket.s3.amazonaws.com/a/report.pdf?X-Amz-Signature=abc&X-Amz-Credential=k",
            "https://bucket.s3.amazonaws.com/a/report.pdf",
        ),
        ("http://user:secret@example.com:8080/feed.xml#top", "http://example.com:8080/feed.xml"),
        ("https://example.com/doc?token=s3cr3t", "https://example.com/doc"),
        ("git@github.com:org/repo.git", "git@github.com:org/repo.git"),
        ("/srv/openviking/temp/upload/abc123/report.pdf", "report.pdf"),
        ("report.pdf", "report.pdf"),
        ("", ""),
        (None, ""),
    ],
)
def test_display_source(value, expected):
    assert display_source(value) == expected


def test_inline_content_becomes_a_hash_label():
    label = display_source("# Secret plan\nline two with password=hunter2")
    assert label.startswith("inline content (sha256:")
    assert "hunter2" not in label
    assert display_source("x" * 2000).startswith("inline content")


def test_scalar_meta_drops_structures_and_redacts_strings():
    meta = {
        "file_count": 3,
        "complete": True,
        "source_url": "https://example.com/a?token=t",
        "nested": {"secret": "x"},
        "items": [1, 2],
        "body": "line\nline",
    }
    assert scalar_meta(meta) == {
        "file_count": 3,
        "complete": True,
        "source_url": "https://example.com/a",
    }
    assert scalar_meta(None) == {}
