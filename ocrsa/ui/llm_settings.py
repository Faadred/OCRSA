"""Settings for "Ask": which local language model answers, and how.

Built-in: OCRSA runs a chat .gguf with its own llama-server (pick a models folder, e.g. LM Studio's, then a
model). External: any OpenAI-compatible server already running (LM Studio, Ollama, llama-server).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..ask import find_models, lmstudio_models_dir, server_models
from ..config import Config
from ..errors import OcrsaError
from .i18n import t


class LLMSettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None, cfg: Config):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle(t("llm_title"))
        self.setMinimumWidth(760)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        intro = QLabel(t("llm_intro"), objectName="muted", wordWrap=True)
        lay.addWidget(intro)

        self.rb_builtin = QRadioButton(t("llm_builtin"))
        self.rb_external = QRadioButton(t("llm_external"))
        group = QButtonGroup(self)
        group.addButton(self.rb_builtin)
        group.addButton(self.rb_external)
        (self.rb_external if cfg.llm_mode == "external" else self.rb_builtin).setChecked(True)

        # ---- built-in
        lay.addWidget(self.rb_builtin)
        self.box_builtin = QGroupBox()
        fb = QFormLayout(self.box_builtin)
        folder_row = QHBoxLayout()
        self.folder = QLineEdit(
            cfg.llm_models_dir or lmstudio_models_dir(), placeholderText=t("llm_folder_hint")
        )
        self.folder.editingFinished.connect(self._scan)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(QPushButton(t("choose_folder"), clicked=self._pick_folder))
        fb.addRow(t("llm_folder"), folder_row)
        model_row = QHBoxLayout()
        self.model_box = QComboBox(placeholderText=t("llm_pick_model"))
        self.model_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.model_box.setMinimumContentsLength(30)
        model_row.addWidget(self.model_box, 1)
        model_row.addWidget(QPushButton(t("llm_pick_file"), clicked=self._pick_file))
        fb.addRow(t("llm_model"), model_row)
        self.models_note = QLabel(objectName="muted", wordWrap=True)
        fb.addRow("", self.models_note)
        self.ctx = QSpinBox(minimum=2048, maximum=262144, singleStep=2048, value=cfg.llm_ctx)
        self.ctx.setToolTip(t("llm_ctx_tip"))
        fb.addRow(t("llm_ctx"), self.ctx)
        self.gpu_layers = QSpinBox(minimum=0, maximum=999, value=cfg.llm_gpu_layers)
        self.gpu_layers.setToolTip(t("llm_gpu_tip"))
        fb.addRow(t("llm_gpu"), self.gpu_layers)
        self.extra = QLineEdit(cfg.llm_extra_args, placeholderText="--flash-attn on -ctk q8_0 -ctv q8_0")
        self.extra.setToolTip(t("llm_extra_tip"))
        fb.addRow(t("llm_extra"), self.extra)
        lay.addWidget(self.box_builtin)

        # ---- external
        lay.addWidget(self.rb_external)
        self.box_external = QGroupBox()
        fe = QFormLayout(self.box_external)
        url_row = QHBoxLayout()
        self.url = QLineEdit(cfg.llm_url, placeholderText="http://localhost:1234/v1")
        url_row.addWidget(self.url, 1)
        url_row.addWidget(QPushButton(t("llm_test"), clicked=self._test))
        fe.addRow(t("llm_url"), url_row)
        self.ext_model = QComboBox(editable=True)
        self.ext_model.lineEdit().setPlaceholderText(t("llm_ext_model_hint"))
        if cfg.llm_model:
            self.ext_model.addItem(cfg.llm_model)
        fe.addRow(t("llm_model"), self.ext_model)
        self.api_key = QLineEdit(cfg.llm_api_key, placeholderText=t("llm_api_key_hint"))
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        fe.addRow(t("llm_api_key"), self.api_key)
        self.test_note = QLabel(objectName="muted", wordWrap=True)
        fe.addRow("", self.test_note)
        lay.addWidget(self.box_external)

        # ---- both
        common = QGroupBox(t("llm_answers"))
        fc = QFormLayout(common)
        self.temperature = QDoubleSpinBox(minimum=0.0, maximum=1.5, singleStep=0.05, decimals=2,
                                          value=cfg.llm_temperature)  # fmt: skip
        self.temperature.setToolTip(t("llm_temp_tip"))
        fc.addRow(t("llm_temp"), self.temperature)
        self.max_tokens = QSpinBox(minimum=128, maximum=16384, singleStep=256, value=cfg.llm_max_tokens)
        fc.addRow(t("llm_max_tokens"), self.max_tokens)
        self.passages = QSpinBox(minimum=2, maximum=20, value=cfg.llm_passages)
        self.passages.setToolTip(t("llm_passages_tip"))
        fc.addRow(t("llm_passages"), self.passages)
        self.think = QCheckBox(t("llm_think"), checked=cfg.llm_think)
        self.think.setToolTip(t("llm_think_tip"))
        fc.addRow("", self.think)
        lay.addWidget(common)

        buttons = QDialogButtonBox()
        buttons.addButton(t("save"), QDialogButtonBox.ButtonRole.AcceptRole).setObjectName("primary")
        buttons.addButton(t("cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

        self.rb_builtin.toggled.connect(self._mode_changed)
        for box in (self.ctx, self.gpu_layers, self.temperature, self.max_tokens, self.passages):
            box.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)  # type, scroll or use the arrow keys
            box.setMaximumWidth(160)
        # Simple by default: choosing a model is all most people need. The tuning knobs fold away.
        self.show_adv = QCheckBox(t("show_advanced"))
        lay.insertWidget(lay.indexOf(common), self.show_adv)
        self._advanced = [(fb, w) for w in (self.ctx, self.gpu_layers, self.extra)] + [(None, common)]
        self.show_adv.toggled.connect(self._toggle_advanced)
        self._toggle_advanced(False)
        self._scan()
        self._mode_changed()

    def _toggle_advanced(self, on: bool) -> None:
        for form, w in self._advanced:
            if form is None:
                w.setVisible(on)
            else:
                form.setRowVisible(w, on)
        self.adjustSize()

    # ---- built-in model list
    def _pick_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, t("llm_folder"), self.folder.text() or str(Path.home()))
        if d:
            self.folder.setText(d)
            self._scan()

    def _pick_file(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, t("llm_model"), self.folder.text(), "GGUF (*.gguf)")
        if f:
            self._add_model(Path(f), select=True)

    def _scan(self) -> None:
        wanted = self.model_box.currentData() or self.cfg.llm_gguf
        self.model_box.clear()
        models = find_models(self.folder.text().strip())
        for p in models:
            self._add_model(p)
        if wanted and self.model_box.findData(wanted) < 0 and Path(wanted).is_file():
            self._add_model(Path(wanted))
        self.model_box.setCurrentIndex(self.model_box.findData(wanted) if wanted else -1)
        folder = self.folder.text().strip()
        self.models_note.setText(t("llm_found", n=len(models)) if folder else t("llm_no_folder"))

    def _add_model(self, p: Path, select: bool = False) -> None:
        if self.model_box.findData(str(p)) < 0:
            try:
                gb = p.stat().st_size / 1e9
            except OSError:
                gb = 0
            self.model_box.addItem(f"{gb:.1f} GB  ·  {p.stem}", str(p))
            self.model_box.setItemData(self.model_box.count() - 1, str(p), Qt.ItemDataRole.ToolTipRole)
        if select:
            self.model_box.setCurrentIndex(self.model_box.findData(str(p)))

    # ---- external server
    def _test(self) -> None:
        url = self.url.text().strip()
        try:
            ids = server_models(url, api_key=self.api_key.text().strip())
        except OcrsaError as e:
            self.test_note.setText(t("llm_test_fail", e=str(e)))
            return
        current = self.ext_model.currentText()
        self.ext_model.clear()
        self.ext_model.addItems(ids)
        self.ext_model.setEditText(current if current else "")
        self.test_note.setText(t("llm_test_ok", n=len(ids)))

    def _mode_changed(self) -> None:
        builtin = self.rb_builtin.isChecked()
        self.box_builtin.setEnabled(builtin)
        self.box_external.setEnabled(not builtin)

    def _accept(self) -> None:
        c = self.cfg
        c.llm_mode = "builtin" if self.rb_builtin.isChecked() else "external"
        c.llm_models_dir = self.folder.text().strip()
        c.llm_gguf = self.model_box.currentData() or ""
        c.llm_ctx, c.llm_gpu_layers = self.ctx.value(), self.gpu_layers.value()
        c.llm_extra_args = self.extra.text().strip()
        c.llm_url, c.llm_model = self.url.text().strip(), self.ext_model.currentText().strip()
        c.llm_api_key = self.api_key.text().strip()
        c.llm_temperature, c.llm_max_tokens = self.temperature.value(), self.max_tokens.value()
        c.llm_passages, c.llm_think = self.passages.value(), self.think.isChecked()
        c.save()
        self.accept()
