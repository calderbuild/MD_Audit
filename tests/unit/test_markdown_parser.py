from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from bs4 import BeautifulSoup

from md_audit.parsers.markdown_parser import MarkdownParser


def test_overlapping_documents_keep_link_definitions_separate(tmp_path):
    first = tmp_path / "first.md"
    first.write_text("# First\n\n[guide][shared]\n\n[shared]: /first\n", encoding="utf-8")
    second = tmp_path / "second.md"
    second.write_text("# Second\n\n[guide][shared]\n", encoding="utf-8")
    parser = MarkdownParser()
    first_converted = Event()
    finish_first = Event()

    def pause_after_first_conversion(html, *args, **kwargs):
        if "<h1>First</h1>" in html:
            first_converted.set()
            assert finish_first.wait(timeout=10)
        return BeautifulSoup(html, *args, **kwargs)

    with patch("md_audit.parsers.markdown_parser.BeautifulSoup", pause_after_first_conversion):
        with ThreadPoolExecutor(max_workers=1) as executor:
            first_result = executor.submit(parser.parse, str(first))
            try:
                assert first_converted.wait(timeout=10)
                second_result = parser.parse(str(second))
            finally:
                finish_first.set()

    assert first_result.result().links == [{"href": "/first", "text": "guide"}]
    assert second_result.links == []
