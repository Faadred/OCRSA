"""Settings: clean elevated scrollable dialog with built-in & custom BYO-OCR engine choices."""

from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import data_dir, mcp_command
from ..config import Config
from ..engines import DEFAULT_ENGINE, get_engine, ui_engines
from ..engines.custom import CustomEngineSpec, delete_custom_engine, save_custom_engine
from ..hardware import detect_hardware
from . import theme
from .i18n import engine_title, t


class AddCustomEngineDialog(QDialog):
    """Modal dialog to add a Bring-Your-Own OCR model (external Vision API or local GGUF)."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.saved_spec: CustomEngineSpec | None = None
        self.setWindowTitle(t("custom_engine_title"))
        self.setMinimumWidth(540)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        badge = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(40, 40)
        badge.setPixmap(theme.icon("plus", theme.ACCENT, 20).pixmap(20, 20))
        badge.setStyleSheet(
            "background: rgba(43,179,163,0.14); border: 1px solid rgba(43,179,163,0.35); border-radius: 10px;"
        )
        title_lbl = QLabel(t("custom_engine_title"))
        title_lbl.setStyleSheet("font-size: 14pt; font-weight: 700;")
        hdr.addWidget(badge)
        hdr.addWidget(title_lbl, 1)
        root.addLayout(hdr)
        root.addWidget(QFrame(objectName="hsep"))

        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Qwen2.5-VL (Ollama)")
        form.addRow(t("custom_engine_name"), self.name_edit)

        self.kind_combo = QComboBox()
        self.kind_combo.addItem(t("custom_kind_api"), "api")
        self.kind_combo.addItem(t("custom_kind_gguf"), "gguf")
        form.addRow(t("custom_engine_kind"), self.kind_combo)
        root.addLayout(form)

        # Stacked fields for API vs GGUF
        self.stack = QStackedWidget()

        api_page = QWidget()
        af = QFormLayout(api_page)
        af.setContentsMargins(0, 4, 0, 0)
        af.setSpacing(10)
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("http://localhost:11434/v1")
        self.url_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText("qwen2.5vl:7b")
        self.model_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("sk-...")
        self.key_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        af.addRow(t("custom_api_url"), self.url_edit)
        af.addRow(t("custom_api_model"), self.model_edit)
        af.addRow(t("custom_api_key"), self.key_edit)
        self.stack.addWidget(api_page)

        gguf_page = QWidget()
        gf = QFormLayout(gguf_page)
        gf.setContentsMargins(0, 4, 0, 0)
        gf.setSpacing(10)
        self.model_path_edit = QLineEdit()
        self.model_path_edit.setPlaceholderText("C:\\models\\model.gguf")
        self.model_path_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        btn_model = QPushButton(t("browse"), clicked=lambda: self._browse(self.model_path_edit))
        btn_model.setIcon(theme.icon("folder", theme.TEXT, 15))
        btn_model.setIconSize(QSize(15, 15))
        mp_row = QHBoxLayout()
        mp_row.setSpacing(6)
        mp_row.addWidget(self.model_path_edit, 1)
        mp_row.addWidget(btn_model)

        self.mmproj_path_edit = QLineEdit()
        self.mmproj_path_edit.setPlaceholderText("C:\\models\\mmproj.gguf")
        self.mmproj_path_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        btn_mmproj = QPushButton(t("browse"), clicked=lambda: self._browse(self.mmproj_path_edit))
        btn_mmproj.setIcon(theme.icon("folder", theme.TEXT, 15))
        btn_mmproj.setIconSize(QSize(15, 15))
        mm_row = QHBoxLayout()
        mm_row.setSpacing(6)
        mm_row.addWidget(self.mmproj_path_edit, 1)
        mm_row.addWidget(btn_mmproj)

        gf.addRow(t("custom_model_path"), mp_row)
        gf.addRow(t("custom_mmproj_path"), mm_row)
        self.stack.addWidget(gguf_page)

        root.addWidget(self.stack)
        self.kind_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)

        prompt_lbl = QLabel(t("custom_prompt"), objectName="muted")
        self.prompt_edit = QTextEdit()
        self.prompt_edit.setFixedHeight(84)
        self.prompt_edit.setStyleSheet(
            f"QTextEdit {{ background: {theme.SURFACE_2}; color: {theme.TEXT}; "
            f"border: 1px solid {theme.LINE}; border-radius: 7px; padding: 6px 8px; }}"
            f"QTextEdit:focus {{ border-color: {theme.ACCENT}; }}"
        )
        root.addWidget(prompt_lbl)
        root.addWidget(self.prompt_edit)

        self.err_label = QLabel(wordWrap=True)
        self.err_label.setStyleSheet("color: #f87171; font-size: 9.5pt; font-weight: 500;")
        self.err_label.hide()
        root.addWidget(self.err_label)

        buttons = QDialogButtonBox()
        save_btn = buttons.addButton(t("save"), QDialogButtonBox.ButtonRole.AcceptRole)
        save_btn.setObjectName("primary")
        save_btn.setIcon(theme.icon("check", theme.ACCENT_INK, 16))
        save_btn.setIconSize(QSize(16, 16))
        buttons.addButton(t("cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _browse(self, target: QLineEdit) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("browse"),
            str(Path(target.text()).parent) if target.text().strip() else "",
            "GGUF models (*.gguf);;All files (*)",
        )
        if path:
            target.setText(path)

    def _save(self) -> None:
        kind = self.kind_combo.currentData() or "api"
        spec = CustomEngineSpec(
            name=self.name_edit.text().strip(),
            kind=kind,
            url=self.url_edit.text().strip() if kind == "api" else "",
            model=self.model_edit.text().strip() if kind == "api" else "",
            api_key=self.key_edit.text().strip() if kind == "api" else "",
            model_path=self.model_path_edit.text().strip() if kind == "gguf" else "",
            mmproj_path=self.mmproj_path_edit.text().strip() if kind == "gguf" else "",
            prompt=self.prompt_edit.toPlainText().strip(),
        )
        try:
            self.saved_spec = save_custom_engine(spec)
        except ValueError as e:
            self.err_label.setText(str(e))
            self.err_label.show()
            return
        self.accept()


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None, cfg: Config, open_llm=None, busy: bool = False):
        super().__init__(parent)
        self.cfg, self.open_llm, self._busy = cfg, open_llm, busy
        self.setWindowTitle(t("settings_title"))
        self.setMinimumWidth(700)
        screen = QGuiApplication.primaryScreen()
        max_h = int(screen.availableGeometry().height() * 0.86) if screen else 780
        self.setMaximumHeight(max_h)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        # ---- Clean dialog header with Lucide settings icon
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        badge = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(42, 42)
        badge.setPixmap(theme.icon("settings", theme.ACCENT, 22).pixmap(22, 22))
        badge.setStyleSheet(
            "background: rgba(43,179,163,0.14); border: 1px solid rgba(43,179,163,0.35);border-radius: 10px;"
        )
        hdr_col = QVBoxLayout()
        hdr_col.setSpacing(2)
        hdr_title = QLabel(t("settings_title"))
        hdr_title.setStyleSheet("font-size: 16pt; font-weight: 700;")
        hdr_sub = QLabel(t("settings_subtitle"), objectName="muted")
        hdr_sub.setStyleSheet("font-size: 9.5pt;")
        hdr_col.addWidget(hdr_title)
        hdr_col.addWidget(hdr_sub)
        hdr.addWidget(badge)
        hdr.addLayout(hdr_col, 1)
        root.addLayout(hdr)
        root.addWidget(QFrame(objectName="hsep"))

        scroll = QScrollArea(objectName="settings_scroll")
        scroll.setWidgetResizable(True)
        body = QWidget(objectName="settings_body")
        scroll.viewport().setObjectName("settings_body")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(2, 2, 6, 4)
        lay.setSpacing(14)

        # ---- reading engine (built-in picks + BYO custom OCR models)
        box = QGroupBox(t("settings_engine"))
        v = QVBoxLayout(box)
        v.setSpacing(8)
        self.engine_buttons: dict[str, QRadioButton] = {}
        self._engine_group = QButtonGroup(self)
        self._engine_list_lay = QVBoxLayout()
        self._engine_list_lay.setSpacing(8)
        v.addLayout(self._engine_list_lay)

        add_row = QHBoxLayout()
        self.btn_add_custom = QPushButton(" " + t("add_custom_engine"), clicked=self._add_custom_engine)
        self.btn_add_custom.setIcon(theme.icon("plus", theme.ACCENT, 16))
        self.btn_add_custom.setIconSize(QSize(16, 16))
        self.btn_add_custom.setEnabled(not busy)
        self.btn_add_custom.setCursor(Qt.CursorShape.PointingHandCursor)
        add_row.addWidget(self.btn_add_custom)
        add_row.addStretch(1)
        v.addLayout(add_row)

        if busy:
            v.addWidget(QLabel(t("settings_busy"), objectName="muted", wordWrap=True))
        lay.addWidget(box)
        self._rebuild_engine_list(cfg.engine)

        # ---- checking
        check = QGroupBox(t("settings_check"))
        f = QFormLayout(check)
        f.setSpacing(8)
        self.marks = QCheckBox(t("settings_marks"), checked=cfg.check_marks)
        self.marks.setStyleSheet("font-weight: 500;")
        f.addRow(self.marks)
        tip_m = QLabel(t("settings_marks_tip"), objectName="muted", wordWrap=True)
        tip_m.setStyleSheet("font-weight: 400; font-size: 9pt;")
        f.addRow("", tip_m)
        self.low_conf = QSpinBox(minimum=50, maximum=99, suffix=" %", value=round(cfg.low_confidence * 100))
        self.low_conf.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.low_conf.setMaximumWidth(120)
        f.addRow(t("settings_low_conf"), self.low_conf)
        tip_lc = QLabel(t("settings_low_conf_tip"), objectName="muted", wordWrap=True)
        tip_lc.setStyleSheet("font-weight: 400; font-size: 9pt;")
        f.addRow("", tip_lc)
        self.low_conf.setEnabled(cfg.check_marks)
        self.marks.toggled.connect(self.low_conf.setEnabled)
        lay.addWidget(check)

        # ---- search by meaning
        from ..embed import SIZE_MB, model_path

        meaning = QGroupBox(t("meaning_title"))
        mv = QVBoxLayout(meaning)
        mv.setSpacing(6)
        self.meaning = QCheckBox(t("meaning_switch"), checked=cfg.meaning_search)
        self.meaning.setStyleSheet("font-weight: 500;")
        mv.addWidget(self.meaning)
        have = model_path() is not None
        m_lbl = QLabel(
            t("meaning_have") if have else t("meaning_missing", mb=SIZE_MB),
            objectName="muted",
            wordWrap=True,
        )
        m_lbl.setStyleSheet("font-weight: 400; font-size: 9pt;")
        mv.addWidget(m_lbl)
        lay.addWidget(meaning)

        # ---- ask (optional BYO)
        ask = QGroupBox(t("ask_title"))
        h = QHBoxLayout(ask)
        self.llm_label = QLabel(objectName="muted", wordWrap=True)
        self.llm_label.setStyleSheet("font-weight: 400;")
        btn_llm = QPushButton(" " + t("llm_settings"), clicked=self._llm)
        btn_llm.setIcon(theme.icon("ask", theme.TEXT, 16))
        btn_llm.setIconSize(QSize(16, 16))
        h.addWidget(self.llm_label, 1)
        h.addWidget(btn_llm)
        lay.addWidget(ask)
        self._update_llm_label()

        # ---- advanced
        self.show_adv = QCheckBox(t("show_advanced"))
        lay.addWidget(self.show_adv)
        self.adv = QGroupBox()
        fa = QFormLayout(self.adv)
        fa.setSpacing(8)
        data = QHBoxLayout()
        data.addWidget(QLabel(str(data_dir()), objectName="muted"), 1)
        b_data = QPushButton(" " + t("open_folder"), clicked=lambda: _open(data_dir()))
        b_data.setIcon(theme.icon("folder", theme.TEXT, 16))
        b_data.setIconSize(QSize(16, 16))
        data.addWidget(b_data)
        fa.addRow(t("settings_data"), data)
        logs = QHBoxLayout()
        logs.addWidget(QLabel(str(data_dir() / "logs"), objectName="muted"), 1)
        b_logs = QPushButton(" " + t("open_folder"), clicked=lambda: _open(data_dir() / "logs"))
        b_logs.setIcon(theme.icon("folder", theme.TEXT, 16))
        b_logs.setIconSize(QSize(16, 16))
        logs.addWidget(b_logs)
        fa.addRow(t("settings_logs"), logs)
        fa.addRow("", QLabel(t("settings_data_tip"), objectName="muted", wordWrap=True))

        self.hw_mode = QComboBox()
        for value, label_key in (
            ("auto", "hw_auto"),
            ("high", "hw_high"),
            ("medium", "hw_medium"),
            ("lite", "hw_lite"),
            ("cpu", "hw_cpu"),
        ):
            self.hw_mode.addItem(t(label_key), value)
        idx = self.hw_mode.findData(cfg.hardware_mode)
        self.hw_mode.setCurrentIndex(max(idx, 0))
        self.hw_mode.setEnabled(not busy)
        fa.addRow(t("settings_hw"), self.hw_mode)
        fa.addRow("", QLabel(detect_hardware().summary(), objectName="muted", wordWrap=True))

        self.auto_deskew = QCheckBox(t("settings_deskew"), checked=cfg.auto_deskew)
        self.auto_deskew.setEnabled(not busy)
        fa.addRow(self.auto_deskew)

        mcp_row = QHBoxLayout()
        self.mcp_preview = QLineEdit(readOnly=True)
        cmd, args = mcp_command()
        self.mcp_preview.setText(" ".join([cmd, *args]))
        self.btn_copy_mcp = QPushButton(" " + t("copy_mcp"), clicked=self._copy_mcp)
        self.btn_copy_mcp.setIcon(theme.icon("copy", theme.TEXT, 16))
        self.btn_copy_mcp.setIconSize(QSize(16, 16))
        mcp_row.addWidget(self.mcp_preview, 1)
        mcp_row.addWidget(self.btn_copy_mcp)
        fa.addRow(t("settings_mcp"), mcp_row)
        fa.addRow("", QLabel(t("settings_mcp_tip"), objectName="muted", wordWrap=True))

        dots = get_engine("dots_mocr")
        self.tables = QCheckBox(t("settings_tables"), checked=bool(cfg.table_engine))
        self.tables.setEnabled(not busy)
        if "surya2" in self.engine_buttons:
            fa.addRow(self.tables)
            tip = t("settings_tables_tip") + (
                "" if dots.installed else " " + t("settings_download", mb=dots.files.size_mb)
            )
            fa.addRow("", QLabel(tip, objectName="muted", wordWrap=True))
        lay.addWidget(self.adv)
        self.adv.setVisible(False)
        self.show_adv.toggled.connect(self._toggle_adv)
        lay.addStretch(1)

        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        # Save / Cancel always pinned outside the scroll area.
        buttons = QDialogButtonBox()
        save_btn = buttons.addButton(t("save"), QDialogButtonBox.ButtonRole.AcceptRole)
        save_btn.setObjectName("primary")
        save_btn.setIcon(theme.icon("check", theme.ACCENT_INK, 18))
        save_btn.setIconSize(QSize(18, 18))
        buttons.addButton(t("cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.resize(720, min(780, max_h))

    def _rebuild_engine_list(self, selected_id: str | None = None) -> None:
        while self._engine_list_lay.count():
            item = self._engine_list_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for btn in list(self._engine_group.buttons()):
            self._engine_group.removeButton(btn)
        self.engine_buttons.clear()

        choices = list(ui_engines())
        for candidate in (selected_id, self.cfg.engine):
            if candidate and candidate not in choices:
                try:
                    get_engine(candidate)
                except KeyError:
                    continue
                choices.append(candidate)

        active_id = selected_id if selected_id in choices else (choices[0] if choices else DEFAULT_ENGINE)

        for eid in choices:
            try:
                engine = get_engine(eid)
            except KeyError:
                continue
            is_custom = eid.startswith("custom:")
            row_frame = QFrame()
            row_frame.setObjectName("engine_card_frame")
            row_frame.setStyleSheet(
                f"#engine_card_frame {{ background: {theme.SURFACE_2}; "
                f"border: 1px solid {theme.LINE}; border-radius: 9px; }}"
            )
            rf_lay = QVBoxLayout(row_frame)
            rf_lay.setContentsMargins(12, 10, 12, 10)
            rf_lay.setSpacing(4)

            top_row = QHBoxLayout()
            top_row.setSpacing(8)
            rb = QRadioButton(engine_title(eid))
            rb.setStyleSheet("font-weight: 600; background: transparent; border: none;")
            rb.setChecked(eid == active_id)
            rb.setEnabled(not self._busy)
            self._engine_group.addButton(rb)
            self.engine_buttons[eid] = rb
            top_row.addWidget(rb, 1)

            if is_custom:
                custom_pill = QLabel(t("custom_badge"))
                custom_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
                custom_pill.setStyleSheet(
                    f"QLabel {{ background: rgba(43,179,163,0.14); color: {theme.ACCENT}; "
                    "border: 1px solid rgba(43,179,163,0.35); border-radius: 9px; "
                    "padding: 2px 9px; font-size: 8.5pt; font-weight: 600; }}"
                )
                top_row.addWidget(custom_pill)

            size_mb = getattr(getattr(engine, "files", None), "size_mb", 0)
            if engine.installed:
                status_text = t("settings_installed")
                status_obj = "status_pill_done"
            elif is_custom:
                status_text = "—"
                status_obj = "status_pill_unread"
            else:
                status_text = t("settings_download", mb=size_mb)
                status_obj = "status_pill_unread"
            status_pill = QLabel(status_text)
            status_pill.setObjectName(status_obj)
            top_row.addWidget(status_pill)

            if is_custom:
                del_btn = QPushButton()
                del_btn.setObjectName("del_custom_btn")
                del_btn.setIcon(theme.icon("trash", theme.MUTED, 15))
                del_btn.setIconSize(QSize(15, 15))
                del_btn.setFixedSize(28, 28)
                del_btn.setStyleSheet(
                    "QPushButton#del_custom_btn { background: transparent; border: none; "
                    "border-radius: 6px; padding: 0; min-width: 28px; max-width: 28px; "
                    "min-height: 28px; max-height: 28px; }"
                    "QPushButton#del_custom_btn:hover { background: rgba(248,113,113,0.16); }"
                )
                del_btn.setToolTip(t("remove"))
                del_btn.setEnabled(not self._busy)
                del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                del_btn.clicked.connect(lambda _=False, e=eid: self._delete_custom_engine(e))
                top_row.addWidget(del_btn)

            if is_custom:
                spec = getattr(engine, "spec", None)
                if spec is not None and spec.description:
                    desc = spec.description
                elif spec is not None and spec.kind == "api":
                    desc = f"{spec.model or 'API'} · {spec.url}"
                elif spec is not None and spec.kind == "gguf":
                    desc = Path(spec.model_path).name if spec.model_path else t("custom_kind_gguf")
                else:
                    desc = t("custom_badge")
            else:
                desc = t(f"engine_{eid}")

            note = QLabel(desc, objectName="muted", wordWrap=True)
            note.setStyleSheet("font-weight: 400; font-size: 9.5pt; background: transparent; border: none;")
            note.setContentsMargins(26, 0, 10, 0)
            rf_lay.addLayout(top_row)
            rf_lay.addWidget(note)
            self._engine_list_lay.addWidget(row_frame)

    def _add_custom_engine(self) -> None:
        dlg = AddCustomEngineDialog(self)
        if dlg.exec() and dlg.saved_spec is not None:
            self._rebuild_engine_list(dlg.saved_spec.id)

    def _delete_custom_engine(self, engine_id: str) -> None:
        cur_selected = next((eid for eid, rb in self.engine_buttons.items() if rb.isChecked()), None)
        delete_custom_engine(engine_id)
        if self.cfg.engine == engine_id:
            self.cfg.engine = DEFAULT_ENGINE
            self.cfg.save()
        next_selected = DEFAULT_ENGINE if cur_selected == engine_id else cur_selected
        self._rebuild_engine_list(next_selected)

    def _toggle_adv(self, on: bool) -> None:
        self.adv.setVisible(on)

    def _llm(self) -> None:
        if self.open_llm:
            self.open_llm()
            self._update_llm_label()

    def _update_llm_label(self) -> None:
        c = self.cfg
        if c.llm_mode == "external":
            text = f"{c.llm_model or t('llm_loaded_model')} · {c.llm_url}"
        elif c.llm_gguf:
            text = f"{Path(c.llm_gguf).stem} · {t('llm_builtin_short')}"
        else:
            text = t("llm_none")
        self.llm_label.setText(text)

    def _copy_mcp(self) -> None:
        cmd, args = mcp_command()
        snippet = json.dumps(
            {
                "mcpServers": {
                    "ocrsa": {
                        "command": cmd,
                        "args": args,
                    }
                }
            },
            indent=2,
        )
        QGuiApplication.clipboard().setText(snippet)
        self.btn_copy_mcp.setText(" " + t("copied"))
        QTimer.singleShot(1500, self.btn_copy_mcp, lambda: self.btn_copy_mcp.setText(" " + t("copy_mcp")))

    def _accept(self) -> None:
        for eid, rb in self.engine_buttons.items():
            if rb.isChecked():
                self.cfg.engine = eid
        self.cfg.low_confidence = self.low_conf.value() / 100
        self.cfg.check_marks = self.marks.isChecked()
        self.cfg.meaning_search = self.meaning.isChecked()
        self.cfg.table_engine = "dots_mocr" if self.tables.isChecked() else ""
        self.cfg.hardware_mode = self.hw_mode.currentData() or "auto"
        self.cfg.auto_deskew = self.auto_deskew.isChecked()
        self.cfg.save()
        self.accept()


def _open(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    os.startfile(str(folder))
