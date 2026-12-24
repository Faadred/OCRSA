from ocrsa.document import Block, Document, Page
from ocrsa.search import Index, stem, tokens


def _docs():
    p1 = Page(0, 1, 1, "p1.png", status="done")
    p1.blocks = [
        Block("section_header", (0, 0, 1, 1), "تعليمات الشيكات المفقودة"),
        Block("text", (0, 0, 1, 1), "يجب على البنك المسحوب عليه إبلاغ الساحب خلال ثلاثة أيام."),
        Block("text", (0, 0, 1, 1), "رسوم إصدار رخصة القيادة الخاصة لمدة عشر سنوات."),
    ]
    p2 = Page(1, 1, 1, "p2.png", status="done")
    p2.blocks = [Block("table", (0, 0, 1, 1), "<table><tr><td>صافي الدخل</td><td>102,499</td></tr></table>")]
    return [Document(source="a.pdf", name="a.pdf", folder="A", pages=[p1, p2])]


def test_arabic_folding_and_prefixes():
    assert stem("والمصرف") == "مصرف" and stem("بالبنك") == "بنك"
    assert tokens("إصدار") == tokens("اصدار")  # hamza forms fold
    assert tokens("المفقودة") == tokens("المفقوده")  # ta marbuta


def test_search_finds_block_with_page_and_section():
    idx = Index.from_documents(_docs())
    hits = idx.search("الشيكات المفقوده البنك")
    assert hits and hits[0].page == 0 and hits[0].block == 1
    assert hits[0].section == "تعليمات الشيكات المفقودة"
    assert "البنك" in hits[0].snippet


def test_search_tables_and_typos():
    idx = Index.from_documents(_docs())
    assert idx.search("صافي الدخل")[0].page == 1
    assert idx.search("رخصه القياده")[0].block == 2  # folded letters
    assert idx.search("رخصة القيدة")[0].block == 2  # one letter missing: near match
