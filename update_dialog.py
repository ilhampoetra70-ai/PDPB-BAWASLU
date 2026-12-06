"""1-click update dialog and background workers for Rekap PDPB Bawaslu."""
import html
from pathlib import Path
import threading

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
)

from app_style import get_qta_icon, get_theme_tokens
from app_updater import (
    UpdateCheckResult,
    UpdateConfig,
    UpdateError,
    UpdateInfo,
    app_install_dir,
    check_for_updates,
    detect_install_mode,
    git_is_dirty,
    inspect_local_zip,
    launch_update_helper,
    load_update_config,
    save_update_config,
    stage_update,
)
from app_version import APP_VERSION, DEFAULT_UPDATE_REPO, format_version_label


def _format_bytes(num_bytes):
    if not num_bytes or num_bytes <= 0:
        return "—"
    units = ("B", "KB", "MB", "GB")
    value = float(num_bytes)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{num_bytes} B"


class UpdateCheckWorker(QThread):
    """Background worker to check GitHub Releases, manifest URL, or LAN folder."""

    finished_check = Signal(object)
    failed_check = Signal(str)

    def __init__(self, config, current_version=APP_VERSION, mode=None, parent=None):
        super().__init__(parent)
        self.config = config
        self.current_version = current_version
        self.mode = mode or detect_install_mode()

    def run(self):
        try:
            result = check_for_updates(
                self.config,
                current_version=self.current_version,
                mode=self.mode,
            )
            self.finished_check.emit(result)
        except Exception as exc:
            self.failed_check.emit(str(exc))


class UpdateStageWorker(QThread):
    """Background worker to download/copy, verify SHA-256, and extract update package."""

    progress_changed = Signal(str, int, int)
    finished_stage = Signal(object)
    failed_stage = Signal(str)

    def __init__(self, info, token="", parent=None):
        super().__init__(parent)
        self.info = info
        self.token = token
        self.cancel_event = threading.Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        try:
            staged = stage_update(
                self.info,
                progress_cb=lambda phase, done, total: self.progress_changed.emit(phase, int(done), int(total)),
                cancel_event=self.cancel_event,
                token=self.token,
            )
            self.finished_stage.emit(staged)
        except Exception as exc:
            self.failed_stage.emit(str(exc))


class UpdateDialog(QDialog):
    """Modal dialog providing 1-click online/offline updates and source settings."""

    def __init__(
        self,
        parent=None,
        preferences=None,
        is_dark_mode=False,
        initial_result=None,
        current_version=APP_VERSION,
        install_mode=None,
        install_dir=None,
    ):
        super().__init__(parent)
        self.preferences = preferences
        self.is_dark_mode = is_dark_mode
        self.current_version = current_version
        self.install_mode = install_mode or detect_install_mode()
        self.install_dir = Path(install_dir or app_install_dir())
        self.config = load_update_config(preferences=self.preferences, app_dir=self.install_dir)
        self.current_info: UpdateInfo | None = None
        self.last_check_result: UpdateCheckResult | None = initial_result
        self._check_worker: UpdateCheckWorker | None = None
        self._stage_worker: UpdateStageWorker | None = None
        self._detached_workers: list[QThread] = []
        self._pending_auto_install = False

        self.setWindowTitle(f"Pembaruan Aplikasi — {format_version_label(self.current_version)}")
        self.setMinimumSize(680, 520)
        self.resize(720, 560)
        self._collapsed_height = 560
        self._build_ui()
        self._apply_local_styles()

        if initial_result is not None:
            self._apply_check_result(initial_result)
        else:
            self.lbl_status.setText("Klik 'Periksa Sekarang' untuk mengecek versi terbaru, atau pilih berkas ZIP lokal.")

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        # Header card
        header = QFrame()
        header.setObjectName("updateHeaderCard")
        h_lay = QVBoxLayout(header)
        h_lay.setContentsMargins(14, 12, 14, 12)
        h_lay.setSpacing(6)

        top_row = QHBoxLayout()
        title = QLabel(f"Versi Terpasang: <b>{format_version_label(self.current_version)}</b>")
        title.setTextFormat(Qt.RichText)
        top_row.addWidget(title)

        mode_label = "Mode Portable (EXE Mandiri)" if self.install_mode == "portable" else "Mode Unpacked (Kode Sumber)"
        self.lbl_mode_badge = QLabel(mode_label)
        self.lbl_mode_badge.setObjectName("updateModeBadge")
        top_row.addWidget(self.lbl_mode_badge)
        top_row.addStretch()
        h_lay.addLayout(top_row)

        self.lbl_install_dir = QLabel(f"Lokasi aplikasi: {self.install_dir}")
        self.lbl_install_dir.setWordWrap(True)
        h_lay.addWidget(self.lbl_install_dir)

        self.lbl_status = QLabel("Memeriksa status pembaruan...")
        self.lbl_status.setWordWrap(True)
        h_lay.addWidget(self.lbl_status)

        self.lbl_package_meta = QLabel("")
        self.lbl_package_meta.setWordWrap(True)
        self.lbl_package_meta.hide()
        h_lay.addWidget(self.lbl_package_meta)

        root.addWidget(header)

        # Release notes
        notes_label = QLabel("Catatan Rilis / Perubahan:")
        root.addWidget(notes_label)

        self.txt_notes = QTextEdit()
        self.txt_notes.setObjectName("updateNotesEdit")
        self.txt_notes.setReadOnly(True)
        self.txt_notes.setPlaceholderText("Catatan versi baru akan tampil di sini setelah pemeriksaan.")
        self.txt_notes.setMinimumHeight(120)
        root.addWidget(self.txt_notes, 1)

        # Progress bar + phase
        self.lbl_progress = QLabel("")
        self.lbl_progress.hide()
        root.addWidget(self.lbl_progress)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.hide()
        root.addWidget(self.progress_bar)

        # Collapsible settings panel
        icon_col = "#CBD5E1" if self.is_dark_mode else "#475569"
        self.btn_toggle_settings = QPushButton("  Pengaturan Sumber Pembaruan")
        self.btn_toggle_settings.setCheckable(True)
        self.btn_toggle_settings.setChecked(False)
        self.btn_toggle_settings.setFixedHeight(36)
        self.btn_toggle_settings.setIcon(get_qta_icon("fa5s.sliders-h", icon_col))
        self.btn_toggle_settings.clicked.connect(self._toggle_settings_panel)
        root.addWidget(self.btn_toggle_settings)

        self.settings_panel = QFrame()
        self.settings_panel.setObjectName("updateSettingsPanel")
        self.settings_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.settings_panel.hide()
        s_lay = QVBoxLayout(self.settings_panel)
        s_lay.setContentsMargins(16, 14, 16, 14)
        s_lay.setSpacing(12)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(12)

        self.chk_auto_check = QCheckBox("Periksa pembaruan otomatis saat aplikasi dibuka")
        self.chk_auto_check.setChecked(bool(self.config.auto_check))
        form.addRow("", self.chk_auto_check)

        self.edit_repo = QLineEdit(self.config.repo or DEFAULT_UPDATE_REPO)
        self.edit_repo.setMinimumHeight(34)
        self.edit_repo.setPlaceholderText("pemilik/nama-repo (mis. ilhampoetra70-ai/PDPB-BAWASLU)")
        form.addRow("Repositori GitHub:", self.edit_repo)

        manifest_row = QHBoxLayout()
        manifest_row.setSpacing(8)
        self.edit_manifest = QLineEdit(self.config.manifest_url)
        self.edit_manifest.setMinimumHeight(34)
        self.edit_manifest.setPlaceholderText("Opsional: URL latest.json atau folder jaringan/lokal")
        manifest_row.addWidget(self.edit_manifest, 1)
        self.btn_pick_folder = QPushButton("Pilih Folder...")
        self.btn_pick_folder.setFixedHeight(34)
        self.btn_pick_folder.clicked.connect(self._pick_manifest_folder)
        manifest_row.addWidget(self.btn_pick_folder)
        form.addRow("Manifest / Folder LAN:", manifest_row)

        self.edit_token = QLineEdit(self.config.token)
        self.edit_token.setMinimumHeight(34)
        self.edit_token.setEchoMode(QLineEdit.Password)
        self.edit_token.setPlaceholderText("Opsional: Token GitHub (untuk repo privat)")
        form.addRow("Token GitHub:", self.edit_token)

        s_lay.addLayout(form)

        s_btn_row = QHBoxLayout()
        s_btn_row.addStretch()
        self.btn_save_check = QPushButton("Simpan && Periksa")
        self.btn_save_check.setFixedHeight(34)
        self.btn_save_check.clicked.connect(self._save_and_check)
        s_btn_row.addWidget(self.btn_save_check)
        s_lay.addLayout(s_btn_row)

        root.addWidget(self.settings_panel)

        # Action row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_check = QPushButton("  Periksa Sekarang")
        self.btn_check.setFixedHeight(36)
        self.btn_check.setIcon(get_qta_icon("fa5s.sync-alt", icon_col))
        self.btn_check.clicked.connect(self.start_check)
        btn_row.addWidget(self.btn_check)

        self.btn_local_zip = QPushButton("  Pasang dari ZIP Lokal...")
        self.btn_local_zip.setFixedHeight(36)
        self.btn_local_zip.setIcon(get_qta_icon("fa5s.file-archive", icon_col))
        self.btn_local_zip.clicked.connect(self._choose_local_zip)
        btn_row.addWidget(self.btn_local_zip)

        btn_row.addStretch()

        self.btn_install = QPushButton("  Perbarui && Mulai Ulang")
        self.btn_install.setObjectName("btnPrimary")
        self.btn_install.setFixedHeight(36)
        self.btn_install.setIcon(get_qta_icon("fa5s.download", "#FFFFFF"))
        self.btn_install.setEnabled(False)
        self.btn_install.clicked.connect(self.start_one_click_update)
        btn_row.addWidget(self.btn_install)

        self.btn_close = QPushButton("Tutup")
        self.btn_close.setFixedHeight(36)
        self.btn_close.clicked.connect(self._handle_close_or_cancel)
        btn_row.addWidget(self.btn_close)

        root.addLayout(btn_row)

    def _apply_local_styles(self):
        tokens = get_theme_tokens(self.is_dark_mode)
        badge_bg = "#1E3A8A" if self.is_dark_mode else "#DBEAFE"
        badge_fg = "#DBEAFE" if self.is_dark_mode else "#1E40AF"
        self.lbl_mode_badge.setStyleSheet(
            f"background-color: {badge_bg}; color: {badge_fg}; "
            "font-weight: 700; padding: 3px 10px; border-radius: 10px;"
        )
        card_style = (
            f"QFrame#updateHeaderCard, QFrame#updateSettingsPanel {{"
            f" background-color: {tokens['card_bg']};"
            f" border: 1px solid {tokens['border']};"
            f" border-radius: 8px; }}"
            f" QTextEdit#updateNotesEdit {{"
            f" font-family: 'Roboto', 'Inter', 'Segoe UI', Arial, sans-serif;"
            f" font-size: 13px; padding: 10px 12px; }}"
        )
        self.setStyleSheet(card_style)
        self.lbl_install_dir.setStyleSheet(f"color: {tokens['muted']};")
        self.lbl_package_meta.setStyleSheet(f"color: {tokens['muted']};")

    def _toggle_settings_panel(self):
        show = self.btn_toggle_settings.isChecked()
        if show:
            self._collapsed_height = self.height()
            self.settings_panel.show()
            panel_h = max(210, self.settings_panel.sizeHint().height())
            screen = QApplication.primaryScreen()
            max_h = (screen.availableGeometry().height() - 60) if screen else 860
            self.resize(self.width(), min(max_h, self._collapsed_height + panel_h + 14))
        else:
            self.settings_panel.hide()
            self.resize(self.width(), max(self.minimumHeight(), self._collapsed_height))

    def _pick_manifest_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Pilih Folder Rilis Pembaruan", str(self.install_dir))
        if folder:
            self.edit_manifest.setText(folder)

    def _collect_config_from_inputs(self):
        return UpdateConfig(
            repo=(self.edit_repo.text().strip() or DEFAULT_UPDATE_REPO),
            manifest_url=self.edit_manifest.text().strip(),
            token=self.edit_token.text().strip(),
            auto_check=self.chk_auto_check.isChecked(),
        )

    def _save_and_check(self):
        self.config = self._collect_config_from_inputs()
        save_update_config(self.config, self.preferences)
        self.start_check()

    def _set_busy(self, busy, phase_text=""):
        self.btn_check.setEnabled(not busy)
        self.btn_local_zip.setEnabled(not busy)
        self.btn_save_check.setEnabled(not busy)
        self.btn_install.setEnabled((not busy) and self.current_info is not None)
        self.btn_close.setText("Batalkan" if self._stage_worker and self._stage_worker.isRunning() else "Tutup")
        if busy:
            self.lbl_progress.setText(phase_text or "Memproses...")
            self.lbl_progress.show()
            self.progress_bar.show()
        else:
            if not phase_text:
                self.lbl_progress.hide()
                self.progress_bar.hide()

    def start_check(self):
        if self._check_worker and self._check_worker.isRunning():
            return
        self.config = self._collect_config_from_inputs()
        self.lbl_status.setText("Sedang memeriksa pembaruan...")
        self.progress_bar.setRange(0, 0)
        self._set_busy(True, "Menghubungi sumber pembaruan...")
        worker = UpdateCheckWorker(
            self.config,
            current_version=self.current_version,
            mode=self.install_mode,
            parent=None,
        )
        self._check_worker = worker
        self._detached_workers.append(worker)
        worker.finished_check.connect(self._on_check_finished)
        worker.failed_check.connect(self._on_check_failed)
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(lambda w=worker: self._detached_workers.remove(w) if w in self._detached_workers else None)
        worker.start()

    def _on_check_finished(self, result: UpdateCheckResult):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.last_check_result = result
        self._apply_check_result(result)
        self._set_busy(False)

    def _on_check_failed(self, error_msg: str):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.current_info = None
        self.lbl_package_meta.hide()
        self.lbl_status.setText(f"Pemeriksaan pembaruan belum berhasil:<br>{html.escape(error_msg)}")
        self._set_busy(False)

    def _apply_check_result(self, result: UpdateCheckResult):
        info = result.info
        self.current_info = info
        if info is None:
            self.lbl_status.setText("Belum ada informasi rilis.")
            self.lbl_package_meta.hide()
            self.btn_install.setEnabled(False)
            return

        if info.is_newer:
            self.lbl_status.setText(
                f"<b>Pembaruan tersedia: {info.tag}</b> (saat ini {format_version_label(self.current_version)}). "
                "Klik <b>Perbarui & Mulai Ulang</b> untuk memasang dalam 1 klik."
            )
            self.btn_install.setText(f"  Perbarui ke {info.tag} && Mulai Ulang")
        else:
            self.lbl_status.setText(
                f"Aplikasi sudah menggunakan versi terbaru ({format_version_label(self.current_version)}). "
                f"Rilis terdeteksi: {info.tag}."
            )
            self.btn_install.setText(f"  Pasang Ulang {info.tag}")

        sha_txt = f"{info.sha256[:12]}..." if info.sha256 else "tidak tersedia"
        self.lbl_package_meta.setText(
            f"Sumber: {result.source_label}  •  Berkas: {info.asset_name}  •  "
            f"Ukuran: {_format_bytes(info.size_bytes)}  •  SHA-256: {sha_txt}"
        )
        self.lbl_package_meta.show()
        self.txt_notes.setPlainText(info.notes or f"Paket rilis {info.tag} ({info.asset_name}).")
        self.btn_install.setEnabled(True)

    def _choose_local_zip(self):
        fn, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Berkas ZIP Pembaruan",
            str(self.install_dir),
            "Arsip Pembaruan (*.zip)",
        )
        if not fn:
            return
        try:
            info = inspect_local_zip(fn, current_version=self.current_version, mode=self.install_mode)
        except UpdateError as exc:
            QMessageBox.warning(self, "Berkas ZIP Tidak Cocok", str(exc))
            return

        self.current_info = info
        self.last_check_result = UpdateCheckResult(
            current_version=self.current_version,
            mode=self.install_mode,
            update_available=info.is_newer,
            info=info,
            checked_at="",
            source_label="ZIP Lokal (Offline)",
        )
        if info.is_newer:
            self.lbl_status.setText(
                f"<b>Paket lokal siap dipasang: {info.tag}</b>. "
                "Klik <b>Perbarui & Mulai Ulang</b> untuk memasang."
            )
            self.btn_install.setText(f"  Perbarui ke {info.tag} && Mulai Ulang")
        else:
            self.lbl_status.setText(
                f"Paket lokal terdeteksi: {info.tag} (versi terpasang saat ini {format_version_label(self.current_version)})."
            )
            self.btn_install.setText(f"  Pasang {info.tag} && Mulai Ulang")
        sha_txt = f"{info.sha256[:12]}..." if info.sha256 else "tidak disertakan"
        self.lbl_package_meta.setText(
            f"Sumber: {info.local_path}  •  Ukuran: {_format_bytes(info.size_bytes)}  •  SHA-256: {sha_txt}"
        )
        self.lbl_package_meta.show()
        self.txt_notes.setPlainText(
            info.notes or f"Pemasangan offline dari berkas lokal:\n{info.local_path}"
        )
        self.btn_install.setEnabled(True)

    def start_one_click_update(self):
        if not self.current_info:
            return
        if self._stage_worker and self._stage_worker.isRunning():
            return

        if not self.current_info.is_newer:
            reply = QMessageBox.question(
                self,
                "Konfirmasi Pemasangan",
                f"Versi pada paket ({self.current_info.tag}) tidak lebih baru dari versi terpasang "
                f"({format_version_label(self.current_version)}).\n\nTetap lanjutkan pemasangan?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        if self.install_mode == "unpacked" and git_is_dirty(self.install_dir):
            reply = QMessageBox.warning(
                self,
                "Perubahan Kode Lokal Terdeteksi",
                "Folder kode sumber ini memiliki perubahan lokal yang belum di-commit di Git.\n"
                "Pembaruan akan mencadangkan sementara lalu mengganti berkas kode sumber "
                "(folder data/, .git/, build/, dan dist/ tetap aman).\n\nLanjutkan pembaruan?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self._set_busy(True, "Menyiapkan paket pembaruan...")
        self._stage_worker = UpdateStageWorker(
            self.current_info,
            token=self.config.token,
            parent=self,
        )
        self._stage_worker.progress_changed.connect(self._on_stage_progress)
        self._stage_worker.finished_stage.connect(self._on_stage_finished)
        self._stage_worker.failed_stage.connect(self._on_stage_failed)
        self._stage_worker.start()

    def _on_stage_progress(self, phase: str, done: int, total: int):
        labels = {
            "download": "Mengunduh paket pembaruan",
            "copy": "Menyalin berkas paket lokal",
            "verify": "Memverifikasi integritas SHA-256",
            "extract": "Mengekstrak berkas aplikasi",
        }
        prefix = labels.get(phase, "Memproses")
        if total > 0:
            pct = max(0, min(100, int((done / total) * 100)))
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            if phase == "download":
                self.lbl_progress.setText(f"{prefix}... {_format_bytes(done)} / {_format_bytes(total)} ({pct}%)")
            else:
                self.lbl_progress.setText(f"{prefix}... ({pct}%)")
        else:
            self.progress_bar.setRange(0, 0)
            self.lbl_progress.setText(f"{prefix}... {_format_bytes(done)}")

    def _on_stage_failed(self, error_msg: str):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self._set_busy(False)
        QMessageBox.critical(self, "Pembaruan Gagal", error_msg)

    def _on_stage_finished(self, staged):
        self.lbl_progress.setText("Menerapkan pembaruan dan memulai ulang aplikasi...")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        parent_win = self.parent()
        if self.preferences is not None:
            try:
                self.preferences.sync()
            except Exception:
                pass
        if parent_win is not None and hasattr(parent_win, "report_workspace"):
            try:
                parent_win.report_workspace.cleanup()
            except Exception:
                pass

        try:
            launch_update_helper(
                staged,
                app_dir=self.install_dir,
                current_version=self.current_version,
                relaunch=True,
                wait_for_completion=False,
            )
        except Exception as exc:
            self._set_busy(False)
            QMessageBox.critical(self, "Gagal Menjalankan Pemasang", str(exc))
            return

        if self._stage_worker and self._stage_worker.isRunning():
            self._stage_worker.wait(2000)
        self.accept()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _persist_auto_check_preference(self):
        if hasattr(self, 'chk_auto_check') and getattr(self, 'preferences', None) is not None:
            self.preferences.setValue("update/auto_check", bool(self.chk_auto_check.isChecked()))
            self.preferences.sync()

    def done(self, result):
        self._persist_auto_check_preference()
        super().done(result)

    def _handle_close_or_cancel(self):
        if self._stage_worker and self._stage_worker.isRunning():
            self._stage_worker.cancel()
            self.lbl_progress.setText("Membatalkan...")
            return
        self.reject()

    def closeEvent(self, event):
        self._persist_auto_check_preference()
        if self._stage_worker and self._stage_worker.isRunning():
            self._stage_worker.cancel()
            if not self._stage_worker.wait(1500):
                self._stage_worker.setParent(None)
                self._detached_workers.append(self._stage_worker)
        if self._check_worker is not None:
            try:
                self._check_worker.finished_check.disconnect(self._on_check_finished)
                self._check_worker.failed_check.disconnect(self._on_check_failed)
            except Exception:
                pass
            if self._check_worker.isRunning():
                self._check_worker.wait(500)
        super().closeEvent(event)
