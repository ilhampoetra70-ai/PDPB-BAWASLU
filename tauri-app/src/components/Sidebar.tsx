import { useState } from 'react';
import type { AppProfile, NavKey } from '../types';

interface SidebarProps {
  activeNav: NavKey;
  onSelectNav: (nav: NavKey) => void;
  profile: AppProfile;
  alertCount: number;
  updateAvailable: boolean;
  onOpenProfile: () => void;
  onOpenHelp: () => void;
  onOpenUpdate: () => void;
  onOpenAbout: () => void;
}

const NAV_ITEMS: Array<{ key: NavKey; label: string }> = [
  { key: 'ringkasan', label: 'Ringkasan' },
  { key: 'data', label: 'Data Rincian' },
  { key: 'arsip', label: 'Pustaka & Arsip' },
  { key: 'pemeriksaan', label: 'Pemeriksaan' },
  { key: 'ujipetik', label: 'Uji Petik' },
  { key: 'perbandingan', label: 'Perbandingan' },
  { key: 'laporan', label: 'Laporan' },
];

function NavIcon({ kind }: { kind: NavKey }) {
  switch (kind) {
    case 'ringkasan':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="3" y="3" width="7" height="9" rx="1.5" />
          <rect x="14" y="3" width="7" height="5" rx="1.5" />
          <rect x="14" y="12" width="7" height="9" rx="1.5" />
          <rect x="3" y="16" width="7" height="5" rx="1.5" />
        </svg>
      );
    case 'data':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M3 3v18h18" />
          <rect x="7" y="10" width="3" height="7" rx="0.8" />
          <rect x="12" y="6" width="3" height="11" rx="0.8" />
          <rect x="17" y="12" width="3" height="5" rx="0.8" />
        </svg>
      );
    case 'arsip':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M3 7a2 2 0 012-2h5l2 2h7a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V7z" />
        </svg>
      );
    case 'pemeriksaan':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="11" cy="11" r="7" />
          <path d="M21 21l-4.35-4.35" />
        </svg>
      );
    case 'ujipetik':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M9 11l3 3L22 4" />
          <path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11" />
        </svg>
      );
    case 'perbandingan':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M3 3v18h18" />
          <path d="M7 15l4-4 4 3 5-7" />
        </svg>
      );
    case 'laporan':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
          <path d="M14 2v6h6M16 13H8M16 17H8" />
        </svg>
      );
  }
}

export function Sidebar({
  activeNav,
  onSelectNav,
  profile,
  alertCount,
  updateAvailable,
  onOpenProfile,
  onOpenHelp,
  onOpenUpdate,
  onOpenAbout,
}: SidebarProps) {
  const [imgFailed, setImgFailed] = useState(false);

  return (
    <aside className="sidebar" aria-label="Navigasi Utama">
      <div className="brand">
        <div className="brand-mark">
          {!imgFailed ? (
            <img
              src="/assets/logo-bawaslu-emblem.png"
              alt="Logo Bawaslu"
              onError={() => setImgFailed(true)}
            />
          ) : (
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" style={{ color: 'var(--gold)' }}>
              <path d="M12 2L4 5v6.5c0 5 3.4 9.6 8 10.5 4.6-.9 8-5.5 8-10.5V5l-8-3z" />
              <path d="M9 12l2 2 4-4" />
            </svg>
          )}
        </div>
        <div>
          <div className="brand-title">REKAP PDPB</div>
          <div className="brand-sub">{profile.institution_short}</div>
        </div>
      </div>

      <div className="nav-section-label">Ruang Kerja</div>
      <nav className="nav-list">
        {NAV_ITEMS.map((item) => (
          <button
            key={item.key}
            type="button"
            className="nav-btn"
            aria-current={activeNav === item.key ? 'page' : undefined}
            onClick={() => onSelectNav(item.key)}
          >
            <NavIcon kind={item.key} />
            <span>{item.label}</span>
            {item.key === 'pemeriksaan' && alertCount > 0 ? (
              <span className="nav-badge" title="Catatan skrining & beban TPS">
                {alertCount}
              </span>
            ) : null}
          </button>
        ))}
      </nav>

      <div className="sidebar-spacer" />

      <div className="sidebar-footer">
        <button type="button" className="sidebar-util-btn" onClick={onOpenProfile}>
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M3 21h18M5 21V7l7-4 7 4v14M9 21v-6h6v6" />
          </svg>
          <span>Pengaturan Lembaga</span>
        </button>

        <button type="button" className="sidebar-util-btn" onClick={onOpenHelp}>
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <path d="M9.09 9a3 3 0 015.83 1c0 2-3 3-3 3M12 17h.01" />
          </svg>
          <span>Panduan Singkat</span>
        </button>

        <button type="button" className="sidebar-util-btn" onClick={onOpenUpdate}>
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" />
            <path d="M7 10l5 5 5-5M12 15V3" />
          </svg>
          <span>Pembaruan Aplikasi</span>
          {updateAvailable ? (
            <span className="update-dot" title="Pembaruan versi baru tersedia" />
          ) : null}
        </button>

        <button type="button" className="sidebar-util-btn" onClick={onOpenAbout}>
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <path d="M12 16v-4M12 8h.01" />
          </svg>
          <span>Tentang Aplikasi</span>
        </button>
      </div>
    </aside>
  );
}
