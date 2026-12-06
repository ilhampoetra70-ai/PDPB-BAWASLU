"""A frozen executable can verify its real GUI and exports without another Python."""
import json
import os
from pathlib import Path
import sys


def run(destination):
    os.environ['PDPB_DISABLE_AUTO_UPDATE_CHECK'] = '1'
    os.environ['PDPB_DISABLE_SETUP_WIZARD'] = '1'
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
    from app_paths import data_directory, portable_root
    from app_version import APP_VERSION, parse_version
    from report_content import DESIGNS, disclaimer_for_profile
    from report_pdf import save_pdf_copy
    from app_language import DIVISION_NAME
    import Aplikasi_PDPB_PySide6 as ui
    import openpyxl

    parse_version(APP_VERSION)
    destination.mkdir(parents=True,exist_ok=True)
    app = QApplication.instance() or QApplication([])
    def failed(*args,**kwargs):
        message = ': '.join(str(a) for a in args[1:3]) if len(args) >= 3 else str(args[-1])
        raise RuntimeError(message)
    def warning_handler(*args,**kwargs):
        if len(args) >= 2 and str(args[1]).startswith('Periksa kesiapan data sebelum'):
            return QMessageBox.Yes
        return failed(*args,**kwargs)
    QMessageBox.warning = staticmethod(warning_handler)
    QMessageBox.critical = staticmethod(failed)
    QMessageBox.question = staticmethod(lambda *args,**kwargs:QMessageBox.No)
    window = ui.MainWindowPDPB()
    assert hasattr(window, 'btn_update')
    window.show()
    QTest.qWait(1000)
    if not window.summary_stats:
        window.autoload_initial_file()
    library = window.period_library
    assert library.path.parent.resolve()==data_directory().resolve()
    assert library.portable and portable_root()
    has_data = bool(library.records)
    if has_data:
        assert window.summary_stats,'Arsip awal belum terbuka.'
        assert all(library.status(record)=='Siap' for record in library.records)
        assert all(Path(record['path']).resolve().is_relative_to(data_directory().resolve()) for record in library.records)
        source = library.primary_record(library.active)
        metadata,tables = ui.core.parse_sidalih_file(source['path'])
        parsed = ui.core.extract_sidalih_tables(tables)
        assert sum(row['total'] for row in parsed['aktif'].values())==window.summary_stats['tot_kpu']
    assert Path(window.preferences.fileName()).resolve()==(data_directory()/'preferences.ini').resolve()
    assert ui.HAS_QTAWESOME
    assert not ui.get_qta_icon('fa5s.file-pdf').isNull()
    asset_root = Path(ui.__file__).resolve().parent
    required_assets = (
        'fonts/Inter-Variable.ttf', 'fonts/Roboto-Variable.ttf',
        'report_assets/print_report.css', 'report_assets/weasyprint.css',
        'report_assets/logo-bawaslu-ri.png',
        'report_assets/fonts/ReportInter-400.ttf', 'report_assets/fonts/ReportInter-600.ttf', 'report_assets/fonts/ReportInter-700.ttf',
        'report_assets/fonts/ReportDisplay-400.ttf', 'report_assets/fonts/ReportDisplay-600.ttf', 'report_assets/fonts/ReportDisplay-700.ttf',
    )
    assert all((asset_root/name).is_file() for name in required_assets)
    from report_pdf import engine_path
    assert engine_path().is_file()
    assert not any('webengine' in p.name.lower() for p in (asset_root/'PySide6').rglob('*'))
    count = window.preferences.value('portable_verification_launches',0,type=int)+1
    window.preferences.setValue('portable_verification_launches',count)
    window.preferences.sync()
    assert QSettings(str(data_directory()/'preferences.ini'),QSettings.IniFormat).value('portable_verification_launches',0,type=int)==count
    window._switch_nav_page(0)
    QTest.qWait(500)
    window.grab().save(str(destination/'Ringkasan.png'))
    result = dict(frozen=bool(getattr(sys,'frozen',False)),executable=sys.executable,
        version=APP_VERSION,library=str(library.path),
        period=library.active if has_data else None,
        population=window.summary_stats.get('tot_kpu',0) if has_data else 0,
        final_id=window.current_final_id if has_data else None,
        ready_sources=len(library.records),preference_launches=count,
        clean_data=not has_data,exports={})
    if has_data:
        for design in DESIGNS:
            window.combo_pdf_design.setCurrentIndex(window.combo_pdf_design.findData(design))
            workspace = window.report_workspace
            assert workspace.ensure_preview(),design
            document = workspace.document
            text = '\n'.join(document.getAllText(i).text() for i in range(document.pageCount()))
            normal = lambda value:' '.join(value.split())
            expected_disclaimer = disclaimer_for_profile(window._active_profile())
            assert normal(expected_disclaimer) in normal(document.getAllText(document.pageCount()-1).text())
            assert normal(DIVISION_NAME) in normal(document.getAllText(document.pageCount()-1).text())
            assert text.count('Kami dari Bawaslu')==1
            assert (document.pagePointSize(0).width()>document.pagePointSize(0).height())==(design=='visual')
            assert not workspace.metadata['errors']
            assert workspace.metadata['engine']=='WeasyPrint'
            output = destination/f'Laporan_{design}.pdf'
            QFileDialog.getSaveFileName = staticmethod(lambda *args,**kwargs:(str(output),''))
            preview = workspace.path.read_bytes()
            window.export_pdf_action()
            assert output.read_bytes()==preview
            result['exports'][design] = dict(pages=document.pageCount(),same_as_preview=True,engine=workspace.metadata['engine'])
            window._switch_nav_page(4)
            QTest.qWait(600)
            window.grab().save(str(destination/f'Laporan_{design}.png'))
        output = destination/'Rekap.xlsx'
        QFileDialog.getSaveFileName = staticmethod(lambda *args,**kwargs:(str(output),''))
        window.export_excel_action()
        workbook = openpyxl.load_workbook(output,data_only=True)
        active = {row[1].value:row[5].value for row in workbook['Pemilih Aktif'].iter_rows(min_row=5)
                  if row[1].value in window.summary_stats['per_kec']}
        assert active=={name:row['total_kpu'] for name,row in window.summary_stats['per_kec'].items()}
        assert sum(active.values())==result['population']
        result['excel_sheets'] = workbook.sheetnames
        workbook.close()
        output = destination/'Laporan.docx'
        QFileDialog.getSaveFileName = staticmethod(lambda *args,**kwargs:(str(output),''))
        window.export_docx_action()
        assert output.is_file() and output.stat().st_size>1000
        result['word_bytes'] = output.stat().st_size
        import supervision_tools
        window._switch_nav_page(5)
        QTest.qWait(400)
        assert hasattr(window, 'uji_petik_page')
        assert window.uji_petik_page.table_sample.rowCount() > 0
        assert window.uji_petik_page.table_tps_notes.rowCount() > 0
        saran_path = destination/'Surat_Saran.docx'
        supervision_tools.build_saran_perbaikan_docx(
            saran_path, window.summary_stats, window.analysis_result,
            window.current_period_label(), window.combo_mode_tahapan.currentText(),
            district_notes=library.district_notes.get(library.active, {})
        )
        assert saran_path.is_file() and saran_path.stat().st_size > 5000
        result['saran_docx_bytes'] = saran_path.stat().st_size
        from PySide6.QtPrintSupport import QPrinter
        window._switch_nav_page(4)
        assert window.report_workspace.ensure_preview()
        printer = window.report_workspace._make_printer()
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        print_path = destination/'Cetak.pdf'
        printer.setOutputFileName(str(print_path))
        result['printed_pages'] = window.report_workspace._print_to(printer)
        assert print_path.is_file() and print_path.read_bytes().startswith(b'%PDF-') and result['printed_pages'] > 0
    window.close()
    ui.plt.close('all')
    result['passed'] = True
    (destination/'hasil.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return 0
