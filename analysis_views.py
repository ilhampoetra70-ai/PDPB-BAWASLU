"""Native visual explanations of the existing analysis, without changing its rules."""
import math
from textwrap import shorten

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QComboBox, QPushButton, QScrollArea, QFrame)
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.ticker import FuncFormatter, MaxNLocator

from data_analysis import TABLE_NAMES, number, percent, decimal, quarter, quarter_name, present
from app_style import get_theme_tokens


class AnalysisGraph(QWidget):
    def __init__(self, owner, section):
        super().__init__()
        self.owner, self.section = owner, section
        self.summary, self.result, self.history = {}, {}, []
        self.click_regions = []
        self.dark, self.text_size = False, 14
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll = self.scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(scroll)
        body = self.body = QWidget()
        body.setObjectName('analysisGraphBody')
        body.setAttribute(Qt.WA_StyledBackground, True)
        content = QVBoxLayout(body)
        content.setContentsMargins(4, 4, 12, 12)
        content.setSpacing(12)
        scroll.setWidget(body)
        self.insight = QLabel()
        self.insight.setWordWrap(True)
        self.insight.setTextFormat(Qt.PlainText)
        content.addWidget(self.insight)

        controls = QHBoxLayout()
        self._unit_label = 'Kecamatan'
        self._unit_plural = 'kecamatan'
        self._scope_title = 'Kabupaten'
        self._scope_lower = 'kabupaten'
        self.region_label = QLabel(self._unit_label)
        self.region = QComboBox()
        self.region.setMinimumWidth(210)
        self.region.setPlaceholderText(f'Belum ada {self._unit_plural}')
        self.region.setAccessibleName(f'Pilih {self._unit_plural} untuk grafik')
        self.region.currentIndexChanged.connect(self.render)
        controls.addWidget(self.region_label)
        controls.addWidget(self.region)
        self.option_label = QLabel('Ukuran')
        self.option = QComboBox()
        self.option.setPlaceholderText('Belum tersedia')
        self.option.setAccessibleName('Pilih ukuran atau rentang grafik')
        options = (
            ['Jumlah catatan', '% dari pemilih aktif'],
            ['Jumlah', '% dari TMS'],
            [],
            ['Pemilih baru', 'TMS', 'Perbaikan data', 'Disabilitas'],
            ['Pemilih per TPS', 'Pemilih disabilitas'],
            ['1 triwulan', '2 triwulan'],
        )
        self.option.addItems(options[section])
        if self.option.count():
            self.option.setCurrentIndex(0)
        self.option.currentIndexChanged.connect(self.render)
        controls.addWidget(self.option_label)
        controls.addWidget(self.option)
        controls.addStretch()
        content.addLayout(controls)
        if section == 2:
            self.option_label.setText('Rentang')
        elif section == 5:
            self.region_label.hide()
            self.region.hide()
            self.option_label.setText('Jarak perkiraan')

        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setTextFormat(Qt.PlainText)
        content.addWidget(self.caption)
        self.empty = QLabel()
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setMinimumHeight(160)
        content.addWidget(self.empty)
        self.figure = Figure(figsize=(9, 5), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(360)
        self.canvas.setAccessibleName('Grafik analisis; rincian tersedia melalui pilihan kecamatan dan tabel')
        self.canvas.mpl_connect('button_press_event', self._select_plot_region)
        content.addWidget(self.canvas, 1)
        self.detail = QLabel()
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.detail)
        self.open_detail = QPushButton(f'Buka rincian {self._unit_plural}')
        self.open_detail.clicked.connect(lambda: self.owner.show_region_details(self.region.currentData()))
        layout.addWidget(self.open_detail, 0, Qt.AlignLeft)
        content.addStretch()
        self.reset()

    def _sync_profile_terms(self):
        prof = self.owner._active_profile() if hasattr(self.owner, '_active_profile') else None
        if prof is not None:
            self._unit_label = prof.sub_unit_label
            self._unit_plural = prof.sub_unit_plural
            self._scope_title = prof.scope_title
            self._scope_lower = prof.scope_lower
            self.region_label.setText(self._unit_label)
            self.region.setPlaceholderText(f'Belum ada {self._unit_plural}')
            self.region.setAccessibleName(f'Pilih {self._unit_plural} untuk grafik')
            self.open_detail.setText(f'Buka rincian {self._unit_plural}')

    def refresh(self, summary, result, history, dark=False, text_size=14):
        self._sync_profile_terms()
        self.summary, self.result, self.history = summary, result or {}, history
        self.dark, self.text_size = dark, text_size
        selected = self.region.currentData()
        self.region.blockSignals(True)
        self.region.clear()
        if self.section in (1, 2, 3):
            self.region.addItem(f'Seluruh {self._scope_lower}', None)
        names = [r['region'] for r in self.result.get('priorities', [])]
        for name in names:
            self.region.addItem(name.title(), name)
        self.region.setCurrentIndex(max(0, self.region.findData(selected)))
        self.region.blockSignals(False)
        if self.section == 2:
            selected = self.option.currentData()
            self.option.blockSignals(True)
            self.option.clear()
            for before, after in zip(history, history[1:]):
                self.option.addItem(quarter_name(quarter(before)) + ' → ' + quarter_name(quarter(after)),
                                    after.get('period') or str(quarter(after)))
            position = self.option.findData(selected) if selected is not None else -1
            self.option.setCurrentIndex(position if position >= 0 else self.option.count() - 1)
            self.option.blockSignals(False)
        self.region.setEnabled(bool(names))
        self.option.setEnabled(bool(summary) and self.option.count() > 0)
        self.render()

    def reset(self):
        self.summary, self.result, self.history = {}, {}, []
        self.region.blockSignals(True)
        self.region.clear()
        self.region.blockSignals(False)
        if self.section == 2:
            self.option.blockSignals(True)
            self.option.clear()
            self.option.blockSignals(False)
        self.region.setEnabled(False)
        self.option.setEnabled(False)
        self.render()

    def render(self, *_):
        tokens = get_theme_tokens(self.dark)
        self.bg = tokens['card_bg']
        self.fg = tokens['fg']
        self.muted = tokens['muted']
        self.grid = tokens['grid']
        self.blue = tokens['blue']
        self.green = tokens['green']
        self.red = tokens['red']
        self.orange = tokens['orange']
        self.font_size = max(10, self.text_size * .8)
        self.body.setStyleSheet(f'QWidget#analysisGraphBody {{ background-color: {self.bg}; color: {self.fg}; }}')
        self.scroll.viewport().setStyleSheet(f'background-color: {self.bg};')
        self.insight.setStyleSheet(f'font-size: {self.text_size + 1}px; font-weight: 600; color: {self.fg};')
        self.caption.setStyleSheet(f'color: {self.muted};')
        self.figure.clear()
        self.figure.set_facecolor(self.bg)
        self.axis = self.figure.subplots()
        self.axis.set_facecolor(self.bg)
        self.axis.tick_params(colors=self.muted, labelsize=self.font_size)
        for spine in self.axis.spines.values():
            spine.set_visible(False)
        self.axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: number(value)))
        self.axis.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        self.axis.xaxis.label.set_color(self.muted)
        self.axis.set_axisbelow(True)
        self.axis.grid(axis='x', color=self.grid, linewidth=.7)
        self.figure.subplots_adjust(left=.25, right=.97, top=.96, bottom=.15)
        self.canvas.setMinimumHeight(360)
        self.click_regions = []
        self.insight.clear()
        self.caption.clear()
        self.detail.clear()
        self.detail.setToolTip('')
        self.open_detail.hide()
        self.empty.hide()
        self.canvas.show()
        if not self.summary:
            self._empty('Belum ada data untuk dianalisis.',
                        'Buka berkas Sidalih atau pilih periode yang tersimpan di bagian atas.')
        else:
            (self._priority, self._causes, self._continuity, self._changes,
             self._services, self._forecasts)[self.section]()
        self.detail.setVisible(bool(self.detail.text()))
        self.canvas.draw_idle()

    def _empty(self, title, instruction):
        self.insight.setText(title)
        self.empty.setText(instruction)
        self.empty.show()
        self.canvas.hide()
        self.axis.set_axis_off()
        self.click_regions = []

    def _complete(self, name, table):
        if not self.result.get('presence', {}).get(name, {}).get(table, False):
            return False
        return not any(r['status'] == 'Belum lengkap' and r['region'] in (name, 'Kabupaten')
                       and r['check'] == TABLE_NAMES[table] for r in self.result.get('quality', []))

    def _bars(self, labels, values, colors=None, suffixes=None, as_percent=False):
        known = [value for value in values if value is not None]
        maximum = max(known, default=0) or 1
        bars = self.axis.barh(range(len(labels)), [v if v is not None else 0 for v in values],
                              color=colors or self.blue, height=.64)
        self.axis.set_yticks(range(len(labels)), labels, fontsize=self.font_size, color=self.fg)
        self.axis.invert_yaxis()
        self.axis.set_xlim(0, maximum * (1.85 if suffixes else 1.22))
        self.axis.tick_params(axis='y', length=0, pad=8)
        if as_percent:
            self.axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: decimal(value) + '%'))
        for i, (bar, value) in enumerate(zip(bars, values)):
            text = percent(value) if as_percent else number(value)
            if suffixes:
                text += ' · ' + suffixes[i]
            self.axis.annotate(text, (bar.get_width(), bar.get_y() + bar.get_height()/2),
                               xytext=(6, 0), textcoords='offset points', va='center',
                               color=self.fg, fontsize=self.font_size, clip_on=False)
        self.canvas.setMinimumHeight(max(340, int(len(labels) * (self.text_size * 2.1) + 75)))
        return bars

    def _select_plot_region(self, event):
        if event.button != 1 or event.inaxes is not self.axis or event.ydata is None or not self.click_regions:
            return
        index = round(event.ydata)
        if 0 <= index < len(self.click_regions) and abs(event.ydata-index) <= .48:
            self.region.setCurrentIndex(self.region.findData(self.click_regions[index]))

    def _region_detail(self):
        name = self.region.currentData()
        row = next((r for r in self.result.get('priorities', []) if r['region'] == name), None)
        if row:
            self.detail.setText(name.title() + ' · ' + row['status'] + '\nAlasan: ' +
                                shorten(row['why'], width=170, placeholder='…') +
                                '\nLangkah berikutnya: ' + shorten(row['action'], width=170, placeholder='…'))
            self.detail.setToolTip(row['why'] + '\nLangkah berikutnya: ' + row['action'])
            self.open_detail.show()

    def _priority(self):
        rows = self.result.get('priorities', [])
        if not rows:
            self._empty('Prioritas belum tersedia.', 'Lengkapi data untuk menyusun urutan pemeriksaan.')
            return
        by_rate = self.option.currentIndex() == 1
        values = [r['rate'] if by_rate else r['gross'] for r in rows]
        values = [value if all(self._complete(r['region'], t) for t in TABLE_NAMES) else None
                  for r, value in zip(rows, values)]
        colors = [dict(zip(range(4), (self.red, self.orange, self.blue, self.muted)))[r['order']] for r in rows]
        bars = self._bars([r['region'].title() for r in rows], values, colors,
                          [r['status'] for r in rows], as_percent=by_rate)
        for row, bar in zip(rows, bars):
            if row['region'] == self.region.currentData():
                bar.set_edgecolor(self.fg)
                bar.set_linewidth(1.5)
        if hasattr(self.owner, '_set_chart_hover'):
            self.owner._set_chart_hover(self.canvas, [
                (bar, f"{r['region'].title()} · {r['status']}\nBaru + TMS: {number(r['gross'])} ({percent(r['rate'])} dari pemilih)\n{r['why']}")
                for bar, r in zip(bars, rows)
            ])
        self.click_regions = [r['region'] for r in rows]
        self.insight.setText('Mulai dari ' + rows[0]['region'].title() + ': ' + rows[0]['status'].lower() + '.')
        self.caption.setText('Urutan mengikuti alasan pemeriksaan. Panjang batang menunjukkan ' +
            ('persentase penambahan + pencoretan terhadap pemilih aktif tiap kecamatan.' if by_rate else
             'jumlah penambahan + pencoretan; bukan skor risiko.') + ' Klik baris atau pilih kecamatan untuk melihat langkahnya.')
        self.axis.set_xlabel('% dari pemilih aktif' if by_rate else 'Jumlah penambahan + pencoretan', fontsize=self.font_size)
        self._region_detail()

    def _causes(self):
        name = self.region.currentData()
        names = [name] if name else list(self.summary['per_kec'])
        if not all(self._complete(n, 'tms') for n in names):
            self._empty('Data TMS belum lengkap.', 'Pilih kecamatan yang datanya lengkap atau lengkapi berkas sumber. Angka kosong belum dapat dianggap nol.')
            return
        labels = ['Meninggal', 'Ganda', 'Belum cukup umur', 'Pindah domisili',
                  'Warga negara asing', 'TNI', 'Polri', 'TPS tidak sesuai']
        counts = [sum(self.summary['per_kec'][n]['tms_list'][i] for n in names) for i in range(8)]
        total = sum(counts)
        order = sorted(range(8), key=lambda i: -counts[i])
        as_percent = self.option.currentIndex() == 1
        values = [counts[i]/total*100 if total else None for i in order] if as_percent else [counts[i] for i in order]
        bars = self._bars([labels[i] for i in order], values, as_percent=as_percent)
        if hasattr(self.owner, '_set_chart_hover'):
            self.owner._set_chart_hover(self.canvas, [
                (bar, f"{labels[i]}\nJumlah: {number(counts[i])} pemilih\n{percent(counts[i]/total*100 if total else 0)} dari TMS")
                for bar, i in zip(bars, order)
            ])
        area = name.title() if name else 'Kabupaten'
        top = [labels[i] for i in order if counts[i] == max(counts) and counts[i] > 0]
        self.insight.setText(area + ': ' + ('alasan TMS terbanyak ' + ', '.join(top).lower() + '.' if total else 'tidak ada TMS tercatat.'))
        self.caption.setText('Jumlah TMS tercatat: ' + number(total) + '. Persentase dihitung dari jumlah TMS pada wilayah yang dipilih.')
        self.axis.set_xlabel('% dari TMS' if as_percent else 'Jumlah TMS tercatat', fontsize=self.font_size)
        self.detail.setText('Langkah berikutnya: periksa dokumen pendukung alasan pencoretan. Rekap ini belum membuktikan keabsahan pencoretan seseorang.')
        if name:
            reason = next((r for r in self.result.get('reasons', []) if r['region'] == name), None)
            if reason and reason.get('action'):
                self.detail.setText('Langkah berikutnya: ' + reason['action'])
            self.open_detail.show()

    def _continuity(self):
        index = self.option.currentIndex()
        if index < 0:
            self._empty('Perbandingan memerlukan dua triwulan.', 'Tambahkan periode berikutnya. Aplikasi akan mencocokkan jumlah akhir sebelumnya dengan penambahan dan pencoretan periode berikutnya.')
            return
        before, after = self.history[index:index+2]
        if quarter(after) - quarter(before) != 1:
            self._empty('Ada triwulan yang belum tersedia.', 'Lengkapi triwulan di antara kedua periode ini. Perubahan tidak dihitung melewati periode yang kosong.')
            return
        name = self.region.currentData()
        names = [name] if name else list(self.summary['per_kec'])
        if any(not before.get('per_kec', {}).get(n) or not after.get('per_kec', {}).get(n) or
               not present(before['per_kec'][n], 'aktif') or
               any(not present(after['per_kec'][n], t) for t in ('aktif', 'baru_ubah', 'tms')) for n in names):
            self._empty('Rincian antartriwulan belum lengkap.', 'Lengkapi data pemilih, penambahan, dan TMS pada kedua periode sebelum mencocokkan jumlah.')
            return
        initial = sum(before['per_kec'][n]['aktif'] for n in names)
        added = sum(after['per_kec'][n]['baru'] for n in names)
        removed = sum(after['per_kec'][n]['tms'] for n in names)
        final = sum(after['per_kec'][n]['aktif'] for n in names)
        expected = initial + added - removed
        issues = [n for n in names if after['per_kec'][n]['aktif'] != before['per_kec'][n]['aktif'] + after['per_kec'][n]['baru'] - after['per_kec'][n]['tms']
                  or after['per_kec'][n].get('awal', before['per_kec'][n]['aktif']) != before['per_kec'][n]['aktif']]
        self.insight.setText((name.title() if name else 'Kabupaten') + ': ' +
            (f'{len(issues)} kecamatan perlu dicocokkan.' if issues and not name else
             'jumlah perlu dicocokkan.' if issues else 'jumlah sesuai dengan alur perubahan.'))
        self.caption.setText(self.option.currentText() + '. Perbaikan elemen data tidak menambah atau mengurangi jumlah pemilih.')
        self.axis.set_axis_off()
        self.figure.subplots_adjust(left=.03, right=.97, top=.96, bottom=.06)
        stages = [('Akhir triwulan\nsebelumnya', initial, self.blue),
                  ('Tambah\npemilih baru', added, self.green),
                  ('Kurangi\nTMS', removed, self.red),
                  ('Hasil\nperhitungan', expected, self.fg)]
        for i, (label, value, color) in enumerate(stages):
            x = .105 + i*.26
            self.axis.text(x, .77, label, transform=self.axis.transAxes, ha='center',
                           color=self.muted, fontsize=self.font_size, linespacing=1.5)
            self.axis.text(x, .61, number(value), transform=self.axis.transAxes, ha='center',
                           color=color, fontsize=self.font_size+5, fontweight='bold')
            if i < 3:
                self.axis.annotate('', xy=(x+.19, .64), xytext=(x+.1, .64),
                                   xycoords='axes fraction', arrowprops=dict(arrowstyle='->', color=self.muted))
        self.axis.text(.5, .29, 'Sidalih: ' + number(final) + ' pemilih', transform=self.axis.transAxes,
                       ha='center', color=self.fg, fontsize=self.font_size+3)
        self.axis.text(.5, .13, 'Selisih Sidalih − hasil hitung: ' + number(final-expected),
                       transform=self.axis.transAxes, ha='center', color=self.red if final != expected else self.green,
                       fontsize=self.font_size+1)
        self.canvas.setMinimumHeight(280)
        self.detail.setText(('Periksa: ' + ', '.join(n.title() for n in issues) + '. ' if issues else '') +
            'Kesesuaian jumlah tetap memerlukan bukti pendukung. Selisih antarkecamatan dapat saling menutup pada jumlah kabupaten.')
        self.open_detail.setVisible(bool(name))

    def _changes(self):
        if len(self.history) < 2:
            self._empty('Riwayat perubahan belum cukup.', 'Tersedia satu triwulan. Tambahkan periode lain untuk melihat grafik perubahan. Penanda lonjakan memerlukan empat triwulan berurutan.')
            return
        field, table = [('baru', 'baru_ubah'), ('tms', 'tms'), ('ubah', 'baru_ubah'), ('disabilitas', 'disabilitas')][self.option.currentIndex()]
        name = self.region.currentData()
        names = [name] if name else list(self.summary['per_kec'])
        last = quarter(self.history[-1])
        lookup = {quarter(item): item for item in self.history}
        positions, values = [], []
        for q in sorted(lookup):
            if positions and q - positions[-1] > 1:
                positions.append(positions[-1]+1)
                values.append(math.nan)
            rows = lookup.get(q, {}).get('per_kec', {})
            valid = all(n in rows and present(rows[n], table) and field in rows[n] for n in names)
            positions.append(q)
            values.append(sum(rows[n][field] for n in names) if valid else math.nan)
        known = [v for v in values if math.isfinite(v)]
        if len(known) < 2:
            self._empty('Angka riwayat belum lengkap.', 'Grafik memerlukan sedikitnya dua periode dengan data lengkap untuk ukuran yang dipilih.')
            return
        self.axis.plot(positions, values, marker='o', color=self.blue, linewidth=2.2)
        self.axis.set_xticks(sorted(lookup), [quarter_name(q).replace(' 20', '\n20') for q in sorted(lookup)], fontsize=self.font_size)
        self.axis.tick_params(axis='x', rotation=0)
        self.axis.yaxis.set_major_formatter(FuncFormatter(lambda value, _: number(value)))
        self.axis.grid(False, axis='x')
        self.axis.grid(axis='y', color=self.grid)
        self.axis.set_ylim(0, max(known)*1.3 or 1)
        self.axis.set_ylabel('Jumlah tercatat', fontsize=self.font_size, color=self.muted)
        self.figure.subplots_adjust(left=.12, right=.96, bottom=.18, top=.94)
        for q, value in zip(positions, values):
            if math.isfinite(value):
                self.axis.annotate(number(value), (q, value), xytext=(0, 10), textcoords='offset points',
                                   ha='center', color=self.fg, fontsize=self.font_size)
        flags = [r for r in self.result.get('unusual', []) if r['region'] in names and
                 (r['check'] == self.option.currentText() or (r['kind'] == 'repeat' and field in ('baru', 'tms', 'ubah')))]
        if flags and math.isfinite(values[-1]):
            self.axis.plot(last, values[-1], marker='o', color=self.red, markersize=10, fillstyle='none', markeredgewidth=2)
        self.insight.setText((name.title() if name else 'Kabupaten') + ' · ' + self.option.currentText() +
                            (': ada perubahan yang perlu diperiksa.' if flags else ': riwayat jumlah tercatat.'))
        self.caption.setText('Garis terputus menandakan periode atau angka yang belum tersedia. Penanda lonjakan memerlukan empat triwulan berurutan.')
        self.detail.setText('\n'.join(r['region'].title() + ': ' + r['detail'] for r in flags) or
                            'Tidak ada penanda perubahan untuk ukuran ini pada riwayat yang tersedia. Tetap periksa cakupan pendataan.')
        self.open_detail.setVisible(bool(name))

    def _services(self):
        disabled = self.option.currentIndex() == 1
        field, old_field, table = ('disabled', None, 'disabilitas') if disabled else ('average', 'old_average', 'aktif')
        rows = sorted(self.result.get('services', []), key=lambda r: -(r[field] or 0))
        values = [r[field] if self._complete(r['region'], table) else None for r in rows]
        if not any(value is not None for value in values):
            self._empty('Angka layanan belum lengkap.', 'Lengkapi data pemilih, TPS, atau disabilitas untuk ukuran yang dipilih. Angka yang belum tersedia tidak dianggap nol.')
            return
        bars = self._bars([r['region'].title() for r in rows], values)
        for row, bar in zip(rows, bars):
            if row['region'] == self.region.currentData():
                bar.set_edgecolor(self.fg)
                bar.set_linewidth(1.5)
        if not disabled:
            for i, (row, value) in enumerate(zip(rows, values)):
                if value is not None and row[old_field] is not None:
                    self.axis.plot(row[old_field], i, 'o', color=self.orange, markersize=6)
            maximum = max([v for v in values if v is not None] +
                          [r[old_field] for r in rows if r[old_field] is not None]) or 1
            self.axis.set_xlim(0, max(maximum, 320)*1.20)
            if maximum >= 240:
                self.axis.axvline(300, color=self.blue, linestyle='--', linewidth=1.1, alpha=0.80)
            if maximum >= 400:
                self.axis.axvline(500, color=self.red, linestyle='--', linewidth=1.1, alpha=0.80)
            # Averages may include fractions; preserve them in the displayed values.
            for text, value in zip(self.axis.texts, values):
                text.set_text(decimal(value))
        if hasattr(self.owner, '_set_chart_hover'):
            hover_targets = [
                (bar, f"{row['region'].title()}\n" +
                      (f"Disabilitas: {number(val)} pemilih\n{row['types']}" if disabled else
                       f"Rata-rata: {decimal(val)} pemilih/TPS (TPS: {number(row['tps'])})\n{row['explanation']}"))
                for bar, row, val in zip(bars, rows, values) if val is not None
            ]
            self.owner._set_chart_hover(self.canvas, hover_targets)
        self.click_regions = [r['region'] for r in rows]
        self.insight.setText('Bandingkan ' + ('jumlah pemilih disabilitas' if disabled else 'rata-rata pemilih per TPS') + ' antarkecamatan.')
        self.caption.setText('Jumlah tercatat membantu menyiapkan pemeriksaan kebutuhan layanan; konfirmasikan keadaan warga.' if disabled else
                            'Batang = periode kini. Titik jingga = triwulan sebelumnya jika tersedia. Garis putus biru = acuan Pemilu 300/TPS; merah = acuan Pilkada 500/TPS. Rata-rata kecamatan tidak menunjukkan jumlah pada setiap TPS.')
        self.axis.set_xlabel('Pemilih disabilitas tercatat' if disabled else 'Rata-rata pemilih per TPS', fontsize=self.font_size)
        row = next((r for r in rows if r['region'] == self.region.currentData()), None)
        if row:
            self.detail.setText(row['region'].title() + ': ' + ('data layanan belum lengkap. Lengkapi berkas sebelum menarik kesimpulan.'
                if not self._complete(row['region'], table) else
                (row['types'] if disabled else 'TPS ' + number(row['old_tps']) + ' → ' + number(row['tps']) +
                 '; rata-rata ' + decimal(row['old_average']) + ' → ' + decimal(row['average']) + '. ' + row['explanation'])))
            self.detail.setToolTip(self.detail.text())
            self.detail.setText(shorten(self.detail.text(), width=320, placeholder='…'))
            self.open_detail.show()

    def _forecasts(self):
        horizon = self.option.currentIndex()+1
        rows = [r for r in self.result.get('forecast_evaluation', []) if r['horizon'] == horizon]
        if not rows:
            self._empty('Belum ada perkiraan tersimpan untuk jarak ini.', 'Tetapkan final pada sedikitnya dua triwulan berurutan. Perkiraan yang dibuat akan dapat dibandingkan setelah hasil final periode tujuan tersedia.')
            return
        labels = [quarter_name(quarter(dict(period=r['period']))) + '\ndari ' +
                  quarter_name(quarter(dict(period=r['origin']))) + f" v{r['origin_revision']}" for r in rows]
        maximum = max(max(r['estimate'], r['actual'] or 0) for r in rows) or 1
        for i, row in enumerate(rows):
            for value, offset, color, label in ((row['estimate'], -.18, self.blue, 'Perkiraan'), (row['actual'], .18, self.green, 'Final')):
                if value is not None:
                    self.axis.barh(i+offset, value, height=.3, color=color)
                    self.axis.annotate(label + ' ' + number(value), (value, i+offset), xytext=(6, 0), textcoords='offset points',
                                       va='center', fontsize=self.font_size, color=self.fg)
            if row['actual'] is None:
                self.axis.text(maximum*.02, i+.18, 'Menunggu final', va='center', color=self.muted, fontsize=self.font_size)
        self.axis.set_yticks(range(len(rows)), labels, fontsize=self.font_size, color=self.fg)
        self.axis.set_ylim(len(rows)-.5, -.5)
        self.axis.set_xlim(0, maximum*1.5)
        self.canvas.setMinimumHeight(max(320, len(rows)*75+80))
        observed = [r for r in rows if r['actual'] is not None]
        self.insight.setText(f'{len(observed)} dari {len(rows)} perkiraan sudah memiliki hasil final pembanding.')
        self.caption.setText('Biru = perkiraan tersimpan. Hijau = hasil final. Jarak perkiraan: ' + str(horizon) + ' triwulan.')
        self.axis.set_xlabel('Jumlah pemilih kabupaten', fontsize=self.font_size)
        if observed:
            avg_mae = sum(r['absolute_error'] for r in observed) / len(observed)
            avg_mape = sum(r.get('mape', 0) or 0 for r in observed) / len(observed)
            self.detail.setText(f'Rata-rata selisih mutlak: {decimal(avg_mae)} pemilih (MAPE {percent(avg_mape)}). '
                                'Perkiraan lama tetap memakai angka yang disimpan saat penetapan final.')
        else:
            self.detail.setText('Hasil final periode tujuan belum tersedia. Angka perkiraan belum dapat dinilai ketepatannya.')
