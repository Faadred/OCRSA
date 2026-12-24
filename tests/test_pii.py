from ocrsa.document import Block, Document, Page
from ocrsa.pii import find, mask, redact_document


def kinds(text):
    return [s.kind for s in find(text)]


def test_saudi_identifiers_arabic_and_western_digits():
    assert kinds("هويتي ١٠٤٨٢٩٣٣٧٥ وجوالي ٠٥٥٤٢١٨٧٦٣") == ["national_id", "phone"]
    assert kinds("رقم الإقامة 2123456789") == ["national_id"]
    assert kinds("جوال +966 554218763") == ["phone"]
    assert kinds("الآيبان SA03 8000 0000 6080 1016 7519") == ["iban"]
    assert kinds("بطاقة 4111 1111 1111 1111 و n.alsaleh@example.com") == ["card", "email"]


def test_no_false_alarms_on_ordinary_numbers():
    assert kinds("صافي الدخل 102,499 ريال بتاريخ 1441/11/25هـ الموافق 2020/07/16م") == []
    assert kinds("بطاقة 4580 1234 5678 9012") == []  # fails Luhn: not a card number
    assert kinds("رقم 3123456789") == []  # IDs start with 1 or 2


def test_mask_keeps_the_rest():
    text, spans = mask("جوالي 0554218763 شكرًا")
    assert text == "جوالي [PHONE] شكرًا" and len(spans) == 1


def test_redact_document_keeps_tables_and_leaves_original_alone():
    page = Page(0, 1, 1, "p.png", status="done")
    page.blocks = [
        Block("text", (0, 0, 1, 1), "هوية 1048293375"),
        Block(
            "table", (0, 0, 1, 1), "<table><tr><td>الآيبان</td><td>SA0380000000608010167519</td></tr></table>"
        ),
    ]
    doc = Document(source="x", name="x", pages=[page], folder="f")
    red, n = redact_document(doc)
    assert n == 2
    assert red.pages[0].blocks[0].html == "هوية [ID]"
    assert "[IBAN]" in red.pages[0].blocks[1].html and "<td>" in red.pages[0].blocks[1].html
    assert "1048293375" in doc.pages[0].blocks[0].html  # original untouched
