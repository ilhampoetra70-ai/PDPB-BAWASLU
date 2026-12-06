"""Pratinjau PDF dan penyimpanan memakai berkas hasil yang sama."""
from pathlib import Path
import os
import tempfile
import hashlib
import json

from PySide6.QtCore import QTimer, QBuffer, QByteArray, QIODevice, QSize
from PySide6.QtGui import QAction, QPainter, QPageLayout, QPageSize
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtPrintSupport import QPrinter, QPrintDialog
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QTabWidget, QTextEdit, QStackedWidget, QFileDialog, QMessageBox, QMenu)
from app_style import get_qta_icon
from report_content import DESIGNS, REPORT_SECTIONS


class ReportWorkspace(QWidget):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.folder = tempfile.TemporaryDirectory(prefix='pdpb-pratinjau-')
        self.path = None
        self.metadata = None
        self.valid = False
        self.busy = False
        self.generation = 0
        self.key = None
        self.preview_cache = {}
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.ensure_preview)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        settings = QHBoxLayout()
        settings.addWidget(QLabel('Konteks:'))
        self.mode = QComboBox()
        self.mode.addItems(['Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Kab)',
                            'Tahapan Pemilihan (Melibatkan Panwaslu Kecamatan)'])
        self.refresh_profile_labels()
        self.mode.setMinimumWidth(220)
        self.mode.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        settings.addWidget(self.mode, 1)
        settings.addWidget(QLabel('Desain PDF:'))
        self.design = QComboBox()
        for key, (label, description) in DESIGNS.items():
            self.design.addItem(label, key)
            self.design.setItemData(self.design.count()-1, description, 3)
        self.design.setMinimumWidth(190)
        selected = owner.preferences.value('pdf_design', 'editorial')
        self.design.setCurrentIndex(max(0, self.design.findData(selected)))
        settings.addWidget(self.design)
        self.btn_sections = QPushButton()
        self.btn_sections.setToolTip(
            'Pilih bagian yang ingin ditampilkan dalam PDF. '
            'Halaman pembuka (Ringkasan laporan) dan penutup (Tindak lanjut & Disclaimer) selalu disertakan.'
        )
        self.sections_menu = QMenu(self)
        self.section_actions = {}
        self.one_page_mode = False
        saved_raw = owner.preferences.value('pdf_sections', '')
        valid_keys = {key for key, _, _ in REPORT_SECTIONS}
        initial_sections = None
        if isinstance(saved_raw, str) and saved_raw.strip():
            try:
                parsed = json.loads(saved_raw)
                if isinstance(parsed, list):
                    if parsed == ['lembar_pleno']:
                        self.one_page_mode = True
                        initial_sections = set()
                    else:
                        expanded = set(parsed)
                        if 'layanan' in expanded:
                            expanded.discard('layanan')
                            expanded.update(('tps', 'disabilitas'))
                        initial_sections = {k for k in expanded if k in valid_keys}
            except (ValueError, TypeError):
                initial_sections = None
        if initial_sections is None:
            initial_sections = {key for key, _, default in REPORT_SECTIONS if default}
        preset_brief = QAction('Preset: Lembar Pleno (1 halaman)', self)
        preset_brief.triggered.connect(lambda: self._apply_section_preset(['lembar_pleno']))
        self.sections_menu.addAction(preset_brief)
        preset_ringkas = QAction('Preset: Ringkas Pleno (5 halaman)', self)
        preset_ringkas.triggered.connect(lambda: self._apply_section_preset(('pencocokan', 'prioritas', 'uji_petik')))
        self.sections_menu.addAction(preset_ringkas)
        preset_standar = QAction('Preset: Lengkap (Standar)', self)
        preset_standar.triggered.connect(
            lambda: self._apply_section_preset([key for key, _, default in REPORT_SECTIONS if default])
        )
        self.sections_menu.addAction(preset_standar)
        preset_semua = QAction('Preset: Semua bagian', self)
        preset_semua.triggered.connect(
            lambda: self._apply_section_preset([key for key, _, _ in REPORT_SECTIONS])
        )
        self.sections_menu.addAction(preset_semua)
        self.sections_menu.addSeparator()
        open_hdr = QAction('Pembuka: Ringkasan laporan (wajib)', self)
        open_hdr.setEnabled(False)
        self.sections_menu.addAction(open_hdr)
        for idx, (key, label, _) in enumerate(REPORT_SECTIONS, 1):
            if idx in (7, 10):
                self.sections_menu.addSeparator()
            act = QAction(f'{idx}. {label}', self)
            act.setCheckable(True)
            act.setChecked(key in initial_sections)
            act.toggled.connect(self._on_section_toggled)
            self.sections_menu.addAction(act)
            self.section_actions[key] = act
        self.sections_menu.addSeparator()
        close_hdr = QAction('Penutup: Tindak lanjut dan pengesahan (wajib)', self)
        close_hdr.setEnabled(False)
        self.sections_menu.addAction(close_hdr)
        self.btn_sections.setMenu(self.sections_menu)
        self._update_sections_button_text()
        settings.addWidget(self.btn_sections)
        layout.addLayout(settings)
        actions = QHBoxLayout()
        self.status = QLabel('Buka data periode untuk membuat laporan.')
        self.status.setWordWrap(True)
        actions.addWidget(self.status, 1)
        self.btn_zoom_out = QPushButton('−')
        self.btn_zoom_out.setFixedWidth(34)
        self.btn_zoom_out.setToolTip('Perkecil tampilan PDF')
        self.btn_zoom_out.clicked.connect(lambda: self._adjust_zoom(-0.15))
        actions.addWidget(self.btn_zoom_out)
        self.btn_zoom_in = QPushButton('+')
        self.btn_zoom_in.setFixedWidth(34)
        self.btn_zoom_in.setToolTip('Perbesar tampilan PDF')
        self.btn_zoom_in.clicked.connect(lambda: self._adjust_zoom(0.15))
        actions.addWidget(self.btn_zoom_in)
        self.btn_zoom_fit = QPushButton('Pas lebar')
        self.btn_zoom_fit.setToolTip('Sesuaikan lebar halaman PDF dengan jendela')
        self.btn_zoom_fit.clicked.connect(lambda: self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth))
        actions.addWidget(self.btn_zoom_fit)
        self.refresh = QPushButton('Perbarui pratinjau')
        self.refresh.clicked.connect(lambda: (self.preview_cache.pop(self.key, None), self.invalidate(), self.ensure_preview()))
        actions.addWidget(self.refresh)
        self.save = QPushButton('Simpan PDF')
        self.save.setIcon(get_qta_icon('fa5s.file-pdf', '#FFFFFF'))
        self.save.setObjectName('btnPrimary')
        self.save.clicked.connect(self.save_pdf)
        actions.addWidget(self.save)
        self.btn_print = QPushButton('Cetak')
        self.btn_print.setIcon(get_qta_icon('fa5s.print', '#E2E8F0' if getattr(owner, 'is_dark_mode', False) else '#334155'))
        self.btn_print.setToolTip('Cetak laporan langsung ke printer, sesuai pratinjau PDF')
        self.btn_print.clicked.connect(self.print_pdf)
        actions.addWidget(self.btn_print)
        self.word = QPushButton('Word')
        self.word.clicked.connect(owner.export_docx_action)
        actions.addWidget(self.word)
        self.copy = QPushButton('Salin teks')
        self.copy.clicked.connect(owner.copy_laporan_action)
        actions.addWidget(self.copy)
        layout.addLayout(actions)
        self.tabs = QTabWidget()
        self.stack = QStackedWidget()
        self.empty = QLabel('Pratinjau halaman laporan akan tampil di sini.')
        self.empty.setWordWrap(True)
        self.stack.addWidget(self.empty)
        self.document = QPdfDocument(self)
        self.buffer = QBuffer(self)
        self.view = QPdfView(self)
        self.view.setDocument(self.document)
        self.view.setPageMode(QPdfView.PageMode.MultiPage)
        self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.stack.addWidget(self.view)
        self.tabs.addTab(self.stack, 'Pratinjau PDF')
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.tabs.addTab(self.text, 'Teks laporan')
        layout.addWidget(self.tabs, 1)
        self.mode.currentIndexChanged.connect(self._settings_changed)
        self.design.currentIndexChanged.connect(self._settings_changed)
        self.invalidate()

    def selected_sections(self):
        if self.one_page_mode:
            return ['lembar_pleno']
        return [key for key, _, _ in REPORT_SECTIONS if self.section_actions[key].isChecked()]

    def _update_sections_button_text(self):
        if self.one_page_mode:
            self.btn_sections.setText('Lembar Pleno (1 hal)')
            return
        count = len(self.selected_sections())
        self.btn_sections.setText(f'Pilih Bagian ({count}/{len(REPORT_SECTIONS)})')

    def _on_section_toggled(self, _checked):
        self.one_page_mode = False
        self._update_sections_button_text()
        self._settings_changed()

    def _apply_section_preset(self, keys):
        target = set(keys)
        self._batching_settings = True
        try:
            self.one_page_mode = (target == {'lembar_pleno'})
            for key, act in self.section_actions.items():
                act.blockSignals(True)
                act.setChecked(False if self.one_page_mode else (key in target))
                act.blockSignals(False)
            self._update_sections_button_text()
        finally:
            self._batching_settings = False
        self._settings_changed()

    def _settings_changed(self):
        if getattr(self, '_batching_settings', False):
            return
        self.owner.preferences.setValue('pdf_design', self.design.currentData())
        self.owner.preferences.setValue('pdf_sections', json.dumps(self.selected_sections()))
        self.owner._render_laporan_eksekutif()
        if self.owner.summary_stats:
            self.owner._render_narasi_saran()
        self.invalidate()

    def _adjust_zoom(self, delta):
        if self.view.zoomMode() != QPdfView.ZoomMode.Custom:
            self.view.setZoomMode(QPdfView.ZoomMode.Custom)
            self.view.setZoomFactor(1.0)
        self.view.setZoomFactor(max(0.5, min(2.5, self.view.zoomFactor() + delta)))

    def refresh_theme_icons(self, dark_mode=False):
        self.btn_print.setIcon(get_qta_icon('fa5s.print', '#E2E8F0' if dark_mode else '#334155'))

    def refresh_profile_labels(self):
        prof = self.owner._active_profile() if hasattr(self.owner, '_active_profile') else None
        if prof and getattr(prof, 'level', 'kabupaten') == 'provinsi':
            self.mode.setItemText(0, 'Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Prov)')
            self.mode.setItemText(1, 'Tahapan Pemilihan (Melibatkan Bawaslu Kab/Kota)')
        else:
            self.mode.setItemText(0, 'Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Kab/Kota)')
            self.mode.setItemText(1, 'Tahapan Pemilihan (Melibatkan Panwaslu Kecamatan)')

    def invalidate(self):
        self.valid = False
        self.generation += 1
        self.view.setDocument(None)
        self.document.close()
        self.buffer.close()
        self.stack.setCurrentIndex(0)
        for control in (self.refresh, self.save, self.btn_print, self.word, self.copy, self.btn_zoom_out, self.btn_zoom_in, self.btn_zoom_fit):
            control.setEnabled(bool(self.owner.summary_stats))
        if not self.owner.summary_stats:
            self.preview_cache.clear()
            self.empty.setText('Belum ada data. Buka berkas Sidalih atau pilih periode yang tersimpan.')
            self.status.setText('Buka data periode untuk membuat laporan.')
        else:
            label = self.owner.current_period_label()
            self.empty.setText('Menyiapkan pratinjau ' + label + '…')
            self.status.setText(label + ' · ' + DESIGNS[self.design.currentData()][0])
            if self.isVisible():
                self.timer.start(250)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.valid and self.owner.summary_stats:
            self.timer.start(100)

    def ensure_preview(self):
        self.timer.stop()
        from report_pdf import ENGINE_VERSION
        key = hashlib.sha256(json.dumps(dict(summary=self.owner.summary_stats,
            pdf_engine='WeasyPrint-'+ENGINE_VERSION,
            source=self.owner.extracted_data, history=self.owner._dashboard_history(),
            analysis=self.owner.analysis_result or (self.owner._calculate_analysis() if self.owner.summary_stats else None),
            period=self.owner.current_period_label(), design=self.design.currentData(),
            archive=self.owner._report_context(),
            profile=self.owner._active_profile().to_dict() if hasattr(self.owner, '_active_profile') else None,
            sections=self.selected_sections(),
            mode=self.mode.currentIndex()), sort_keys=True, default=str).encode('utf-8')).hexdigest()
        if self.valid and key == self.key:
            return True
        if self.valid:
            self.invalidate()
            self.timer.stop()
        if self.busy or not self.owner.summary_stats or not self.owner._can_export():
            return False
        self.busy = True
        for control in (self.mode, self.design, self.btn_sections, self.refresh, self.save):
            control.setEnabled(False)
        try:
            cached = self.preview_cache.get(key)
            if cached and Path(cached[0]).is_file():
                path, result = cached
            else:
                path = Path(self.folder.name) / f'laporan_{self.generation}_{key[:10]}.pdf'
                result = self.owner._write_pdf(path, self.design.currentData())
                if result is None:
                    self.empty.setText('Pratinjau dibatalkan. Pilih Perbarui pratinjau untuk mencoba lagi.')
                    return False
                if len(self.preview_cache) >= 9:
                    old_k, (old_p, _) = next(iter(self.preview_cache.items()))
                    self.preview_cache.pop(old_k, None)
                    if old_p != self.path:
                        Path(old_p).unlink(missing_ok=True)
                self.preview_cache[key] = (path, result)
            self.document.close()
            self.buffer.close()
            self.buffer.setData(QByteArray(path.read_bytes()))
            self.buffer.open(QIODevice.ReadOnly)
            self.document.load(self.buffer)
            if self.document.error() != QPdfDocument.Error.None_:
                raise RuntimeError('Halaman PDF belum dapat dibuka.')
            self.view.setDocument(self.document)
            self.path, self.metadata, self.valid = path, result, True
            self.key = key
            self.stack.setCurrentIndex(1)
            analysis = self.owner.analysis_result or (self.owner._calculate_analysis() if self.owner.summary_stats else None)
            r_status = ((analysis or {}).get('readiness') or {}).get('status', '')
            suffix = f' · {r_status}' if r_status else ''
            self.status.setText(f'{self.owner.current_period_label()} · {self.document.pageCount()} halaman · '
                                + DESIGNS[self.design.currentData()][0] + suffix)
            return True
        except Exception as exc:
            self.empty.setText('Pratinjau belum tersedia. ' + str(exc))
            self.status.setText('Periksa sumber data, lalu perbarui pratinjau.')
            QMessageBox.warning(self, 'Pratinjau belum tersedia', str(exc))
            return False
        finally:
            self.busy = False
            has_data = bool(self.owner.summary_stats)
            for control in (self.mode, self.design, self.btn_sections, self.refresh, self.save, self.btn_print, self.btn_zoom_out, self.btn_zoom_in, self.btn_zoom_fit):
                control.setEnabled(has_data if control not in (self.mode, self.design, self.btn_sections) else True)

    def _confirm_readiness(self, title, question):
        analysis = self.owner.analysis_result or (self.owner._calculate_analysis() if self.owner.summary_stats else None)
        readiness = (analysis or {}).get('readiness') or {}
        if readiness.get('status') == 'Perlu cek ulang' and readiness.get('blockers'):
            reasons = '\n'.join(f'- {b}' for b in readiness['blockers'])
            proceed = QMessageBox.warning(
                self, title,
                f'Data periode ini berstatus "Perlu cek ulang":\n\n{reasons}\n\n{question}',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            return proceed == QMessageBox.Yes
        return True

    def save_pdf(self):
        if not self.owner._can_export() or not self.ensure_preview():
            return
        if not self._confirm_readiness('Periksa kesiapan data sebelum simpan PDF', 'Tetap simpan PDF sekarang?'):
            return
        design = self.design.currentData()
        destination, _ = QFileDialog.getSaveFileName(self, 'Simpan laporan PDF',
            f'Laporan_PDPB_{self.owner._period_filename_tag()}_{design}.pdf', 'Dokumen PDF (*.pdf)')
        if not destination:
            return
        from report_pdf import save_pdf_copy
        try:
            save_pdf_copy(self.path, destination)
            self.owner.statusBar().showMessage('PDF disimpan: ' + destination, 12000)
            reply = QMessageBox.question(self, 'PDF tersimpan',
                f'{self.document.pageCount()} halaman disimpan sesuai pratinjau.\n{destination}\n\nBuka berkas sekarang?',
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                os.startfile(destination)
        except OSError as exc:
            QMessageBox.critical(self, 'PDF belum tersimpan', 'Tutup berkas tujuan jika sedang dibuka, lalu coba lagi.\n' + str(exc))

    def _make_printer(self, mode=QPrinter.HighResolution):
        printer = QPrinter(mode)
        printer.setResolution(300)
        printer.setPageSize(QPageSize(QPageSize.A4))
        landscape = self.design.currentData() == 'visual'
        printer.setPageOrientation(QPageLayout.Landscape if landscape else QPageLayout.Portrait)
        printer.setDocName(f'Laporan PDPB {self.owner.current_period_label()}')
        return printer

    def _print_to(self, printer):
        """Gambar halaman pratinjau PDF yang sama ke printer; mengembalikan jumlah halaman tercetak."""
        document = self.document
        count = document.pageCount()
        pages = list(range(count))
        if printer.printRange() == QPrinter.PrintRange.PageRange and printer.fromPage():
            first = max(1, printer.fromPage())
            last = min(count, printer.toPage() or count)
            pages = list(range(first - 1, last))
        if not pages:
            raise RuntimeError('Tidak ada halaman yang dipilih untuk dicetak.')
        painter = QPainter()
        if not painter.begin(printer):
            raise RuntimeError('Printer belum dapat dipakai. Periksa sambungan dan pengaturan printer.')
        try:
            for position, index in enumerate(pages):
                if position:
                    printer.newPage()
                size = document.pagePointSize(index)
                area = printer.pageRect(QPrinter.Unit.DevicePixel)
                scale = min(area.width() / size.width(), area.height() / size.height())
                pixels = QSize(max(1, int(size.width() * scale)), max(1, int(size.height() * scale)))
                image = document.render(index, pixels)
                if image.isNull():
                    raise RuntimeError(f'Halaman {index + 1} belum dapat disiapkan untuk dicetak.')
                painter.drawImage(int((area.width() - pixels.width()) / 2), int((area.height() - pixels.height()) / 2), image)
        finally:
            painter.end()
        return len(pages)

    def print_pdf(self):
        if not self.owner._can_export() or not self.ensure_preview():
            return
        if not self._confirm_readiness('Periksa kesiapan data sebelum cetak', 'Tetap cetak sekarang?'):
            return
        printer = self._make_printer()
        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle('Cetak laporan PDPB')
        dialog.setOption(QPrintDialog.PrintDialogOption.PrintPageRange, True)
        dialog.setMinMax(1, self.document.pageCount())
        if dialog.exec() != QPrintDialog.DialogCode.Accepted:
            return
        try:
            printed = self._print_to(printer)
        except Exception as exc:
            QMessageBox.critical(self, 'Laporan belum tercetak', str(exc))
            return
        self.owner.statusBar().showMessage(f'{printed} halaman laporan dikirim ke printer.', 8000)

    def cleanup(self):
        self.generation += 1
        self.timer.stop()
        self.view.setDocument(None)
        self.document.close()
        self.buffer.close()
        self.folder.cleanup()
