from ocrsa.metrics import score_page
from ocrsa.textnorm import normalize, numbers, parse_tables, to_plain

REF = """مصرف الإنماء
قائمة الدخل الشامل المرحلية الموحدة (غير مدققة)
| البند | 2011 | 2010 |
|---|---|---|
| الدخل من الاستثمارات والتمويل | 300,799 | 167,194 |
| عائدات على استثمارات لأجل | (17,432) | (5,581) |
تعد الإيضاحات المرفقة جزءاً لا يتجزأ من هذه القوائم المالية"""


def test_normalize_light_folds_forms_digits_and_diacritics():
    assert normalize("ﻣﺼﺮﻑ") == "مصرف"  # presentation forms
    assert normalize("١٢٬٣٤٥٫٦") == "12,345.6"
    assert normalize("مُحَمَّد") == "محمد"
    assert normalize("الســـلام") == "السلام"
    assert normalize(chr(0x200F) + "نص  \t عربي" + chr(0x200E)) == "نص عربي"


def test_normalize_loose_folds_letter_variants():
    assert normalize("إلى مدرسة أخرى", "loose") == "الي مدرسه اخري"
    assert normalize("إلى", "light") == "إلى"


def test_to_plain_strips_markdown_but_keeps_numbered_clauses():
    md = "# عنوان\n**نص** مهم\n- بند\n1. أولًا\n| أ | ب |\n|---|---|\n| ج | د |"
    assert to_plain(md).split("\n") == ["عنوان", "نص مهم", "بند", "1. أولًا", "أ", "ب", "ج", "د"]


def test_parse_tables_markdown_and_html_colspan():
    md = "x\n| a | b |\n|---|---|\n| 1 | 2 |\ny"
    assert parse_tables(md) == [[["a", "b"], ["1", "2"]]]
    h = '<table><tr><th colspan="2">2016</th></tr><tr><td>1</td><td>2</td></tr></table>'
    assert parse_tables(h) == [[["2016", "2016"], ["1", "2"]]]


def test_numbers():
    assert numbers("صافي 300,799 و(17,432) بنسبة 23.3%") == ["300,799", "(17,432)", "23.3%"]


def test_perfect_page():
    s = score_page(REF, REF)
    assert s.accuracy == 100 and s.strict_cer == 0 and s.extra == 0
    assert s.table_f1 == 100 and s.num_recall == 100 and s.reading_order == 100


def test_empty_output_scores_zero():
    s = score_page(REF, "")
    assert s.accuracy == 0 and s.table_f1 == 0


def test_line_order_does_not_change_deepsa_accuracy_but_lowers_order_score():
    lines = to_plain(REF).split("\n")
    shuffled = "\n".join(reversed(lines))
    s = score_page(REF, shuffled)
    # Placing lines back in reference order is a heuristic: a fully reversed page can lose a character or
    # two at the joins, never more than scoring it in its own order would.
    assert s.accuracy >= 99
    assert s.reading_order is not None and s.reading_order < 50


def test_duplicated_text_is_free_in_deepsa_metric_but_counts_as_extra():
    s = score_page(REF, REF + "\n" + REF)
    assert s.accuracy == 100
    assert s.extra > 90 and s.strict_cer > 90


def test_merged_columns_hurt_table_score_not_accuracy():
    merged = REF.replace("| 300,799 | 167,194 |", "| 300,799 167,194 |").replace(
        "| (17,432) | (5,581) |", "| (17,432) (5,581) |"
    )
    s = score_page(REF, merged)
    assert s.accuracy > 99
    assert s.table_f1 < 60


def test_missing_empty_note_column_is_not_punished():
    ref = (
        "| البند | إيضاح | 2011 | 2010 |\n|---|---|---|---|\n"
        + "".join(f"| بند {i} |  | {i}00 | {i}50 |\n" for i in range(1, 9))
        + "| ربح السهم | 10 | 0.07 | 0.002 |"
    )
    hyp = (
        "| البند | 2011 | 2010 |\n|---|---|---|\n"
        + "".join(f"| بند {i} | {i}00 | {i}50 |\n" for i in range(1, 9))
        + "| ربح السهم | 0.07 | 0.002 |"
    )
    assert score_page(ref, hyp).table_f1 > 95


def test_mirrored_column_order_is_not_an_error():
    mirrored = "\n".join(
        "| " + " | ".join(reversed([c.strip() for c in line.strip().strip("|").split("|")])) + " |"
        if line.startswith("|") and "---" not in line
        else line
        for line in REF.split("\n")
    )
    assert score_page(REF, mirrored).table_f1 == 100


def test_one_wrong_letter():
    s = score_page("السلام عليكم", "السلام عليكن")
    assert 90 < s.accuracy < 100


def test_markdown_bold_in_reference_cells_is_ignored():
    ref = "<table><tr><td>**التخصص**</td><td>**اللغة**</td></tr><tr><td>**إدارة الأعمال**</td><td>**TR**</td></tr></table>"
    hyp = "<table><tr><td>التخصص</td><td>اللغة</td></tr><tr><td>إدارة الأعمال</td><td>TR</td></tr></table>"
    assert score_page(ref, hyp).table_f1 == 100
