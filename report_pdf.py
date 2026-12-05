"""Self-contained WeasyPrint output; the PDF preview is also the saved document."""
import os
from pathlib import Path
import re
import sys
import tempfile

from report_content import build_html, DESIGNS, DISCLAIMER

ENGINE_VERSION = '70.0'


def engine_path():
    root = Path(__file__).resolve().parent
    return root/('pdf_engine/weasyprint' if getattr(sys,'frozen',False) else 'build/vendor/weasyprint')/'weasyprint.exe'


def save_pdf_copy(source, destination):
    destination = Path(destination).resolve()
    data = Path(source).read_bytes()
    if not data.startswith(b'%PDF-'):
        raise ValueError('Pratinjau PDF belum tersedia.')
    handle, temporary = tempfile.mkstemp(prefix='.pdpb-', suffix='.pdf', dir=destination.parent)
    try:
        with os.fdopen(handle, 'wb') as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)


_PREFLIGHT_FONT_CACHE = {}


def _preflight(html):
    from bs4 import BeautifulSoup
    from PIL import ImageFont
    soup = BeautifulSoup(html, 'html.parser')
    fonts = Path(__file__).resolve().parent/'report_assets/fonts'
    def intersects(a,b):
        return min(a[2],b[2])-max(a[0],b[0])>.5 and min(a[3],b[3])-max(a[1],b[1])>.5
    for svg in soup.find_all('svg'):
        width = float(svg.get('viewbox',svg.get('viewBox')).split()[2])
        boxes = []
        for node in svg.find_all('text'):
            weight = int(node.get('font-weight',400)); size = float(node.get('font-size',14))
            f_key = (weight, round(size*10))
            font = _PREFLIGHT_FONT_CACHE.get(f_key)
            if font is None:
                font = ImageFont.truetype(str(fonts/f'ReportInter-{weight}.ttf'), f_key[1])
                _PREFLIGHT_FONT_CACHE[f_key] = font
            left,top,right,bottom = [v/10 for v in font.getbbox(node.get_text(),anchor='ls')]
            x,y = float(node['x']),float(node['y'])
            box = (x+left,y+top,x+right,y+bottom)
            if box[0]<-.5 or box[2]>width+.5 or any(intersects(box,old) for old in boxes):
                raise RuntimeError('Tulisan grafik perlu diberi ruang: '+node.get_text())
            for bar in svg.select('rect.bar'):
                bx,by,bw,bh = [float(bar[v]) for v in ('x','y','width','height')]
                if intersects(box,(bx,by,bx+bw,by+bh)):
                    raise RuntimeError('Tulisan grafik bertumpuk dengan batang: '+node.get_text())
            boxes.append(box)
    return soup


def _validate_pdf(path, soup, design):
    from PySide6.QtPdf import QPdfDocument
    normal = lambda value:re.sub(r'\s+','',value)
    document = QPdfDocument()
    document.load(str(path))
    try:
        if document.error()!=QPdfDocument.Error.None_ or not document.pageCount():
            return {'pages':0,'errors':['PDF belum dapat dibaca.']}
        count = document.pageCount(); errors=[]; pages=[]
        header = soup.select_one('#report-header'); footer = soup.select_one('#report-footer')
        for i in range(count):
            selection = document.getAllText(i)
            text = normal(selection.text()); size = document.pagePointSize(i)
            if (size.width()>size.height()) != (design=='visual'):
                errors.append('Ukuran atau arah halaman tidak sesuai desain.')
            for polygon in selection.bounds():
                box = polygon.boundingRect()
                if box.left()<-.5 or box.right()>size.width()+.5 or box.top()<-.5 or box.bottom()>size.height()+.5:
                    errors.append('Tulisan melewati batas kertas.')
            if header:
                text = text.replace(normal(header.get_text()),'')
            if footer:
                label = normal(footer.get_text()); number=f'{i+1}/{count}'
                if label not in text or not text.endswith(number):
                    errors.append('Kaki atau nomor halaman belum lengkap.')
                text = text.replace(label,'')
                if text.endswith(number): text=text[:-len(number)]
            pages.append(text)
        text = ''.join(pages)
        missing=[]
        for node in soup.select('.page-content th,.page-content td,.page-content p,.page-content h1,.page-content h2,.page-content h3,.lead-number'):
            value=normal(node.get_text())
            if value and value not in text: missing.append(node.get_text(' ',strip=True)[:90])
        if missing:
            errors.append('Isi belum terbaca lengkap: '+'; '.join(dict.fromkeys(missing))[:400])
        disc_node = soup.select_one('.report-disclaimer p')
        if disc_node:
            note = normal(disc_node.get_text()) or normal(DISCLAIMER)
            if text.count(note) != 1 or note not in pages[-1] or 'WITA' not in pages[-1]:
                errors.append('Catatan akhir dan waktu cetak harus berada di halaman terakhir.')
        return dict(ready=True,pages=count,errors=list(dict.fromkeys(errors)),engine='WeasyPrint',engine_version=ENGINE_VERSION)
    finally:
        document.close()


def _run_engine(source, target, progress, timeout_ms):
    from PySide6.QtCore import QEventLoop, QProcess, QProcessEnvironment, QTimer
    executable=engine_path()
    if not executable.is_file():
        raise RuntimeError('Komponen cetak belum tersedia. Jalankan penyiapan WeasyPrint atau ekstrak ulang seluruh paket portable.')
    process=QProcess(); loop=QEventLoop(); poll=QTimer(); timeout=QTimer(); timeout.setSingleShot(True)
    state={'cancelled':False,'timeout':False,'failed':False}
    env=QProcessEnvironment.systemEnvironment()
    for key in list(env.keys()):
        if key.startswith(('_PYI_','PYTHON','QT_','PYSIDE')) or key in ('VIRTUAL_ENV','TCL_LIBRARY','TK_LIBRARY'):
            env.remove(key)
    system=os.environ.get('SystemRoot','C:/Windows')
    env.insert('PATH',str(Path(system)/'System32')+';'+system)
    env.insert('PYINSTALLER_RESET_ENVIRONMENT','1')
    process.setProcessEnvironment(env); process.setWorkingDirectory(str(source.parent))
    process.setProgram(str(executable)); process.setArguments(['--verbose',str(source),str(target)])
    process.finished.connect(loop.quit)
    def failed(*args):
        state['failed']=True;loop.quit()
    process.errorOccurred.connect(failed)
    def stop(*,cancelled=False,timed_out=False):
        state['cancelled']=cancelled;state['timeout']=timed_out
        process.kill();loop.quit()
    def check():
        if progress and progress.wasCanceled():stop(cancelled=True)
    poll.timeout.connect(check);timeout.timeout.connect(lambda:stop(timed_out=True))
    if progress and progress.wasCanceled():return None
    try:
        if sys.platform=='win32' and getattr(sys,'frozen',False):
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        try:
            process.start()
            if not process.waitForStarted(5000):
                raise RuntimeError('Mesin cetak belum dapat dijalankan: '+process.errorString())
        finally:
            if sys.platform=='win32' and getattr(sys,'frozen',False):
                ctypes.windll.kernel32.SetDllDirectoryW(str(sys._MEIPASS))
        poll.start(50);timeout.start(timeout_ms)
        if process.state()!=QProcess.NotRunning:loop.exec()
        if process.state()!=QProcess.NotRunning:
            process.kill();process.waitForFinished(3000)
        log=bytes(process.readAllStandardError()).decode('utf-8','replace')
        def _write_failure_log(text):
            try:
                from app_paths import data_directory
                log_dir = data_directory()/'logs'
                log_dir.mkdir(parents=True, exist_ok=True)
                (log_dir/'weasyprint.log').write_text(text, encoding='utf-8')
            except OSError:
                pass
        if state['cancelled']:return None
        if state['timeout']:
            _write_failure_log(log)
            raise RuntimeError('Pembuatan PDF melebihi waktu tunggu. Berkas tujuan belum diubah.')
        if state['failed'] or process.exitCode()!=0 or process.exitStatus()!=QProcess.NormalExit:
            _write_failure_log(log)
            raise RuntimeError('Mesin cetak berhenti sebelum selesai. '+log[-1500:])
        if re.search(r'(?:ERROR|CRITICAL):|Failed to load (?:image|font)|Failed to fetch|Font-face .+ cannot be loaded',log,re.I):
            _write_failure_log(log)
            raise RuntimeError('Gambar, font, atau isi laporan belum termuat lengkap. '+log[-1500:])
        return log
    finally:
        poll.stop();timeout.stop()
        if process.state()!=QProcess.NotRunning:
            process.kill();process.waitForFinished(3000)


def print_html_pdf(html_path, destination, design, *, parent=None, progress=None, timeout_ms=90000):
    source=Path(html_path).resolve(); html=source.read_text(encoding='utf-8'); soup=_preflight(html)
    destination=Path(destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pdpb-weasy-',dir=destination.parent,ignore_cleanup_errors=True) as folder:
        folder=Path(folder); target=folder/'laporan.pdf'
        worker_source=folder/'laporan.html'; worker_source.write_text(html,encoding='utf-8')
        log=_run_engine(worker_source,target,progress,timeout_ms)
        if log is None:return None
        result=_validate_pdf(target,soup,design)
        if result['errors'] and design=='visual' and soup.select('.visual-split'):
            for section in soup.select('.sheet'): section['class']=section.get('class',[])+['linear']
            worker_source.write_text(str(soup),encoding='utf-8')
            target.unlink(missing_ok=True)
            log=_run_engine(worker_source,target,progress,timeout_ms)
            if log is None:return None
            result=_validate_pdf(target,soup,design)
            result['continued_columns']=True
        if result['errors']:
            raise RuntimeError('Tata letak laporan perlu diperiksa: '+'; '.join(result['errors']))
        if progress and progress.wasCanceled():return None
        save_pdf_copy(target,destination)
        return result


def export_pdf(destination, summary, volatility, period, design='editorial', *, parent=None,
               history=(), projection=None, non_stage=True, analysis=None, report_context=None,
               include_sampling=False, included_sections=None, profile=None):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QProgressDialog
    if design not in DESIGNS:raise ValueError('Pilihan desain PDF tidak dikenal.')
    progress=QProgressDialog('Menyiapkan data dan grafik laporan…','Batalkan',0,0,parent)
    progress.setWindowTitle('Ekspor PDF · '+DESIGNS[design][0]);progress.setWindowModality(Qt.ApplicationModal)
    progress.setMinimumDuration(0);progress.show();QApplication.processEvents()
    try:
        with tempfile.TemporaryDirectory(prefix='pdpb-pdf-') as folder:
            if progress.wasCanceled():return None
            html=build_html(summary,volatility,period,design,history=history,projection=projection,
                            non_stage=non_stage,analysis=analysis,report_context=report_context,
                            include_sampling=include_sampling,included_sections=included_sections,
                            profile=profile)
            source=Path(folder)/'laporan.html';source.write_text(html,encoding='utf-8')
            progress.setLabelText('Menata halaman laporan…')
            return print_html_pdf(source,destination,design,parent=parent,progress=progress)
    finally:
        progress.close();progress.deleteLater()
