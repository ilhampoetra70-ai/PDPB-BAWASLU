import { useEffect, useRef, useState } from 'react';
import { sidecarCall } from '../api';
import type { AppState } from '../types';

interface ReportViewProps {
  state: AppState;
  busy: boolean;
  onExportDocx: (nonStage: boolean) => void;
  onExportSaranDocx: (nonStage: boolean) => void;
  onNotify: (msg: string) => void;
}

export function ReportView({
  state,
  busy,
  onExportDocx,
  onExportSaranDocx,
  onNotify,
}: ReportViewProps) {
  const [design, setDesign] = useState('editorial');
  const [nonStage, setNonStage] = useState(true);
  const [reportMode, setReportMode] = useState<'full' | 'ringkasan_1_hal' | 'lembar_pleno'>('full');
  const [includeDividers, setIncludeDividers] = useState(true);
  const [selectedSections, setSelectedSections] = useState<string[]>(() =>
    state.report_sections.filter((s) => s.default).map((s) => s.key),
  );
  const [sectionsOpen, setSectionsOpen] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);
  const [zoomMode, setZoomMode] = useState<'fit' | 'custom'>('fit');
  const [zoomFactor, setZoomFactor] = useState(1.0);
  const [viewMode, setViewMode] = useState<'preview' | 'text'>('preview');
  const [html, setHtml] = useState('');
  const [plainText, setPlainText] = useState('');
  const [loading, setLoading] = useState(false);
  const frameRef = useRef<HTMLIFrameElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!exportOpen) return;
    const onDown = (ev: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(ev.target as Node)) {
        setExportOpen(false);
      }
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setExportOpen(false);
    };
    window.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
    };
  }, [exportOpen]);

  const summary = state.summary && 'per_kec' in state.summary ? state.summary : null;

  useEffect(() => {
    if (!summary) return;
    let cancelled = false;
    setLoading(true);
    const effectiveSections =
      reportMode === 'ringkasan_1_hal'
        ? ['ringkasan_1_hal']
        : reportMode === 'lembar_pleno'
          ? ['lembar_pleno']
          : selectedSections;
    void (async () => {
      try {
        const res = await sidecarCall<{ html: string; text: string }>('get_report_html', {
          design,
          non_stage: nonStage,
          included_sections: effectiveSections,
          include_dividers: reportMode === 'full' ? includeDividers : false,
          font_base_url: `${window.location.origin}/assets/report-fonts/`,
        });
        if (!cancelled) {
          setHtml(res.html);
          setPlainText(res.text);
        }
      } catch (err) {
        if (!cancelled) {
          onNotify(`Gagal memuat pratinjau: ${String(err)}`);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [summary, state.active_period, design, nonStage, reportMode, includeDividers, selectedSections, onNotify]);

  const sendZoom = (mode: 'fit' | 'custom', factor: number) => {
    setZoomMode(mode);
    setZoomFactor(factor);
    frameRef.current?.contentWindow?.postMessage({ type: 'set-zoom', mode, factor }, '*');
  };

  if (!summary) {
    return (
      <div className="card">
        <h2 className="card-title">Laporan belum tersedia</h2>
        <p className="card-sub">Buka berkas data periode untuk menampilkan pratinjau laporan dan ekspor Word/PDF.</p>
      </div>
    );
  }

  const handlePrint = () => {
    const win = frameRef.current?.contentWindow;
    if (win) {
      win.focus();
      win.print();
    }
  };

  const handleCopyText = async () => {
    await navigator.clipboard.writeText(plainText);
    onNotify('Teks laporan eksekutif disalin ke clipboard.');
  };

  const toggleSection = (key: string) => {
    setReportMode('full');
    setSelectedSections((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key],
    );
  };

  const designShortLabel = (key: string, fallback: string) =>
    key === 'editorial'
      ? 'Editorial'
      : key === 'formal'
        ? 'Resmi'
        : key === 'visual'
          ? 'Visual Lanskap'
          : fallback;

  const activeDesignObj = state.report_designs.find((d) => d.key === design);
  const modeSummaryLabel =
    reportMode === 'ringkasan_1_hal'
      ? 'Ringkasan 1 Halaman'
      : reportMode === 'lembar_pleno'
        ? 'Lembar Pleno (1 hal)'
        : 'Laporan Lengkap';
  const orientationLabel = design === 'visual' ? 'A4 Lanskap' : 'A4 Potret';

  return (
    <div className="view-enter" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="card report-control-card">
        <div className="report-toolbar">
          <div className="report-controls-left">
            <div className="report-group">
              <span className="report-group-label">Format</span>
              <div className="seg" role="group" aria-label="Versi Laporan">
                <button
                  type="button"
                  aria-pressed={reportMode === 'ringkasan_1_hal'}
                  onClick={() => {
                    setReportMode('ringkasan_1_hal');
                    setSectionsOpen(false);
                  }}
                >
                  Ringkasan 1 Hal
                </button>
                <button
                  type="button"
                  aria-pressed={reportMode === 'full'}
                  onClick={() => setReportMode('full')}
                >
                  Laporan Lengkap
                </button>
                <button
                  type="button"
                  aria-pressed={reportMode === 'lembar_pleno'}
                  onClick={() => {
                    setReportMode('lembar_pleno');
                    setSectionsOpen(false);
                  }}
                >
                  Lembar Pleno
                </button>
              </div>
            </div>

            <div className="report-group">
              <span className="report-group-label">Gaya</span>
              <div className="seg" role="group" aria-label="Desain PDF">
                {state.report_designs.map((d) => (
                  <button
                    key={d.key}
                    type="button"
                    title={`${d.label} — ${d.description}`}
                    aria-pressed={design === d.key}
                    onClick={() => setDesign(d.key)}
                  >
                    {designShortLabel(d.key, d.label)}
                  </button>
                ))}
              </div>
            </div>

            {reportMode === 'full' ? (
              <button
                type="button"
                className="btn"
                aria-expanded={sectionsOpen}
                onClick={() => setSectionsOpen((v) => !v)}
              >
                Atur Isi ({selectedSections.length}/{state.report_sections.length}) ▾
              </button>
            ) : null}
          </div>

          <div className="report-controls-right">
            <button
              type="button"
              className="btn btn-primary"
              disabled={loading || !html}
              title={`Cetak atau simpan PDF identik dengan pratinjau (${orientationLabel})`}
              onClick={handlePrint}
            >
              Cetak / PDF
            </button>

            <div className="report-menu-wrap" ref={menuRef}>
              <button
                type="button"
                className="btn"
                aria-expanded={exportOpen}
                onClick={() => setExportOpen((v) => !v)}
              >
                Ekspor Lain ▾
              </button>
              {exportOpen ? (
                <div className="report-menu" role="menu">
                  <button
                    type="button"
                    role="menuitem"
                    disabled={busy}
                    onClick={() => {
                      setExportOpen(false);
                      onExportDocx(nonStage);
                    }}
                  >
                    Word Eksekutif (.docx)
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    disabled={busy}
                    onClick={() => {
                      setExportOpen(false);
                      onExportSaranDocx(nonStage);
                    }}
                  >
                    Surat Saran (.docx)
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    disabled={!plainText}
                    onClick={() => {
                      setExportOpen(false);
                      void handleCopyText();
                    }}
                  >
                    Salin Teks Laporan
                  </button>
                </div>
              ) : null}
            </div>
          </div>
        </div>

        {reportMode === 'full' && sectionsOpen ? (
          <div className="dropdown-panel">
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 10 }}>
              <select
                className="period-select"
                aria-label="Konteks pengawasan"
                value={nonStage ? 'non' : 'tahapan'}
                onChange={(e) => setNonStage(e.target.value === 'non')}
              >
                <option value="non">Non-Tahapan (PDPB Berkelanjutan)</option>
                <option value="tahapan">Tahapan Pemilihan ({state.profile.sub_supervisor_label})</option>
              </select>

              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.8rem', fontWeight: 600, cursor: 'pointer', padding: '0 6px' }}>
                <input
                  type="checkbox"
                  checked={includeDividers}
                  onChange={(e) => setIncludeDividers(e.target.checked)}
                />
                <span>Pembatas Bab</span>
              </label>

              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginLeft: 'auto' }}>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setSelectedSections(['pencocokan', 'prioritas', 'uji_petik'])}
                >
                  Ringkas Pleno
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() =>
                    setSelectedSections(state.report_sections.filter((s) => s.default).map((s) => s.key))
                  }
                >
                  Standar
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setSelectedSections(state.report_sections.map((s) => s.key))}
                >
                  Semua
                </button>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 6 }}>
              {state.report_sections.map((s) => (
                <label key={s.key} style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: '0.8rem', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={selectedSections.includes(s.key)}
                    onChange={() => toggleSection(s.key)}
                  />
                  <span>{s.label}</span>
                </label>
              ))}
            </div>
          </div>
        ) : null}
      </div>

      {viewMode === 'preview' ? (
        <div className="report-canvas-shell">
          <div className="report-preview-bar">
            <div className="report-preview-meta">
              <span>
                <strong>{modeSummaryLabel}</strong> · {activeDesignObj?.label ?? design} · {orientationLabel}
                {reportMode === 'full' && includeDividers ? ' · Pembatas bab aktif' : ''} ·{' '}
                {nonStage ? 'Non-Tahapan' : 'Tahapan'}
              </span>
              {loading ? <span className="pill">Menyusun pratinjau…</span> : null}
            </div>

            <div className="report-preview-tools">
              <div className="scale-group" role="group" aria-label="Zoom pratinjau">
                <button
                  type="button"
                  title="Perkecil halaman"
                  onClick={() => sendZoom('custom', Math.max(0.45, Number((zoomFactor - 0.1).toFixed(2))))}
                >
                  −
                </button>
                <button
                  type="button"
                  style={{ fontWeight: zoomMode === 'fit' ? 800 : 600 }}
                  onClick={() => sendZoom('fit', 1.0)}
                >
                  Pas
                </button>
                <button
                  type="button"
                  style={{ fontWeight: zoomMode === 'custom' && zoomFactor === 1 ? 800 : 600 }}
                  onClick={() => sendZoom('custom', 1.0)}
                >
                  100%
                </button>
                <button
                  type="button"
                  title="Perbesar halaman"
                  onClick={() => sendZoom('custom', Math.min(1.8, Number((zoomFactor + 0.1).toFixed(2))))}
                >
                  +
                </button>
              </div>

              <div className="seg" role="group" aria-label="Mode pratinjau">
                <button type="button" aria-pressed={viewMode === 'preview'} onClick={() => setViewMode('preview')}>
                  Pratinjau
                </button>
                <button type="button" aria-pressed={false} onClick={() => setViewMode('text')}>
                  Teks
                </button>
              </div>
            </div>
          </div>

          <iframe
            ref={frameRef}
            title="Pratinjau Laporan PDPB"
            className="report-frame"
            srcDoc={html}
            onLoad={() => sendZoom(zoomMode, zoomFactor)}
          />
        </div>
      ) : (
        <div className="report-canvas-shell">
          <div className="report-preview-bar">
            <div className="report-preview-meta">
              <span>
                <strong>Teks Laporan Eksekutif</strong> · {nonStage ? 'Non-Tahapan' : 'Tahapan'}
              </span>
            </div>
            <div className="report-preview-tools">
              <button type="button" className="btn" disabled={!plainText} onClick={() => void handleCopyText()}>
                Salin Teks
              </button>
              <div className="seg" role="group" aria-label="Mode pratinjau">
                <button type="button" aria-pressed={false} onClick={() => setViewMode('preview')}>
                  Pratinjau
                </button>
                <button type="button" aria-pressed={true} onClick={() => setViewMode('text')}>
                  Teks
                </button>
              </div>
            </div>
          </div>
          <pre
            style={{
              margin: 0,
              padding: '16px 20px',
              whiteSpace: 'pre-wrap',
              fontFamily: 'var(--font-sans)',
              fontSize: '0.86rem',
              lineHeight: 1.6,
              color: 'var(--ink)',
              background: 'var(--bg-card)',
            }}
          >
            {plainText}
          </pre>
        </div>
      )}
    </div>
  );
}
