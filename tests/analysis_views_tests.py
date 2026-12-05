"""Real widget interaction, source figures, history gates, and independent forecasts."""
import copy
import json
import math
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pdpb_summary import build_summary
from tests import ux_workflow_tests as ux


def add_four_final_quarters(case):
    """Synthetic periods in the test's temporary library, never user archives."""
    base = copy.deepcopy(case.window.extracted_data)
    base.pop('_quality', None)
    baseline = dict(case.window.pemilih_awal_dict)
    for i, period in enumerate(('2026-1', '2026-2', '2026-3', '2026-4')):
        data = copy.deepcopy(base)
        if i == 3:
            first = next(iter(data['baru_ubah']))
            row = data['baru_ubah'][first]
            row['baru_lk'] += 120
            row['total_baru'] += 120
        for name, row in data['aktif'].items():
            final = baseline[name] + data['baru_ubah'][name]['total_baru'] - data['tms'][name][8]
            row['total'] = final
            row['lk'] = final - row['pr']
        summary = build_summary(data, baseline, list(baseline))
        source = case.root / (period + '.pdpb')
        source.write_text(json.dumps(dict(extracted_data=data)), encoding='utf-8')
        record, _ = case.library.add(source, period, 'UJI grafis')
        case.library.primary[period] = record['id']
        case.library.set_baseline(period, baseline)
        case.library.finalize(period, data, baseline, summary)
        baseline = {name: row['total_kpu'] for name, row in summary['per_kec'].items()}
    case.assertTrue(case.window._activate_period('2026-4'))


class AnalysisViewsTests(unittest.TestCase):
    setUp = ux.NativeUxTests.setUp
    tearDown = ux.NativeUxTests.tearDown

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def show_analysis(self, index=0):
        self.window.resize(1150, 750)
        self.window.show()
        self.window._switch_nav_page(2)
        self.window.analysis_tabs.setCurrentIndex(index)
        self.app.processEvents()
        return self.window.analysis_graphs[index]

    def test_all_six_graph_table_buttons_and_single_quarter_states(self):
        w = self.window
        for index in range(6):
            graph = self.show_analysis(index)
            with self.subTest(section=index):
                group = w.analysis_view_buttons[index]
                stack = w.analysis_view_stacks[index]
                self.assertEqual(stack.currentIndex(), 0)
                self.assertTrue(group.button(0).isChecked())
                self.assertEqual(graph.option.currentIndex(), -1 if index == 2 else 0)
                QTest.mouseClick(group.button(1), Qt.LeftButton)
                self.app.processEvents()
                self.assertEqual(stack.currentIndex(), 1)
                self.assertTrue(w.analysis_tables[index][1].isVisible())
                QTest.mouseClick(group.button(0), Qt.LeftButton)
                self.app.processEvents()
                self.assertEqual(stack.currentIndex(), 0)
                self.assertEqual(graph.canvas.isVisible(), index in (0, 1, 4))
                self.assertEqual(graph.empty.isVisible(), index in (2, 3, 5))
        self.assertEqual(w.analysis_tabs.count(), 7)
        self.assertEqual(w.analysis_tabs.tabText(6), 'Saran')

    def test_priority_preserves_inspection_order_and_plot_click_opens_actions(self):
        w = self.window
        name = 'UNA UNA'
        w.extracted_data['aktif'][name]['total'] += 1
        w._recalculate_and_refresh()
        graph = self.show_analysis()
        expected = copy.deepcopy(w.analysis_result)
        self.assertEqual(expected['priorities'][0]['region'], name)
        self.assertLess(expected['priorities'][0]['gross'], 595)
        self.assertEqual(graph.axis.patches[0].get_width(), expected['priorities'][0]['gross'])
        self.assertIn('Periksa angka', graph.axis.texts[0].get_text())
        self.assertEqual([t.get_text() for t in graph.axis.get_yticklabels()],
                         [r['region'].title() for r in expected['priorities']])
        graph.canvas.draw()
        target = 1
        x, y = graph.axis.transData.transform((graph.axis.patches[target].get_width()/2, target))
        QTest.mouseClick(graph.canvas, Qt.LeftButton, pos=QPoint(round(x), round(graph.canvas.height()-y)))
        self.app.processEvents()
        selected = expected['priorities'][target]['region']
        self.assertEqual(graph.region.currentData(), selected)
        self.assertIn(selected.title(), graph.detail.text())
        self.assertIn('Langkah berikutnya', graph.detail.text())
        with patch.object(w, 'show_region_details') as detail:
            graph.open_detail.click()
            detail.assert_called_once_with(selected)
        graph.option.setCurrentIndex(1)
        self.assertAlmostEqual(graph.axis.patches[0].get_width(), expected['priorities'][0]['rate'])
        self.assertEqual(w.analysis_result, expected)

    def test_causes_count_percent_missing_and_recorded_zero_are_distinct(self):
        w = self.window
        graph = self.show_analysis(1)
        self.assertEqual(sum(p.get_width() for p in graph.axis.patches), 1211)
        self.assertEqual(graph.axis.get_yticklabels()[0].get_text(), 'Pindah domisili')
        self.assertEqual(graph.axis.patches[0].get_width(), 1102)
        graph.region.setCurrentIndex(graph.region.findData('RATOLINDO'))
        self.assertEqual(sum(p.get_width() for p in graph.axis.patches), 289)
        graph.option.setCurrentIndex(1)
        self.assertAlmostEqual(sum(p.get_width() for p in graph.axis.patches), 100)
        w.extracted_data['tms']['RATOLINDO'] = [0]*9
        w._recalculate_and_refresh()
        self.assertIn('tidak ada TMS tercatat', graph.insight.text())
        self.assertTrue(all(p.get_width() == 0 for p in graph.axis.patches))
        del w.extracted_data['tms']['RATOLINDO']
        w._recalculate_and_refresh()
        self.assertIn('belum lengkap', graph.insight.text())
        self.assertFalse(graph.canvas.isVisible())

    def test_final_period_switch_flow_changes_and_saved_forecasts(self):
        w = self.window
        add_four_final_quarters(self)
        for index in range(6):
            graph = self.show_analysis(index)
            with self.subTest(section=index):
                self.assertTrue(graph.canvas.isVisible())
                self.assertFalse(graph.empty.isVisible())
        continuity = w.analysis_graphs[2]
        self.assertIn('jumlah sesuai', continuity.insight.text())
        self.assertIn('Selisih Sidalih − hasil hitung: 0', [t.get_text() for t in continuity.axis.texts])
        changes = w.analysis_graphs[3]
        self.assertEqual(len(changes.axis.lines[0].get_xdata()), 4)
        self.assertIn('perlu diperiksa', changes.insight.text())
        forecasts = w.analysis_graphs[5]
        rows = [r for r in w.analysis_result['forecast_evaluation'] if r['horizon'] == 1]
        expected_widths = [value for row in rows for value in (row['estimate'], row['actual']) if value is not None]
        self.assertEqual([p.get_width() for p in forecasts.axis.patches], expected_widths)
        self.assertIn('Menunggu final', [t.get_text() for t in forecasts.axis.texts])
        forecasts.canvas.draw()
        renderer = forecasts.canvas.get_renderer()
        plot_bounds = forecasts.axis.get_window_extent(renderer)
        for text in forecasts.axis.texts:
            bounds = text.get_window_extent(renderer)
            self.assertGreater(bounds.y0, plot_bounds.y0)
            self.assertLess(bounds.y1, plot_bounds.y1)
        self.assertTrue(w._activate_period('2026-1'))
        self.show_analysis(2)
        self.assertFalse(continuity.canvas.isVisible())
        self.assertEqual(continuity.option.count(), 0)
        self.assertFalse(forecasts.canvas.isVisible())

    def test_missing_quarter_does_not_connect_flow_or_trend(self):
        w = self.window
        add_four_final_quarters(self)
        history = w._dashboard_history()
        with patch.object(w, '_dashboard_history', return_value=[history[0], *history[2:]]):
            w._refresh_analysis()
        graph = self.show_analysis(2)
        graph.option.setCurrentIndex(0)
        self.assertIn('belum tersedia', graph.insight.text())
        self.assertFalse(graph.canvas.isVisible())
        changes = self.show_analysis(3)
        self.assertTrue(any(math.isnan(v) for v in changes.axis.lines[0].get_ydata()))

    def test_theme_text_size_and_clear_remove_old_graphs_and_controls(self):
        w = self.window
        graph = self.show_analysis()
        selected = graph.region.currentData()
        w.toggle_theme()
        w.change_text_size(2)
        self.assertEqual(graph.region.currentData(), selected)
        self.assertEqual(graph.text_size, 16)
        self.assertTrue(graph.dark)
        w._clear_active_data()
        for graph in w.analysis_graphs:
            self.assertFalse(graph.summary)
            self.assertFalse(graph.result)
            self.assertEqual(graph.click_regions, [])
            self.assertEqual(graph.region.count(), 0)
            self.assertFalse(graph.region.isEnabled())
            self.assertFalse(graph.option.isEnabled())
            self.assertEqual(len(graph.axis.patches), 0)
            self.assertIn('Belum ada data', graph.insight.text())
        self.assertTrue(w._activate_period('2026-3'))
        graph = self.show_analysis()
        self.assertTrue(graph.canvas.isVisible())
        self.assertEqual(len(graph.axis.patches), 12)


if __name__ == '__main__':
    unittest.main()
