"""Bounded text extraction. Never execute scripts, macros, embedded files or URLs."""
import io
import json
import sys
from html.parser import HTMLParser


class Rejected(Exception):
    pass


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = []
        self.title_depth = 0
        self.title = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "noscript", "iframe", "object"):
            self.hidden.append(tag)
        if tag == "title":
            self.title_depth += 1
        if tag in ("p", "br", "div", "li", "tr", "h1", "h2", "h3", "section"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        if tag == "title":
            self.title_depth = max(0, self.title_depth - 1)
        if tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "section"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            if self.title_depth:
                self.title.append(data)
            else:
                self.parts.append(data)


def extract(data, kind, encoding):
    title = ""
    if kind == "pdf":
        from pypdf import PdfReader
        book = PdfReader(io.BytesIO(data), strict=True)
        if book.is_encrypted:
            raise Rejected("SOURCE_ENCRYPTED_PDF")
        if len(book.pages) > 200:
            raise Rejected("SOURCE_PAGE_LIMIT")
        parts = []
        for number, page in enumerate(book.pages, 1):
            stream = page.get_contents()
            if stream and len(stream.get_data()) > 8 * 1024 * 1024:
                raise Rejected("SOURCE_TOO_LARGE")
            value = page.extract_text() or ""
            if not value.strip() and len(page.images):
                raise Rejected("SOURCE_OCR_REQUIRED")
            if value.strip():
                parts.append("[第 " + str(number) + " 页]\n" + value)
            if sum(len(x.encode("utf-8")) for x in parts) > 65536:
                raise Rejected("SOURCE_TEXT_TOO_LARGE")
        text = "\n\n".join(parts)
        if not text.strip():
            raise Rejected("SOURCE_OCR_REQUIRED")
    else:
        if encoding not in ("utf-8", "utf-8-sig", "gb18030", "gbk", "gb2312", "big5"):
            raise Rejected("SOURCE_ENCODING_UNSUPPORTED")
        try:
            text = data.decode(encoding, errors="strict")
        except UnicodeError:
            raise Rejected("SOURCE_ENCODING_UNSUPPORTED")
        if "\0" in text:
            raise Rejected("SOURCE_TYPE_UNSUPPORTED")
        if kind == "html":
            page = Page()
            page.feed(text)
            page.close()
            title = " ".join("".join(page.title).split())[:240]
            text = "\n".join(" ".join(line.split()) for line in "".join(page.parts).splitlines())
            text = "\n".join(line for line in text.splitlines() if line)
    text = text.strip()
    if not text:
        raise Rejected("SOURCE_EMPTY")
    if len(text.encode("utf-8")) > 65536:
        raise Rejected("SOURCE_TEXT_TOO_LARGE")
    return {"title": title, "text": text}


try:
    data = sys.stdin.buffer.read(8 * 1024 * 1024 + 1)
    if not data or len(data) > 8 * 1024 * 1024:
        raise Rejected("SOURCE_TOO_LARGE")
    result = extract(data, sys.argv[1], sys.argv[2])
except Rejected as exc:
    result = {"error": str(exc)}
except ImportError:
    result = {"error": "SOURCE_PARSER_UNAVAILABLE"}
except Exception:
    result = {"error": "SOURCE_PARSE_FAILED"}
sys.stdout.write(json.dumps(result, ensure_ascii=False))
