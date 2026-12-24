/* OCRSA v2 Local Web Studio — Vanilla JS, zero build step, 100% offline & LAN ready */
(() => {
  "use strict";

  const I18N = {
    ar: {
      brand_sub: "استوديو المستندات",
      upload: "رفع ملفات",
      quick_find: "بحث سريع…",
      nav_library: "المكتبة",
      nav_search: "بحث",
      nav_ask: "اسأل",
      nav_settings: "الإعدادات",
      folders: "المجلدات",
      new_folder: "مجلد جديد",
      rename_folder: "إعادة تسمية المجلد",
      delete_folder_title: "حذف المجلد",
      delete_folder_q: "حذف مجلد «{name}»؟ ستبقى المستندات داخل «كل المستندات».",
      all_docs: "كل المستندات",
      no_folder: "بدون مجلد",
      lib_sub: "كل شيء يعمل محليًا على جهازك — اسحب ملفات PDF أو صور في أي مكان.",
      filter_docs: "تصفية المستندات…",
      filter_all: "الكل",
      filter_done: "مقروء",
      filter_pending: "غير مقروء",
      select_all: "تحديد الكل",
      deselect_all: "إلغاء تحديد الكل",
      selected_n: "{n} محدد",
      search_selected: "بحث في المحدد",
      ask_selected: "اسأل المحدد",
      move_to_folder: "نقل إلى مجلد",
      clear_selection: "إلغاء التحديد",
      read_unread: "اقرأ غير المقروء",
      empty_title: "لا توجد مستندات بعد",
      empty_desc: "اسحب ملف PDF أو صورة هنا أو اضغط «رفع ملفات» للبدء.",
      open_doc: "فتح المستند",
      pages_done: "{done} / {total}",
      pages_word: "{n} صفحة",
      pending: "بانتظار القراءة",
      back_library: "العودة للمكتبة",
      prev_page: "الصفحة السابقة",
      next_page: "الصفحة التالية",
      zoom_out: "تصغير",
      zoom_in: "تكبير",
      fit_page: "ملاءمة الصفحة",
      fit_width: "ملاءمة العرض",
      actual_size: "الحجم الفعلي (100%)",
      toggle_boxes: "إظهار / إخفاء مربعات القراءة (B)",
      find_in_doc: "بحث داخل المستند (Ctrl+F)",
      resize_pane: "اسحب لتغيير العرض (نقر مزدوج لإعادة الضبط)",
      extracted_blocks: "المحتوى المستخرج",
      deskew: "تعديل الميلان",
      read_area: "قراءة منطقة محددة",
      reread_page: "إعادة قراءة الصفحة",
      read: "اقرأ",
      reread_doc: "إعادة قراءة المستند",
      copy_page_text: "نسخ نص الصفحة",
      copy_all_text: "نسخ كل نص المستند",
      copy_block: "نسخ النص",
      merge_next: "دمج مع التالي",
      delete: "حذف",
      ask_doc: "اسأل عن المستند",
      export: "تصدير",
      tools: "أدوات",
      rotate_left: "تدوير لليسار",
      rotate_right: "تدوير لليمين",
      crop_banner: "اسحب مربعًا على الصفحة لقراءة تلك المنطقة",
      cancel: "إلغاء",
      confirm: "تأكيد",
      low_conf_page: "{n} للمراجعة",
      redact: "إخفاء البيانات الشخصية",
      find_placeholder: "ابحث داخل هذا المستند…",
      add_block: "إضافة جزء نصي",
      search_heading: "ابحث في كل مستنداتك",
      search_sub: "بحث عربي ذكي يتجاهل التشكيل والهمزات ويتسامح مع الأخطاء الإملائية.",
      search_placeholder: "ابحث عن كلمة أو عبارة أو رقم…",
      search_btn: "بحث",
      ask_heading: "اسأل مستنداتك",
      ask_empty: "اسأل أي سؤال حول مستنداتك المقروءة وستحصل على إجابات موثقة بأرقام الصفحات.",
      new_chat: "محادثة جديدة",
      configure_llm: "إعداد النموذج",
      ask_optional_note: "ملاحظة: نموذج المحادثة اختياري تمامًا ولا يُنزَّل تلقائيًا. إذا كنت تستخدم وكيل ذكاء اصطناعي (MCP) فسيجيب مباشرة.",
      ask_placeholder: "اكتب سؤالك عن المستندات…",
      send: "إرسال",
      settings_heading: "الإعدادات",
      engine_section: "محرك القراءة",
      engine_section_sub: "يتم اختيار النسخة المناسبة لجهازك تلقائيًا (Q4 أو Q8).",
      add_custom_engine: "إضافة نموذج مخصص",
      custom_engine_title: "إضافة نموذج قراءة مخصص",
      custom_engine_sub: "اربط خادم رؤية خارجي أو ملف GGUF محلي.",
      custom_engine_name: "الاسم",
      custom_engine_name_ph: "مثال: Qwen2.5-VL (Ollama)",
      custom_engine_kind: "النوع",
      custom_kind_api: "خادم رؤية API",
      custom_kind_gguf: "نموذج GGUF محلي",
      custom_api_url: "عنوان الخادم",
      custom_api_model: "اسم النموذج",
      custom_api_key: "مفتاح API (اختياري)",
      custom_model_path: "ملف النموذج (.gguf)",
      custom_mmproj_path: "ملف الرؤية (mmproj .gguf)",
      custom_prompt: "أمر القراءة (اختياري)",
      custom_prompt_ph: "اتركه فارغًا لاستخدام أمر القراءة الافتراضي.",
      custom_badge: "مخصص",
      custom_save: "إضافة النموذج",
      custom_added: "أُضيف النموذج المخصص",
      custom_removed: "حُذف النموذج المخصص",
      custom_delete_title: "حذف النموذج المخصص",
      custom_delete_q: "حذف «{name}»؟",
      custom_err_name: "أدخل اسمًا للنموذج.",
      custom_err_api: "أدخل عنوان خادم API.",
      custom_err_gguf: "أدخل مسار ملف .gguf وملف mmproj .gguf.",
      custom_missing_file: "الملف غير موجود",
      reading_section: "الجهاز والقراءة",
      hw_mode: "وضع الجهاز",
      hw_auto: "تلقائي (مستحسن)",
      check_marks: "تمييز الأجزاء غير المؤكدة (إيقافه يسرّع القراءة 25–45٪)",
      low_conf: "حد الثقة (%)",
      auto_deskew: "تعديل ميلان الصور الممسوحة تلقائيًا قبل القراءة",
      agent_section: "وكيل الذكاء الاصطناعي ومشاركة المكتب",
      mcp_note: "انسخ هذا الإعداد إلى Claude أو Cursor أو Hermes أو Antigravity:",
      copy_mcp: "نسخ إعداد MCP",
      llm_section: "نموذج المحادثة لميزة «اسأل» (اختياري)",
      llm_sub: "استخدم LM Studio أو Ollama أو أي خادم متوافق مع OpenAI — أو نموذج GGUF محلي.",
      llm_mode: "الوضع",
      llm_url: "عنوان الخادم",
      llm_model: "النموذج",
      llm_api_key: "مفتاح API (اختياري)",
      save: "حفظ الإعدادات",
      drop_here: "أفلت الملفات هنا للرفع",
      uploading: "جارٍ رفع «{name}»…",
      saved: "تم الحفظ",
      saving: "جارٍ الحفظ…",
      copied: "تم النسخ ✓",
      installed: "مثبّت",
      recommended: "مستحسن",
      download: "تنزيل ({mb} MB)",
      downloading: "جارٍ التنزيل…",
      delete_doc_title: "حذف المستند",
      delete_q: "حذف «{name}» من المكتبة؟ (لن يُحذف الملف الأصلي)",
      folder_q: "اسم المجلد الجديد:",
      folder_rename_q: "الاسم الجديد للمجلد:",
      moved_to: "نُقل إلى «{name}»",
      copy_table: "نسخ الجدول",
      no_results: "لم يُعثر على نتائج.",
      results_n: "{n} نتيجة",
      deskew_done: "تم تعديل الميلان ({a}°)",
      deskew_none: "الصفحة مستقيمة بالفعل",
      lan_label: "مشاركة المكتب: ocrsa web --lan ← {url}",
      theme_toggle: "تبديل المظهر",
      lang_toggle: "تبديل اللغة",
      theme_light: "فاتح",
      theme_dark: "داكن",
      cmd_placeholder: "انتقل إلى مستند أو ابحث في النص أو نفّذ أمرًا…",
      cmd_group_docs: "المستندات",
      cmd_group_hits: "نتائج داخل النص",
      cmd_group_actions: "إجراءات سريعة",
      cmd_search_all: "بحث في كل المستندات عن «{q}»",
      cmd_nav: "تنقل",
      cmd_open: "فتح",
      cmd_close: "إغلاق",
      cmd_empty: "لا توجد نتائج مطابقة",
      cmd_toggle_theme: "تبديل المظهر (فاتح / داكن)",
      cmd_toggle_lang: "تبديل اللغة (عربي / EN)",
      no_blocks_yet: "لم تُقرأ هذه الصفحة بعد. اضغط «اقرأ» للبدء.",
      page_word: "صفحة",
      labels: {
        title: "عنوان", section_header: "عنوان فرعي", text: "نص", list: "قائمة", table: "جدول",
        caption: "تعليق", footnote: "حاشية", page_header: "ترويسة", page_footer: "تذييل",
        page_number: "رقم الصفحة", formula: "معادلة", picture: "صورة", seal: "ختم", form: "نموذج", other: "أخرى"
      }
    },
    en: {
      brand_sub: "Document Studio",
      upload: "Upload files",
      quick_find: "Quick find…",
      nav_library: "Library",
      nav_search: "Search",
      nav_ask: "Ask",
      nav_settings: "Settings",
      folders: "Folders",
      new_folder: "New folder",
      rename_folder: "Rename folder",
      delete_folder_title: "Delete folder",
      delete_folder_q: "Delete folder “{name}”? Its documents will remain in All documents.",
      all_docs: "All documents",
      no_folder: "No folder",
      lib_sub: "Everything runs locally on your device — drop PDFs or images anywhere.",
      filter_docs: "Filter documents…",
      filter_all: "All",
      filter_done: "Done",
      filter_pending: "Unread",
      select_all: "Select all",
      deselect_all: "Clear all",
      selected_n: "{n} selected",
      search_selected: "Search selected",
      ask_selected: "Ask selected",
      move_to_folder: "Move to folder",
      clear_selection: "Clear selection",
      read_unread: "Read unread",
      empty_title: "No documents yet",
      empty_desc: "Drop a PDF or image anywhere here, or click Upload files to start.",
      open_doc: "Open document",
      pages_done: "{done} / {total}",
      pages_word: "{n} pages",
      pending: "Pending",
      back_library: "Back to library",
      prev_page: "Previous page",
      next_page: "Next page",
      zoom_out: "Zoom out",
      zoom_in: "Zoom in",
      fit_page: "Fit page",
      fit_width: "Fit width",
      actual_size: "Actual size (100%)",
      toggle_boxes: "Show / hide OCR boxes (B)",
      find_in_doc: "Find in document (Ctrl+F)",
      resize_pane: "Drag to resize (double-click to reset)",
      extracted_blocks: "Extracted content",
      deskew: "Deskew",
      read_area: "Read selected area",
      reread_page: "Re-read page",
      read: "Read",
      reread_doc: "Re-read document",
      copy_page_text: "Copy page text",
      copy_all_text: "Copy all text",
      copy_block: "Copy text",
      merge_next: "Merge with next",
      delete: "Delete",
      ask_doc: "Ask this doc",
      export: "Export",
      tools: "Tools",
      rotate_left: "Rotate left",
      rotate_right: "Rotate right",
      crop_banner: "Drag a box on the page to read that area",
      cancel: "Cancel",
      confirm: "Confirm",
      low_conf_page: "{n} to check",
      redact: "Mask personal data",
      find_placeholder: "Find in this document…",
      add_block: "Add text block",
      search_heading: "Search all documents",
      search_sub: "Smart Arabic-aware search that ignores diacritics and handles typos.",
      search_placeholder: "Search words, clauses, or numbers…",
      search_btn: "Search",
      ask_heading: "Ask your documents",
      ask_empty: "Ask any question about your read documents and get answers cited with page numbers.",
      new_chat: "New chat",
      configure_llm: "Model settings",
      ask_optional_note: "Note: The chat LLM is completely optional and never downloaded automatically. If you use an AI agent (MCP), it answers directly.",
      ask_placeholder: "Ask a question about your documents…",
      send: "Send",
      settings_heading: "Settings",
      engine_section: "Reading engine",
      engine_section_sub: "Automatically picks the best Q4/Q8 size for your computer.",
      add_custom_engine: "Add custom model",
      custom_engine_title: "Add custom OCR model",
      custom_engine_sub: "Connect an external vision API or a local GGUF model.",
      custom_engine_name: "Name",
      custom_engine_name_ph: "e.g. Qwen2.5-VL (Ollama)",
      custom_engine_kind: "Type",
      custom_kind_api: "External Vision API",
      custom_kind_gguf: "Local GGUF model",
      custom_api_url: "API Base URL",
      custom_api_model: "Model ID",
      custom_api_key: "API Key (optional)",
      custom_model_path: "Model (.gguf)",
      custom_mmproj_path: "Vision projector (mmproj .gguf)",
      custom_prompt: "OCR prompt (optional)",
      custom_prompt_ph: "Leave blank to use the default bilingual OCR prompt.",
      custom_badge: "Custom",
      custom_save: "Add model",
      custom_added: "Custom model added",
      custom_removed: "Custom model removed",
      custom_delete_title: "Remove custom model",
      custom_delete_q: "Remove “{name}”?",
      custom_err_name: "Please enter a model name.",
      custom_err_api: "Please enter an API base URL.",
      custom_err_gguf: "Please enter both .gguf and mmproj .gguf paths.",
      custom_missing_file: "File not found",
      reading_section: "Hardware & reading",
      hw_mode: "Hardware mode",
      hw_auto: "Auto (recommended)",
      check_marks: "Mark unsure blocks (turn off for 25–45% faster reading)",
      low_conf: "Confidence threshold (%)",
      auto_deskew: "Auto-straighten tilted scans before reading",
      agent_section: "AI agents & office sharing",
      mcp_note: "Paste into Claude, Cursor, Hermes, or Antigravity MCP config:",
      copy_mcp: "Copy MCP config",
      llm_section: "Chat model for Ask (optional)",
      llm_sub: "Connect LM Studio, Ollama, any OpenAI-compatible API, or a local GGUF file.",
      llm_mode: "Mode",
      llm_url: "Server URL",
      llm_model: "Model",
      llm_api_key: "API key (optional)",
      save: "Save settings",
      drop_here: "Drop files here to upload",
      uploading: "Uploading “{name}”…",
      saved: "Saved",
      saving: "Saving…",
      copied: "Copied ✓",
      installed: "Installed",
      recommended: "Recommended",
      download: "Download ({mb} MB)",
      downloading: "Downloading…",
      delete_doc_title: "Remove document",
      delete_q: "Remove “{name}” from the library? (Original file is untouched.)",
      folder_q: "New folder name:",
      folder_rename_q: "New folder name:",
      moved_to: "Moved to “{name}”",
      copy_table: "Copy table",
      no_results: "No results found.",
      results_n: "{n} results",
      deskew_done: "Straightened ({a}°)",
      deskew_none: "Page is already straight",
      lan_label: "Office sharing: ocrsa web --lan → {url}",
      theme_toggle: "Toggle theme",
      lang_toggle: "Toggle language",
      theme_light: "Light",
      theme_dark: "Dark",
      cmd_placeholder: "Jump to a document, search text, or run an action…",
      cmd_group_docs: "Documents",
      cmd_group_hits: "Text matches",
      cmd_group_actions: "Quick actions",
      cmd_search_all: "Search all documents for “{q}”",
      cmd_nav: "Navigate",
      cmd_open: "Open",
      cmd_close: "Close",
      cmd_empty: "No matching items",
      cmd_toggle_theme: "Toggle theme (Light / Dark)",
      cmd_toggle_lang: "Switch language (Arabic / EN)",
      no_blocks_yet: "This page hasn't been read yet. Click Read to start.",
      page_word: "Page",
      labels: {
        title: "Title", section_header: "Heading", text: "Text", list: "List", table: "Table",
        caption: "Caption", footnote: "Footnote", page_header: "Header", page_footer: "Footer",
        page_number: "Page #", formula: "Formula", picture: "Picture", seal: "Seal", form: "Form", other: "Other"
      }
    }
  };

  const state = {
    lang: localStorage.getItem("ocrsa_lang") || "ar",
    theme: localStorage.getItem("ocrsa_theme") || "dark",
    view: "library",
    folder: "",
    statusFilter: "all",
    docs: [],
    folders: [],
    selectedDocs: new Set(),
    scopeDocIds: [], // doc_ids passed from Library selection into Search/Ask
    cfgData: null,
    doc: null,
    pageIdx: 0,
    zoom: 1, // 1 = Fit-to-Page
    fitScale: 1,
    showBoxes: true,
    selectedBlock: -1,
    cropMode: false,
    findMatches: [],
    findPos: -1,
    saveTimer: null,
    popoverDocId: null,
    cmdItems: [],
    cmdActive: 0,
    cmdSearchTimer: null,
    cmdHits: [],
    cmdOpen: false,
    ceKind: "api",
    ceOpen: false,
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const ico = (name, cls = "ico-sm") => `<svg class="ico ${cls}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
  const t = (key, vars = {}) => {
    let s = (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
    for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
    return s;
  };

  function toast(msg, ms = 2400) {
    const el = $("toast");
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => { el.hidden = true; }, ms);
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, opts);
    if (!res.ok) {
      let msg = `${res.status}`;
      try { msg = (await res.json()).error || msg; } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  }

  // ---- Reusable Modal Dialog (replaces prompt / confirm) ----
  function openDialog({ title, desc = "", inputValue = null, placeholder = "", confirmLabel = null, danger = false }) {
    return new Promise((resolve) => {
      const bd = $("dialog-backdrop");
      const inp = $("dialog-input");
      const ok = $("dialog-confirm");
      const cancel = $("dialog-cancel");
      $("dialog-title").textContent = title;
      $("dialog-desc").textContent = desc;
      $("dialog-desc").hidden = !desc;
      inp.hidden = inputValue === null;
      inp.value = inputValue ?? "";
      inp.placeholder = placeholder;
      ok.textContent = confirmLabel || (danger ? t("delete") : t("confirm"));
      ok.className = danger ? "btn-danger-sm" : "btn-primary-sm";
      cancel.textContent = t("cancel");
      bd.hidden = false;

      const cleanup = (val) => {
        bd.hidden = true;
        ok.onclick = null;
        cancel.onclick = null;
        bd.onclick = null;
        inp.onkeydown = null;
        resolve(val);
      };
      ok.onclick = () => cleanup(inputValue === null ? true : inp.value.trim());
      cancel.onclick = () => cleanup(inputValue === null ? false : null);
      bd.onclick = (e) => { if (e.target === bd) cleanup(inputValue === null ? false : null); };
      inp.onkeydown = (e) => {
        if (e.key === "Enter") { e.preventDefault(); cleanup(inp.value.trim()); }
        if (e.key === "Escape") cleanup(null);
      };
      setTimeout(() => (inputValue === null ? ok : inp).focus(), 20);
      if (inputValue !== null) inp.select();
    });
  }

  // ---- Theme & Language ----
  function applyLangAndTheme() {
    document.documentElement.lang = state.lang;
    document.documentElement.dir = state.lang === "ar" ? "rtl" : "ltr";
    document.documentElement.dataset.theme = state.theme;
    localStorage.setItem("ocrsa_lang", state.lang);
    localStorage.setItem("ocrsa_theme", state.theme);

    $("lang-label").textContent = state.lang === "ar" ? "EN" : "عربي";
    $("theme-label").textContent = state.theme === "dark" ? t("theme_light") : t("theme_dark");
    $("theme-icon").innerHTML = `<use href="#i-${state.theme === "dark" ? "sun" : "moon"}"/>`;

    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => { el.placeholder = t(el.dataset.i18nPlaceholder); });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => { el.title = t(el.dataset.i18nTitle); });

    renderFolders();
    renderLibrary();
    renderSidebarStatus();
    if (state.view === "search") renderSearchChips();
    if (state.view === "ask") updateAskScope();
    if (state.view === "doc" && state.doc) {
      updateWarnBadge();
      renderBlocks();
    }
    if (state.cfgData) renderSettings();
  }

  function showView(name) {
    closePopover();
    closeDropdowns();
    state.view = name;
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    $(`view-${name}`).classList.add("active");
    document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
    if (name === "library") loadLibrary();
    if (name === "search") {
      renderSearchChips();
      setTimeout(() => $("search-input").focus(), 40);
    }
    if (name === "ask") {
      updateAskScope();
      setTimeout(() => $("ask-input").focus(), 40);
    }
    if (name === "settings") loadConfig();
    if (name === "doc") requestAnimationFrame(() => fitOrApplyZoom());
  }

  function closeDropdowns() {
    $("tools-menu").hidden = true;
    $("export-menu").hidden = true;
    $("sel-move-menu").hidden = true;
  }

  function closePopover() {
    $("card-popover").hidden = true;
    state.popoverDocId = null;
    document.querySelectorAll(".card-menu-btn.open").forEach((b) => b.classList.remove("open"));
  }

  // ---- Config & Settings ----
  async function loadConfig() {
    state.cfgData = await api("/v1/config");
    const c = state.cfgData.config;
    if (c.ui_lang && c.ui_lang !== state.lang) state.lang = c.ui_lang;
    if (c.ui_theme && c.ui_theme !== state.theme) state.theme = c.ui_theme;
    applyLangAndTheme();
  }

  function engineLabel(e, field = "name") {
    const val = e && e[field];
    if (typeof val === "string") return val;
    if (val && typeof val === "object") return val[state.lang] || val.en || val.ar || "";
    return field === "name" ? (e?.id || "OCRSA") : "";
  }

  function renderSidebarStatus() {
    if (!state.cfgData) return;
    const hw = state.cfgData.hardware;
    const backend = (state.cfgData.llama_backend || "cpu").toUpperCase();
    $("sidebar-hw").textContent = `${hw.profile.toUpperCase()} · ${backend}`;
    const sel = state.cfgData.ui_engines.find((e) => e.id === state.cfgData.config.engine) || state.cfgData.ui_engines[0];
    $("sidebar-engine-name").textContent = sel ? engineLabel(sel, "name") : "OCRSA";
  }

  function renderSettings() {
    if (!state.cfgData) return;
    const { config: c, hardware: hw, ui_engines, mcp_config, lan_hint } = state.cfgData;
    const gpu = hw.gpu_name ? `${hw.gpu_name} (${hw.vram_gb.toFixed(1)} GB)` : "CPU";
    $("settings-hw-text").textContent = `${hw.profile.toUpperCase()} · ${state.cfgData.llama_backend.toUpperCase()} · ${gpu} · ${Math.round(hw.ram_gb)} GB RAM`;

    const cards = $("engine-cards");
    cards.innerHTML = "";
    ui_engines.forEach((e) => {
      const isCustom = !!e.custom || String(e.id || "").startsWith("custom:");
      const name = engineLabel(e, "name");
      const desc = engineLabel(e, "description") || (isCustom && e.kind === "api" ? `${e.model || "API"} · ${e.url || ""}` : "");
      const card = document.createElement("div");
      card.className = "engine-card" + (c.engine === e.id ? " selected" : "");
      card.innerHTML = `
        <div class="engine-card-top">
          <strong title="${esc(name)}">${esc(name)}</strong>
          <div class="engine-card-badges">
            ${isCustom ? `<span class="custom-tag">${esc(t("custom_badge"))}</span>` : ""}
            ${e.recommended && !isCustom ? `<span class="rec-tag">${esc(t("recommended"))}</span>` : ""}
            ${isCustom ? `<button type="button" class="engine-del-btn" data-del-custom="${esc(e.id)}" title="${esc(t("delete"))}">${ico("trash-2", "ico-xs")}</button>` : ""}
          </div>
        </div>
        <p>${esc(desc)}</p>
        <div class="engine-card-foot">
          ${e.installed
            ? `<span class="inst-tag">${ico("check-circle-2", "ico-sm")}<span>${esc(t("installed"))}</span></span>`
            : isCustom
              ? `<span class="miss-tag">${ico("alert-triangle", "ico-xs")}<span>${esc(t("custom_missing_file"))}</span></span>`
              : `<span class="muted tabular">${e.size_mb} MB</span>`}
          ${!isCustom && !e.installed && e.downloadable ? `<button class="btn-secondary-sm" data-dl="${esc(e.id)}">${ico("download", "ico-sm")}<span>${esc(t("download", { mb: e.size_mb }))}</span></button>` : ""}
        </div>`;
      card.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-dl]") || ev.target.closest("[data-del-custom]")) return;
        c.engine = e.id;
        renderSettings();
        renderSidebarStatus();
      });
      const delBtn = card.querySelector("[data-del-custom]");
      if (delBtn) {
        delBtn.addEventListener("click", async (ev) => {
          ev.stopPropagation();
          const ok = await openDialog({
            title: t("custom_delete_title"),
            desc: t("custom_delete_q", { name }),
            danger: true,
          });
          if (!ok) return;
          try {
            const res = await api(`/v1/custom-engines/${encodeURIComponent(e.id)}`, { method: "DELETE" });
            state.cfgData.ui_engines = res.ui_engines || state.cfgData.ui_engines.filter((x) => x.id !== e.id);
            if (state.cfgData.config.engine === e.id) {
              const fallback = state.cfgData.ui_engines[0]?.id || "nuqta4b";
              state.cfgData.config.engine = fallback;
              await api("/v1/config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ engine: fallback }),
              });
            }
            renderSettings();
            renderSidebarStatus();
            toast(t("custom_removed"));
          } catch (err) {
            toast(err.message, 4000);
          }
        });
      }
      const dlBtn = card.querySelector("[data-dl]");
      if (dlBtn) {
        dlBtn.addEventListener("click", async (ev) => {
          ev.stopPropagation();
          dlBtn.disabled = true;
          dlBtn.textContent = t("downloading");
          try {
            const { job_id } = await api(`/v1/engines/${encodeURIComponent(e.id)}/download`, { method: "POST" });
            pollJob(job_id, (j) => {
              if (j.total) dlBtn.textContent = `${Math.round((j.done / j.total) * 100)}%`;
            }, async () => {
              toast(t("installed"));
              await loadConfig();
            });
          } catch (err) {
            dlBtn.disabled = false;
            dlBtn.textContent = t("download", { mb: e.size_mb });
            toast(err.message);
          }
        });
      }
      cards.appendChild(card);
    });

    $("cfg-hw-mode").value = c.hardware_mode || "auto";
    $("cfg-check-marks").checked = !!c.check_marks;
    $("cfg-low-conf").value = Math.round((c.low_confidence ?? 0.85) * 100);
    $("cfg-auto-deskew").checked = !!c.auto_deskew;
    $("cfg-llm-mode").value = c.llm_mode || "external";
    $("cfg-llm-url").value = c.llm_url || "";
    $("cfg-llm-model").value = c.llm_model || "";
    $("cfg-llm-key").value = c.llm_api_key || "";
    $("cfg-llm-gguf").value = c.llm_gguf || "";
    toggleLlmMode();
    $("mcp-json").textContent = JSON.stringify(mcp_config, null, 2);
    $("lan-hint").textContent = t("lan_label", { url: lan_hint });
  }

  function toggleLlmMode() {
    const ext = $("cfg-llm-mode").value === "external";
    $("llm-ext-fields").hidden = !ext;
    $("llm-builtin-fields").hidden = ext;
  }

  async function saveSettings(patch = {}) {
    const payload = {
      ui_lang: state.lang,
      ui_theme: state.theme,
      engine: state.cfgData?.config.engine,
      hardware_mode: $("cfg-hw-mode").value,
      check_marks: $("cfg-check-marks").checked,
      low_confidence: Math.max(50, Math.min(99, Number($("cfg-low-conf").value) || 85)) / 100,
      auto_deskew: $("cfg-auto-deskew").checked,
      llm_mode: $("cfg-llm-mode").value,
      llm_url: $("cfg-llm-url").value.trim(),
      llm_model: $("cfg-llm-model").value.trim(),
      llm_api_key: $("cfg-llm-key").value.trim(),
      llm_gguf: $("cfg-llm-gguf").value.trim(),
      ...patch,
    };
    state.cfgData = await api("/v1/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    renderSidebarStatus();
    toast(t("saved"));
  }

  // ---- Library & Folders ----
  async function loadLibrary() {
    const [lib, fl] = await Promise.all([api("/v1/library"), api("/v1/folders")]);
    state.docs = lib.documents || [];
    state.folders = fl.folders || [];
    // Prune deleted docs from selection
    const validIds = new Set(state.docs.map((d) => d.doc_id));
    state.selectedDocs.forEach((id) => { if (!validIds.has(id)) state.selectedDocs.delete(id); });
    state.scopeDocIds = state.scopeDocIds.filter((id) => validIds.has(id));
    $("nav-doc-count").textContent = String(state.docs.length);
    renderFolders();
    renderLibrary();
  }

  function renderFolders() {
    const list = $("folder-list");
    list.innerHTML = "";
    const addRow = (name, label, count, editable = false) => {
      const active = state.folder === name && state.view !== "settings";
      const row = document.createElement("div");
      row.className = "folder-row" + (active ? " active" : "");
      row.setAttribute("role", "button");
      row.tabIndex = 0;
      const folderIcon = name === "" ? (active ? "folder-open" : "files") : (active ? "folder-open" : "folder");
      row.innerHTML = `
        <span class="folder-ico">${ico(folderIcon, "ico-md")}</span>
        <span class="folder-name" title="${esc(label)}">${esc(label)}</span>
        <span class="folder-cnt${editable ? " has-actions" : ""}">${count}</span>
        ${editable ? `
          <span class="folder-actions">
            <button type="button" class="folder-act-btn" data-ren="${esc(name)}" title="${esc(t("rename_folder"))}">${ico("pencil", "ico-xs")}</button>
            <button type="button" class="folder-act-btn danger" data-del="${esc(name)}" title="${esc(t("delete"))}">${ico("trash-2", "ico-xs")}</button>
          </span>` : ""}`;
      row.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-ren]")) { ev.stopPropagation(); renameFolder(name); return; }
        if (ev.target.closest("[data-del]")) { ev.stopPropagation(); deleteFolder(name); return; }
        state.folder = name;
        if (state.view !== "library") showView("library");
        renderFolders();
        renderLibrary();
      });
      row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); row.click(); } });
      list.appendChild(row);
    };
    addRow("", t("all_docs"), state.docs.length, false);
    state.folders.forEach((f) => {
      const cnt = state.docs.filter((d) => d.folder === f.name).length;
      addRow(f.name, f.name, cnt, true);
    });
  }

  async function createFolder() {
    const name = await openDialog({ title: t("new_folder"), desc: t("folder_q"), inputValue: "", placeholder: t("new_folder") });
    if (!name) return;
    await api("/v1/folders", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "create", name }) });
    toast(t("saved"));
    loadLibrary();
  }

  async function renameFolder(oldName) {
    const next = await openDialog({ title: t("rename_folder"), desc: t("folder_rename_q"), inputValue: oldName });
    if (!next || next === oldName) return;
    await api("/v1/folders", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "rename", old: oldName, new: next }) });
    if (state.folder === oldName) state.folder = next;
    toast(t("saved"));
    loadLibrary();
  }

  async function deleteFolder(name) {
    const ok = await openDialog({ title: t("delete_folder_title"), desc: t("delete_folder_q", { name }), danger: true });
    if (!ok) return;
    await api("/v1/folders", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "delete", name }) });
    if (state.folder === name) state.folder = "";
    toast(t("saved"));
    loadLibrary();
  }

  function filteredDocs() {
    const q = ($("lib-filter").value || "").trim().toLowerCase();
    return state.docs.filter((d) => {
      if (state.folder && d.folder !== state.folder) return false;
      if (state.statusFilter === "done" && !d.done) return false;
      if (state.statusFilter === "pending" && d.done) return false;
      if (q && !d.name.toLowerCase().includes(q) && !(d.folder || "").toLowerCase().includes(q)) return false;
      return true;
    });
  }

  function renderSelectionBar(shownDocs) {
    const selBar = $("selection-bar");
    const count = state.selectedDocs.size;
    selBar.hidden = count === 0;
    $("sel-count").textContent = t("selected_n", { n: count });
    $("doc-grid").classList.toggle("has-selection", count > 0);
    const selAllBtn = $("btn-select-all");
    selAllBtn.hidden = shownDocs.length === 0;
    const allSelected = shownDocs.length > 0 && shownDocs.every((d) => state.selectedDocs.has(d.doc_id));
    selAllBtn.querySelector("span").textContent = allSelected ? t("deselect_all") : t("select_all");
  }

  function renderLibrary() {
    const shown = filteredDocs();
    $("lib-heading").textContent = state.folder || t("all_docs");
    $("lib-count-pill").textContent = String(shown.length);

    const unread = shown.filter((d) => !d.done);
    const ru = $("btn-read-unread");
    ru.hidden = unread.length === 0;
    $("btn-read-unread-label").textContent = `${t("read_unread")} (${unread.length})`;

    document.querySelectorAll("#lib-status-pills .filter-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.filter === state.statusFilter);
    });

    const grid = $("doc-grid");
    grid.innerHTML = "";
    $("lib-empty").hidden = shown.length > 0;
    renderSelectionBar(shown);

    shown.forEach((d) => {
      const isSelected = state.selectedDocs.has(d.doc_id);
      const card = document.createElement("div");
      card.className = "doc-card" + (isSelected ? " selected" : "");
      const thumbUrl = `/v1/library/${encodeURIComponent(d.doc_id)}/page/1/thumb`;
      const pill = d.done
        ? `<span class="status-pill done">${ico("check", "ico-xs")}<span>${esc(t("pages_done", { done: d.pages_done, total: d.pages }))}</span></span>`
        : `<span class="status-pill pending">${esc(t("pages_done", { done: d.pages_done, total: d.pages }))}</span>`;
      const folderTag = d.folder ? `<span class="folder-tag" title="${esc(d.folder)}">${ico("folder", "ico-xs")}<span>${esc(d.folder)}</span></span>` : "";
      card.innerHTML = `
        <div class="doc-cover">
          <img src="${thumbUrl}" loading="lazy" alt="${esc(d.name)}" />
          <button type="button" class="card-check" data-chk="${esc(d.doc_id)}" aria-label="Select">${ico("check", "ico-sm")}</button>
          <button type="button" class="card-menu-btn" data-menu="${esc(d.doc_id)}" aria-label="Menu">${ico("more-horizontal", "ico-md")}</button>
        </div>
        <div class="doc-meta">
          <div class="doc-name" title="${esc(d.name)}">${esc(d.name)}</div>
          <div class="doc-row">${pill}${folderTag}</div>
        </div>`;

      card.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-chk]")) {
          ev.stopPropagation();
          if (state.selectedDocs.has(d.doc_id)) state.selectedDocs.delete(d.doc_id);
          else state.selectedDocs.add(d.doc_id);
          card.classList.toggle("selected", state.selectedDocs.has(d.doc_id));
          renderSelectionBar(filteredDocs());
          return;
        }
        const menuBtn = ev.target.closest("[data-menu]");
        if (menuBtn) {
          ev.stopPropagation();
          openCardPopover(d, menuBtn);
          return;
        }
        openDoc(d.doc_id, 0);
      });
      grid.appendChild(card);
    });
  }

  function openCardPopover(doc, anchorEl) {
    const pop = $("card-popover");
    if (state.popoverDocId === doc.doc_id && !pop.hidden) {
      closePopover();
      return;
    }
    closePopover();
    closeDropdowns();
    state.popoverDocId = doc.doc_id;
    anchorEl.classList.add("open");

    const folderItems = state.folders
      .filter((f) => f.name !== doc.folder)
      .map((f) => `<button type="button" data-move="${esc(f.name)}">${ico("folder-input", "ico-sm")}<span>${esc(f.name)}</span></button>`)
      .join("");
    const clearFolderBtn = doc.folder
      ? `<button type="button" data-move="">${ico("files", "ico-sm")}<span>${esc(t("no_folder"))}</span></button>`
      : "";

    pop.innerHTML = `
      <button type="button" data-act="open">${ico("external-link", "ico-sm")}<span>${esc(t("open_doc"))}</span></button>
      <button type="button" data-act="read">${ico("play", "ico-sm")}<span>${esc(doc.done ? t("reread_doc") : t("read"))}</span></button>
      <button type="button" data-act="ask">${ico("message-square", "ico-sm")}<span>${esc(t("ask_doc"))}</span></button>
      ${folderItems || clearFolderBtn ? `<div class="menu-sep"></div><div class="popover-label">${esc(t("move_to_folder"))}</div>${clearFolderBtn}${folderItems}` : ""}
      <div class="menu-sep"></div>
      <button type="button" class="danger" data-act="del">${ico("trash-2", "ico-sm")}<span>${esc(t("delete"))}</span></button>`;

    pop.hidden = false;
    const rect = anchorEl.getBoundingClientRect();
    const popW = pop.offsetWidth || 210;
    const popH = pop.offsetHeight || 220;
    let left = state.lang === "ar" ? rect.left : rect.right - popW;
    if (left < 8) left = 8;
    if (left + popW > window.innerWidth - 8) left = window.innerWidth - popW - 8;
    let top = rect.bottom + 6;
    if (top + popH > window.innerHeight - 8) top = Math.max(8, rect.top - popH - 6);
    pop.style.left = `${left}px`;
    pop.style.top = `${top}px`;

    pop.onclick = async (ev) => {
      ev.stopPropagation();
      const actBtn = ev.target.closest("[data-act]");
      const moveBtn = ev.target.closest("[data-move]");
      if (actBtn) {
        const act = actBtn.dataset.act;
        closePopover();
        if (act === "open") openDoc(doc.doc_id, 0);
        if (act === "read") { await openDoc(doc.doc_id, 0); startRead({ redo: !!doc.done }); }
        if (act === "ask") { state.scopeDocIds = [doc.doc_id]; showView("ask"); }
        if (act === "del") removeDoc(doc);
      } else if (moveBtn) {
        const target = moveBtn.dataset.move;
        closePopover();
        await moveDocsToFolder([doc.doc_id], target);
      }
    };
  }

  async function moveDocsToFolder(docIds, folderName) {
    for (const id of docIds) {
      await api("/v1/folders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "move", doc_id: id, folder: folderName }),
      });
    }
    toast(t("moved_to", { name: folderName || t("all_docs") }));
    state.selectedDocs.clear();
    loadLibrary();
  }

  async function removeDoc(d) {
    const ok = await openDialog({ title: t("delete_doc_title"), desc: t("delete_q", { name: d.name }), danger: true });
    if (!ok) return;
    await api(`/v1/library/${encodeURIComponent(d.doc_id)}`, { method: "DELETE" });
    state.selectedDocs.delete(d.doc_id);
    toast(t("saved"));
    loadLibrary();
  }

  async function uploadFiles(files) {
    const valid = [...files].filter((f) => /\.(pdf|png|jpe?g|tiff?|bmp|webp)$/i.test(f.name));
    if (!valid.length) return;
    let lastId = null;
    for (const file of valid) {
      toast(t("uploading", { name: file.name }), 5000);
      const res = await fetch("/v1/upload", {
        method: "POST",
        headers: {
          "X-Filename": encodeURIComponent(file.name),
          "X-Folder": encodeURIComponent(state.folder || ""),
        },
        body: file,
      });
      if (res.ok) {
        const data = await res.json();
        lastId = data.doc_id;
      } else {
        let msg = `Upload failed (${res.status})`;
        try { msg = (await res.json()).error || msg; } catch (_) {}
        toast(msg, 4000);
      }
    }
    await loadLibrary();
    if (lastId && valid.length === 1) openDoc(lastId, 0);
    else toast(t("saved"));
  }

  // ---- Document Studio ----
  async function openDoc(docId, pageIdx = 0, selectBlockIdx = -1) {
    state.doc = await api(`/v1/library/${encodeURIComponent(docId)}/pages`);
    state.pageIdx = Math.max(0, Math.min(pageIdx, state.doc.pages.length - 1));
    state.selectedBlock = selectBlockIdx;
    state.zoom = 1; // Always Fit-to-Page default on open
    $("studio-title").textContent = state.doc.name;
    $("studio-title").title = state.doc.name;
    $("save-status").textContent = "";
    updateBoxesToggleUI();
    showView("doc");
    renderThumbs();
    renderStudioPage();
    if (selectBlockIdx >= 0) setTimeout(() => selectBlock(selectBlockIdx, true), 120);
  }

  function renderThumbs() {
    const rail = $("thumbs-rail");
    rail.innerHTML = "";
    state.doc.pages.forEach((p, idx) => {
      const item = document.createElement("div");
      item.className = "thumb-item" + (idx === state.pageIdx ? " active" : "");
      const badge = p.status === "done"
        ? `<span class="thumb-badge done">✓</span>`
        : p.status === "error"
          ? `<span class="thumb-badge err">!</span>`
          : "";
      item.innerHTML = `<div class="thumb-img-wrap"><img src="/v1/library/${encodeURIComponent(state.doc.doc_id)}/page/${p.number}/thumb" loading="lazy" alt="${p.number}" />${badge}</div><span>${p.number}</span>`;
      item.addEventListener("click", () => {
        state.pageIdx = idx;
        state.selectedBlock = -1;
        renderThumbs();
        renderStudioPage();
      });
      rail.appendChild(item);
      if (idx === state.pageIdx) requestAnimationFrame(() => item.scrollIntoView({ block: "nearest" }));
    });
  }

  function updateWarnBadge() {
    if (!state.doc) { $("warn-badge").hidden = true; return; }
    const p = state.doc.pages[state.pageIdx];
    const lowThresh = state.cfgData?.config.low_confidence ?? 0.85;
    const lowCount = p.blocks.filter((b) => b.confidence != null && b.confidence < lowThresh && !b.edited && b.label !== "picture").length;
    const warnEl = $("warn-badge");
    if (lowCount > 0) {
      $("warn-badge-text").textContent = t("low_conf_page", { n: lowCount });
      warnEl.hidden = false;
    } else {
      warnEl.hidden = true;
    }
  }

  function updateBoxesToggleUI() {
    const btn = $("btn-boxes-toggle");
    btn.classList.toggle("active", state.showBoxes);
    $("boxes-icon").innerHTML = `<use href="#i-${state.showBoxes ? "eye" : "eye-off"}"/>`;
    $("bbox-layer").classList.toggle("hidden-overlay", !state.showBoxes);
  }

  function renderStudioPage() {
    if (!state.doc) return;
    const p = state.doc.pages[state.pageIdx];
    updateWarnBadge();
    $("studio-page-label").textContent = `${p.number} / ${state.doc.pages.length}`;
    const stage = $("page-stage");
    stage.classList.add("loading");
    const img = $("page-img");
    img.src = `/v1/library/${encodeURIComponent(state.doc.doc_id)}/page/${p.number}/image?t=${Date.now()}`;
    img.onload = () => {
      stage.classList.remove("loading");
      fitOrApplyZoom();
      renderBboxes();
    };
    renderBlocks();
  }

  function fitOrApplyZoom() {
    const pane = $("canvas-pane");
    const img = $("page-img");
    if (!img.naturalWidth || !img.naturalHeight || !pane.clientWidth || !pane.clientHeight) return;
    const availW = Math.max(160, pane.clientWidth - 40);
    const availH = Math.max(160, pane.clientHeight - 40);
    const fitScale = Math.min(availW / img.naturalWidth, availH / img.naturalHeight);
    state.fitScale = fitScale;
    const effScale = fitScale * state.zoom;
    const targetW = Math.max(120, Math.round(img.naturalWidth * effScale));
    const targetH = Math.max(120, Math.round(img.naturalHeight * effScale));
    img.style.width = `${targetW}px`;
    img.style.height = `${targetH}px`;
    $("btn-zoom-reset").textContent = `${Math.max(10, Math.round(effScale * 100))}%`;
    const overflows = targetW + 24 > pane.clientWidth || targetH + 24 > pane.clientHeight;
    pane.classList.toggle("pannable", overflows && !state.cropMode);
  }

  function renderBboxes() {
    if (!state.doc) return;
    const p = state.doc.pages[state.pageIdx];
    const svg = $("bbox-layer");
    svg.setAttribute("viewBox", `0 0 ${p.width} ${p.height}`);
    svg.innerHTML = "";
    const lowThresh = state.cfgData?.config.low_confidence ?? 0.85;
    p.blocks.forEach((b, i) => {
      const [x0, y0, x1, y1] = b.bbox;
      if (x1 <= x0 || y1 <= y0) return;
      const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      const isLow = b.confidence != null && b.confidence < lowThresh && !b.edited && b.label !== "picture";
      rect.setAttribute("x", x0);
      rect.setAttribute("y", y0);
      rect.setAttribute("width", x1 - x0);
      rect.setAttribute("height", y1 - y0);
      rect.setAttribute("rx", 3);
      rect.setAttribute("class", `bbox-rect ${b.is_table ? "table" : ""} ${isLow ? "low" : ""} ${i === state.selectedBlock ? "selected" : ""}`);
      rect.addEventListener("click", (ev) => {
        ev.stopPropagation();
        selectBlock(i, true);
      });
      svg.appendChild(rect);
    });
    updateBoxesToggleUI();
  }

  function selectBlock(idx, scrollCard = false) {
    state.selectedBlock = idx;
    document.querySelectorAll(".bbox-rect").forEach((r, i) => r.classList.toggle("selected", i === idx));
    document.querySelectorAll(".block-card").forEach((c, i) => {
      c.classList.toggle("selected", i === idx);
      if (i === idx && scrollCard) c.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }

  function renderBlocks() {
    const list = $("blocks-list");
    list.innerHTML = "";
    const p = state.doc.pages[state.pageIdx];
    const lowThresh = state.cfgData?.config.low_confidence ?? 0.85;
    const labels = I18N[state.lang].labels;
    $("blocks-count").textContent = String(p.blocks.length);

    if (!p.blocks.length) {
      list.innerHTML = `<div class="cmd-empty">${esc(t("no_blocks_yet"))}</div>`;
      return;
    }

    p.blocks.forEach((b, i) => {
      const card = document.createElement("div");
      const isPic = b.label === "picture";
      card.className = "block-card" + (isPic ? " picture-card" : "") + (i === state.selectedBlock ? " selected" : "");
      const opts = Object.entries(labels).map(([k, v]) => `<option value="${k}" ${b.label === k ? "selected" : ""}>${esc(v)}</option>`).join("");
      const isLow = b.confidence != null && b.confidence < lowThresh && !b.edited && !isPic;
      const confHtml = isLow ? `<span class="conf-badge low">${ico("alert-triangle", "ico-xs")}<span>${Math.round(b.confidence * 100)}%</span></span>` : "";
      const canMerge = i + 1 < p.blocks.length && !b.is_table && !isPic && !p.blocks[i + 1].is_table && p.blocks[i + 1].label !== "picture";
      card.innerHTML = `
        <div class="block-head">
          ${isPic ? `<span class="block-pic-ico">${ico("image", "ico-sm")}</span>` : ""}
          <select data-relabel="${i}">${opts}</select>
          ${confHtml}
          <span class="spacer"></span>
          ${b.is_table ? `<button type="button" class="pill-btn" style="height:26px;padding:0 9px;font-size:11.5px" data-copy-tbl="${i}">${ico("copy", "ico-xs")}<span>${esc(t("copy_table"))}</span></button>` : ""}
          <span class="block-actions">
            ${!isPic && !b.is_table ? `<button type="button" class="icon-btn" data-copy-blk="${i}" title="${esc(t("copy_block"))}">${ico("copy", "ico-xs")}</button>` : ""}
            ${canMerge ? `<button type="button" class="icon-btn" data-merge="${i}" title="${esc(t("merge_next"))}">${ico("arrow-down-to-line", "ico-xs")}</button>` : ""}
            <button type="button" class="icon-btn danger" data-del-blk="${i}" title="${esc(t("delete"))}">${ico("trash-2", "ico-xs")}</button>
          </span>
        </div>
        ${b.is_table
          ? `<div class="block-table-wrap">${sanitizeTableHtml(b.html)}</div>`
          : isPic
            ? ""
            : `<textarea class="block-text" data-txt="${i}" dir="auto">${esc(b.text)}</textarea>`}`;

      card.addEventListener("click", () => selectBlock(i, false));
      card.querySelector(`[data-relabel="${i}"]`).addEventListener("change", (ev) => {
        b.label = ev.target.value;
        b.edited = true;
        scheduleSavePage();
        updateWarnBadge();
        renderBboxes();
      });
      const copyBlk = card.querySelector(`[data-copy-blk="${i}"]`);
      if (copyBlk) copyBlk.addEventListener("click", (ev) => {
        ev.stopPropagation();
        navigator.clipboard.writeText(b.text || "");
        toast(t("copied"));
      });
      const del = card.querySelector(`[data-del-blk="${i}"]`);
      if (del) del.addEventListener("click", (ev) => {
        ev.stopPropagation();
        p.blocks.splice(i, 1);
        savePageNow();
        updateWarnBadge();
        renderBlocks();
        renderBboxes();
      });
      const merge = card.querySelector(`[data-merge="${i}"]`);
      if (merge) merge.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const next = p.blocks[i + 1];
        b.html = `${b.html}<br/>${next.html}`;
        b.text = `${b.text}\n${next.text}`;
        b.edited = true;
        p.blocks.splice(i + 1, 1);
        savePageNow();
        updateWarnBadge();
        renderBlocks();
        renderBboxes();
      });
      const cpyTbl = card.querySelector(`[data-copy-tbl="${i}"]`);
      if (cpyTbl) cpyTbl.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const tmp = document.createElement("div"); tmp.innerHTML = sanitizeTableHtml(b.html);
        const rows = [...tmp.querySelectorAll("tr")].map((tr) => [...tr.querySelectorAll("th,td")].map((c) => c.textContent.trim()).join("\t"));
        navigator.clipboard.writeText(rows.join("\n"));
        toast(t("copied"));
      });
      const ta = card.querySelector(`[data-txt="${i}"]`);
      if (ta) {
        const auto = () => { ta.style.height = "auto"; ta.style.height = `${Math.min(520, ta.scrollHeight + 4)}px`; };
        ta.addEventListener("input", () => {
          b.text = ta.value;
          b.html = esc(ta.value).replace(/\n/g, "<br/>");
          b.edited = true;
          auto();
          updateWarnBadge();
          scheduleSavePage();
        });
        requestAnimationFrame(auto);
      }
      card.querySelectorAll("td, th").forEach((cell) => {
        cell.setAttribute("contenteditable", "true");
        cell.addEventListener("input", () => {
          b.html = card.querySelector(".block-table-wrap").innerHTML;
          b.edited = true;
          scheduleSavePage();
        });
      });
      list.appendChild(card);
    });
  }

  function sanitizeTableHtml(html) {
    const tmp = document.createElement("div");
    tmp.innerHTML = html || "";
    tmp.querySelectorAll("script,style,iframe,object,embed").forEach((el) => el.remove());
    return tmp.innerHTML;
  }

  function scheduleSavePage() {
    $("save-status").textContent = t("saving");
    clearTimeout(state.saveTimer);
    state.saveTimer = setTimeout(savePageNow, 650);
  }

  async function savePageNow() {
    if (!state.doc) return;
    const p = state.doc.pages[state.pageIdx];
    await api(`/v1/library/${encodeURIComponent(state.doc.doc_id)}/page/${p.number}/blocks`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ blocks: p.blocks }),
    });
    $("save-status").textContent = `✓ ${t("saved")}`;
  }

  function pollJob(jobId, onTick, onDone) {
    const timer = setInterval(async () => {
      try {
        const j = await api(`/v1/jobs/${jobId}`);
        onTick(j);
        if (j.status === "done") { clearInterval(timer); onDone(j); }
        else if (j.status === "error") { clearInterval(timer); toast(`Error: ${j.error}`, 4000); $("studio-job").hidden = true; }
      } catch (err) {
        clearInterval(timer);
        toast(err.message);
      }
    }, 600);
  }

  async function startRead(opts = {}) {
    if (!state.doc) return;
    const { job_id } = await api(`/v1/library/${encodeURIComponent(state.doc.doc_id)}/read`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(opts),
    });
    const banner = $("studio-job");
    banner.hidden = false;
    $("studio-job-bar").style.width = "6%";
    pollJob(job_id, (j) => {
      $("studio-job-msg").textContent = j.message || "Reading…";
      const pct = j.total ? Math.round((j.done / j.total) * 100) : 10;
      $("studio-job-pct").textContent = `${pct}%`;
      $("studio-job-bar").style.width = `${Math.max(6, pct)}%`;
    }, async () => {
      banner.hidden = true;
      await openDoc(state.doc.doc_id, state.pageIdx);
      toast(t("saved"));
    });
  }

  // ---- Smooth Click-and-Drag Panning on Canvas ----
  function initCanvasPan() {
    const pane = $("canvas-pane");
    let panning = false, startX = 0, startY = 0, scrollL = 0, scrollT = 0;
    pane.addEventListener("pointerdown", (e) => {
      if (state.cropMode || e.button !== 0 || e.target.closest(".bbox-rect")) return;
      if (!pane.classList.contains("pannable")) return;
      panning = true;
      startX = e.clientX;
      startY = e.clientY;
      scrollL = pane.scrollLeft;
      scrollT = pane.scrollTop;
      pane.classList.add("panning");
      pane.setPointerCapture(e.pointerId);
    });
    pane.addEventListener("pointermove", (e) => {
      if (!panning) return;
      pane.scrollLeft = scrollL - (e.clientX - startX);
      pane.scrollTop = scrollT - (e.clientY - startY);
    });
    const endPan = () => {
      if (!panning) return;
      panning = false;
      pane.classList.remove("panning");
    };
    pane.addEventListener("pointerup", endPan);
    pane.addEventListener("pointercancel", endPan);

    if (typeof ResizeObserver !== "undefined") {
      new ResizeObserver(() => {
        if (state.view === "doc") fitOrApplyZoom();
      }).observe(pane);
    }
  }

  // ---- Draggable Split-Pane Resizer ----
  function initSplitResizer() {
    const resizer = $("split-resizer");
    const root = document.documentElement;
    const saved = Number(localStorage.getItem("ocrsa_blocks_w"));
    if (saved >= 280 && saved <= 900) root.style.setProperty("--blocks-w", `${saved}px`);

    let dragging = false, startX = 0, startW = 410;
    resizer.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      dragging = true;
      startX = e.clientX;
      startW = $("blocks-pane").getBoundingClientRect().width;
      resizer.classList.add("dragging");
      resizer.setPointerCapture(e.pointerId);
    });
    resizer.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      // In RTL blocks-pane is on the LEFT edge, so moving RIGHT widens it (+dx).
      // In LTR blocks-pane is on the RIGHT edge, so moving LEFT widens it (-dx).
      const dx = e.clientX - startX;
      const isRtl = document.documentElement.dir === "rtl";
      const next = Math.max(280, Math.min(Math.round(window.innerWidth * 0.62), startW + (isRtl ? dx : -dx)));
      root.style.setProperty("--blocks-w", `${next}px`);
      fitOrApplyZoom();
    });
    const stop = () => {
      if (!dragging) return;
      dragging = false;
      resizer.classList.remove("dragging");
      const w = Math.round($("blocks-pane").getBoundingClientRect().width);
      localStorage.setItem("ocrsa_blocks_w", String(w));
    };
    resizer.addEventListener("pointerup", stop);
    resizer.addEventListener("pointercancel", stop);
    resizer.addEventListener("dblclick", () => {
      root.style.setProperty("--blocks-w", "410px");
      localStorage.removeItem("ocrsa_blocks_w");
      fitOrApplyZoom();
    });
  }

  // ---- Crop Area ----
  function initCrop() {
    const overlay = $("crop-overlay");
    let start = null, rectEl = null;
    overlay.addEventListener("mousedown", (e) => {
      const r = overlay.getBoundingClientRect();
      start = { x: e.clientX - r.left, y: e.clientY - r.top };
      rectEl = document.createElement("div");
      rectEl.className = "crop-rect";
      overlay.innerHTML = "";
      overlay.appendChild(rectEl);
    });
    overlay.addEventListener("mousemove", (e) => {
      if (!start || !rectEl) return;
      const r = overlay.getBoundingClientRect();
      const x = Math.max(0, Math.min(r.width, e.clientX - r.left));
      const y = Math.max(0, Math.min(r.height, e.clientY - r.top));
      rectEl.style.left = `${Math.min(start.x, x)}px`;
      rectEl.style.top = `${Math.min(start.y, y)}px`;
      rectEl.style.width = `${Math.abs(x - start.x)}px`;
      rectEl.style.height = `${Math.abs(y - start.y)}px`;
    });
    overlay.addEventListener("mouseup", (e) => {
      if (!start || !rectEl) return;
      const r = overlay.getBoundingClientRect();
      const p = state.doc.pages[state.pageIdx];
      const sx = p.width / r.width, sy = p.height / r.height;
      const x = Math.max(0, Math.min(r.width, e.clientX - r.left));
      const y = Math.max(0, Math.min(r.height, e.clientY - r.top));
      const x0 = Math.min(start.x, x) * sx, y0 = Math.min(start.y, y) * sy;
      const x1 = Math.max(start.x, x) * sx, y1 = Math.max(start.y, y) * sy;
      start = null; rectEl = null;
      overlay.innerHTML = ""; overlay.hidden = true;
      state.cropMode = false;
      $("crop-banner").hidden = true;
      $("btn-crop-toggle").classList.remove("active");
      fitOrApplyZoom();
      if (x1 - x0 > 12 && y1 - y0 > 12) startRead({ page: p.number, crop: [x0, y0, x1, y1] });
    });
  }

  // ---- Search & Ask ----
  function commonFolderForScope() {
    if (!state.scopeDocIds.length) return state.folder || null;
    const folders = new Set(state.scopeDocIds.map((id) => state.docs.find((d) => d.doc_id === id)?.folder || ""));
    if (folders.size === 1) {
      const only = [...folders][0];
      return only || null;
    }
    return null;
  }

  function renderSearchChips() {
    const wrap = $("search-scope-chips");
    wrap.innerHTML = "";
    if (state.scopeDocIds.length) {
      state.scopeDocIds.forEach((id) => {
        const d = state.docs.find((x) => x.doc_id === id);
        if (!d) return;
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "chip-btn chip-doc";
        chip.innerHTML = `${ico("file-text", "ico-xs")}<span>${esc(d.name)}</span>${ico("x", "ico-xs")}`;
        chip.addEventListener("click", () => {
          state.scopeDocIds = state.scopeDocIds.filter((x) => x !== id);
          renderSearchChips();
          if ($("search-input").value.trim()) runSearch();
        });
        wrap.appendChild(chip);
      });
      return;
    }
    ["", ...state.folders.map((f) => f.name)].forEach((name) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip-btn" + (state.folder === name ? " active" : "");
      b.textContent = name || t("all_docs");
      b.addEventListener("click", () => { state.folder = name; renderSearchChips(); runSearch(); });
      wrap.appendChild(b);
    });
  }

  function highlightSnippet(snippet, query) {
    let html = esc(snippet);
    const terms = query.split(/\s+/).map((s) => s.trim()).filter((s) => s.length >= 2);
    terms.forEach((term) => {
      const safe = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      try { html = html.replace(new RegExp(`(${safe})`, "gi"), "<mark>$1</mark>"); } catch (_) {}
    });
    return html;
  }

  async function runSearch() {
    const q = $("search-input").value.trim();
    if (!q) return;
    const scopedSet = state.scopeDocIds.length ? new Set(state.scopeDocIds) : null;
    const data = await api("/v1/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: q, folder: commonFolderForScope(), limit: scopedSet ? 100 : 30 }),
    });
    const hits = scopedSet ? data.hits.filter((h) => scopedSet.has(h.doc_id)) : data.hits;
    $("search-meta").textContent = hits.length ? t("results_n", { n: hits.length }) : t("no_results");
    const box = $("search-results");
    box.innerHTML = "";
    hits.forEach((h) => {
      const el = document.createElement("div");
      el.className = "result-card";
      el.innerHTML = `
        <div class="result-top">
          <span class="result-doc">${ico("file-text", "ico-sm")}<span>${esc(h.doc_name)}</span></span>
          <span class="result-loc">${esc(t("page_word"))} ${h.page}${h.section ? " · " + esc(h.section) : ""}</span>
        </div>
        <p class="result-snippet" dir="auto">${highlightSnippet(h.snippet, q)}</p>`;
      el.addEventListener("click", () => openDoc(h.doc_id, h.page - 1, h.block));
      box.appendChild(el);
    });
  }

  function updateAskScope() {
    const row = $("ask-scope-row");
    row.innerHTML = "";
    if (state.scopeDocIds.length) {
      state.scopeDocIds.forEach((id) => {
        const d = state.docs.find((x) => x.doc_id === id);
        if (!d) return;
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chip-btn chip-doc";
        b.innerHTML = `${ico("file-text", "ico-xs")}<span>${esc(d.name)}</span>${ico("x", "ico-xs")}`;
        b.addEventListener("click", () => {
          state.scopeDocIds = state.scopeDocIds.filter((x) => x !== id);
          updateAskScope();
        });
        row.appendChild(b);
      });
    } else {
      row.innerHTML = `<span class="badge-subtle" id="ask-scope-badge">${esc(state.folder || t("all_docs"))}</span>`;
    }
  }

  async function sendAsk(ev) {
    ev.preventDefault();
    const q = $("ask-input").value.trim();
    if (!q) return;
    $("ask-input").value = "";
    const empty = $("chat-empty");
    if (empty) empty.hidden = true;
    const thread = $("chat-thread");
    thread.insertAdjacentHTML("beforeend", `<div class="msg user">${esc(q)}</div>`);
    const bot = document.createElement("div");
    bot.className = "msg assistant";
    bot.textContent = "…";
    thread.appendChild(bot);
    thread.scrollTop = thread.scrollHeight;
    try {
      const res = await api("/v1/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q, folder: commonFolderForScope() }),
      });
      const sources = res.sources || [];
      let html = esc(res.answer).replace(/\[(\d+)\]/g, (_, n) => `<span class="cite-pill" data-cite="${n}">[${n}]</span>`).replace(/\n/g, "<br/>");
      if (sources.length) {
        html += `<div class="sources-row">` + sources.map((s) => `<span class="cite-pill" data-cite="${s.n}">[${s.n}] ${esc(s.document)} · p${s.page}</span>`).join("") + `</div>`;
      }
      bot.innerHTML = html;
      bot.querySelectorAll("[data-cite]").forEach((el) => {
        const s = sources.find((x) => String(x.n) === el.dataset.cite);
        if (s) el.addEventListener("click", () => openDoc(s.doc_id, s.page - 1));
      });
      $("btn-new-chat").hidden = false;
    } catch (err) {
      bot.textContent = `Error: ${err.message}`;
    }
    thread.scrollTop = thread.scrollHeight;
  }

  // ---- Ctrl+K Quick Command / Spotlight Modal ----
  function openCmd() {
    closeDropdowns();
    closePopover();
    state.cmdOpen = true;
    state.cmdHits = [];
    state.cmdActive = 0;
    $("cmd-backdrop").hidden = false;
    $("cmd-input").value = "";
    renderCmdResults();
    setTimeout(() => $("cmd-input").focus(), 20);
  }

  function closeCmd() {
    state.cmdOpen = false;
    $("cmd-backdrop").hidden = true;
    clearTimeout(state.cmdSearchTimer);
  }

  function renderCmdResults() {
    const q = ($("cmd-input").value || "").trim();
    const ql = q.toLowerCase();
    const container = $("cmd-results");
    container.innerHTML = "";
    state.cmdItems = [];

    const pushGroup = (label, items) => {
      if (!items.length) return;
      const gl = document.createElement("div");
      gl.className = "cmd-group-label";
      gl.textContent = label;
      container.appendChild(gl);
      items.forEach((it) => {
        const idx = state.cmdItems.length;
        state.cmdItems.push(it);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "cmd-item" + (idx === state.cmdActive ? " active" : "");
        btn.innerHTML = `
          ${ico(it.icon, "ico-md")}
          <span class="cmd-item-body">
            <span class="cmd-item-title">${esc(it.title)}</span>
            ${it.sub ? `<span class="cmd-item-sub">${esc(it.sub)}</span>` : ""}
          </span>
          ${it.meta ? `<span class="cmd-item-meta">${esc(it.meta)}</span>` : ""}`;
        btn.addEventListener("mouseenter", () => {
          state.cmdActive = idx;
          container.querySelectorAll(".cmd-item").forEach((el, i) => el.classList.toggle("active", i === idx));
        });
        btn.addEventListener("click", () => {
          closeCmd();
          it.run();
        });
        container.appendChild(btn);
      });
    };

    const docMatches = state.docs
      .filter((d) => !ql || d.name.toLowerCase().includes(ql) || (d.folder || "").toLowerCase().includes(ql))
      .slice(0, q ? 6 : 5)
      .map((d) => ({
        icon: "file-text",
        title: d.name,
        sub: d.folder || t("all_docs"),
        meta: `${d.pages_done}/${d.pages}`,
        run: () => openDoc(d.doc_id, 0),
      }));

    const actionItems = [];
    if (q) {
      actionItems.push({
        icon: "search",
        title: t("cmd_search_all", { q }),
        sub: t("nav_search"),
        run: () => {
          state.scopeDocIds = [];
          $("search-input").value = q;
          showView("search");
          runSearch();
        },
      });
    }
    const baseActions = [
      { icon: "upload", title: t("upload"), run: () => $("file-input").click() },
      { icon: "layout-grid", title: t("nav_library"), run: () => showView("library") },
      { icon: "search", title: t("nav_search"), run: () => showView("search") },
      { icon: "message-square", title: t("nav_ask"), run: () => showView("ask") },
      { icon: "settings", title: t("nav_settings"), run: () => showView("settings") },
      { icon: state.theme === "dark" ? "sun" : "moon", title: t("cmd_toggle_theme"), run: () => $("btn-theme").click() },
      { icon: "globe", title: t("cmd_toggle_lang"), run: () => $("btn-lang").click() },
    ].filter((a) => !ql || a.title.toLowerCase().includes(ql));

    const hitItems = state.cmdHits.slice(0, 5).map((h) => ({
      icon: "corner-down-left",
      title: h.doc_name,
      sub: h.snippet,
      meta: `${t("page_word")} ${h.page}`,
      run: () => openDoc(h.doc_id, h.page - 1, h.block),
    }));

    if (q) {
      pushGroup(t("cmd_group_actions"), actionItems);
      pushGroup(t("cmd_group_docs"), docMatches);
      pushGroup(t("cmd_group_hits"), hitItems);
      if (baseActions.length) pushGroup(t("tools"), baseActions);
    } else {
      pushGroup(t("cmd_group_docs"), docMatches);
      pushGroup(t("cmd_group_actions"), baseActions);
    }

    if (!state.cmdItems.length) {
      container.innerHTML = `<div class="cmd-empty">${esc(t("cmd_empty"))}</div>`;
    }
    if (state.cmdActive >= state.cmdItems.length) state.cmdActive = 0;
  }

  // ---- Wire Events ----
  document.querySelectorAll(".nav-item").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));
  $("btn-upload-trigger").addEventListener("click", () => $("file-input").click());
  $("btn-empty-upload").addEventListener("click", () => $("file-input").click());
  $("file-input").addEventListener("change", (e) => { uploadFiles(e.target.files); e.target.value = ""; });
  $("btn-cmd-trigger").addEventListener("click", openCmd);
  $("cmd-backdrop").addEventListener("click", (e) => { if (e.target === $("cmd-backdrop")) closeCmd(); });
  $("cmd-input").addEventListener("input", () => {
    state.cmdActive = 0;
    renderCmdResults();
    clearTimeout(state.cmdSearchTimer);
    const q = $("cmd-input").value.trim();
    if (q.length < 2) { state.cmdHits = []; return; }
    state.cmdSearchTimer = setTimeout(async () => {
      try {
        const res = await api("/v1/search", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: q, limit: 6 }),
        });
        if ($("cmd-input").value.trim() === q && state.cmdOpen) {
          state.cmdHits = res.hits || [];
          renderCmdResults();
        }
      } catch (_) {}
    }, 220);
  });
  $("cmd-input").addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (state.cmdItems.length) state.cmdActive = (state.cmdActive + 1) % state.cmdItems.length;
      renderCmdResults();
      const act = $("cmd-results").querySelector(".cmd-item.active");
      if (act) act.scrollIntoView({ block: "nearest" });
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (state.cmdItems.length) state.cmdActive = (state.cmdActive - 1 + state.cmdItems.length) % state.cmdItems.length;
      renderCmdResults();
      const act = $("cmd-results").querySelector(".cmd-item.active");
      if (act) act.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      e.preventDefault();
      const it = state.cmdItems[state.cmdActive];
      if (it) { closeCmd(); it.run(); }
    } else if (e.key === "Escape") {
      closeCmd();
    }
  });

  // Library controls
  $("lib-filter").addEventListener("input", renderLibrary);
  document.querySelectorAll("#lib-status-pills .filter-pill").forEach((b) => {
    b.addEventListener("click", () => {
      state.statusFilter = b.dataset.filter;
      renderLibrary();
    });
  });
  $("btn-select-all").addEventListener("click", () => {
    const shown = filteredDocs();
    const allSelected = shown.length > 0 && shown.every((d) => state.selectedDocs.has(d.doc_id));
    if (allSelected) shown.forEach((d) => state.selectedDocs.delete(d.doc_id));
    else shown.forEach((d) => state.selectedDocs.add(d.doc_id));
    renderLibrary();
  });
  $("btn-sel-clear").addEventListener("click", () => { state.selectedDocs.clear(); renderLibrary(); });
  $("btn-sel-search").addEventListener("click", () => {
    state.scopeDocIds = [...state.selectedDocs];
    showView("search");
  });
  $("btn-sel-ask").addEventListener("click", () => {
    state.scopeDocIds = [...state.selectedDocs];
    showView("ask");
  });
  $("btn-sel-move").addEventListener("click", (e) => {
    e.stopPropagation();
    const menu = $("sel-move-menu");
    if (!menu.hidden) { menu.hidden = true; return; }
    menu.innerHTML = `<button type="button" data-mv="">${ico("files", "ico-sm")}<span>${esc(t("no_folder"))}</span></button>`
      + state.folders.map((f) => `<button type="button" data-mv="${esc(f.name)}">${ico("folder", "ico-sm")}<span>${esc(f.name)}</span></button>`).join("");
    menu.hidden = false;
    menu.querySelectorAll("[data-mv]").forEach((btn) => {
      btn.addEventListener("click", () => {
        menu.hidden = true;
        moveDocsToFolder([...state.selectedDocs], btn.dataset.mv);
      });
    });
  });
  $("sel-move-menu").addEventListener("click", (e) => e.stopPropagation());

  $("btn-new-folder").addEventListener("click", createFolder);
  $("btn-read-unread").addEventListener("click", async () => {
    const unread = filteredDocs().filter((d) => !d.done);
    if (!unread.length) return;
    await openDoc(unread[0].doc_id, 0);
    startRead({ redo: false });
  });

  $("btn-theme").addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    applyLangAndTheme();
    if (state.cfgData) api("/v1/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ui_theme: state.theme }) });
  });
  $("btn-lang").addEventListener("click", () => {
    state.lang = state.lang === "ar" ? "en" : "ar";
    applyLangAndTheme();
    if (state.cfgData) api("/v1/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ui_lang: state.lang }) });
  });

  // Studio controls
  $("btn-doc-back").addEventListener("click", () => showView("library"));
  const stepPage = (delta) => {
    if (!state.doc) return;
    const next = state.pageIdx + delta;
    if (next < 0 || next >= state.doc.pages.length) return;
    state.pageIdx = next;
    state.selectedBlock = -1;
    renderThumbs();
    renderStudioPage();
  };
  $("btn-page-prev").addEventListener("click", () => stepPage(-1));
  $("btn-page-next").addEventListener("click", () => stepPage(1));
  $("btn-zoom-in").addEventListener("click", () => { state.zoom = Math.min(5, state.zoom * 1.2); fitOrApplyZoom(); });
  $("btn-zoom-out").addEventListener("click", () => { state.zoom = Math.max(0.35, state.zoom / 1.2); fitOrApplyZoom(); });
  $("btn-zoom-fit").addEventListener("click", () => { state.zoom = 1; fitOrApplyZoom(); });
  $("btn-zoom-reset").addEventListener("click", () => { state.zoom = 1; fitOrApplyZoom(); });
  $("btn-zoom-fit-width").addEventListener("click", () => {
    const pane = $("canvas-pane"), img = $("page-img");
    if (!img.naturalWidth || !img.naturalHeight) return;
    const availW = Math.max(160, pane.clientWidth - 40);
    const availH = Math.max(160, pane.clientHeight - 40);
    const fitScale = Math.min(availW / img.naturalWidth, availH / img.naturalHeight);
    state.zoom = Math.max(0.4, (availW / img.naturalWidth) / fitScale);
    fitOrApplyZoom();
    $("tools-menu").hidden = true;
  });
  $("btn-zoom-actual").addEventListener("click", () => {
    if (state.fitScale > 0) state.zoom = Math.max(0.2, Math.min(5, 1 / state.fitScale));
    fitOrApplyZoom();
    $("tools-menu").hidden = true;
  });
  $("btn-boxes-toggle").addEventListener("click", () => {
    state.showBoxes = !state.showBoxes;
    updateBoxesToggleUI();
  });
  $("warn-badge").addEventListener("click", () => {
    if (!state.doc) return;
    const p = state.doc.pages[state.pageIdx];
    const lowThresh = state.cfgData?.config.low_confidence ?? 0.85;
    const lows = p.blocks.map((b, i) => (b.confidence != null && b.confidence < lowThresh && !b.edited && b.label !== "picture" ? i : -1)).filter((i) => i >= 0);
    if (!lows.length) return;
    const nextIdx = lows.find((i) => i > state.selectedBlock) ?? lows[0];
    selectBlock(nextIdx, true);
  });

  window.addEventListener("resize", () => { if (state.view === "doc") fitOrApplyZoom(); });
  $("canvas-pane").addEventListener("wheel", (e) => {
    if (!e.ctrlKey || state.view !== "doc") return;
    e.preventDefault();
    state.zoom = Math.max(0.35, Math.min(5, state.zoom * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
    fitOrApplyZoom();
  }, { passive: false });

  $("btn-rot-left").addEventListener("click", async () => {
    $("tools-menu").hidden = true;
    await api(`/v1/library/${encodeURIComponent(state.doc.doc_id)}/page/${state.pageIdx + 1}/rotate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ clockwise: false }) });
    openDoc(state.doc.doc_id, state.pageIdx);
  });
  $("btn-rot-right").addEventListener("click", async () => {
    $("tools-menu").hidden = true;
    await api(`/v1/library/${encodeURIComponent(state.doc.doc_id)}/page/${state.pageIdx + 1}/rotate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ clockwise: true }) });
    openDoc(state.doc.doc_id, state.pageIdx);
  });
  $("btn-deskew").addEventListener("click", async () => {
    $("tools-menu").hidden = true;
    const res = await api(`/v1/library/${encodeURIComponent(state.doc.doc_id)}/page/${state.pageIdx + 1}/deskew`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    toast(res.angle ? t("deskew_done", { a: res.angle }) : t("deskew_none"));
    if (res.angle) openDoc(state.doc.doc_id, state.pageIdx);
  });
  $("btn-copy-page").addEventListener("click", () => {
    $("tools-menu").hidden = true;
    if (!state.doc) return;
    const p = state.doc.pages[state.pageIdx];
    const txt = p.blocks.filter((b) => b.label !== "picture").map((b) => b.text).filter(Boolean).join("\n\n");
    navigator.clipboard.writeText(txt);
    toast(t("copied"));
  });
  $("btn-copy-all").addEventListener("click", () => {
    $("tools-menu").hidden = true;
    if (!state.doc) return;
    const txt = state.doc.pages.map((p) => p.blocks.filter((b) => b.label !== "picture").map((b) => b.text).filter(Boolean).join("\n\n")).filter(Boolean).join("\n\n---\n\n");
    navigator.clipboard.writeText(txt);
    toast(t("copied"));
  });
  $("btn-read-doc").addEventListener("click", () => startRead({ redo: !!state.doc?.done }));
  $("btn-reread-page").addEventListener("click", () => { $("tools-menu").hidden = true; startRead({ page: state.pageIdx + 1, redo: true }); });
  const setCropMode = (on) => {
    state.cropMode = on;
    $("crop-overlay").hidden = !on;
    $("crop-banner").hidden = !on;
    $("btn-crop-toggle").classList.toggle("active", on);
    fitOrApplyZoom();
  };
  $("btn-crop-toggle").addEventListener("click", () => { $("tools-menu").hidden = true; setCropMode(!state.cropMode); });
  $("btn-crop-cancel").addEventListener("click", () => setCropMode(false));
  $("btn-ask-this").addEventListener("click", () => {
    $("tools-menu").hidden = true;
    if (state.doc) state.scopeDocIds = [state.doc.doc_id];
    showView("ask");
  });
  $("btn-add-block").addEventListener("click", () => {
    if (!state.doc) return;
    const p = state.doc.pages[state.pageIdx];
    p.blocks.push({ label: "text", bbox: [0, 0, p.width, p.height], html: "", text: "", confidence: null, edited: true, is_table: false });
    savePageNow();
    renderBlocks();
  });

  // Dropdowns
  $("btn-tools-menu").addEventListener("click", (e) => {
    e.stopPropagation();
    closePopover();
    $("export-menu").hidden = true;
    $("tools-menu").hidden = !$("tools-menu").hidden;
  });
  $("tools-menu").addEventListener("click", (e) => e.stopPropagation());
  $("btn-export-menu").addEventListener("click", (e) => {
    e.stopPropagation();
    closePopover();
    $("tools-menu").hidden = true;
    $("export-menu").hidden = !$("export-menu").hidden;
  });
  $("export-menu").addEventListener("click", (e) => e.stopPropagation());
  document.addEventListener("click", () => {
    closeDropdowns();
    closePopover();
  });
  $("export-menu").querySelectorAll("[data-fmt]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!state.doc) return;
      const redact = $("chk-redact").checked ? "?redact=1" : "";
      window.location.href = `/v1/library/${encodeURIComponent(state.doc.doc_id)}/download/${btn.dataset.fmt}${redact}`;
      $("export-menu").hidden = true;
    });
  });

  // Find bar (Ctrl+F inside studio)
  const runDocFind = () => {
    const q = $("find-input").value.trim().toLowerCase();
    state.findMatches = [];
    if (q && state.doc) {
      state.doc.pages.forEach((p, pi) => p.blocks.forEach((b, bi) => {
        if (b.label !== "picture" && (b.text || "").toLowerCase().includes(q)) state.findMatches.push([pi, bi]);
      }));
    }
    state.findPos = state.findMatches.length ? 0 : -1;
    $("find-count").textContent = state.findMatches.length ? `1 / ${state.findMatches.length}` : (q ? "0" : "");
    if (state.findPos >= 0) jumpFind();
  };
  const jumpFind = () => {
    const [pi, bi] = state.findMatches[state.findPos];
    $("find-count").textContent = `${state.findPos + 1} / ${state.findMatches.length}`;
    if (pi !== state.pageIdx) { state.pageIdx = pi; renderThumbs(); renderStudioPage(); }
    setTimeout(() => selectBlock(bi, true), 60);
  };
  $("btn-find-toggle").addEventListener("click", () => {
    $("find-bar").hidden = !$("find-bar").hidden;
    if (!$("find-bar").hidden) $("find-input").focus();
  });
  $("find-close").addEventListener("click", () => { $("find-bar").hidden = true; });
  $("find-input").addEventListener("input", runDocFind);
  $("find-next").addEventListener("click", () => { if (state.findMatches.length) { state.findPos = (state.findPos + 1) % state.findMatches.length; jumpFind(); } });
  $("find-prev").addEventListener("click", () => { if (state.findMatches.length) { state.findPos = (state.findPos - 1 + state.findMatches.length) % state.findMatches.length; jumpFind(); } });

  // Global keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    const inInput = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (state.cmdOpen) closeCmd(); else openCmd();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f" && state.view === "doc") {
      e.preventDefault();
      $("find-bar").hidden = false;
      $("find-input").focus();
      $("find-input").select();
      return;
    }
    if (e.key === "Escape") {
      if (state.ceOpen) { closeCustomEngineModal(); return; }
      if (state.cmdOpen) { closeCmd(); return; }
      closeDropdowns();
      closePopover();
      if (state.view === "doc") {
        if (!$("find-bar").hidden) $("find-bar").hidden = true;
        if (state.cropMode) setCropMode(false);
      }
      return;
    }
    if (!inInput && state.view === "doc") {
      if (e.key.toLowerCase() === "b") {
        state.showBoxes = !state.showBoxes;
        updateBoxesToggleUI();
      } else if (e.key === "PageDown") {
        e.preventDefault();
        stepPage(1);
      } else if (e.key === "PageUp") {
        e.preventDefault();
        stepPage(-1);
      }
    }
  });

  // Search, Ask, Settings events
  $("search-form").addEventListener("submit", (e) => { e.preventDefault(); runSearch(); });
  $("ask-form").addEventListener("submit", sendAsk);
  $("btn-new-chat").addEventListener("click", () => {
    const thread = $("chat-thread");
    thread.querySelectorAll(".msg").forEach((m) => m.remove());
    const empty = $("chat-empty");
    if (empty) empty.hidden = false;
    $("btn-new-chat").hidden = true;
  });
  // Custom OCR model (BYO-OCR) modal
  function setCustomKind(kind) {
    state.ceKind = kind === "gguf" ? "gguf" : "api";
    document.querySelectorAll("[data-ce-kind]").forEach((btn) => {
      const active = btn.dataset.ceKind === state.ceKind;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    $("ce-api-fields").hidden = state.ceKind !== "api";
    $("ce-gguf-fields").hidden = state.ceKind !== "gguf";
    $("ce-error").hidden = true;
  }

  function openCustomEngineModal() {
    state.ceOpen = true;
    $("ce-name").value = "";
    $("ce-url").value = "";
    $("ce-model").value = "";
    $("ce-api-key").value = "";
    $("ce-model-path").value = "";
    $("ce-mmproj-path").value = "";
    $("ce-prompt").value = "";
    $("ce-error").hidden = true;
    setCustomKind("api");
    $("custom-engine-modal").hidden = false;
    setTimeout(() => $("ce-name").focus(), 20);
  }

  function closeCustomEngineModal() {
    state.ceOpen = false;
    $("custom-engine-modal").hidden = true;
  }

  async function saveCustomEngineModal() {
    const errEl = $("ce-error");
    errEl.hidden = true;
    const name = $("ce-name").value.trim();
    const kind = state.ceKind;
    const url = $("ce-url").value.trim();
    const model = $("ce-model").value.trim();
    const api_key = $("ce-api-key").value.trim();
    const model_path = $("ce-model-path").value.trim();
    const mmproj_path = $("ce-mmproj-path").value.trim();
    const prompt = $("ce-prompt").value.trim();

    if (!name) { errEl.textContent = t("custom_err_name"); errEl.hidden = false; $("ce-name").focus(); return; }
    if (kind === "api" && !url) { errEl.textContent = t("custom_err_api"); errEl.hidden = false; $("ce-url").focus(); return; }
    if (kind === "gguf" && (!model_path || !mmproj_path)) { errEl.textContent = t("custom_err_gguf"); errEl.hidden = false; return; }

    const saveBtn = $("btn-custom-save");
    saveBtn.disabled = true;
    try {
      const res = await api("/v1/custom-engines", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, kind, url, model, api_key, model_path, mmproj_path, prompt }),
      });
      const newId = res.engine?.id;
      if (state.cfgData) {
        if (res.ui_engines) state.cfgData.ui_engines = res.ui_engines;
        if (newId) {
          state.cfgData.config.engine = newId;
          await api("/v1/config", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ engine: newId }),
          });
        }
      }
      closeCustomEngineModal();
      renderSettings();
      renderSidebarStatus();
      toast(t("custom_added"));
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    } finally {
      saveBtn.disabled = false;
    }
  }

  $("btn-add-custom-engine").addEventListener("click", openCustomEngineModal);
  $("btn-custom-close").addEventListener("click", closeCustomEngineModal);
  $("btn-custom-cancel").addEventListener("click", closeCustomEngineModal);
  $("btn-custom-save").addEventListener("click", saveCustomEngineModal);
  $("custom-engine-modal").addEventListener("click", (e) => {
    if (e.target === $("custom-engine-modal")) closeCustomEngineModal();
  });
  document.querySelectorAll("[data-ce-kind]").forEach((btn) => {
    btn.addEventListener("click", () => setCustomKind(btn.dataset.ceKind));
  });

  $("btn-ask-settings").addEventListener("click", () => showView("settings"));
  $("cfg-llm-mode").addEventListener("change", toggleLlmMode);
  $("btn-save-settings").addEventListener("click", () => saveSettings());
  $("btn-copy-mcp").addEventListener("click", () => {
    navigator.clipboard.writeText($("mcp-json").textContent);
    toast(t("copied"));
  });

  // Whole-window Drag & Drop
  let dragDepth = 0;
  window.addEventListener("dragenter", (e) => {
    if (!e.dataTransfer?.types?.includes("Files")) return;
    e.preventDefault();
    dragDepth++;
    $("drop-overlay").hidden = false;
  });
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) $("drop-overlay").hidden = true;
  });
  window.addEventListener("drop", (e) => {
    e.preventDefault();
    dragDepth = 0;
    $("drop-overlay").hidden = true;
    if (e.dataTransfer?.files?.length) uploadFiles(e.dataTransfer.files);
  });

  initCrop();
  initCanvasPan();
  initSplitResizer();
  applyLangAndTheme();
  Promise.all([loadConfig(), loadLibrary()]).catch((err) => toast(err.message));
})();
