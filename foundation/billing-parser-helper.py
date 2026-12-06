"""Isolated XLS/XLSX/text-PDF extraction, binary stdin and one JSON stdout result.

No macros/formulas are executed, no embedded attachment is opened, no network.
The parent owns cancellation and a 60-second wall-clock bound.
"""
import datetime
import io
import json
import sys
import zipfile

MAX_ROWS = 51024
MAX_TEXT = 20000


class Rejected(Exception):
    pass


def value_text(value):
    if value is None:
        return ""
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def row(line, cells, sheet=None, page=None, issues=None):
    if len(cells) > 256:
        raise Rejected("ROW_TOO_LARGE")
    raw = json.dumps({"sheet": sheet, "cells": cells}, ensure_ascii=False)
    if len(raw) > MAX_TEXT:
        raise Rejected("ROW_TOO_LARGE")
    return {"line": line, "page": page, "cells": cells, "raw_text": raw, "issues": issues or []}


def extract(data, kind):
    tables = []
    warnings = []
    count = 0
    if kind == "xlsx":
        import openpyxl
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 10000 or sum(member.file_size for member in members) > 128 * 1024 * 1024:
                raise Rejected("WORKBOOK_EXPANSION_LIMIT")
            if any(member.flag_bits & 1 for member in members):
                raise Rejected("ENCRYPTED_STATEMENT")
            if "xl/workbook.xml" not in archive.namelist():
                raise Rejected("INVALID_XLSX")
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            for sheet in book.worksheets:
                records = []
                # A worksheet can falsely declare A1:A1; parse its actual XML rows.
                sheet.reset_dimensions()
                for line, source in enumerate(sheet.iter_rows(), 1):
                    cells = [value_text(cell.value) for cell in source]
                    if not any(cells):
                        continue
                    count += 1
                    if count > MAX_ROWS:
                        raise Rejected("ROW_LIMIT_EXCEEDED")
                    issues = []
                    if any(cell.data_type == "f" for cell in source):
                        issues.append("FORMULA_CELL_REQUIRES_REVIEW")
                    record = row(line, cells, sheet.title, issues=issues)
                    record["numeric_columns"] = [i for i, cell in enumerate(source) if cell.data_type == "n" and cell.value is not None]
                    record["formula_columns"] = [i for i, cell in enumerate(source) if cell.data_type == "f"]
                    records.append(record)
                if records:
                    tables.append({"records": records})
        finally:
            book.close()
    elif kind == "xls":
        import xlrd
        book = xlrd.open_workbook(file_contents=data, on_demand=True)
        warnings.append("XLS_CACHED_VALUES_UNVERIFIED")
        try:
            for sheet in book.sheets():
                records = []
                for index in range(sheet.nrows):
                    values = []
                    for cell in sheet.row(index):
                        if cell.ctype == xlrd.XL_CELL_DATE:
                            values.append(xlrd.xldate_as_datetime(cell.value, book.datemode).isoformat())
                        else:
                            values.append(value_text(cell.value))
                    if not any(values):
                        continue
                    count += 1
                    if count > MAX_ROWS:
                        raise Rejected("ROW_LIMIT_EXCEEDED")
                    record = row(index + 1, values, sheet.name)
                    record["numeric_columns"] = [i for i, cell in enumerate(sheet.row(index)) if cell.ctype == xlrd.XL_CELL_NUMBER]
                    records.append(record)
                if records:
                    tables.append({"records": records})
        finally:
            book.release_resources()
    elif kind == "pdf":
        import re
        from pypdf import PdfReader
        book = PdfReader(io.BytesIO(data), strict=True)
        if book.is_encrypted:
            raise Rejected("ENCRYPTED_STATEMENT")
        if len(book.pages) > 1000:
            raise Rejected("PDF_PAGE_LIMIT")
        for number, page in enumerate(book.pages, 1):
            stream = page.get_contents()
            if stream is not None and len(stream.get_data()) > 20 * 1024 * 1024:
                raise Rejected("PDF_CONTENT_LIMIT")
            content = page.extract_text(extraction_mode="layout") or ""
            if not content.strip():
                # Do not silently accept the text pages of a partially scanned statement.
                if len(page.images):
                    raise Rejected("OCR_REQUIRED")
                warnings.append("BLANK_PDF_PAGE_" + str(number))
                continue
            records = []
            for line, raw in enumerate(content.splitlines(), 1):
                if not raw.strip():
                    continue
                if len(raw) > MAX_TEXT:
                    raise Rejected("ROW_TOO_LARGE")
                count += 1
                if count > MAX_ROWS:
                    raise Rejected("ROW_LIMIT_EXCEEDED")
                # Explicit tabular separators / layout columns only; never guess
                # whether a second amount is the transaction or the balance.
                separator = "\t" if "\t" in raw else "|" if "|" in raw else None
                cells = raw.split(separator) if separator else re.split(r"\s{2,}", raw.strip())
                records.append({"line": line, "page": number, "raw_text": raw, "cells": cells})
            if records:
                tables.append({"records": records})
        if not tables:
            raise Rejected("OCR_REQUIRED")
        warnings.append("PDF_LAYOUT_REQUIRES_REVIEW")
    else:
        raise Rejected("UNSUPPORTED_STATEMENT_FORMAT")
    return {"tables": tables, "warnings": warnings}


try:
    document = sys.stdin.buffer.read(20 * 1024 * 1024 + 1)
    if not document or len(document) > 20 * 1024 * 1024:
        raise Rejected("INVALID_STATEMENT_SIZE")
    result = extract(document, sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
except ImportError:
    print(json.dumps({"error": "PARSER_DEPENDENCY_MISSING"}))
    sys.exit(2)
except Rejected as error:
    print(json.dumps({"error": str(error)}))
    sys.exit(2)
except Exception:
    # Do not include bank text, file paths, names or library exception messages.
    print(json.dumps({"error": "EXTRACTION_FAILED"}))
    sys.exit(2)
