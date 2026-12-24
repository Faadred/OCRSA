"""UI text in Arabic and English. `t("key")` returns the current language; missing Arabic falls back to English."""

from __future__ import annotations

LANG = "ar"

STRINGS: dict[str, dict[str, str]] = {
    "app_title": {"en": "OCRSA: Arabic document reader", "ar": "OCRSA: قارئ المستندات العربية"},
    "open": {"en": "Open…", "ar": "فتح…"},
    "read": {"en": "Read", "ar": "اقرأ"},
    "read_again": {"en": "Read again", "ar": "اقرأ مرة أخرى"},
    "edited_pages_q": {
        "en": "{n} page(s) have your edits. Read them again too? Their edits would be replaced by a new reading.",
        "ar": "في {n} صفحة تعديلات منك. هل تريد قراءتها مرة أخرى أيضًا؟ ستُستبدل تعديلاتها بقراءة جديدة.",
    },
    "keep_edits": {"en": "Keep my edits", "ar": "أبقِ تعديلاتي"},
    "read_edited_too": {"en": "Read them again too", "ar": "اقرأها مرة أخرى أيضًا"},
    "stop": {"en": "Stop", "ar": "إيقاف"},
    "export": {"en": "Export…", "ar": "تصدير…"},
    "copy_all": {"en": "Copy all text", "ar": "نسخ النص كله"},
    "engine": {"en": "Engine", "ar": "المحرك"},
    "drop_hint": {
        "en": "Drop a PDF or image here, or press Open.\nEverything runs on this PC; nothing is uploaded.",
        "ar": "أفلت ملف PDF أو صورة هنا، أو اضغط فتح.\nكل شيء يعمل على هذا الجهاز، ولا يُرفع أي ملف.",
    },
    "pages": {"en": "Pages", "ar": "الصفحات"},
    "page_n": {"en": "Page {n}", "ar": "صفحة {n}"},
    "text": {"en": "Text", "ar": "النص"},
    "not_read": {
        "en": "This page hasn't been read yet. Press Read.",
        "ar": "لم تُقرأ هذه الصفحة بعد. اضغط اقرأ.",
    },
    "page_error": {"en": "Reading this page failed: {e}", "ar": "تعذّرت قراءة هذه الصفحة: {e}"},
    "starting": {"en": "Starting the engine…", "ar": "تشغيل المحرك…"},
    "reading": {"en": "Reading page {done} of {total}…", "ar": "قراءة الصفحة {done} من {total}…"},
    "done_in": {"en": "Done: {n} pages in {s} s", "ar": "اكتمل: {n} صفحة في {s} ثانية"},
    "stopped": {"en": "Stopped. Pages read so far are kept.", "ar": "أُوقف. حُفظت الصفحات المقروءة."},
    "low_conf": {"en": "check: {p}% sure", "ar": "راجِع: الثقة {p}٪"},
    "conf": {"en": "{p}% sure", "ar": "الثقة {p}٪"},
    "edited": {"en": "edited", "ar": "معدّل"},
    "saved_to": {"en": "Saved: {files}", "ar": "حُفظ: {files}"},
    "export_title": {"en": "Export", "ar": "تصدير"},
    "export_pick": {"en": "Formats to save:", "ar": "الصيغ المطلوبة:"},
    "choose_folder": {"en": "Choose folder…", "ar": "اختر المجلد…"},
    "save": {"en": "Save", "ar": "حفظ"},
    "cancel": {"en": "Cancel", "ar": "إلغاء"},
    "download_title": {"en": "Download the OCR model", "ar": "تنزيل نموذج القراءة"},
    "download_body": {
        "en": "{name} needs to download its reading files once ({mb} MB) before it can read.\nDownload now?",
        "ar": "يحتاج {name} إلى تنزيل ملفات القراءة مرة واحدة ({mb} ميغابايت) قبل القراءة.\nهل تريد التنزيل الآن؟",
    },
    "downloading": {
        "en": "Downloading {name}: {done} / {total} MB",
        "ar": "تنزيل {name}: {done} / {total} ميغابايت",
    },
    "error": {"en": "Error", "ar": "خطأ"},
    "unexpected_error": {
        "en": "Something went wrong: {e}\n\nDetails were saved to {log}",
        "ar": "حدث خطأ غير متوقع: {e}\n\nحُفظت التفاصيل في {log}",
    },
    "lang_toggle": {"en": "عربي", "ar": "English"},
    "library": {"en": "Library", "ar": "المكتبة"},
    "open_files": {"en": "Open files…", "ar": "فتح ملفات…"},
    "read_all": {"en": "Read all unread", "ar": "اقرأ كل غير المقروء"},
    "search_title": {"en": "Search all documents", "ar": "البحث في كل المستندات"},
    "search_placeholder": {
        "en": "Type words to find (Arabic or English), press Enter",
        "ar": "اكتب كلمات للبحث (بالعربية أو الإنجليزية) ثم اضغط Enter",
    },
    "results_n": {"en": "{n} results", "ar": "{n} نتيجة"},
    "no_results": {"en": "Nothing found.", "ar": "لا نتائج."},
    "pages_read": {"en": "{done} of {total} pages read", "ar": "قُرئت {done} من {total} صفحة"},
    "opening": {"en": "Opening: page {done} of {total}…", "ar": "فتح الملف: صفحة {done} من {total}…"},
    "queue_doc": {"en": "Document {n} of {total}: {name}", "ar": "المستند {n} من {total}: {name}"},
    "queue_done": {"en": "Done: {n} pages read", "ar": "اكتمل: قُرئت {n} صفحة"},
    "zoom_in": {"en": "Zoom in", "ar": "تكبير"},
    "zoom_out": {"en": "Zoom out", "ar": "تصغير"},
    "zoom_reset_tip": {"en": "Click to fit page to screen", "ar": "اضغط لملاءمة الصفحة للشاشة"},
    "fit": {"en": "Fit to screen", "ar": "ملاءمة الشاشة"},
    "fit_page": {"en": "Fit to screen", "ar": "ملاءمة الشاشة"},
    "fit_width": {"en": "Fit width", "ar": "ملاءمة العرض"},
    "toggle_boxes_hide": {"en": "Hide boxes", "ar": "إخفاء المربعات"},
    "toggle_boxes_show": {"en": "Show boxes", "ar": "إظهار المربعات"},
    "toggle_boxes_tip": {
        "en": "Show or hide OCR bounding boxes on the page",
        "ar": "إظهار أو إخفاء مربعات التحديد على الصفحة",
    },
    "pages_badge_done": {"en": "✓ {done} / {total}", "ar": "✓ {done} / {total}"},
    "pages_badge_unread": {"en": "{done} / {total} read", "ar": "{done} / {total} مقروءة"},
    "no_docs_match": {"en": "No documents match your filter.", "ar": "لا توجد مستندات مطابقة للتصفية."},
    "empty_folder": {
        "en": "This folder is empty. Drop a PDF or image here, or right-click a document to move it here.",
        "ar": "هذا المجلد فارغ. أفلت ملف PDF أو صورة هنا، أو انقر بالزر الأيمن على مستند لنقله إلى هنا.",
    },
    "select_doc_tip": {"en": "Select for Search or Ask", "ar": "تحديد للبحث أو السؤال"},
    "settings_subtitle": {
        "en": "Local OCR engine, review highlights, and optional tools.",
        "ar": "محرك القراءة المحلي، علامات المراجعة، والأدوات الاختيارية.",
    },
    "settings_installed": {"en": "Installed", "ar": "مثبّت"},
    "doc_count": {"en": "{n} docs", "ar": "{n} مستندات"},
    "nav_search": {"en": "Search", "ar": "البحث"},
    "nav_ask": {"en": "Ask", "ar": "اسأل"},
    "folders_heading": {"en": "Folders", "ar": "المجلدات"},
    "find_tip": {"en": "Find in document (Ctrl+F)", "ar": "بحث في المستند (Ctrl+F)"},
    "filter_docs": {"en": "Filter documents…", "ar": "تصفية المستندات…"},
    "low_conf_page": {"en": "{n} to check", "ar": "{n} للمراجعة"},
    "more_tools": {"en": "Tools", "ar": "أدوات"},
    "more_tools_tip": {
        "en": "Page tools (rotate, deskew, read area, re-read, copy, ask)",
        "ar": "أدوات الصفحة (تدوير، تعديل الميلان، قراءة منطقة، إعادة قراءة، نسخ، اسأل)",
    },
    "block_actions": {"en": "Block actions", "ar": "خيارات الجزء"},
    "block_type": {"en": "Change type", "ar": "تغيير النوع"},
    "merge_next": {"en": "Merge with next", "ar": "دمج مع التالي"},
    "delete_block": {"en": "Delete block", "ar": "حذف الجزء"},
    "crop_banner": {
        "en": "Drag a box on the page to read that area",
        "ar": "اسحب مربعًا على الصفحة لقراءة تلك المنطقة",
    },
    "back_to_library": {"en": "Back to library", "ar": "العودة إلى المكتبة"},
    "prev_page": {"en": "Previous page", "ar": "الصفحة السابقة"},
    "next_page": {"en": "Next page", "ar": "الصفحة التالية"},
    "page_of": {"en": "{n} / {total}", "ar": "{n} / {total}"},
    "copy_page": {"en": "Copy page", "ar": "نسخ الصفحة"},
    "copy_table": {"en": "Copy table", "ar": "نسخ الجدول"},
    "copy_table_tip": {
        "en": "Copies the cells: paste into Excel or Google Sheets and each value lands in its own cell.",
        "ar": "ينسخ الخلايا: الصقها في Excel أو Google Sheets فتقع كل قيمة في خليتها.",
    },
    "copied": {"en": "Copied ✓", "ar": "نُسخ ✓"},
    "save_table": {"en": "Save table", "ar": "حفظ الجدول"},
    "table_saved": {"en": "Table saved: {file}", "ar": "حُفظ الجدول: {file}"},
    "redact": {
        "en": "Mask personal data (IDs, phones, IBANs, cards, e-mails)",
        "ar": "إخفاء البيانات الشخصية (الهويات، الجوالات، الآيبان، البطاقات، البريد)",
    },
    "redact_tip": {
        "en": "Replaces them with [ID], [PHONE], [IBAN]… in the exported files only; your document keeps them.",
        "ar": "تُستبدل بـ [ID] و[PHONE] و[IBAN]… في الملفات المصدّرة فقط، ويبقى مستندك كما هو.",
    },
    "masked_n": {"en": "{n} personal items masked", "ar": "أُخفي {n} من البيانات الشخصية"},
    "legend": {
        "en": "Dashed orange box = the model wasn't sure: please check it.",
        "ar": "الإطار البرتقالي المتقطع = النموذج غير متأكد: يرجى المراجعة.",
    },
    # ---- settings, library menu, export formats
    "settings": {"en": "Settings", "ar": "الإعدادات"},
    "settings_title": {"en": "Settings", "ar": "الإعدادات"},
    "settings_engine": {"en": "Reading engine", "ar": "محرك القراءة"},
    "settings_download": {"en": "downloads {mb} MB on first use", "ar": "يُنزَّل {mb} ميغابايت عند أول استخدام"},
    # Built-in community engines show their real model names; the user's fine-tuned model keeps the OCRSA brand.
    # Licences: THIRD_PARTY_LICENSES.txt.
    "engine_name_nuqta4b": {"en": "Nuqta 4B · Most accurate", "ar": "Nuqta 4B · الأدق"},
    "engine_nuqta4b": {
        "en": "Best for complex reports, tables, and charts. Apache-2.0. Needs 10+ GB GPU memory.",
        "ar": "الأفضل للتقارير المعقدة والجداول والرسوم البيانية. Apache-2.0. يحتاج بطاقة 10+ غيغابايت.",
    },
    "engine_name_nuqta4b_q4": {"en": "Nuqta 4B (Q4) · Balanced", "ar": "Nuqta 4B (Q4) · متوازن"},
    "engine_nuqta4b_q4": {
        "en": "Best for complex reports and tables, sized for 6–8 GB graphics cards. Apache-2.0.",
        "ar": "الأفضل للتقارير المعقدة والجداول، بحجم مناسب لبطاقات 6–8 غيغابايت. Apache-2.0.",
    },
    "engine_name_athr08b": {"en": "ATHR-OCR-v1 · Fast", "ar": "ATHR-OCR-v1 · سريع"},
    "engine_athr08b": {
        "en": "Strong Arabic + English documents, financial tables, and handwriting.\n"
        "Fast on normal laptops (2–4 GB graphics memory). Non-commercial.",
        "ar": "ممتاز للمستندات العربية والإنجليزية والجداول المالية والخط اليدوي.\n"
        "سريع على الحواسيب العادية (2–4 غيغابايت). غير تجاري.",
    },
    "engine_name_athr08b_q4": {"en": "ATHR-OCR-v1 (Q4) · Ultra-light", "ar": "ATHR-OCR-v1 (Q4) · خفيف جدًا"},
    "engine_athr08b_q4": {
        "en": "Ultra-light bilingual Arabic + English (~652 MB) for laptops and CPU.\nNon-commercial.",
        "ar": "خفيف جدًا للعربية والإنجليزية (~652 ميغابايت) للحواسيب العادية والمعالج.\nغير تجاري.",
    },
    "engine_name_nuqta08b_q4": {"en": "Nuqta 0.8B (Q4) · Ultra-light", "ar": "Nuqta 0.8B (Q4) · خفيف جدًا"},
    "engine_nuqta08b_q4": {
        "en": "Ultra-light (~765 MB) for normal laptops and CPU-only machines. Apache-2.0.",
        "ar": "خفيف جدًا (~765 ميغابايت) للحواسيب المحمولة العادية أو بدون بطاقة رسوميات. Apache-2.0.",
    },
    "engine_name_surya2_ocrsa": {"en": "OCRSA · Charts", "ar": "OCRSA · الرسوم البيانية"},
    "engine_surya2_ocrsa": {
        "en": "Fine-tuned for Saudi statistics reports: turns values printed on charts into tables for Excel.\n"
        "About 1.5 times faster, needs 6 GB of graphics memory, a little less accurate on other pages.",
        "ar": "مدرَّب لتقارير الإحصاء السعودية: يحوّل القيم المطبوعة على الرسوم البيانية إلى جداول لبرنامج Excel.\n"
        "وأسرع بنحو مرة ونصف ويحتاج 6 غيغابايت من ذاكرة الرسوميات؛ وأقل دقة بقليل في الصفحات الأخرى.",
    },
    "engine_name_surya2": {"en": "Surya 2 · Fast", "ar": "Surya 2 · سريع"},
    "engine_surya2": {
        "en": "Reads about 1.5 times faster and needs half the graphics memory (6 GB), a little less accurate.\n"
        "Marks exactly where each part sits on the page.",
        "ar": "أسرع بنحو مرة ونصف ويحتاج نصف ذاكرة الرسوميات (6 غيغابايت)، وأقل دقة بقليل.\n"
        "ويحدد مكان كل جزء على الصفحة بدقة.",
    },
    "engine_name_nuqta08b": {"en": "Nuqta 0.8B · Light", "ar": "Nuqta 0.8B · خفيف"},
    "engine_nuqta08b": {
        "en": "For computers with a small graphics card (4 GB). Good for letters, memos, and forms. Apache-2.0.",
        "ar": "للأجهزة ذات بطاقة الرسوميات الصغيرة (4 غيغابايت). جيد للخطابات والمذكرات والنماذج. Apache-2.0.",
    },
    "engine_name_dots_mocr": {"en": "dots.mocr · Tables helper", "ar": "dots.mocr · مساعد الجداول"},
    "engine_dots_mocr": {
        "en": "Reads pages with tables a second time for Surya 2.",
        "ar": "يعيد قراءة الصفحات التي فيها جداول لمحرك Surya 2.",
    },
    # ---- custom BYO-OCR engines
    "add_custom_engine": {"en": "Add custom OCR model…", "ar": "إضافة نموذج قراءة مخصص…"},
    "custom_engine_title": {"en": "Add custom OCR model", "ar": "إضافة نموذج قراءة مخصص"},
    "custom_engine_name": {"en": "Name", "ar": "الاسم"},
    "custom_engine_kind": {"en": "Type", "ar": "النوع"},
    "custom_kind_api": {
        "en": "External Vision API (Ollama, LM Studio, OpenAI-compatible)",
        "ar": "خادم رؤية خارجي (Ollama أو LM Studio أو OpenAI)",
    },
    "custom_kind_gguf": {
        "en": "Local GGUF vision model (.gguf + mmproj)",
        "ar": "نموذج GGUF محلي (.gguf + mmproj)",
    },
    "custom_model_path": {"en": "Model (.gguf)", "ar": "ملف النموذج (.gguf)"},
    "custom_mmproj_path": {"en": "Vision projector (mmproj .gguf)", "ar": "ملف الرؤية (mmproj .gguf)"},
    "custom_api_url": {"en": "API Base URL", "ar": "عنوان الخادم"},
    "custom_api_model": {"en": "Model ID", "ar": "اسم النموذج"},
    "custom_api_key": {"en": "API Key (optional)", "ar": "مفتاح API (اختياري)"},
    "custom_prompt": {"en": "OCR prompt (optional)", "ar": "أمر القراءة (اختياري)"},
    "custom_badge": {"en": "Custom", "ar": "مخصص"},
    "remove": {"en": "Remove", "ar": "حذف"},
    "browse": {"en": "Browse…", "ar": "استعراض…"},
    "settings_tables": {
        "en": "Fast engine: read pages with tables a second time (slower, more accurate tables)",
        "ar": "المحرك السريع: أعد قراءة الصفحات التي فيها جداول (أبطأ، وجداول أدق)",
    },
    "settings_tables_tip": {
        "en": "Only for the Fast engine; the others read tables well by themselves.",
        "ar": "للمحرك السريع فقط؛ المحركات الأخرى تقرأ الجداول جيدًا بنفسها.",
    },
    "tables_download_q": {
        "en": "Reading table pages a second time needs one more download ({mb} MB).\nDownload now?",
        "ar": "إعادة قراءة صفحات الجداول تحتاج إلى تنزيل إضافي ({mb} ميغابايت).\nهل تريد التنزيل الآن؟",
    },
    "settings_busy": {
        "en": "Reading is in progress: the engine can be changed when it finishes.",
        "ar": "القراءة جارية: يمكن تغيير المحرك بعد انتهائها.",
    },
    "settings_check": {"en": "Checking", "ar": "المراجعة"},
    "settings_marks": {
        "en": "Mark the parts the model is unsure of, so you can check them",
        "ar": "علّم الأجزاء التي لا يثق بها النموذج لتراجعها",
    },
    "settings_marks_tip": {
        "en": "Switched off, reading is about a quarter faster (almost twice as fast with Nuqta 0.8B · Light), "
        "but nothing is outlined. Takes effect from the next reading.",
        "ar": "عند إيقافه تصبح القراءة أسرع بنحو الربع (وأسرع بمرتين تقريبًا مع Nuqta 0.8B · خفيف)، "
        "لكن لا يُحدَّد أي جزء. يسري من القراءة التالية.",
    },
    "settings_low_conf": {
        "en": "Outline text the model is less sure of than",
        "ar": "حدّد النص إذا قلّت ثقة النموذج عن",
    },
    "settings_low_conf_tip": {
        "en": "Those blocks get a dashed orange box so you can check them. 85 % is a good default.",
        "ar": "تظهر هذه الأجزاء بإطار برتقالي متقطع لتراجعها. القيمة 85٪ مناسبة لمعظم المستندات.",
    },
    "show_advanced": {"en": "Show advanced options", "ar": "إظهار الخيارات المتقدمة"},
    "settings_data": {"en": "Data folder", "ar": "مجلد البيانات"},
    "settings_logs": {"en": "Logs", "ar": "السجلات"},
    "settings_data_tip": {
        "en": "Library, models and settings live here. Set OCRSA_HOME to keep them elsewhere.",
        "ar": "المكتبة والنماذج والإعدادات هنا. لتغيير المكان عيّن المتغير OCRSA_HOME.",
    },
    "settings_hw": {"en": "Hardware mode", "ar": "وضع الجهاز"},
    "hw_auto": {"en": "Auto (recommended)", "ar": "تلقائي (مستحسن)"},
    "hw_high": {"en": "High (10+ GB GPU)", "ar": "عالٍ (بطاقة 10+ غيغابايت)"},
    "hw_medium": {"en": "Medium (6–8 GB GPU)", "ar": "متوسط (بطاقة 6–8 غيغابايت)"},
    "hw_lite": {"en": "Lite (laptop GPU / 2–5 GB)", "ar": "خفيف (حاسوب محمول / 2–5 غيغابايت)"},
    "hw_cpu": {"en": "CPU only", "ar": "المعالج فقط"},
    "settings_mcp": {"en": "AI agent (MCP)", "ar": "وكيل الذكاء الاصطناعي (MCP)"},
    "copy_mcp": {"en": "Copy MCP config", "ar": "نسخ إعداد MCP"},
    "settings_mcp_tip": {
        "en": "Paste this into your AI agent's MCP config so it can read PDFs, extract tables, and search your library.",
        "ar": "الصق هذا في إعدادات MCP لوكيلك ليتمكن من قراءة الملفات واستخراج الجداول والبحث في مكتبتك.",
    },
    "exporting": {"en": "Exporting…", "ar": "جارٍ التصدير…"},
    "queued_files": {"en": "Queued {n} file(s) to open when ready", "ar": "أُضيف {n} ملف إلى قائمة الانتظار"},
    "settings_deskew": {
        "en": "Automatically straighten tilted scans/photos before reading",
        "ar": "تعديل ميلان الصور والمستندات تلقائيًا قبل القراءة",
    },
    "theme_light": {"en": "Light", "ar": "فاتح"},
    "theme_dark": {"en": "Dark", "ar": "داكن"},
    "theme_toggle_tip": {
        "en": "Switch between Light and Dark themes",
        "ar": "التبديل بين الوضع الفاتح والداكن",
    },
    "batch_export": {"en": "Export all…", "ar": "تصدير الكل…"},
    "batch_export_done": {
        "en": "Exported {docs} document(s) ({files} file(s))",
        "ar": "صُدِّر {docs} مستند ({files} ملف)",
    },
    "batch_export_progress": {
        "en": "Exporting {done}/{total}: {name}",
        "ar": "تصدير {done}/{total}: {name}",
    },
    "new_chat": {"en": "New chat", "ar": "محادثة جديدة"},
    "rotate_left_tip": {"en": "Rotate page 90° left", "ar": "تدوير الصفحة لليسار 90°"},
    "rotate_right_tip": {"en": "Rotate page 90° right", "ar": "تدوير الصفحة لليمين 90°"},
    "deskew_btn": {"en": "Deskew", "ar": "تعديل الميلان"},
    "deskew_tip": {"en": "Straighten tilted page", "ar": "تعديل ميلان الصفحة"},
    "deskew_done": {
        "en": "Straightened by {angle}° — press Read to re-read",
        "ar": "عُدِّل الميلان بمقدار {angle}° — اضغط اقرأ لإعادة القراءة",
    },
    "deskew_none": {"en": "Page looks straight already", "ar": "الصفحة مستقيمة بالفعل"},
    "reread_page": {"en": "Re-read page", "ar": "إعادة قراءة الصفحة"},
    "reread_page_with": {"en": "Re-read with {name}", "ar": "إعادة القراءة باستخدام {name}"},
    "read_area": {"en": "Read area", "ar": "قراءة منطقة"},
    "read_area_tip": {
        "en": "Drag a box on the page to OCR just that region and add it to the text",
        "ar": "اسحب مربعًا على الصفحة لقراءة هذه المنطقة فقط وإضافتها إلى النص",
    },
    "ask_this_doc": {"en": "Ask this doc", "ar": "اسأل عن هذا المستند"},
    "find_in_doc": {"en": "Find in this document…", "ar": "بحث في هذا المستند…"},
    "find_count": {"en": "{n} / {total}", "ar": "{n} / {total}"},
    "find_none": {"en": "0 matches", "ar": "لا نتائج"},
    "change_label_tip": {"en": "Click to change block type", "ar": "اضغط لتغيير نوع الجزء"},
    "merge_next_tip": {"en": "Merge with the next block", "ar": "دمج مع الجزء التالي"},
    "delete_block_tip": {"en": "Delete this block", "ar": "حذف هذا الجزء"},
    "add_block": {"en": "+ Add text block", "ar": "+ إضافة جزء نصي"},
    "region_added": {"en": "Added {n} block(s) from selected area", "ar": "أُضيف {n} جزء من المنطقة المحددة"},
    "region_empty": {"en": "No text found in selected area", "ar": "لم يُعثر على نص في المنطقة المحددة"},
    "rotated_notice": {
        "en": "Page rotated — press Re-read page",
        "ar": "دُوِّرت الصفحة — اضغط إعادة قراءة الصفحة",
    },
    "onboard_title": {"en": "Welcome to OCRSA", "ar": "مرحبًا بك في OCRSA"},
    "onboard_intro": {
        "en": "Choose the reading profile that fits your computer. Everything runs locally on your device.",
        "ar": "اختر وضع القراءة المناسب لجهازك. كل شيء يعمل محليًا على جهازك.",
    },
    "onboard_pick": {"en": "Recommended preset", "ar": "الإعداد المستحسن"},
    "onboard_lite_title": {"en": "Laptop / Light (~650 MB)", "ar": "حاسوب محمول / خفيف (~650 ميغابايت)"},
    "onboard_lite_desc": {
        "en": "Fast, small download for normal laptops, integrated graphics, or CPU-only PCs.",
        "ar": "سريع وخفيف للحواسيب المحمولة العادية أو بدون بطاقة رسوميات.",
    },
    "onboard_balanced_title": {"en": "Balanced (~3.6 GB)", "ar": "متوازن (~3.6 غيغابايت)"},
    "onboard_balanced_desc": {
        "en": "Higher accuracy for mid-range PCs and laptops with 6–8 GB graphics memory.",
        "ar": "دقة أعلى للأجهزة المتوسطة بذاكرة رسوميات 6–8 غيغابايت.",
    },
    "onboard_high_title": {"en": "Most Accurate (~5.3 GB)", "ar": "الأدق (~5.3 غيغابايت)"},
    "onboard_high_desc": {
        "en": "Best accuracy for tables and complex documents. Needs 10+ GB graphics memory.",
        "ar": "أفضل دقة للجداول والمستندات المعقدة. يحتاج ذاكرة رسوميات 10+ غيغابايت.",
    },
    "onboard_llm_note": {
        "en": "Note: The chat model for Ask is completely optional and not downloaded here. If you use an AI agent, it answers directly.",
        "ar": "ملاحظة: نموذج المحادثة لميزة «اسأل» اختياري تمامًا ولا يُنزَّل هنا. إذا كنت تستخدم وكيل ذكاء اصطناعي فسيجيب مباشرة.",
    },
    "onboard_use": {"en": "Use this preset", "ar": "استخدام هذا الإعداد"},
    "onboard_skip": {"en": "Skip for now", "ar": "تخطي الآن"},
    "open_folder": {"en": "Open folder", "ar": "فتح المجلد"},
    "library_tip": {
        "en": "Click to open. Tick the box to search or ask only in the ticked documents.\n"
        "Right-click for more (move to a folder, show the file, remove).",
        "ar": "اضغط للفتح. ضع علامة في المربع للبحث أو السؤال في المستندات المحددة فقط.\n"
        "وبالزر الأيمن لخيارات أخرى (النقل إلى مجلد، إظهار الملف، الحذف).",
    },
    "folders_all": {"en": "All documents ({n})", "ar": "كل المستندات ({n})"},
    "folder_item": {"en": "{name} ({n})", "ar": "{name} ({n})"},
    "folder_watched": {"en": "watched", "ar": "مراقَب"},
    "folder_new": {"en": "New folder", "ar": "مجلد جديد"},
    "folder_new_menu": {"en": "New folder…", "ar": "مجلد جديد…"},
    "folder_name_q": {
        "en": "Folder name (e.g. HR, Finance):",
        "ar": "اسم المجلد (مثل: الموارد البشرية، المالية):",
    },
    "folder_exists": {
        "en": "There is already a folder called “{name}”.",
        "ar": "يوجد مجلد باسم «{name}» بالفعل.",
    },
    "folder_rename": {"en": "Rename…", "ar": "إعادة تسمية…"},
    "folder_delete": {"en": "Delete folder…", "ar": "حذف المجلد…"},
    "folder_delete_q": {
        "en": "Delete the folder “{name}”?\n\nIts {n} documents stay in the library, under All documents.",
        "ar": "حذف المجلد «{name}»؟\n\nتبقى مستنداته ({n}) في المكتبة ضمن «كل المستندات».",
    },
    "folder_watch": {"en": "Watch a Windows folder…", "ar": "مراقبة مجلد في ويندوز…"},
    "folder_watch_change": {"en": "Change the watched folder…", "ar": "تغيير المجلد المراقَب…"},
    "folder_unwatch": {"en": "Stop watching", "ar": "إيقاف المراقبة"},
    "folder_watch_tip": {
        "en": "Watching {path}: new files there are added here and read while OCRSA is open.",
        "ar": "يراقب {path}: الملفات الجديدة فيه تُضاف هنا وتُقرأ ما دام OCRSA مفتوحًا.",
    },
    "watch_existing_q": {
        "en": "{n} files are already in “{path}”.\n\nAdd and read them too, or only files that arrive from now on?",
        "ar": "يوجد {n} ملف في «{path}» بالفعل.\n\nهل تُضاف وتُقرأ أيضًا، أم الملفات الجديدة فقط من الآن؟",
    },
    "watch_add_existing": {"en": "Add them too", "ar": "أضفها أيضًا"},
    "watch_only_new": {"en": "Only new files", "ar": "الملفات الجديدة فقط"},
    "watch_set": {
        "en": "“{name}” now watches {path}. New files are added and read while OCRSA is open.",
        "ar": "المجلد «{name}» يراقب الآن {path}. الملفات الجديدة تُضاف وتُقرأ ما دام OCRSA مفتوحًا.",
    },
    "watch_found": {
        "en": "{n} new files in watched folders: adding them",
        "ar": "{n} ملف جديد في المجلدات المراقَبة: جارٍ إضافتها",
    },
    "doc_move": {"en": "Move to folder", "ar": "نقل إلى مجلد"},
    "doc_no_folder": {"en": "No folder", "ar": "بلا مجلد"},
    "scope_all": {"en": "Searching all documents ({n})", "ar": "البحث في كل المستندات ({n})"},
    "scope_folder": {"en": "Searching in “{name}” ({n} documents)", "ar": "البحث في «{name}» ({n} مستندات)"},
    "scope_ticked": {"en": "Searching in the {n} ticked documents", "ar": "البحث في المستندات المحددة ({n})"},
    "scope_clear": {"en": "Clear ticks", "ar": "إلغاء التحديد"},
    "doc_open": {"en": "Open", "ar": "فتح"},
    "doc_show_file": {"en": "Show the original file", "ar": "إظهار الملف الأصلي"},
    "doc_remove": {"en": "Remove from library…", "ar": "حذف من المكتبة…"},
    "doc_remove_q": {
        "en": "Remove “{name}” from the library?\n\nIts read text and your edits are deleted. The original file "
        "stays where it is.",
        "ar": "حذف «{name}» من المكتبة؟\n\nسيُحذف النص المقروء وتعديلاتك عليه. يبقى الملف الأصلي في مكانه.",
    },
    "doc_removed": {"en": "Removed: {name}", "ar": "حُذف: {name}"},
    "search_hint": {
        "en": "Finds words in every read document, even with spelling differences (e.g. الغرامة, رخصة القيادة).",
        "ar": "يبحث في كل مستنداتك المقروءة ويتسامح مع اختلاف الإملاء (مثل: الغرامة، رخصة القيادة).",
    },
    "ask_hint": {
        "en": "Ask in your own words. Try one of these:",
        "ar": "اسأل بكلماتك. جرّب أحد هذه الأسئلة:",
    },
    "ask_examples": {
        "en": "What penalties are mentioned?|What are the deadlines?|ما مدة العقد؟",
        "ar": "ما الغرامات المذكورة؟|ما المواعيد النهائية المذكورة؟|ما مدة العقد؟",
    },
    "ask_hint_cite": {
        "en": "The answer cites the pages it used: click [1] to open one.",
        "ar": "تذكر الإجابة الصفحات التي استخدمتها: اضغط [1] لفتحها.",
    },
    "more_formats": {"en": "More formats", "ar": "صيغ أخرى"},
    "save_in": {"en": "Save in:", "ar": "الحفظ في:"},
    "fmt_docx": {"en": "Word", "ar": "Word"},
    "fmt_docx_tip": {
        "en": "Editable document, right-to-left, tables kept.",
        "ar": "مستند قابل للتحرير من اليمين إلى اليسار، مع الجداول.",
    },
    "fmt_xlsx": {"en": "Excel (tables)", "ar": "Excel (الجداول)"},
    "fmt_xlsx_tip": {
        "en": "One sheet per table, numbers as real numbers.",
        "ar": "ورقة لكل جدول، والأرقام أرقام حقيقية.",
    },
    "fmt_pdf": {"en": "Searchable PDF", "ar": "PDF قابل للبحث"},
    "fmt_pdf_tip": {
        "en": "Looks like the original; you can search and copy its text.",
        "ar": "يبدو مثل الأصل، ويمكن البحث في نصه ونسخه.",
    },
    "fmt_md": {"en": "Markdown", "ar": "Markdown"},
    "fmt_md_tip": {
        "en": "Plain text with headings and tables, for AI tools and notes.",
        "ar": "نص بعناوين وجداول، لأدوات الذكاء الاصطناعي والملاحظات.",
    },
    "fmt_txt": {"en": "Plain text", "ar": "نص عادي"},
    "fmt_txt_tip": {"en": "Just the text.", "ar": "النص فقط."},
    "fmt_json": {"en": "JSON (for developers)", "ar": "JSON (للمطورين)"},
    "fmt_json_tip": {
        "en": "Every block with its type, position on the page and confidence.",
        "ar": "كل جزء مع نوعه وموضعه في الصفحة ودرجة الثقة.",
    },
    "fmt_html": {"en": "Web page (HTML)", "ar": "صفحة ويب (HTML)"},
    "fmt_html_tip": {"en": "Opens in any browser.", "ar": "تُفتح في أي متصفح."},
    # ---- search by meaning
    "meaning_title": {"en": "Search by meaning", "ar": "البحث بالمعنى"},
    "meaning_switch": {
        "en": "Also find passages that mean the same in other words or the other language",
        "ar": "اعثر أيضًا على المقاطع التي تحمل المعنى نفسه بكلمات أخرى أو باللغة الأخرى",
    },
    "meaning_have": {
        "en": "Ready (runs on this PC).",
        "ar": "جاهز (يعمل على هذا الجهاز).",
    },
    "meaning_missing": {
        "en": "Needs a small search model ({mb} MB), downloaded once when you switch this on.",
        "ar": "يحتاج إلى نموذج بحث صغير ({mb} ميغابايت) يُنزَّل مرة واحدة عند التفعيل.",
    },
    "meaning_get": {"en": "Also search by meaning ({mb} MB)…", "ar": "ابحث بالمعنى أيضًا ({mb} ميغابايت)…"},
    "meaning_get_tip": {
        "en": "Finds passages that say the same thing in other words, and English questions about Arabic pages.",
        "ar": "يجد المقاطع التي تقول الشيء نفسه بكلمات أخرى، والأسئلة الإنجليزية عن صفحات عربية.",
    },
    "meaning_download_q": {
        "en": "Download the search model ({mb} MB)? It runs on this PC, like everything else.",
        "ar": "تنزيل نموذج البحث ({mb} ميغابايت)؟ يعمل على هذا الجهاز مثل كل شيء آخر.",
    },
    "meaning_busy": {
        "en": "Preparing search by meaning: {done} / {total}",
        "ar": "تجهيز البحث بالمعنى: {done} / {total}",
    },
    "meaning_ready": {"en": "✓ Also searching by meaning", "ar": "✓ البحث بالمعنى مفعّل أيضًا"},
    # ---- Ask
    "ask_title": {"en": "Ask your documents", "ar": "اسأل مستنداتك"},
    "ask": {"en": "Ask", "ar": "اسأل"},
    "ask_placeholder": {
        "en": "Ask a question (Arabic or English), press Enter",
        "ar": "اكتب سؤالك (بالعربية أو الإنجليزية) ثم اضغط Enter",
    },
    "ask_note": {
        "en": "The answer comes only from your read documents, on this PC. Click [n] to see the source.",
        "ar": "الإجابة من مستنداتك المقروءة فقط، على هذا الجهاز. اضغط [n] لرؤية المصدر.",
    },
    "ask_sources": {"en": "Sources", "ar": "المصادر"},
    "ask_not_cited": {"en": "Given to the model but not cited", "ar": "أُعطي للنموذج ولم يُستشهد به"},
    "ask_searching": {"en": "Finding passages…", "ar": "البحث عن المقاطع…"},
    "ask_loading": {
        "en": "Loading the language model (the first question takes a little longer)…",
        "ar": "تحميل نموذج اللغة (السؤال الأول يستغرق وقتًا أطول قليلًا)…",
    },
    "ask_answering": {"en": "Writing the answer…", "ar": "كتابة الإجابة…"},
    "ask_done_in": {"en": "Answered in {s} s", "ar": "أُجيب في {s} ثانية"},
    "ask_stopped": {"en": "Stopped.", "ar": "أُوقف."},
    "ask_wait_reading": {
        "en": "Reading is in progress: ask again when it finishes (both models need the GPU).",
        "ar": "القراءة جارية: اسأل بعد انتهائها (النموذجان يحتاجان بطاقة الرسوميات).",
    },
    "ask_no_docs": {"en": "Read a document first, then ask about it.", "ar": "اقرأ مستندًا أولًا ثم اسأل عنه."},
    "llm_settings": {"en": "Language model…", "ar": "نموذج اللغة…"},
    "llm_none": {"en": "No language model chosen yet", "ar": "لم يُختر نموذج لغة بعد"},
    "llm_builtin_short": {"en": "built-in", "ar": "مدمج"},
    "llm_loaded_model": {"en": "the loaded model", "ar": "النموذج المحمّل"},
    # ---- language model settings
    "llm_title": {"en": "Language model for Ask", "ar": "نموذج اللغة لميزة اسأل"},
    "llm_intro": {
        "en": "Optional — bring your own local model or API. Nothing is downloaded automatically, and if you use OCRSA with an AI agent you don't need this (the agent answers directly).",
        "ar": "اختياري — استخدم نموذجك المحلي أو واجهة برمجة خاصة بك. لا يُنزَّل شيء تلقائيًا، وإذا كنت تستخدم OCRSA مع وكيل ذكاء اصطناعي فلن تحتاج إلى هذا القسم.",
    },
    "llm_api_key": {"en": "API key (optional)", "ar": "مفتاح API (اختياري)"},
    "llm_api_key_hint": {"en": "leave empty for local servers", "ar": "اتركه فارغًا للخوادم المحلية"},
    "llm_builtin": {
        "en": "Built-in: OCRSA runs a .gguf model itself (recommended)",
        "ar": "مدمج: يشغّل OCRSA نموذج ‎.gguf‎ بنفسه (مستحسن)",
    },
    "llm_external": {
        "en": "External server already running (LM Studio, Ollama…)",
        "ar": "خادم خارجي يعمل مسبقًا (LM Studio وOllama…)",
    },
    "llm_folder": {"en": "Models folder", "ar": "مجلد النماذج"},
    "llm_folder_hint": {"en": "e.g. LM Studio's models folder", "ar": "مثل مجلد نماذج LM Studio"},
    "llm_no_folder": {"en": "Choose a folder with .gguf files.", "ar": "اختر مجلدًا فيه ملفات ‎.gguf‎."},
    "llm_found": {"en": "{n} chat models found", "ar": "وُجد {n} نموذج محادثة"},
    "llm_model": {"en": "Model", "ar": "النموذج"},
    "llm_pick_file": {"en": "File…", "ar": "ملف…"},
    "llm_pick_model": {"en": "Choose a model…", "ar": "اختر نموذجًا…"},
    "llm_ctx": {"en": "Context (tokens)", "ar": "السياق (رموز)"},
    "llm_ctx_tip": {
        "en": "How much text the model can take at once. 16384 is plenty for 6 passages; more uses more memory.",
        "ar": "مقدار النص الذي يستوعبه النموذج دفعة واحدة. 16384 يكفي لستة مقاطع، والأكثر يستهلك ذاكرة أكبر.",
    },
    "llm_gpu": {"en": "Layers on GPU", "ar": "الطبقات على بطاقة الرسوميات"},
    "llm_gpu_tip": {
        "en": "99 = all (fastest). Lower it if the model doesn't fit in GPU memory; the rest runs on the CPU.",
        "ar": "99 = الكل (الأسرع). خفّضه إذا لم يتسع النموذج في ذاكرة البطاقة، ويعمل الباقي على المعالج.",
    },
    "llm_extra": {"en": "Extra server options", "ar": "خيارات إضافية للخادم"},
    "llm_extra_tip": {
        "en": "Passed as is to the built-in server, for advanced tuning.",
        "ar": "تُمرَّر كما هي إلى الخادم المدمج، للضبط المتقدم.",
    },
    "llm_url": {"en": "Server address", "ar": "عنوان الخادم"},
    "llm_test": {"en": "Test", "ar": "اختبار"},
    "llm_test_ok": {"en": "Connected: {n} models available.", "ar": "متصل: {n} نموذج متاح."},
    "llm_test_fail": {"en": "Not reachable: {e}", "ar": "تعذّر الاتصال: {e}"},
    "llm_ext_model_hint": {"en": "empty = the model loaded there", "ar": "فارغ = النموذج المحمّل هناك"},
    "llm_answers": {"en": "Answers", "ar": "الإجابات"},
    "llm_temp": {"en": "Temperature", "ar": "درجة العشوائية"},
    "llm_temp_tip": {
        "en": "Low = sticks to the text. 0.1 is a good default for answering from documents.",
        "ar": "المنخفضة = التزام أكبر بالنص. 0.1 مناسبة للإجابة من المستندات.",
    },
    "llm_max_tokens": {"en": "Longest answer (tokens)", "ar": "أطول إجابة (رموز)"},
    "llm_passages": {"en": "Passages given to the model", "ar": "المقاطع المعطاة للنموذج"},
    "llm_passages_tip": {
        "en": "How many search results the model reads before answering.",
        "ar": "عدد نتائج البحث التي يقرؤها النموذج قبل الإجابة.",
    },
    "llm_think": {
        "en": "Let reasoning models think first (slower)",
        "ar": "اسمح لنماذج التفكير بالتفكير أولًا (أبطأ)",
    },
    "llm_think_tip": {
        "en": "For models like Qwen3: sometimes better answers, but much slower. Off answers straight away.",
        "ar": "لنماذج مثل Qwen3: إجابات أفضل أحيانًا لكنها أبطأ بكثير. عند الإيقاف يجيب مباشرة.",
    },
    "label_title": {"en": "Title", "ar": "عنوان"},
    "label_section_header": {"en": "Heading", "ar": "عنوان فرعي"},
    "label_text": {"en": "Text", "ar": "نص"},
    "label_list": {"en": "List", "ar": "قائمة"},
    "label_table": {"en": "Table", "ar": "جدول"},
    "label_caption": {"en": "Caption", "ar": "تعليق"},
    "label_footnote": {"en": "Footnote", "ar": "حاشية"},
    "label_page_header": {"en": "Page header", "ar": "ترويسة"},
    "label_page_footer": {"en": "Page footer", "ar": "تذييل"},
    "label_page_number": {"en": "Page number", "ar": "رقم الصفحة"},
    "label_formula": {"en": "Formula", "ar": "معادلة"},
    "label_picture": {"en": "Picture", "ar": "صورة"},
    "label_seal": {"en": "Seal", "ar": "ختم"},
    "label_form": {"en": "Form", "ar": "نموذج"},
    "label_other": {"en": "Other", "ar": "أخرى"},
}


def set_lang(lang: str) -> None:
    global LANG
    LANG = "ar" if lang == "ar" else "en"


def engine_title(engine_id: str) -> str:
    """Display title for an engine: built-in localized name, custom engine name, or raw id."""
    key = f"engine_name_{engine_id}"
    if key in STRINGS:
        return t(key)
    if engine_id.startswith("custom:"):
        from ..engines.custom import custom_engine_by_id

        eng = custom_engine_by_id(engine_id)
        if eng is not None:
            return eng.name
    return engine_id


def t(key: str, **kw) -> str:
    entry = STRINGS.get(key, {})
    text = entry.get(LANG) or entry.get("en") or key
    return text.format(**kw) if kw else text
