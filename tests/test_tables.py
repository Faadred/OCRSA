import csv
import io
import json

from ocrsa.export import save_tables, table_records, table_tsv
from ocrsa.tables import html_to_grids


def _table(rows, header=True):
    head = "<tr>" + "".join(f"<th>{c}</th>" for c in rows[0]) + "</tr>" if header else ""
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows[1 if header else 0 :])
    return f"<table>{head}{body}</table>"


# The Umm al-Qura auction table (page 40 of a real gazette): written in Arabic order, serial column first.
AUCTION = _table([
    ["م", "المزايدة", "مدة العقد", "قيمة الكراسة", "آخر موعد لتقديم العطاءات"],
    ["13", "تأجير القطعة رقم: (31) لإقامة محلات تجارية", "20 سنة", "500 ريال", "الإثنين<br/>2026/10/26"],
    ["14", "تأجير القطعة رقم: (32) لإقامة محلات تجارية", "20 سنة", "500 ريال", "الإثنين<br/>2026/10/26"],
    ["15", "تأجير القطعة رقم: (33) لإقامة محلات تجارية", "20 سنة", "500 ريال", "الثلاثاء<br/>2026/10/27"],
])  # fmt: skip


def test_serial_column_first_is_already_arabic_order():
    (g,) = html_to_grids(AUCTION)
    assert g.matrix()[0][0] == "م" and g.matrix()[1][0] == "13"


def test_serial_column_last_is_flipped():
    rows = [list(reversed(r)) for r in (
        ["#", "البند", "الوصف"], ["1", "151710900000", "غيرها"], ["2", "151790000000", "غيرها"], ["3", "1", "x"],
    )]  # fmt: skip
    (g,) = html_to_grids(_table(rows))
    assert g.matrix()[0][0] == "#"


def test_financial_table_with_label_last_is_flipped_even_with_dashes_and_section_rows():
    html = (
        "<table><tr><th></th><th>30 يونيو 2010</th><th>31 ديسمبر 2010</th></tr>"
        "<tr><td colspan='3'>الموجودات</td></tr>"
        "<tr><td>1,700,774</td><td>2,549,776</td><td>مرابحات مع مؤسسات مالية</td></tr>"
        "<tr><td>-</td><td>25,394</td><td>استثمارات مدرجة</td></tr>"
        "<tr><td>(7,090)</td><td>73,813</td><td>الدخل</td></tr></table>"
    )
    (g,) = html_to_grids(html)
    assert g.matrix()[2][0] == "مرابحات مع مؤسسات مالية"


def test_codes_and_text_tables_stay_as_written():
    codes = _table([["الرمز التعريفي", "بند المخالفة", "العقوبة"], ["HFV083", "عدم اجتياز", "تعليق الترخيص"],
                    ["HFV089", "عدم توفير", "إغلاق مؤقت"]])  # fmt: skip
    text = _table([["النوع", "التعريف"], ["نزل موسم الحج", "مبانٍ قائمة أو مؤقتة تستخدم لإسكان الحجاج"]])
    assert html_to_grids(codes)[0].matrix()[1][0] == "HFV083"
    assert html_to_grids(text)[0].matrix()[0][0] == "النوع"


def test_copy_table_pastes_cell_by_cell():
    tsv = table_tsv(html_to_grids(AUCTION))
    lines = tsv.splitlines()
    assert lines[0].split("\t")[:2] == ["م", "المزايدة"]
    assert lines[1].split("\t")[4] == "الإثنين 2026/10/26"  # line break inside a cell -> space


def test_table_json_uses_header_as_keys():
    data = table_records(html_to_grids(AUCTION)[0])
    assert data["columns"][0] == "م" and data["rows"][0]["م"] == "13"
    assert data["rows"][2]["آخر موعد لتقديم العطاءات"] == "الثلاثاء\n2026/10/27"
    assert table_records(html_to_grids(_table([["a", "b"], ["1", "2"]], header=False))[0]) == {
        "rows": [["a", "b"], ["1", "2"]]
    }


def test_save_one_table_as_excel_csv_json(tmp_path):
    from openpyxl import load_workbook

    grids = html_to_grids(AUCTION)
    ws = load_workbook(save_tables(grids, tmp_path / "t.xlsx")).active
    assert ws.sheet_view.rightToLeft and ws["A2"].value == 13 and ws["B1"].value == "المزايدة"
    save_tables(grids, tmp_path / "t.csv")
    raw = (tmp_path / "t.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM: Excel opens the Arabic correctly
    assert b"\r\r" not in raw  # no doubled line endings
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert rows[0][0] == "م" and rows[1][3] == "500 ريال"
    data = json.loads(save_tables(grids, tmp_path / "t.json").read_text(encoding="utf-8"))
    assert data["rows"][1]["مدة العقد"] == "20 سنة"
