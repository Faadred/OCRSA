"""First-run onboarding dialog: auto-detects hardware and lets the user pick the right OCR preset."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QLabel,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ..config import Config
from ..engines import commercial_build
from ..hardware import HardwareInfo, detect_hardware
from .i18n import t


def onboarding_presets(commercial: bool | None = None) -> list[tuple[str, str, str, bool]]:
    """Return list of `(engine_id, title_key, desc_key, default_check_marks)` presets."""
    if commercial is None:
        commercial = commercial_build()
    lite_id = "nuqta08b_q4" if commercial else "athr08b_q4"
    return [
        (lite_id, "onboard_lite_title", "onboard_lite_desc", False),
        ("nuqta4b_q4", "onboard_balanced_title", "onboard_balanced_desc", False),
        ("nuqta4b", "onboard_high_title", "onboard_high_desc", True),
    ]


def default_preset_for(hw: HardwareInfo, commercial: bool | None = None) -> str:
    presets = onboarding_presets(commercial)
    if hw.profile == "high":
        return presets[2][0]
    if hw.profile == "medium":
        return presets[1][0]
    return presets[0][0]


class OnboardingDialog(QDialog):
    def __init__(self, parent: QWidget | None, cfg: Config, hw: HardwareInfo | None = None):
        super().__init__(parent)
        self.cfg = cfg
        self.hw = hw or detect_hardware()
        self.setWindowTitle(t("onboard_title"))
        self.setMinimumWidth(620)

        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(QLabel(t("onboard_intro"), wordWrap=True))
        lay.addWidget(QLabel(self.hw.summary(), objectName="muted", wordWrap=True))

        box = QGroupBox(t("onboard_pick"))
        v = QVBoxLayout(box)
        self.buttons: dict[str, tuple[QRadioButton, bool]] = {}
        group = QButtonGroup(self)
        default_id = default_preset_for(self.hw)
        for eid, title_key, desc_key, check_marks in onboarding_presets():
            rb = QRadioButton(t(title_key))
            rb.setChecked(eid == default_id)
            group.addButton(rb)
            note = QLabel(t(desc_key), objectName="muted", wordWrap=True)
            note.setContentsMargins(26, 0, 26, 6)
            v.addWidget(rb)
            v.addWidget(note)
            self.buttons[eid] = (rb, check_marks)
        lay.addWidget(box)

        lay.addWidget(QLabel(t("onboard_llm_note"), objectName="muted", wordWrap=True))

        btns = QDialogButtonBox()
        btns.addButton(t("onboard_use"), QDialogButtonBox.ButtonRole.AcceptRole).setObjectName("primary")
        btns.addButton(t("onboard_skip"), QDialogButtonBox.ButtonRole.RejectRole)
        btns.accepted.connect(self._apply)
        btns.rejected.connect(self._skip)
        lay.addWidget(btns)

    def _apply(self) -> None:
        for eid, (rb, check_marks) in self.buttons.items():
            if rb.isChecked():
                self.cfg.engine = eid
                self.cfg.check_marks = check_marks
                break
        self.cfg.onboarding_done = True
        self.cfg.save()
        self.accept()

    def _skip(self) -> None:
        self.cfg.onboarding_done = True
        self.cfg.save()
        self.reject()
