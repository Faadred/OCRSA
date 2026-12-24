"""Built-in community engines show their real names with zero duplicates; OCRSA keeps its brand on its tuned model."""

from ocrsa.engines import ENGINES, shown_engines
from ocrsa.ui import i18n

EXPECTED_BRAND = {
    "nuqta4b": "Nuqta",
    "nuqta4b_q4": "Nuqta",
    "nuqta08b": "Nuqta",
    "nuqta08b_q4": "Nuqta",
    "athr08b": "ATHR-OCR-v1",
    "athr08b_q4": "ATHR-OCR-v1",
    "surya2_ocrsa": "OCRSA",
    "surya2": "Surya 2",
    "dots_mocr": "dots.mocr",
}


def test_every_engine_has_unique_real_name_and_note():
    for lang in ("en", "ar"):
        i18n.set_lang(lang)
        titles = {}
        for eid in ENGINES:
            title = i18n.engine_title(eid)
            note = i18n.t(f"engine_{eid}")
            assert title != eid and title.strip(), (eid, lang, title)
            assert note != f"engine_{eid}" and note.strip(), (eid, lang, note)
            brand = EXPECTED_BRAND[eid]
            if eid == "surya2_ocrsa":
                assert title.startswith("OCRSA"), (eid, lang, title)
            else:
                assert brand in title, (eid, lang, title, brand)
            assert title not in titles, f"Duplicate {lang} title {title!r} for {eid} and {titles[title]}"
            titles[title] = eid
    i18n.set_lang("ar")


def test_byo_ocr_i18n_keys_present():
    required = [
        "add_custom_engine",
        "custom_engine_title",
        "custom_engine_name",
        "custom_engine_kind",
        "custom_kind_api",
        "custom_kind_gguf",
        "custom_model_path",
        "custom_mmproj_path",
        "custom_api_url",
        "custom_api_model",
        "custom_api_key",
        "custom_prompt",
        "custom_badge",
        "remove",
        "browse",
    ]
    for k in required:
        entry = i18n.STRINGS.get(k)
        assert entry and entry.get("en") and entry.get("ar"), k


def test_shown_engines(monkeypatch):
    monkeypatch.delenv("OCRSA_COMMERCIAL", raising=False)
    monkeypatch.delenv("OCRSA_MODEL_REPO", raising=False)
    shown = shown_engines()
    assert shown[0] == "nuqta4b" and "nuqta08b" in shown and "dots_mocr" not in shown
    monkeypatch.setenv("OCRSA_COMMERCIAL", "1")
    sell = shown_engines()
    assert sell[0] == "nuqta4b"
    assert not any(e.startswith(("surya", "athr")) for e in sell)
