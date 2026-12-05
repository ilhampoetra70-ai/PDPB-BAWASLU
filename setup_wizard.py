"""First-run institutional setup wizard and profile editor with live Kop Surat preview."""
import html
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app_profile import (
    AppProfile,
    DEFAULT_KAB_DIVISION,
    DEFAULT_PROV_DIVISION,
    default_profile,
    list_presets,
    preset_profile,
)
from app_style import get_qta_icon, get_theme_tokens, load_bawaslu_emblem_pixmap


class SetupWizardDialog(QDialog):
    """3-step wizard for selecting Provinsi/Kabupaten-Kota, kop surat identity, and sub-regions."""

    def __init__(
        self,
        parent=None,
        current_profile: AppProfile | None = None,
        is_dark_mode: bool = False,
        is_first_run: bool = True,
    ):
        super().__init__(parent)
        self.is_dark_mode = is_dark_mode
        self.is_first_run = is_first_run
        base_profile = current_profile or default_profile()
        self._working_profile = AppProfile.from_dict(base_profile.to_dict())
        self._suppress_sync = False

        self.setWindowTitle(
            "Penyiapan Lembaga — Rekap PDPB Bawaslu"
            if is_first_run
            else "Pengaturan Lembaga & Kop Laporan"
        )
        self.setMinimumSize(700, 560)
        self.resize(740, 610)

        self._build_ui()
        self._apply_local_styles()
        self._load_from_profile(self._working_profile)
        self._go_to_step(0)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        # Header + step indicator
        header = QFrame()
        header.setObjectName("wizardHeaderCard")
        h_lay = QVBoxLayout(header)
        h_lay.setContentsMargins(16, 12, 16, 12)
        h_lay.setSpacing(6)

        title_row = QHBoxLayout()
        lbl_emblem = QLabel()
        emblem = load_bawaslu_emblem_pixmap(28)
        if not emblem.isNull():
            lbl_emblem.setPixmap(emblem)
            lbl_emblem.setFixedSize(30, 30)
            title_row.addWidget(lbl_emblem)

        self.lbl_heading = QLabel(
            "<b>Selamat Datang di Rekap PDPB Bawaslu Sulawesi Tengah</b>"
            if self.is_first_run
            else "<b>Pengaturan Lembaga & Wilayah Pengawasan</b>"
        )
        self.lbl_heading.setTextFormat(Qt.RichText)
        title_row.addWidget(self.lbl_heading, 1)
        h_lay.addLayout(title_row)

        self.lbl_step_indicator = QLabel("")
        self.lbl_step_indicator.setWordWrap(True)
        h_lay.addWidget(self.lbl_step_indicator)
        root.addWidget(header)

        # 3-step stacked pages
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_step_level())
        self.stack.addWidget(self._build_step_identity())
        self.stack.addWidget(self._build_step_preview_regions())
        root.addWidget(self.stack, 1)

        # Bottom navigation bar
        nav = QHBoxLayout()
        nav.setSpacing(8)
        icon_col = "#CBD5E1" if self.is_dark_mode else "#475569"

        self.btn_cancel = QPushButton("Lewati" if self.is_first_run else "Batal")
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.clicked.connect(self.reject)
        nav.addWidget(self.btn_cancel)

        nav.addStretch()

        self.btn_back = QPushButton("  Kembali")
        self.btn_back.setFixedHeight(36)
        self.btn_back.setIcon(get_qta_icon("fa5s.arrow-left", icon_col))
        self.btn_back.clicked.connect(lambda: self._go_to_step(self.stack.currentIndex() - 1))
        nav.addWidget(self.btn_back)

        self.btn_next = QPushButton("Lanjut  ")
        self.btn_next.setObjectName("btnPrimary")
        self.btn_next.setFixedHeight(36)
        self.btn_next.clicked.connect(lambda: self._go_to_step(self.stack.currentIndex() + 1))
        nav.addWidget(self.btn_next)

        self.btn_finish = QPushButton("  Simpan && Terapkan")
        self.btn_finish.setObjectName("btnPrimary")
        self.btn_finish.setFixedHeight(36)
        self.btn_finish.setIcon(get_qta_icon("fa5s.check", "#FFFFFF"))
        self.btn_finish.clicked.connect(self._accept_profile)
        nav.addWidget(self.btn_finish)

        root.addLayout(nav)

    def _build_step_level(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(12)

        intro = QLabel(
            "Pilih tingkatan lembaga pengawasan yang menggunakan aplikasi ini. "
            "Pilihan ini otomatis mengatur unit wilayah (Kabupaten/Kota atau Kecamatan), "
            "dasar hukum, serta kop laporan resmi."
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.level_group = QButtonGroup(self)

        # Card 1: Provinsi
        prov_card = QFrame()
        prov_card.setObjectName("wizardChoiceCard")
        p_lay = QVBoxLayout(prov_card)
        p_lay.setContentsMargins(14, 12, 14, 12)
        p_lay.setSpacing(4)
        self.btn_level_prov = QRadioButton("Bawaslu Provinsi Sulawesi Tengah (Tingkat Provinsi)")
        self.btn_level_prov.setStyleSheet("font-weight: 700;")
        self.level_group.addButton(self.btn_level_prov)
        p_lay.addWidget(self.btn_level_prov)
        p_desc = QLabel(
            "• Merekap 13 Kabupaten/Kota se-Sulawesi Tengah (Pasal 97 UU 7/2017).\n"
            "• Cocok untuk berkas Sidalih tingkat Provinsi dengan jajaran Bawaslu Kabupaten/Kota."
        )
        p_desc.setWordWrap(True)
        p_lay.addWidget(p_desc)
        lay.addWidget(prov_card)

        # Card 2: Kabupaten / Kota
        kab_card = QFrame()
        kab_card.setObjectName("wizardChoiceCard")
        k_lay = QVBoxLayout(kab_card)
        k_lay.setContentsMargins(14, 12, 14, 12)
        k_lay.setSpacing(8)
        self.btn_level_kab = QRadioButton("Bawaslu Kabupaten / Kota (Tingkat Kabupaten/Kota)")
        self.btn_level_kab.setStyleSheet("font-weight: 700;")
        self.level_group.addButton(self.btn_level_kab)
        k_lay.addWidget(self.btn_level_kab)
        kab_presets = list_presets("kabkota")
        total_kec = sum(len(p.expected_regions) for p in kab_presets)
        k_desc = QLabel(
            "• Merekap seluruh kecamatan di Kabupaten/Kota terpilih (Pasal 101 UU 7/2017).\n"
            f"• Sudah dilengkapi preset resmi {len(kab_presets)} Kabupaten/Kota ({total_kec} kecamatan) se-Sulawesi Tengah."
        )
        k_desc.setWordWrap(True)
        k_lay.addWidget(k_desc)

        row_kab = QHBoxLayout()
        row_kab.setSpacing(10)
        row_kab.addWidget(QLabel("Pilih Kabupaten/Kota:"))
        self.combo_kabkota = QComboBox()
        self.combo_kabkota.setMinimumHeight(34)
        for preset in kab_presets:
            self.combo_kabkota.addItem(
                f"{preset.institution_line2} ({len(preset.expected_regions)} kecamatan)",
                preset.scope_id,
            )
        row_kab.addWidget(self.combo_kabkota, 1)
        k_lay.addLayout(row_kab)
        lay.addWidget(kab_card)

        lay.addStretch()

        self.btn_level_prov.toggled.connect(self._on_scope_selection_changed)
        self.btn_level_kab.toggled.connect(self._on_scope_selection_changed)
        self.combo_kabkota.currentIndexChanged.connect(self._on_scope_selection_changed)
        return page

    def _build_step_identity(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(10)

        hint = QLabel(
            "Identitas di bawah terisi otomatis sesuai wilayah pilihan Anda. "
            "Sesuaikan nama divisi, kota penandatanganan, atau alamat sekretariat bila diperlukan."
        )
        hint.setWordWrap(True)
        lay.addWidget(hint)

        card = QFrame()
        card.setObjectName("wizardChoiceCard")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 14, 16, 14)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(12)

        def _line(ph=""):
            w = QLineEdit()
            w.setMinimumHeight(34)
            if ph:
                w.setPlaceholderText(ph)
            w.textChanged.connect(self._refresh_kop_preview)
            return w

        self.edit_institution = _line("Badan Pengawas Pemilihan Umum ...")
        self.edit_line2 = _line("Provinsi Sulawesi Tengah / Kabupaten ...")
        self.edit_kpu = _line("KPU Provinsi / Kabupaten / Kota ...")
        self.edit_division = _line("Divisi pengampu PDPB")
        self.edit_city = _line("Kota penandatanganan (mis. Palu, Ampana, Luwuk)")
        self.edit_code = _line("Kode surat (mis. ST atau K.ST-10)")
        self.edit_address = _line("Opsional: alamat sekretariat untuk kop Surat Saran (.docx)")

        form.addRow("Nama Lembaga:", self.edit_institution)
        form.addRow("Baris 2 Kop (Wilayah):", self.edit_line2)
        form.addRow("Mitra KPU:", self.edit_kpu)
        form.addRow("Divisi Pengampu:", self.edit_division)
        form.addRow("Kota Penandatanganan:", self.edit_city)
        form.addRow("Kode Surat Dinas:", self.edit_code)
        form.addRow("Alamat Sekretariat:", self.edit_address)

        c_lay.addLayout(form)
        lay.addWidget(card)
        lay.addStretch()
        return page

    def _build_step_preview_regions(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(10)

        lbl_prev = QLabel("Pratinjau Kop Surat Otomatis (Logo Polos + Teks Lembaga):")
        lay.addWidget(lbl_prev)

        kop_card = QFrame()
        kop_card.setObjectName("wizardKopPreview")
        kop_lay = QHBoxLayout(kop_card)
        kop_lay.setContentsMargins(16, 12, 16, 12)
        kop_lay.setSpacing(14)

        lbl_logo = QLabel()
        emblem = load_bawaslu_emblem_pixmap(44)
        if not emblem.isNull():
            lbl_logo.setPixmap(emblem)
            lbl_logo.setFixedSize(48, 48)
        kop_lay.addWidget(lbl_logo, 0, Qt.AlignVCenter)

        self.lbl_kop_preview = QLabel("")
        self.lbl_kop_preview.setTextFormat(Qt.RichText)
        self.lbl_kop_preview.setWordWrap(True)
        kop_lay.addWidget(self.lbl_kop_preview, 1)
        lay.addWidget(kop_card)

        self.chk_auto_detect = QCheckBox(
            "Sesuaikan daftar wilayah otomatis mengikuti berkas Sidalih jika ada pemekaran/perbedaan"
        )
        lay.addWidget(self.chk_auto_detect)

        reg_row = QHBoxLayout()
        self.lbl_regions_title = QLabel("Daftar Wilayah Bawahan (satu nama per baris):")
        reg_row.addWidget(self.lbl_regions_title, 1)
        self.btn_reset_regions = QPushButton("Kembalikan Preset")
        self.btn_reset_regions.setFixedHeight(30)
        self.btn_reset_regions.clicked.connect(self._reset_regions_to_preset)
        reg_row.addWidget(self.btn_reset_regions)
        lay.addLayout(reg_row)

        self.txt_regions = QTextEdit()
        self.txt_regions.setObjectName("wizardRegionsEdit")
        self.txt_regions.setMinimumHeight(140)
        lay.addWidget(self.txt_regions, 1)
        return page

    def _apply_local_styles(self):
        tokens = get_theme_tokens(self.is_dark_mode)
        self.setStyleSheet(
            f"QFrame#wizardHeaderCard, QFrame#wizardChoiceCard {{"
            f" background-color: {tokens['card_bg']};"
            f" border: 1px solid {tokens['border']};"
            f" border-radius: 8px; }}"
            f" QFrame#wizardKopPreview {{"
            f" background-color: #FFFFFF; color: #0F2C59;"
            f" border: 1.5px solid #CBD5E1; border-radius: 8px; }}"
            f" QTextEdit#wizardRegionsEdit {{"
            f" font-family: 'Roboto', 'Inter', 'Segoe UI', Arial, sans-serif;"
            f" font-size: 13px; padding: 8px 10px; }}"
        )
        self.lbl_kop_preview.setStyleSheet("color: #0F2C59;")

    def _active_scope_id(self) -> str:
        if self.btn_level_prov.isChecked():
            return "prov_sulteng"
        return str(self.combo_kabkota.currentData() or "kab_tojo_una_una")

    def _load_from_profile(self, prof: AppProfile):
        self._suppress_sync = True
        try:
            if prof.is_provinsi:
                self.btn_level_prov.setChecked(True)
            else:
                self.btn_level_kab.setChecked(True)
                idx = self.combo_kabkota.findData(prof.scope_id)
                if idx >= 0:
                    self.combo_kabkota.setCurrentIndex(idx)
            self.combo_kabkota.setEnabled(not self.btn_level_prov.isChecked())
            self._populate_fields_from_profile(prof)
        finally:
            self._suppress_sync = False
        self._refresh_kop_preview()

    def _populate_fields_from_profile(self, prof: AppProfile):
        self.edit_institution.setText(prof.institution_full)
        self.edit_line2.setText(prof.institution_line2)
        self.edit_kpu.setText(prof.partner_kpu)
        self.edit_division.setText(prof.division_name)
        self.edit_city.setText(prof.signing_city)
        self.edit_code.setText(prof.letter_code)
        self.edit_address.setText(prof.office_address)
        self.chk_auto_detect.setChecked(bool(prof.auto_detect_regions))
        self.txt_regions.setPlainText("\n".join(prof.expected_regions))
        self.lbl_regions_title.setText(
            f"Daftar {prof.sub_unit_label} Bawahan ({len(prof.expected_regions)} wilayah, satu per baris):"
        )

    def _on_scope_selection_changed(self):
        self.combo_kabkota.setEnabled(not self.btn_level_prov.isChecked())
        if self._suppress_sync:
            return
        preset = preset_profile(self._active_scope_id())
        self._populate_fields_from_profile(preset)
        self._refresh_kop_preview()

    def _reset_regions_to_preset(self):
        preset = preset_profile(self._active_scope_id())
        self.txt_regions.setPlainText("\n".join(preset.expected_regions))
        self.lbl_regions_title.setText(
            f"Daftar {preset.sub_unit_label} Bawahan ({len(preset.expected_regions)} wilayah, satu per baris):"
        )

    def _refresh_kop_preview(self):
        line2 = html.escape((self.edit_line2.text() or "").strip() or "Provinsi / Kabupaten")
        div = html.escape((self.edit_division.text() or "").strip())
        addr = html.escape((self.edit_address.text() or "").strip())
        preview_html = (
            "<div style='line-height:1.35;'>"
            "<b style='font-size:14px; color:#0F2C59;'>BADAN PENGAWAS PEMILIHAN UMUM</b><br>"
            f"<b style='font-size:13px; color:#0F2C59;'>{line2.upper()}</b>"
        )
        if div:
            preview_html += f"<br><span style='font-size:11px; color:#475569;'>{div}</span>"
        if addr:
            preview_html += f"<br><span style='font-size:11px; color:#475569;'>{addr}</span>"
        preview_html += "</div>"
        self.lbl_kop_preview.setText(preview_html)

    def _go_to_step(self, index: int):
        idx = max(0, min(2, index))
        self.stack.setCurrentIndex(idx)
        labels = [
            "Langkah 1 dari 3: Pilih Tingkatan & Wilayah",
            "Langkah 2 dari 3: Identitas Lembaga & Kop Surat",
            "Langkah 3 dari 3: Pratinjau Kop & Daftar Wilayah Bawahan",
        ]
        self.lbl_step_indicator.setText(labels[idx])
        self.btn_back.setVisible(idx > 0)
        self.btn_next.setVisible(idx < 2)
        self.btn_finish.setVisible(idx == 2)
        if idx == 2:
            self._refresh_kop_preview()

    def selected_profile(self) -> AppProfile:
        base = preset_profile(self._active_scope_id())
        regions = [
            " ".join(line.strip().upper().split())
            for line in self.txt_regions.toPlainText().splitlines()
            if line.strip()
        ]
        if not regions:
            regions = list(base.expected_regions)

        line2 = self.edit_line2.text().strip() or base.institution_line2
        inst_full = self.edit_institution.text().strip() or base.institution_full
        if base.is_provinsi:
            inst_short = f"Bawaslu {line2}" if line2 != base.institution_line2 else base.institution_short
            div_default = DEFAULT_PROV_DIVISION
        else:
            if line2 != base.institution_line2:
                short_l2 = line2.replace("Kabupaten ", "Kab. ").replace("KABUPATEN ", "Kab. ")
                inst_short = f"Bawaslu {short_l2}"
            else:
                short_prefix = "Kota" if base.level == "kota" else "Kab."
                inst_short = f"Bawaslu {short_prefix} {base.region_name}"
            div_default = DEFAULT_KAB_DIVISION

        return AppProfile(
            scope_id=base.scope_id,
            level=base.level,
            region_name=base.region_name,
            institution_full=inst_full,
            institution_short=inst_short,
            institution_line2=line2,
            partner_kpu=self.edit_kpu.text().strip() or base.partner_kpu,
            division_name=self.edit_division.text().strip() or div_default,
            signing_city=self.edit_city.text().strip() or base.signing_city,
            office_address=self.edit_address.text().strip(),
            letter_code=self.edit_code.text().strip() or base.letter_code,
            legal_basis_article=base.legal_basis_article,
            sub_unit_label=base.sub_unit_label,
            sub_unit_plural=base.sub_unit_plural,
            sub_supervisor_label=base.sub_supervisor_label,
            expected_regions=regions,
            auto_detect_regions=self.chk_auto_detect.isChecked(),
            configured=True,
        )

    def _accept_profile(self):
        regions = [ln.strip() for ln in self.txt_regions.toPlainText().splitlines() if ln.strip()]
        if not regions and not self.chk_auto_detect.isChecked():
            QMessageBox.warning(
                self,
                "Daftar Wilayah Kosong",
                "Isi minimal 1 wilayah bawahan atau centang deteksi otomatis dari berkas Sidalih.",
            )
            return
        self.accept()
