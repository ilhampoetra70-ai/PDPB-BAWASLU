# Susunan halaman; perhitungan dan arsip berada di modul terpisah.
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QTextEdit, QStackedWidget, QTabWidget,
    QTableWidget, QHeaderView, QScrollArea, QMenu, QSizePolicy, QButtonGroup)
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from app_style import get_qta_icon, ModernKPICardQt, ReadableTable, load_bawaslu_emblem_pixmap
from app_version import format_version_label
from analysis_views import AnalysisGraph

class WorkspacePages:
    def _setup_page_data(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)
        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(2, 0, 2, 0)
        self.lbl_workflow_stepper = QLabel('① Buka data  →  ② Atur pemilih awal  →  ③ Pemeriksaan  →  ④ Tetapkan final')
        self.lbl_workflow_stepper.setWordWrap(True)
        filter_row.addWidget(self.lbl_workflow_stepper, 1)
        self.txt_table_filter = QLineEdit()
        self.txt_table_filter.setPlaceholderText('Cari kecamatan pada tabel… (Ctrl+F)')
        self.txt_table_filter.setClearButtonEnabled(True)
        self.txt_table_filter.setFixedWidth(240)
        self.txt_table_filter.textChanged.connect(self._filter_data_tables)
        filter_row.addWidget(self.txt_table_filter)
        outer.addLayout(filter_row)
        self.data_tabs = QTabWidget()
        outer.addWidget(self.data_tabs, 1)
        period_page = QWidget()
        layout = QVBoxLayout(period_page)
        hint = QLabel('Buka data → periksa tahun dan triwulan → atur angka awal → periksa hasil → tetapkan final.')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        actions = QHBoxLayout()
        self.btn_comp_add = QPushButton('Tambah berkas')
        self.btn_comp_add.setObjectName('btnPrimary')
        self.btn_comp_add.clicked.connect(self.add_timeline_files_dialog)
        actions.addWidget(self.btn_comp_add)
        self.btn_use_record = QPushButton('Gunakan berkas dipilih')
        self.btn_use_record.clicked.connect(self.set_selected_primary)
        actions.addWidget(self.btn_use_record)
        baseline = QPushButton('Atur pemilih awal')
        baseline.clicked.connect(self.open_baseline_dialog)
        actions.addWidget(baseline)
        actions.addStretch()
        manage = QPushButton('Kelola berkas')
        menu = QMenu(manage)
        menu.addAction('Tautkan atau tinjau sumber', self.relink_selected_record)
        menu.addAction('Simpan salinan data', self.save_snapshot_action)
        menu.addAction('Bandingkan dua berkas / periode (Diff)', self.show_revision_diff_dialog)
        menu.addSeparator()
        menu.addAction('Hapus entri dipilih', self.remove_selected_timeline_item)
        manage.setMenu(menu)
        actions.addWidget(manage)
        layout.addLayout(actions)
        self.lbl_record_selection = QLabel('Pilih berkas pada tabel untuk mengelolanya. Periode yang ditampilkan tetap tercantum di bagian atas.')
        self.lbl_record_selection.setWordWrap(True)
        layout.addWidget(self.lbl_record_selection)
        self.table_timeline_repo = QTableWidget(0, 7)
        self.table_timeline_repo.setHorizontalHeaderLabels(['No', 'Periode', 'Berkas', 'Keadaan', 'Pemilih', 'Baru', 'TMS'])
        self.table_timeline_repo.verticalHeader().hide()
        self.table_timeline_repo.setAlternatingRowColors(True)
        self.table_timeline_repo.setSelectionBehavior(QTableWidget.SelectRows)
        self.table_timeline_repo.setSelectionMode(QTableWidget.SingleSelection)
        self.table_timeline_repo.itemSelectionChanged.connect(self._record_selection_changed)
        layout.addWidget(self.table_timeline_repo, 1)
        self.lbl_final_status = QLabel('Pilih periode untuk menetapkan data final.')
        self.lbl_final_status.setWordWrap(True)
        layout.addWidget(self.lbl_final_status)
        final_actions = QHBoxLayout()
        self.btn_finalize = QPushButton('Tetapkan final')
        self.btn_finalize.setObjectName('btnPrimary')
        self.btn_finalize.clicked.connect(self.finalize_period_action)
        self.btn_reopen = QPushButton('Buka perbaikan')
        self.btn_reopen.clicked.connect(self.reopen_period_action)
        self.btn_final_history = QPushButton('Riwayat final')
        self.btn_final_history.clicked.connect(self.show_final_history)
        self.btn_revision_diff = QPushButton('Bandingkan revisi')
        self.btn_revision_diff.clicked.connect(self.show_revision_diff_dialog)
        for button in (self.btn_finalize, self.btn_reopen, self.btn_final_history, self.btn_revision_diff):
            final_actions.addWidget(button)
        final_actions.addStretch()
        layout.addLayout(final_actions)
        backup_actions = QHBoxLayout()
        backup_actions.addWidget(QLabel('Arsip komputer ini:'))
        for title, callback in (('Cadangkan seluruh periode', self.backup_periods_action), ('Pulihkan cadangan', self.restore_periods_action)):
            button = QPushButton(title)
            button.clicked.connect(callback)
            backup_actions.addWidget(button)
        backup_actions.addStretch()
        layout.addLayout(backup_actions)
        self.period_archive_page = period_page
        self.stacked_pages.addWidget(page)

    def _init_ui(self):
        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)

        main_hlay = QHBoxLayout(central)
        main_hlay.setContentsMargins(0, 0, 0, 0)
        main_hlay.setSpacing(0)

        # 1. Left Sidebar Navigation
        main_hlay.addWidget(self._build_sidebar())

        # 2. Right Workspace (Top Bar + KPI Cards + Stacked Pages)
        right_panel = QWidget()
        right_vlay = QVBoxLayout(right_panel)
        right_vlay.setContentsMargins(0, 0, 0, 0)
        right_vlay.setSpacing(0)

        right_vlay.addWidget(self._build_top_bar())
        self.kpi_area = self._build_kpi_area()
        right_vlay.addWidget(self.kpi_area)

        # Stacked Pages
        self.stacked_pages = QStackedWidget()
        self.stacked_pages.setContentsMargins(18, 10, 18, 14)

        self._setup_page_dashboard()
        self._setup_page_data()
        self._setup_page_forma()
        self._setup_page_tms()
        self._setup_page_baru_ubah()
        self._setup_page_disabilitas()
        self._setup_page_gender()
        self._setup_page_growth()
        self.data_tabs.addTab(self.period_archive_page, 'Periode dan arsip')
        self.data_tabs.setCurrentIndex(0)
        self._setup_page_narasi()
        self._setup_page_komparasi()
        self._setup_page_laporan()
        self._setup_page_uji_petik()

        right_vlay.addWidget(self.stacked_pages, 1)
        main_hlay.addWidget(right_panel, 1)

        self._wire_region_details()
        self.statusBar().showMessage("Mulai dengan Buka data, lalu periksa periode dan angka awal.")


    def _build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setAttribute(Qt.WA_StyledBackground, True)
        sidebar.setMinimumWidth(228)
        self.sidebar = sidebar

        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(16, 20, 16, 16)
        lay.setSpacing(10)

        # Brand / Logo Header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        diamond_icon = QLabel()
        emblem = load_bawaslu_emblem_pixmap(24)
        if not emblem.isNull():
            diamond_icon.setPixmap(emblem)
            diamond_icon.setFixedWidth(26)
        else:
            diamond_icon.setPixmap(get_qta_icon("fa5s.vote-yea", "#2563EB").pixmap(20, 20))
            diamond_icon.setFixedWidth(22)

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(1)
        b_title = QLabel("REKAP PDPB")
        b_title.setObjectName("brandTitle")
        b_sub = QLabel("Bawaslu Kab. Tojo Una-Una")
        b_sub.setObjectName("brandSubtitle")
        self.lbl_brand_sub = b_sub
        brand_text_col.addWidget(b_title)
        brand_text_col.addWidget(b_sub)

        brand_row.addWidget(diamond_icon)
        brand_row.addLayout(brand_text_col)
        lay.addLayout(brand_row)

        lay.addSpacing(16)

        # Nav Buttons with crisp vector icons (QtAwesome)
        self.nav_items_data = [
            ("Ringkasan",            "fa5s.tachometer-alt",  0),
            ("Data && Periode",      "fa5s.folder-open",     1),
            ("Pemeriksaan",          "fa5s.search",          2),
            ("Uji Petik && Skrining","fa5s.clipboard-check", 5),
            ("Perbandingan",         "fa5s.chart-line",      3),
            ("Laporan",              "fa5s.file-alt",        4),
        ]

        self.nav_buttons = []
        for label, icon_name, idx in self.nav_items_data:
            btn = QPushButton(f"  {label}")
            btn.setProperty("class", "navBtn")
            btn.setCheckable(True)
            btn.setIcon(get_qta_icon(icon_name, "#A59AC5" if self.is_dark_mode else "#64748B"))
            btn.setIconSize(QSize(16, 16))
            btn.clicked.connect(lambda checked=False, i=idx: self._switch_nav_page(i))
            lay.addWidget(btn)
            self.nav_buttons.append(btn)

        if self.nav_buttons:
            self.nav_buttons[0].setChecked(True)

        lay.addStretch()

        self.btn_profile = QPushButton("  Pengaturan Lembaga")
        self.btn_profile.setIcon(get_qta_icon('fa5s.building', '#94A3B8' if self.is_dark_mode else '#64748B'))
        self.btn_profile.setToolTip('Atur tingkat Bawaslu (Provinsi / Kab-Kota), wilayah pengawasan, dan Kop Surat')
        self.btn_profile.clicked.connect(self.open_profile_settings)
        lay.addWidget(self.btn_profile)

        self.btn_update = QPushButton(f"  Pembaruan · {format_version_label()}")
        self.btn_update.setIcon(get_qta_icon('fa5s.sync-alt', '#94A3B8' if self.is_dark_mode else '#64748B'))
        self.btn_update.setToolTip('Periksa atau pasang pembaruan aplikasi (online atau ZIP lokal)')
        self.btn_update.clicked.connect(self.open_update_dialog)
        lay.addWidget(self.btn_update)

        help_button = QPushButton('  Panduan singkat')
        help_button.setIcon(get_qta_icon('fa5s.question-circle', '#94A3B8' if self.is_dark_mode else '#64748B'))
        help_button.clicked.connect(self.show_quick_help)
        self.btn_help = help_button
        lay.addWidget(help_button)

        about_button = QPushButton('  Tentang Aplikasi')
        about_button.setIcon(get_qta_icon('fa5s.info-circle', '#94A3B8' if self.is_dark_mode else '#64748B'))
        about_button.setToolTip('Informasi pengembang, versi, dan fitur utama aplikasi')
        about_button.clicked.connect(self.show_about_dialog)
        self.btn_about = about_button
        lay.addWidget(about_button)
        font_row = QHBoxLayout()
        font_row.addWidget(QLabel('Teks'))
        for label, step in (('A−', -1), ('A+', 1)):
            button = QPushButton(label)
            button.setFixedWidth(44)
            button.setStyleSheet('padding: 6px 8px;')
            button.setAccessibleName('Perkecil teks' if step < 0 else 'Perbesar teks')
            button.clicked.connect(lambda checked=False, delta=step: self.change_text_size(delta))
            font_row.addWidget(button)
        lay.addLayout(font_row)

        return sidebar


    def _build_top_bar(self):
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bar.setFixedHeight(60)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(20, 0, 20, 0)
        lay.setSpacing(10)

        self.lbl_breadcrumb_current = QLabel("Ringkasan")
        self.lbl_breadcrumb_current.setObjectName("breadcrumbCurrent")
        lay.addWidget(self.lbl_breadcrumb_current)

        lay.addStretch()

        # File indicator & Picker
        self.combo_active_period = QComboBox()
        self.combo_active_period.setMinimumWidth(210)
        self.combo_active_period.setToolTip("Data periode ini dipakai untuk seluruh halaman dan laporan.")
        self.combo_active_period.setAccessibleName('Periode yang sedang ditampilkan')
        self.combo_active_period.currentIndexChanged.connect(self._active_period_changed)
        lay.addWidget(self.combo_active_period)

        self.txt_file = QLineEdit()
        self.txt_file.setReadOnly(True)
        self.txt_file.setPlaceholderText("Belum ada berkas")
        self.txt_file.setFixedWidth(145)
        self.txt_file.setFixedHeight(34)
        self.txt_file.hide()  # Rincian berkas berada di Data & Periode.

        btn_browse = QPushButton("  Buka data")
        btn_browse.setIcon(get_qta_icon("fa5s.folder-open", "#FFFFFF"))
        btn_browse.setObjectName("btnPrimary")
        btn_browse.setFixedHeight(34)
        btn_browse.clicked.connect(self.browse_file)
        lay.addWidget(btn_browse)

        # Audit Badge
        self.lbl_audit_badge = QLabel("BELUM ADA DATA")
        self.lbl_audit_badge.setAutoFillBackground(True)
        self.lbl_audit_badge.setAlignment(Qt.AlignCenter)
        self.lbl_audit_badge.setFixedHeight(32)
        self._apply_badge_style("neutral")
        lay.addWidget(self.lbl_audit_badge)

        # Theme Toggle Button
        self.btn_theme = QPushButton("  Gelap")
        self.btn_theme.setIcon(get_qta_icon("fa5s.moon", "#475569"))
        self.btn_theme.setObjectName("btnThemeToggle")
        self.btn_theme.setFixedHeight(34)
        self.btn_theme.clicked.connect(self.toggle_theme)
        lay.addWidget(self.btn_theme)

        return bar


    def _build_kpi_area(self):
        area = QWidget()
        area.setMinimumHeight(102)
        area.setMaximumHeight(126)
        lay = QHBoxLayout(area)
        lay.setContentsMargins(18, 4, 18, 6)
        lay.setSpacing(10)

        # 6 Cards styled with circular avatar icon badges
        self.kpi_aktif = ModernKPICardQt("Pemilih Aktif", "—", "L: —  •  P: —  •  — TPS", "fa5s.users", "#DBEAFE", "#2563EB")
        self.kpi_baru  = ModernKPICardQt("Pemilih Baru", "—", "Periode ini", "fa5s.user-plus", "#D1FAE5", "#059669")
        self.kpi_tms   = ModernKPICardQt("Pemilih TMS", "—", "Periode ini", "fa5s.user-minus", "#FEE2E2", "#DC2626")
        self.kpi_ubah  = ModernKPICardQt("Ubah Data", "—", "Periode ini", "fa5s.user-edit", "#FEF3C7", "#D97706")
        self.kpi_audit = ModernKPICardQt("Jumlah cocok", "—", "Hasil hitung dan Sidalih", "fa5s.balance-scale", "#E0E7FF", "#4F46E5")
        self.kpi_dis   = ModernKPICardQt("Disabilitas", "—", "—% dari pemilih", "fa5s.wheelchair", "#F3E8FF", "#7C3AED")

        for card in [self.kpi_aktif, self.kpi_baru, self.kpi_tms,
                     self.kpi_ubah, self.kpi_audit, self.kpi_dis]:
            lay.addWidget(card)

        return area


    def _setup_page_dashboard(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        tb = QWidget()
        tb.setObjectName("dashboardToolbar")
        tb.setAttribute(Qt.WA_StyledBackground, True)
        tb_lay = QHBoxLayout(tb)
        tb_lay.setContentsMargins(12, 8, 12, 8)
        tb_lay.setSpacing(12)

        self.lbl_dashboard_period = QLabel("Buka berkas untuk melihat ikhtisar")
        tb_lay.addWidget(self.lbl_dashboard_period)
        tb_lay.addStretch()
        btn_flow = QPushButton("  Alur angka")
        btn_flow.setIcon(get_qta_icon("fa5s.project-diagram", "#64748B"))
        btn_flow.setFixedHeight(32)
        btn_flow.clicked.connect(self._show_reconciliation_flow)
        tb_lay.addWidget(btn_flow)
        btn_comp = QPushButton("  Detail tren")
        btn_comp.setIcon(get_qta_icon("fa5s.chart-line", "#3B82F6"))
        btn_comp.setFixedHeight(32)
        btn_comp.clicked.connect(self._open_trend_detail)
        tb_lay.addWidget(btn_comp)

        btn_png = QPushButton("  Simpan grafik")
        btn_png.setIcon(get_qta_icon("fa5s.download", "#64748B"))
        btn_png.setFixedHeight(32)
        btn_png.clicked.connect(self.export_dashboard_png)
        tb_lay.addWidget(btn_png)

        lay.addWidget(tb)

        self.lbl_dashboard_audit = QLabel("Status pemeriksaan muncul setelah berkas dibuka.")
        self.lbl_dashboard_audit.setWordWrap(True)
        self.lbl_dashboard_audit.setObjectName("dashboardToolbar")
        self.lbl_dashboard_audit.setStyleSheet("padding: 9px 12px;")
        lay.addWidget(self.lbl_dashboard_audit)

        self.fig_dashboard = Figure(figsize=(12, 5.2), dpi=100)
        grid = self.fig_dashboard.add_gridspec(2, 2, width_ratios=(1.3, 1), hspace=0.42)
        self.ax_dashboard_change = self.fig_dashboard.add_subplot(grid[:, 0])
        self.ax_dashboard_reasons = self.fig_dashboard.add_subplot(grid[0, 1])
        self.ax_dashboard_trend = self.fig_dashboard.add_subplot(grid[1, 1])
        self.canvas_dashboard = FigureCanvas(self.fig_dashboard)
        self.canvas_dashboard.setMinimumHeight(440)
        scroll = QScrollArea()
        scroll.setWidget(self.canvas_dashboard)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        lay.addWidget(scroll, 1)

        self.stacked_pages.addWidget(w)


    def _setup_page_forma(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top export bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Form A.DPB3</b>")
        bl.addWidget(lbl)
        bl.addStretch()

        # Segmented view switch buttons
        forma_seg_frame = QFrame()
        forma_seg_frame.setObjectName("segmentedContainer")
        forma_seg_lay = QHBoxLayout(forma_seg_frame)
        forma_seg_lay.setContentsMargins(2, 2, 2, 2)
        forma_seg_lay.setSpacing(2)

        self.btn_forma_view_tbl = QPushButton("  Tabel")
        self.btn_forma_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_forma_view_tbl.setCheckable(True)
        self.btn_forma_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_forma_view_chart = QPushButton("  Grafik")
        self.btn_forma_view_chart.setProperty("class", "segmentedBtn")
        self.btn_forma_view_chart.setCheckable(True)
        self.btn_forma_view_chart.setIcon(get_qta_icon("fa5s.chart-bar", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_forma_view_tbl.clicked.connect(lambda: self._switch_forma_view(0))
        self.btn_forma_view_chart.clicked.connect(lambda: self._switch_forma_view(1))

        forma_seg_lay.addWidget(self.btn_forma_view_tbl)
        forma_seg_lay.addWidget(self.btn_forma_view_chart)
        bl.addWidget(forma_seg_frame)

        btn_excel = QPushButton("  Ekspor Excel")
        btn_excel.setIcon(get_qta_icon("fa5s.file-excel", "#FFFFFF"))
        btn_excel.setObjectName("btnSuccess")
        btn_excel.setFixedHeight(30)
        btn_excel.clicked.connect(self.export_excel_action)
        bl.addWidget(btn_excel)
        lay.addWidget(bar)

        # Stacked Container for Table vs Chart
        self.stack_forma = QStackedWidget()

        # View 0: Full-Height Clean Data Table
        self.table_forma = ReadableTable()
        self.table_forma.setColumnCount(10)
        self.table_forma.setHorizontalHeaderLabels([
            "No", "Nama Kecamatan", "Pemilih Awal (C3)", "Total TMS", "Total Baru",
            "Hasil BA (C3-TMS+Baru)", "Sidalih KPU", "Selisih (+/-)", "Jumlah TPS", "Disabilitas"
        ])
        self.table_forma.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_forma.setAlternatingRowColors(True)
        self.table_forma.verticalHeader().setVisible(False)
        self.table_forma.setShowGrid(True)
        self.stack_forma.addWidget(self.table_forma)

        # View 1: regional comparison with a county-wide gender composition pie.
        self.widget_forma_chart = QWidget()
        fcl = QHBoxLayout(self.widget_forma_chart)
        fcl.setContentsMargins(0, 0, 0, 0)
        fcl.setSpacing(10)
        self.fig_forma_regions = Figure(figsize=(8, 6), dpi=100)
        self.ax_forma_regions = self.fig_forma_regions.add_subplot(111)
        self.canvas_forma_regions = FigureCanvas(self.fig_forma_regions)
        fcl.addWidget(self.canvas_forma_regions, 7)
        gender_panel = QWidget()
        gender_layout = QVBoxLayout(gender_panel)
        gender_layout.setContentsMargins(0, 0, 0, 0)
        self.fig_forma_gender = Figure(figsize=(4.5, 6), dpi=100)
        self.ax_forma_gender = self.fig_forma_gender.add_subplot(111)
        self.canvas_forma_gender = FigureCanvas(self.fig_forma_gender)
        gender_layout.addWidget(self.canvas_forma_gender, 1)
        self.lbl_forma_gender_note = QLabel()
        self.lbl_forma_gender_note.setWordWrap(True)
        gender_layout.addWidget(self.lbl_forma_gender_note)
        fcl.addWidget(gender_panel, 4)
        self.stack_forma.addWidget(self.widget_forma_chart)

        lay.addWidget(self.stack_forma, 1)
        self._switch_forma_view(1)

        self.data_tabs.addTab(w, 'Rekap pemilih')


    def _setup_page_tms(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Pemilih tidak memenuhi syarat (TMS)</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        tms_seg_frame = QFrame()
        tms_seg_frame.setObjectName("segmentedContainer")
        tms_seg_lay = QHBoxLayout(tms_seg_frame)
        tms_seg_lay.setContentsMargins(2, 2, 2, 2)
        tms_seg_lay.setSpacing(2)

        self.btn_tms_view_tbl = QPushButton("  Tabel")
        self.btn_tms_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_tms_view_tbl.setCheckable(True)
        self.btn_tms_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_tms_view_chart = QPushButton("  Grafik")
        self.btn_tms_view_chart.setProperty("class", "segmentedBtn")
        self.btn_tms_view_chart.setCheckable(True)
        self.btn_tms_view_chart.setIcon(get_qta_icon("fa5s.chart-pie", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_tms_view_tbl.clicked.connect(lambda: self._switch_tms_view(0))
        self.btn_tms_view_chart.clicked.connect(lambda: self._switch_tms_view(1))

        tms_seg_lay.addWidget(self.btn_tms_view_tbl)
        tms_seg_lay.addWidget(self.btn_tms_view_chart)

        bl.addStretch()
        bl.addWidget(QLabel("Ukuran"))
        self.combo_tms_metric = QComboBox()
        self.combo_tms_metric.addItems(["Jumlah", "% dari pemilih awal"])
        self.combo_tms_metric.setMinimumWidth(175)
        self.combo_tms_metric.setToolTip("Persentase TMS dihitung terhadap jumlah pemilih awal per kecamatan.")
        self.combo_tms_metric.currentIndexChanged.connect(self._render_tms_charts)
        self.combo_tms_metric.hide()
        bl.addWidget(self.combo_tms_metric)
        bl.addWidget(tms_seg_frame)
        lay.addWidget(bar)

        # Stacked Container for Table vs Charts
        self.stack_tms = QStackedWidget()

        # View 0: Full-Height Clean Data Table
        self.table_tms = ReadableTable()
        self.table_tms.setColumnCount(11)
        self.table_tms.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Meninggal", "Ganda", "Di Bawah Umur",
            "Pindah Domisili", "WNA", "TNI", "Polri", "TPS Tidak Sesuai", "Total TMS"
        ])
        self.table_tms.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_tms.setAlternatingRowColors(True)
        self.table_tms.verticalHeader().setVisible(False)
        self.table_tms.setShowGrid(True)
        self.stack_tms.addWidget(self.table_tms)

        # View 1: reasons and regional incidence answer different questions.
        self.widget_tms_charts = QWidget()
        tms_c_lay = QHBoxLayout(self.widget_tms_charts)
        tms_c_lay.setContentsMargins(0, 0, 0, 0)
        tms_c_lay.setSpacing(12)

        self.fig_tms_reason = Figure(figsize=(5, 6), dpi=100)
        self.ax_tms_reason = self.fig_tms_reason.add_subplot(111)
        self.canvas_tms_reason = FigureCanvas(self.fig_tms_reason)
        self.fig_tms_bar = Figure(figsize=(7, 6), dpi=100)
        self.ax_tms_bar = self.fig_tms_bar.add_subplot(111)
        self.canvas_tms_bar = FigureCanvas(self.fig_tms_bar)
        tms_c_lay.addWidget(self.canvas_tms_reason, 4)
        tms_c_lay.addWidget(self.canvas_tms_bar, 6)

        self.stack_tms.addWidget(self.widget_tms_charts)

        lay.addWidget(self.stack_tms, 1)
        self._switch_tms_view(1)

        self.data_tabs.addTab(w, 'Tidak memenuhi syarat')


    def _setup_page_baru_ubah(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Pemilih baru dan perubahan data</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        baru_seg_frame = QFrame()
        baru_seg_frame.setObjectName("segmentedContainer")
        baru_seg_lay = QHBoxLayout(baru_seg_frame)
        baru_seg_lay.setContentsMargins(2, 2, 2, 2)
        baru_seg_lay.setSpacing(2)

        self.btn_baru_view_tbl = QPushButton("  Tabel")
        self.btn_baru_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_baru_view_tbl.setCheckable(True)
        self.btn_baru_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_baru_view_chart = QPushButton("  Grafik")
        self.btn_baru_view_chart.setProperty("class", "segmentedBtn")
        self.btn_baru_view_chart.setCheckable(True)
        self.btn_baru_view_chart.setIcon(get_qta_icon("fa5s.exchange-alt", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_baru_view_tbl.clicked.connect(lambda: self._switch_baru_view(0))
        self.btn_baru_view_chart.clicked.connect(lambda: self._switch_baru_view(1))

        baru_seg_lay.addWidget(self.btn_baru_view_tbl)
        baru_seg_lay.addWidget(self.btn_baru_view_chart)

        bl.addStretch()
        bl.addWidget(baru_seg_frame)
        lay.addWidget(bar)

        # Stacked Container for Table vs Charts
        self.stack_baru = QStackedWidget()

        # View 0: Full-Height Clean Data Table
        self.table_baru = ReadableTable()
        self.table_baru.setColumnCount(11)
        self.table_baru.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Baru Lk", "Baru Pr", "Total Baru", "Ubah Lk", "Ubah Pr", "Total Ubah",
            "% Baru Lk", "% Baru Pr", "% Baru dari Aktif"
        ])
        self.table_baru.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_baru.setAlternatingRowColors(True)
        self.table_baru.verticalHeader().setVisible(False)
        self.table_baru.setShowGrid(True)
        self.stack_baru.addWidget(self.table_baru)

        # Regional comparison with a county-wide Baru/Ubah composition pie.
        self.widget_baru_charts = QWidget()
        baru_c_lay = QHBoxLayout(self.widget_baru_charts)
        baru_c_lay.setContentsMargins(0, 0, 0, 0)
        baru_c_lay.setSpacing(10)
        self.fig_baru = Figure(figsize=(9, 6), dpi=100)
        self.ax_baru = self.fig_baru.add_subplot(111)
        self.canvas_baru = FigureCanvas(self.fig_baru)
        baru_c_lay.addWidget(self.canvas_baru, 7)

        baru_pie_panel = QWidget()
        baru_pie_layout = QVBoxLayout(baru_pie_panel)
        baru_pie_layout.setContentsMargins(0, 0, 0, 0)
        baru_pie_layout.setSpacing(4)
        self.fig_baru_pie = Figure(figsize=(4.5, 5.5), dpi=100)
        self.ax_baru_pie = self.fig_baru_pie.add_subplot(111)
        self.canvas_baru_pie = FigureCanvas(self.fig_baru_pie)
        baru_pie_layout.addWidget(self.canvas_baru_pie, 1)
        self.lbl_baru_pie_note = QLabel()
        self.lbl_baru_pie_note.setWordWrap(True)
        self.lbl_baru_pie_note.setContentsMargins(8, 0, 4, 2)
        baru_pie_layout.addWidget(self.lbl_baru_pie_note)
        baru_c_lay.addWidget(baru_pie_panel, 4)

        self.stack_baru.addWidget(self.widget_baru_charts)

        lay.addWidget(self.stack_baru, 1)
        self._switch_baru_view(1)

        self.data_tabs.addTab(w, 'Baru dan perbaikan')


    def _setup_page_disabilitas(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Pemilih disabilitas</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        dis_seg_frame = QFrame()
        dis_seg_frame.setObjectName("segmentedContainer")
        dis_seg_lay = QHBoxLayout(dis_seg_frame)
        dis_seg_lay.setContentsMargins(2, 2, 2, 2)
        dis_seg_lay.setSpacing(2)

        self.btn_dis_view_tbl = QPushButton("  Tabel")
        self.btn_dis_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_dis_view_tbl.setCheckable(True)
        self.btn_dis_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_dis_view_chart = QPushButton("  Grafik")
        self.btn_dis_view_chart.setProperty("class", "segmentedBtn")
        self.btn_dis_view_chart.setCheckable(True)
        self.btn_dis_view_chart.setIcon(get_qta_icon("fa5s.wheelchair", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_dis_view_tbl.clicked.connect(lambda: self._switch_dis_view(0))
        self.btn_dis_view_chart.clicked.connect(lambda: self._switch_dis_view(1))

        dis_seg_lay.addWidget(self.btn_dis_view_tbl)
        dis_seg_lay.addWidget(self.btn_dis_view_chart)

        bl.addStretch()
        bl.addWidget(QLabel("Ukuran"))
        self.combo_dis_metric = QComboBox()
        self.combo_dis_metric.addItems(["Jumlah", "Per 1.000 pemilih"])
        self.combo_dis_metric.setMinimumWidth(175)
        self.combo_dis_metric.setToolTip("Rasio memakai total pemilih aktif per kecamatan.")
        self.combo_dis_metric.currentIndexChanged.connect(self._render_disabilitas_charts)
        self.combo_dis_metric.hide()
        bl.addWidget(self.combo_dis_metric)
        bl.addWidget(dis_seg_frame)
        lay.addWidget(bar)

        # Stacked Container for Table vs Charts
        self.stack_dis = QStackedWidget()

        # View 0: Full-Height Clean Data Table
        self.table_dis = ReadableTable()
        self.table_dis.setColumnCount(9)
        self.table_dis.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Fisik", "Intelektual", "Mental", "Wicara", "Rungu", "Netra", "Total Disabilitas"
        ])
        self.table_dis.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_dis.setAlternatingRowColors(True)
        self.table_dis.verticalHeader().setVisible(False)
        self.table_dis.setShowGrid(True)
        self.stack_dis.addWidget(self.table_dis)

        # View 1: category composition and a normalized regional comparison.
        self.widget_dis_charts = QWidget()
        dis_c_lay = QHBoxLayout(self.widget_dis_charts)
        dis_c_lay.setContentsMargins(0, 0, 0, 0)
        dis_c_lay.setSpacing(12)

        self.fig_dis_types = Figure(figsize=(5, 6), dpi=100)
        self.ax_dis_types = self.fig_dis_types.add_subplot(111)
        self.canvas_dis_types = FigureCanvas(self.fig_dis_types)
        self.fig_dis_regions = Figure(figsize=(7, 6), dpi=100)
        self.ax_dis_regions = self.fig_dis_regions.add_subplot(111)
        self.canvas_dis_regions = FigureCanvas(self.fig_dis_regions)
        dis_c_lay.addWidget(self.canvas_dis_types, 4)
        dis_c_lay.addWidget(self.canvas_dis_regions, 6)

        self.stack_dis.addWidget(self.widget_dis_charts)

        lay.addWidget(self.stack_dis, 1)
        self._switch_dis_view(1)

        self.data_tabs.addTab(w, 'Disabilitas')

    def _setup_page_gender(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.addWidget(QLabel("<b>Proporsi gender per kecamatan</b>"))
        bl.addStretch()

        bl.addWidget(QLabel("Cakupan"))
        self.combo_gender_scope = QComboBox()
        self.combo_gender_scope.addItems(["Pemilih aktif", "Pemilih baru", "Perbaikan data"])
        self.combo_gender_scope.setFixedWidth(160)
        self.combo_gender_scope.currentIndexChanged.connect(self._render_gender_charts)
        bl.addWidget(self.combo_gender_scope)

        seg_frame = QFrame()
        seg_frame.setObjectName("segmentedContainer")
        seg_lay = QHBoxLayout(seg_frame)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)

        self.btn_gender_view_tbl = QPushButton("  Tabel")
        self.btn_gender_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_gender_view_tbl.setCheckable(True)
        self.btn_gender_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_gender_view_chart = QPushButton("  Grafik")
        self.btn_gender_view_chart.setProperty("class", "segmentedBtn")
        self.btn_gender_view_chart.setCheckable(True)
        self.btn_gender_view_chart.setIcon(get_qta_icon("fa5s.venus-mars", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_gender_view_tbl.clicked.connect(lambda: self._switch_gender_view(0))
        self.btn_gender_view_chart.clicked.connect(lambda: self._switch_gender_view(1))

        seg_lay.addWidget(self.btn_gender_view_tbl)
        seg_lay.addWidget(self.btn_gender_view_chart)
        bl.addWidget(seg_frame)
        lay.addWidget(bar)

        self.stack_gender = QStackedWidget()

        self.table_gender = ReadableTable()
        self.table_gender.setColumnCount(13)
        self.table_gender.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Aktif L", "Aktif P", "% L", "% P", "Rasio L/P",
            "Baru L", "Baru P", "% Baru P", "Ubah L", "Ubah P", "Status"
        ])
        self.table_gender.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_gender.setAlternatingRowColors(True)
        self.table_gender.verticalHeader().setVisible(False)
        self.table_gender.setShowGrid(True)
        self.stack_gender.addWidget(self.table_gender)

        self.widget_gender_charts = QWidget()
        g_lay = QHBoxLayout(self.widget_gender_charts)
        g_lay.setContentsMargins(0, 0, 0, 0)
        g_lay.setSpacing(10)
        self.fig_gender_kec = Figure(figsize=(8.2, 6), dpi=100)
        self.ax_gender_kec = self.fig_gender_kec.add_subplot(111)
        self.canvas_gender_kec = FigureCanvas(self.fig_gender_kec)
        g_lay.addWidget(self.canvas_gender_kec, 6)

        right_panel = QWidget()
        r_lay = QVBoxLayout(right_panel)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(4)
        self.fig_gender_summary = Figure(figsize=(5.5, 5.5), dpi=100)
        self.ax_gender_summary = self.fig_gender_summary.add_subplot(111)
        self.canvas_gender_summary = FigureCanvas(self.fig_gender_summary)
        r_lay.addWidget(self.canvas_gender_summary, 1)
        self.lbl_gender_summary_note = QLabel()
        self.lbl_gender_summary_note.setWordWrap(True)
        self.lbl_gender_summary_note.setContentsMargins(8, 0, 4, 2)
        r_lay.addWidget(self.lbl_gender_summary_note)
        g_lay.addWidget(right_panel, 5)

        self.stack_gender.addWidget(self.widget_gender_charts)
        lay.addWidget(self.stack_gender, 1)
        self._switch_gender_view(1)
        self.data_tabs.addTab(w, 'Proporsi gender')

    def _setup_page_growth(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.addWidget(QLabel("<b>Pertumbuhan & progres mutasi per kecamatan</b>"))
        bl.addStretch()

        seg_frame = QFrame()
        seg_frame.setObjectName("segmentedContainer")
        seg_lay = QHBoxLayout(seg_frame)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)

        self.btn_growth_view_tbl = QPushButton("  Tabel")
        self.btn_growth_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_growth_view_tbl.setCheckable(True)
        self.btn_growth_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_growth_view_chart = QPushButton("  Grafik")
        self.btn_growth_view_chart.setProperty("class", "segmentedBtn")
        self.btn_growth_view_chart.setCheckable(True)
        self.btn_growth_view_chart.setIcon(get_qta_icon("fa5s.chart-line", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_growth_view_tbl.clicked.connect(lambda: self._switch_growth_view(0))
        self.btn_growth_view_chart.clicked.connect(lambda: self._switch_growth_view(1))

        seg_lay.addWidget(self.btn_growth_view_tbl)
        seg_lay.addWidget(self.btn_growth_view_chart)
        bl.addWidget(seg_frame)
        lay.addWidget(bar)

        self.stack_growth = QStackedWidget()

        self.table_growth = ReadableTable()
        self.table_growth.setColumnCount(10)
        self.table_growth.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Awal", "Baru (+)", "TMS (-)", "Akhir",
            "Naik / Turun", "% Tumbuh", "Laju Mutasi", "Kelompok"
        ])
        self.table_growth.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_growth.setAlternatingRowColors(True)
        self.table_growth.verticalHeader().setVisible(False)
        self.table_growth.setShowGrid(True)
        self.stack_growth.addWidget(self.table_growth)

        self.widget_growth_charts = QWidget()
        gr_lay = QHBoxLayout(self.widget_growth_charts)
        gr_lay.setContentsMargins(0, 0, 0, 0)
        gr_lay.setSpacing(10)
        self.fig_growth_net = Figure(figsize=(7.5, 6), dpi=100)
        self.ax_growth_net = self.fig_growth_net.add_subplot(111)
        self.canvas_growth_net = FigureCanvas(self.fig_growth_net)
        gr_lay.addWidget(self.canvas_growth_net, 6)

        right_panel = QWidget()
        r_lay = QVBoxLayout(right_panel)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(4)
        self.fig_growth_progress = Figure(figsize=(6.2, 5.5), dpi=100)
        self.ax_growth_progress = self.fig_growth_progress.add_subplot(111)
        self.canvas_growth_progress = FigureCanvas(self.fig_growth_progress)
        r_lay.addWidget(self.canvas_growth_progress, 1)
        self.lbl_growth_note = QLabel()
        self.lbl_growth_note.setWordWrap(True)
        self.lbl_growth_note.setContentsMargins(8, 0, 4, 2)
        r_lay.addWidget(self.lbl_growth_note)
        gr_lay.addWidget(right_panel, 5)

        self.stack_growth.addWidget(self.widget_growth_charts)
        lay.addWidget(self.stack_growth, 1)
        self._switch_growth_view(1)
        self.data_tabs.addTab(w, 'Pertumbuhan kecamatan')


    def _setup_page_komparasi(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        self.lbl_comparison_state = QLabel('Perbandingan memerlukan dua triwulan. Tingkat perubahan periode aktif tetap dapat dibaca pada tab Perubahan wilayah.')
        self.lbl_comparison_state.setWordWrap(True)
        lay.addWidget(self.lbl_comparison_state)
        self.btn_comparison_add = QPushButton('Tambahkan data triwulan lain')
        self.btn_comparison_add.clicked.connect(lambda: (self._open_period_archive_tab(), self.browse_file()))
        lay.addWidget(self.btn_comparison_add)
        repo_card = QFrame()
        repo_card.setObjectName('dashboardToolbar')
        rc_lay = QVBoxLayout(repo_card)
        # Baris Rentang Analisis & Eksekusi
        range_row = QHBoxLayout()
        range_row.setSpacing(10)

        lbl_range = QLabel("<b>Rentang</b>")
        range_row.addWidget(lbl_range)

        range_row.addWidget(QLabel("Dari"))
        self.combo_comp_time_start = QComboBox()
        self.combo_comp_time_start.currentIndexChanged.connect(self.on_comp_timeline_changed)
        range_row.addWidget(self.combo_comp_time_start, 2)

        range_row.addWidget(QLabel("Sampai"))
        self.combo_comp_time_end = QComboBox()
        self.combo_comp_time_end.currentIndexChanged.connect(self.on_comp_timeline_changed)
        range_row.addWidget(self.combo_comp_time_end, 2)

        range_row.addWidget(QLabel("Pilihan"))
        self.combo_comp_preset = QComboBox()
        self.combo_comp_preset.addItems(["Semua Periode", "2 Periode Terakhir", "Awal dan terbaru"])
        self.combo_comp_preset.currentIndexChanged.connect(self.on_timeline_preset_changed)
        range_row.addWidget(self.combo_comp_preset, 1)

        btn_run = QPushButton("  Tampilkan")
        btn_run.setIcon(get_qta_icon("fa5s.bolt", "#FFFFFF"))
        btn_run.setObjectName("btnPrimary")
        btn_run.setFixedHeight(30)
        btn_run.clicked.connect(self.run_comparison_analysis)
        range_row.addWidget(btn_run)

        rc_lay.addLayout(range_row)
        lay.addWidget(repo_card)

        # 2. Enam Kartu Metrik Delta & Proyeksi (Grid 3x2 agar label dan badge selalu lega)
        cards_widget = QWidget()
        self.comp_cards_widget = cards_widget
        cards_lay = QGridLayout(cards_widget)
        cards_lay.setContentsMargins(0, 0, 0, 0)
        cards_lay.setHorizontalSpacing(10)
        cards_lay.setVerticalSpacing(10)

        self.kpi_c_aktif = ModernKPICardQt("Pertumbuhan Bersih", "0", "TW Awal → TW Lanjutan", "fa5s.chart-line", "#1E1B4B", "#818CF8", "Net Growth")
        self.kpi_c_rate  = ModernKPICardQt("Pertumbuhan (%)", "0.00%", "Rata-rata per triwulan", "fa5s.percentage", "#0C4A6E", "#38BDF8", "CQGR")
        self.kpi_c_baru  = ModernKPICardQt("Perubahan baru", "0", "Selisih antarperiode", "fa5s.user-plus", "#064E3B", "#34D399", "Inflow")
        self.kpi_c_tms   = ModernKPICardQt("Perubahan TMS", "0", "Selisih antarperiode", "fa5s.user-minus", "#831843", "#F472B6", "Outflow")
        self.kpi_c_proj  = ModernKPICardQt("Perkiraan berikutnya", "0", "Perkiraan sementara", "fa5s.magic", "#3B0764", "#C084FC", "T+1")
        self.kpi_c_tps   = ModernKPICardQt("Rata-rata per TPS", "Aman", "Rekap kecamatan", "fa5s.exclamation-triangle", "#78350F", "#FBBF24", "Beban TPS")

        comp_cards = [self.kpi_c_aktif, self.kpi_c_rate, self.kpi_c_baru,
                      self.kpi_c_tms, self.kpi_c_proj, self.kpi_c_tps]
        for idx, c in enumerate(comp_cards):
            c.setMinimumHeight(92)
            cards_lay.addWidget(c, idx // 3, idx % 3)
        for col_idx in range(3):
            cards_lay.setColumnStretch(col_idx, 1)
        lay.addWidget(cards_widget)

        # 3. Inner Tabs: Tabel, Grafik, Perubahan wilayah, Narasi
        self.inner_comp_tabs = QTabWidget()
        lay.addWidget(self.inner_comp_tabs, 1)

        # Sub-tab 0: Tabel Komparasi Wilayah
        tab_tabel_w = QWidget()
        ttl = QVBoxLayout(tab_tabel_w)
        ttl.setContentsMargins(6, 6, 6, 6)

        self.table_comp = ReadableTable()
        self.table_comp.setColumnCount(15)
        self.table_comp.setHorizontalHeaderLabels([
            "Kecamatan", "Aktif Basis", "Aktif Lanjutan", "Perubahan (±)", "Laju (%)",
            "Baru Basis", "Baru Lanjutan", "TMS Basis", "TMS Lanjutan",
            "Disabilitas Basis", "Disabilitas Lanjutan", "TPS", "Rata2 TPS Basis", "Rata2 TPS Lanjutan", "Status"
        ])
        self.table_comp.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table_comp.verticalHeader().setVisible(False)
        self.table_comp.setAlternatingRowColors(True)
        ttl.addWidget(self.table_comp)
        self.inner_comp_tabs.addTab(tab_tabel_w, get_qta_icon("fa5s.table", "#8B5CF6" if self.is_dark_mode else "#0F2C59"), "Tabel")

        # Sub-tab 1: Grafik Komparasi & Proyeksi Tren
        tab_grafik_w = QWidget()
        tgl = QVBoxLayout(tab_grafik_w)
        tgl.setContentsMargins(6, 6, 6, 6)
        tgl.setSpacing(6)

        g_top = QHBoxLayout()
        lbl_g_hdr = QLabel("<b>Pertumbuhan dan proyeksi</b>")
        g_top.addWidget(lbl_g_hdr)
        self.lbl_comp_projection_basis = QLabel()
        self.lbl_comp_projection_basis.setStyleSheet("color: #64748B; font-size: 9px;")
        g_top.addWidget(self.lbl_comp_projection_basis)
        g_top.addStretch()

        self.combo_comp_engine = QComboBox()
        self.combo_comp_engine.addItems(["Perubahan wilayah", "Tren dan proyeksi"])
        self.combo_comp_engine.currentIndexChanged.connect(self._on_comp_engine_changed)
        g_top.addWidget(self.combo_comp_engine)

        btn_g_png = QPushButton("  Simpan PNG")
        btn_g_png.setIcon(get_qta_icon("fa5s.camera", "#06B6D4" if self.is_dark_mode else "#0288D1"))
        btn_g_png.clicked.connect(self.export_comp_chart_png)
        g_top.addWidget(btn_g_png)
        tgl.addLayout(g_top)

        # Each question gets the full chart area.
        self.comp_chart_stack = QStackedWidget()
        self.fig_comp_growth = Figure(figsize=(11, 5.4), dpi=100)
        self.ax_comp_growth = self.fig_comp_growth.add_subplot(111)
        self.canvas_comp_growth = FigureCanvas(self.fig_comp_growth)
        self.comp_chart_stack.addWidget(self.canvas_comp_growth)
        self.fig_comp = Figure(figsize=(11, 5.4), dpi=100)
        self.ax_comp_trend = self.fig_comp.add_subplot(111)
        self.canvas_comp = FigureCanvas(self.fig_comp)
        self.comp_chart_stack.addWidget(self.canvas_comp)
        self.combo_comp_engine.setCurrentIndex(1)
        self.comp_chart_stack.setCurrentIndex(1)

        tgl.addWidget(self.comp_chart_stack, 1)
        self.inner_comp_tabs.addTab(tab_grafik_w, get_qta_icon("fa5s.chart-line", "#06B6D4" if self.is_dark_mode else "#0288D1"), "Grafik")
        self.inner_comp_tabs.setCurrentIndex(1)

        # Sub-tab 2: Peringkat Perubahan wilayah
        tab_vol_w = QWidget()
        tvl = QVBoxLayout(tab_vol_w)
        tvl.setContentsMargins(6, 6, 6, 6)
        tvl.setSpacing(6)

        v_top = QHBoxLayout()
        lbl_v_hdr = QLabel("<b>Tingkat perubahan per kecamatan</b>")
        v_top.addWidget(lbl_v_hdr)
        v_top.addStretch()

        self.combo_vol_engine = QComboBox()
        self.combo_vol_engine.addItems(["Peringkat", "Kelompok perubahan", "Tabel lengkap"])
        self.combo_vol_engine.currentIndexChanged.connect(self._on_vol_engine_changed)
        v_top.addWidget(self.combo_vol_engine)

        btn_v_copy = QPushButton("  Salin Tabel")
        btn_v_copy.setIcon(get_qta_icon("fa5s.copy", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        btn_v_copy.clicked.connect(self.copy_volatility_table)
        v_top.addWidget(btn_v_copy)
        btn_v_png = QPushButton("  Simpan PNG")
        btn_v_png.setIcon(get_qta_icon("fa5s.camera", "#06B6D4" if self.is_dark_mode else "#0288D1"))
        btn_v_png.clicked.connect(self.export_volatility_chart_png)
        v_top.addWidget(btn_v_png)
        tvl.addLayout(v_top)

        # Split left table & right canvas
        v_body = QVBoxLayout()
        v_body.setSpacing(10)

        self.table_volatility = ReadableTable()
        self.table_volatility.setColumnCount(10)
        self.table_volatility.setHorizontalHeaderLabels([
            "Urutan", "Kecamatan", "Aktif", "Baru", "TMS", "Ubah", "Baru + TMS", "Perubahan (%)", "Selisih bersih (%)", "Kelompok"
        ])
        self.table_volatility.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_volatility.verticalHeader().setVisible(False)
        self.table_volatility.setAlternatingRowColors(True)

        # Full-size ranking and risk matrix are separate views.
        self.vol_chart_stack = QStackedWidget()
        self.fig_vol_rank = Figure(figsize=(7, 5), dpi=100)
        self.ax_vol_rank = self.fig_vol_rank.add_subplot(111)
        self.canvas_vol_rank = FigureCanvas(self.fig_vol_rank)
        self.vol_chart_stack.addWidget(self.canvas_vol_rank)
        self.fig_vol = Figure(figsize=(7, 5), dpi=100)
        self.ax_vol_matrix = self.fig_vol.add_subplot(111)
        self.canvas_vol = FigureCanvas(self.fig_vol)
        self.vol_chart_stack.addWidget(self.canvas_vol)
        self.vol_chart_stack.addWidget(self.table_volatility)

        v_body.addWidget(self.vol_chart_stack, 7)

        tvl.addLayout(v_body, 1)
        self.inner_comp_tabs.addTab(tab_vol_w, get_qta_icon("fa5s.bolt", "#F59E0B" if self.is_dark_mode else "#D97706"), "Perubahan wilayah")

        # Sub-tab 3: Laporan Intelijen & Rekomendasi
        tab_nar_w = QWidget()
        tnl = QVBoxLayout(tab_nar_w)
        tnl.setContentsMargins(6, 6, 6, 6)
        tnl.setSpacing(6)

        n_top = QHBoxLayout()
        lbl_n_hdr = QLabel("<b>Ringkasan hasil analisis</b>")
        n_top.addWidget(lbl_n_hdr)
        n_top.addStretch()
        btn_n_copy = QPushButton("  Salin Teks")
        btn_n_copy.setIcon(get_qta_icon("fa5s.copy", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        btn_n_copy.clicked.connect(self.copy_comp_narrative)
        n_top.addWidget(btn_n_copy)
        tnl.addLayout(n_top)

        self.txt_comp = QTextEdit()
        self.txt_comp.setReadOnly(True)
        self.txt_comp.setFont(QFont("Roboto", 11))
        tnl.addWidget(self.txt_comp, 1)
        self.inner_comp_tabs.addTab(tab_nar_w, get_qta_icon("fa5s.file-alt", "#10B981" if self.is_dark_mode else "#15803D"), "Ringkasan")
        self.inner_comp_tabs.currentChanged.connect(self._on_comp_tab_changed)

        self.stacked_pages.addWidget(w)


    def _setup_page_narasi(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        hdr_row = QHBoxLayout()
        lbl = QLabel("<b>Analisis data dan langkah pemeriksaan</b>")
        lbl.setStyleSheet("font-size: 13px;")
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()

        self.btn_sampling_plan = QPushButton("  Buka Uji Petik")
        self.btn_sampling_plan.setIcon(get_qta_icon("fa5s.clipboard-check", "#3B82F6" if self.is_dark_mode else "#1D4ED8"))
        self.btn_sampling_plan.setFixedHeight(32)
        self.btn_sampling_plan.setToolTip("Buka halaman Uji Petik & Skrining (Alokasi Sampel Berstrata)")
        self.btn_sampling_plan.clicked.connect(lambda: self._open_uji_petik_tab(0))
        hdr_row.addWidget(self.btn_sampling_plan)

        self.btn_district_notes = QPushButton("  Catatan && TPS")
        self.btn_district_notes.setIcon(get_qta_icon("fa5s.tasks", "#F59E0B" if self.is_dark_mode else "#D97706"))
        self.btn_district_notes.setFixedHeight(32)
        self.btn_district_notes.setToolTip("Buka Kepadatan TPS & Catatan Tindak Lanjut di halaman Uji Petik & Skrining")
        self.btn_district_notes.clicked.connect(lambda: self._open_uji_petik_tab(2))
        hdr_row.addWidget(self.btn_district_notes)

        self.btn_saran_docx = QPushButton("  Surat Saran (.docx)")
        self.btn_saran_docx.setIcon(get_qta_icon("fa5s.file-word", "#FFFFFF"))
        self.btn_saran_docx.setObjectName("btnPrimary")
        self.btn_saran_docx.setFixedHeight(32)
        self.btn_saran_docx.setToolTip("Buat draf resmi Surat Saran Perbaikan / Imbauan Bawaslu (.docx)")
        self.btn_saran_docx.clicked.connect(self.export_saran_letter_action)
        hdr_row.addWidget(self.btn_saran_docx)

        btn_copy = QPushButton("Salin Semua Analisis")
        btn_copy.setFixedHeight(32)
        btn_copy.clicked.connect(self.copy_narasi_action)
        hdr_row.addWidget(btn_copy)
        lay.addLayout(hdr_row)

        quality_panel = QFrame()
        quality_panel.setObjectName("dashboardToolbar")
        quality_panel.setAttribute(Qt.WA_StyledBackground, True)
        quality_lay = QVBoxLayout(quality_panel)
        quality_lay.setContentsMargins(10, 6, 10, 6)
        quality_lay.setSpacing(4)
        quality_head = QHBoxLayout()
        quality_head.addWidget(QLabel("<b>Pemeriksaan data</b>"))
        quality_head.addStretch()
        self.lbl_quality_summary = QLabel("Menunggu data")
        quality_head.addWidget(self.lbl_quality_summary)
        quality_lay.addLayout(quality_head)
        self.lbl_quality_scope = QLabel('Jumlah dan kelengkapan tabel telah diperiksa. Dokumen dan keadaan di lapangan tetap perlu diperiksa.')
        self.lbl_quality_scope.setWordWrap(True)
        quality_lay.addWidget(self.lbl_quality_scope)
        self.table_quality = QTableWidget(0, 4)
        self.table_quality.setHorizontalHeaderLabels(["Status", "Kecamatan", "Pemeriksaan", "Rincian"])
        self.table_quality.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table_quality.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table_quality.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table_quality.verticalHeader().setVisible(False)
        self.table_quality.setAlternatingRowColors(True)
        self.table_quality.setMaximumHeight(156)
        quality_lay.addWidget(self.table_quality)
        lay.addWidget(quality_panel)

        self.analysis_tabs = QTabWidget()
        short_names = ['Prioritas', 'Penyebab TMS', 'Antartriwulan', 'Perubahan', 'Layanan', 'Perkiraan']
        for index, title in enumerate(short_names):
            page = QWidget()
            content = QVBoxLayout(page)
            content.setContentsMargins(12, 10, 12, 10)
            toolbar = QHBoxLayout()
            toolbar.addStretch()
            segment = QFrame()
            segment.setObjectName('segmentedContainer')
            buttons = QHBoxLayout(segment)
            buttons.setContentsMargins(2, 2, 2, 2)
            buttons.setSpacing(2)
            group = QButtonGroup(segment)
            stack = QStackedWidget()
            graph = AnalysisGraph(self, index)
            stack.addWidget(graph)
            for position, (label, icon) in enumerate((('Grafik', 'fa5s.chart-bar'), ('Tabel', 'fa5s.table'))):
                button = QPushButton('  ' + label)
                button.setCheckable(True)
                button.setProperty('class', 'segmentedBtn')
                button.setIcon(get_qta_icon(icon, '#FFFFFF' if position == 0 else '#64748B'))
                button.setAccessibleName(title + ': tampilkan ' + label.lower())
                group.addButton(button, position)
                buttons.addWidget(button)
            group.button(0).setChecked(True)
            group.idClicked.connect(stack.setCurrentIndex)
            group.idClicked.connect(self._update_segmented_buttons)
            stack.currentChanged.connect(lambda position, g=group: g.button(position).setChecked(True))
            group.idClicked.connect(lambda _: QTimer.singleShot(0, self._resize_analysis_rows))
            toolbar.addWidget(segment)
            content.addLayout(toolbar)
            table_page = QWidget()
            table_layout = QVBoxLayout(table_page)
            table_layout.setContentsMargins(0, 0, 0, 0)
            notes = QLabel('Buka data periode untuk menampilkan analisis.')
            notes.setWordWrap(True)
            notes.setTextFormat(Qt.PlainText)
            table_layout.addWidget(notes)
            table = QTableWidget()
            table.setAlternatingRowColors(True)
            table.verticalHeader().setVisible(False)
            table.setWordWrap(True)
            table_layout.addWidget(table, 1)
            stack.addWidget(table_page)
            content.addWidget(stack, 1)
            self.analysis_tabs.addTab(page, title)
            self.analysis_tables.append((notes, table))
            self.analysis_graphs.append(graph)
            self.analysis_view_stacks.append(stack)
            self.analysis_view_buttons.append(group)
        self.txt_narasi = QTextEdit()
        self.txt_narasi.setReadOnly(True)
        self.analysis_tabs.addTab(self.txt_narasi, 'Saran')
        self.analysis_tabs.currentChanged.connect(lambda _: QTimer.singleShot(0,self._resize_analysis_rows))
        lay.addWidget(self.analysis_tabs, 1)

        self.stacked_pages.addWidget(w)


    def _setup_page_laporan(self):
        from report_workspace import ReportWorkspace
        self.report_workspace = ReportWorkspace(self)
        self.combo_mode_tahapan = self.report_workspace.mode
        self.combo_pdf_design = self.report_workspace.design
        self.txt_laporan = self.report_workspace.text
        self.stacked_pages.addWidget(self.report_workspace)

    def _setup_page_uji_petik(self):
        from supervision_tools import UjiPetikPage
        self.uji_petik_page = UjiPetikPage(self)
        self.stacked_pages.addWidget(self.uji_petik_page)
