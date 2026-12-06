"""Generate clearly synthetic binary fixtures; never accepts user data."""
import io
import json
import pathlib
import sys
from openpyxl import Workbook
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from PIL import Image

root = pathlib.Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)
headers = ["Date", "Direction", "Amount", "Currency", "TransactionId", "Description"]
book = Workbook()
sheet = book.active
sheet.title = "Synthetic"
sheet.append(headers)
sheet.append(["2026-12-02", "out", "12.34", "CNY", "xlsx-exact-1", "synthetic expense"])
sheet.append(["2026-12-03", "in", "20.00", "USD", "xlsx-exact-2", "synthetic income"])
sheet.append(["2026-12-04", "out", "=1+2", "CNY", "xlsx-formula", "never calculate"])
book.save(root / "synthetic.xlsx")
identifiers = Workbook()
identifier_sheet = identifiers.active
identifier_sheet.append(headers + ["ReferenceId"])
for value in [123456789012345678, 123456789012345679, "000123456789012345678901", "000123456789012345678902", "=1+2"]:
    identifier_sheet.append(["2026-12-02", "out", "1.00", "CNY", value, "identifier evidence", value])
identifiers.save(root / "identifiers.xlsx")
import xlwt
legacy = xlwt.Workbook()
legacy_sheet = legacy.add_sheet("Synthetic")
for row_index, values in enumerate([headers, ["2026-12-02", "out", 12.34, "CNY", "xls-001", "legacy expense"], ["2026-12-03", "in", 50, "CNY", 123456789, "numeric ID needs review"]]):
    for column_index, value in enumerate(values):
        legacy_sheet.write(row_index, column_index, value)
legacy.save(str(root / "synthetic.xls"))
canvas = Canvas(str(root / "synthetic.pdf"))
canvas.setFont("Helvetica", 9)
canvas.drawString(25, 780, " | ".join(headers))
canvas.drawString(25, 760, "2026-12-02 | out | 123.45 | CNY | pdf-001 | synthetic expense")
canvas.drawString(25, 740, "2026-12-03 | in | 50.00 | USD | pdf-002 | synthetic income")
canvas.save()
canvas = Canvas(str(root / "scanned.pdf"))
canvas.drawImage(ImageReader(Image.new("RGB", (50, 50), "white")), 20, 600, 200, 200)
canvas.save()
canvas = Canvas(str(root / "mixed.pdf"))
canvas.setFont("Helvetica", 9)
canvas.drawString(25, 780, " | ".join(headers))
canvas.drawString(25, 760, "2026-12-02 | out | 123.45 | CNY | pdf-001 | synthetic expense")
canvas.showPage()
canvas.drawImage(ImageReader(Image.new("RGB", (50, 50), "white")), 20, 600, 200, 200)
canvas.save()
from pypdf import PdfReader, PdfWriter
writer = PdfWriter()
writer.append(PdfReader(str(root / "synthetic.pdf")))
writer.encrypt("synthetic-test-only")
with (root / "encrypted.pdf").open("wb") as target:
    writer.write(target)
(root / "gb18030.csv").write_bytes("交易时间,收支,金额,币种,交易单号,商品\n2026-12-02,支出,12.34,人民币,gbk-1,中文咖啡\n".encode("gb18030"))
print(json.dumps({"synthetic": True, "files": sorted(p.name for p in root.iterdir())}))
