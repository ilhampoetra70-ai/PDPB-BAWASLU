import { TopLayerDialog } from './TopLayerDialog';

interface OpenDataDialogProps {
  open: boolean;
  busy: boolean;
  onClose: () => void;
  onChooseSidalih: () => void;
  onChooseLocalFile: () => void;
}

export function OpenDataDialog({
  open,
  busy,
  onClose,
  onChooseSidalih,
  onChooseLocalFile,
}: OpenDataDialogProps) {
  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      titleId="dlgOpenDataTitle"
      title="Buka Data PDPB"
      subtitle="Pilih sumber data rekapitulasi yang ingin dimuat ke aplikasi."
    >
      <div className="open-data-grid">
        <button
          type="button"
          className="open-data-choice"
          disabled={busy}
          onClick={onChooseSidalih}
        >
          <span className="open-data-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.9">
              <circle cx="12" cy="12" r="9" />
              <path d="M3.6 9h16.8M3.6 15h16.8" />
              <path d="M12 3a14.5 14.5 0 0 0 0 18M12 3a14.5 14.5 0 0 1 0 18" />
            </svg>
          </span>
          <span className="open-data-title">Ambil dari Portal Sidalih</span>
          <span className="open-data-desc">
            Login langsung di jendela browser bawaan aplikasi dan tangkap tabel rekap tanpa mengunduh berkas manual.
          </span>
        </button>

        <button
          type="button"
          className="open-data-choice"
          disabled={busy}
          onClick={onChooseLocalFile}
        >
          <span className="open-data-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.9">
              <path d="M3 7a2 2 0 0 1 2-2h4.2l2 2H19a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z" />
              <path d="M12 11v5M9.5 13.5L12 11l2.5 2.5" />
            </svg>
          </span>
          <span className="open-data-title">Ambil dari File Lokal</span>
          <span className="open-data-desc">
            Pilih berkas halaman Sidalih (.mhtml, .html, .htm) atau salinan data (.pdpb) dari komputer.
          </span>
        </button>
      </div>

      <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 14 }}>
        <button type="button" className="btn" onClick={onClose}>
          Batal
        </button>
      </div>
    </TopLayerDialog>
  );
}
