"""Stdio JSON-RPC 2.0 backend sidecar for the Rekap PDPB Tauri v2 desktop shell.

Reuses all verified domain modules (pdpb_core, pdpb_summary, data_analysis,
period_library, period_backup, report_content, app_profile, saran_docx)
without importing PySide6 or Matplotlib, and communicates exclusively via
line-delimited JSON over stdin/stdout (no open TCP ports).
"""
from __future__ import annotations

import argparse
import base64
import copy
from html import escape as html_escape
import json
import logging
import math
import os
from pathlib import Path
import re
import sys
import traceback
from urllib.parse import unquote, urlparse
import uuid

from app_paths import data_directory
from app_profile import (
    AppProfile,
    default_profile,
    detect_scope_from_lokasi,
    list_presets,
    load_profile,
    match_region_list,
    regions_match,
    save_profile,
)
from app_language import format_angka, signed_angka
from app_updater import (
    UpdateConfig,
    UpdateError,
    UpdateInfo,
    app_install_dir,
    check_for_updates,
    consume_last_update_result,
    detect_install_mode,
    git_is_dirty,
    inspect_local_zip,
    is_git_checkout,
    launch_update_helper,
    load_update_config,
    stage_update,
)
from app_version import APP_NAME, APP_VERSION, BUILD_CHANNEL, DEFAULT_UPDATE_REPO, RELEASE_DATE
from data_analysis import (
    DIS_NAMES,
    TMS_NAMES,
    analyze,
    as_text as analysis_as_text,
    linear_fit,
    projection_scenarios,
    quarter as analysis_quarter,
    sections as analysis_sections,
    stratified_sampling_plan,
)
import pdpb_core as core
from pdpb_summary import build_summary
from period_library import (
    PeriodLibrary,
    analysis_from_summary,
    fingerprint,
    period_from_text,
    period_key,
    period_label,
    previous_period,
)
from report_content import DESIGNS, REPORT_SECTIONS
from saran_docx import FOLLOWUP_STATUSES


_ASSET_DATA_URI_CACHE: dict[str, str] = {}
_FILE_URI_RE = re.compile(r'file:///[^\s"\')<>]+')


def _configure_stdio():
    for stream_name in ('stdin', 'stdout', 'stderr'):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.WARNING,
        format='[pdpb-sidecar] %(levelname)s: %(message)s',
    )


def _inline_file_uris(html: str, font_base_url: str | None = None) -> str:
    """Resolve file:/// fonts via HTTP asset URL when provided and inline small logo images offline."""
    mime_map = {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.svg': 'image/svg+xml',
        '.ttf': 'font/ttf',
        '.woff2': 'font/woff2',
    }
    font_exts = {'.ttf', '.woff2'}

    def _replace(match: re.Match[str]) -> str:
        uri = match.group(0)
        cache_key = f'{font_base_url or ""}|{uri}'
        cached = _ASSET_DATA_URI_CACHE.get(cache_key)
        if cached is not None:
            return cached
        parsed = urlparse(uri)
        raw_path = unquote(parsed.path or '')
        if os.name == 'nt' and len(raw_path) >= 3 and raw_path[0] == '/' and raw_path[2] == ':':
            raw_path = raw_path[1:]
        file_path = Path(raw_path)
        if not file_path.is_file():
            return uri
        ext = file_path.suffix.lower()
        if ext in font_exts and font_base_url:
            resolved = f"{font_base_url.rstrip('/')}/{file_path.name}"
            _ASSET_DATA_URI_CACHE[cache_key] = resolved
            return resolved
        mime = mime_map.get(ext)
        if not mime:
            return uri
        encoded = base64.b64encode(file_path.read_bytes()).decode('ascii')
        data_uri = f'data:{mime};base64,{encoded}'
        _ASSET_DATA_URI_CACHE[cache_key] = data_uri
        return data_uri

    return _FILE_URI_RE.sub(_replace, html)


def _screen_friendly_report_html(html: str, design: str = 'editorial') -> str:
    """Fix WebView2 screen auto-fit zoom and A4 landscape @page print rules without clipping."""
    is_visual = design == 'visual'
    page_width_px = 1122.5 if is_visual else 793.7
    print_rules = (
        '@page{size:A4 landscape;margin:0}'
        'html,body{width:297mm!important;background:white!important;margin:0!important;padding:0!important}'
        '.paper,body.visual .paper{display:flex!important;flex-direction:column!important;overflow:hidden!important;width:297mm!important;height:209.8mm!important;min-height:209.8mm!important;padding:10mm 12mm 9mm!important;box-shadow:none!important;margin:0!important}'
        'body.visual .paper.tldr-page{padding:8mm 10mm 7mm!important}'
        'body.visual .paper.divider-page{padding:0!important}'
        '.paper .page-content{display:flex!important;flex-direction:column!important;flex:1!important;min-height:0!important;}'
        '.sheet:not(.tldr-page)>.running,.sheet>footer{display:flex!important;}'
        'body.visual .divider-page>.running,.tldr-page>.running{display:none!important;}'
        '#report-header,#report-footer{display:none!important;}'
        if is_visual
        else '@page{size:A4 portrait;margin:0}'
        '.paper,body.visual .paper{display:flex!important;flex-direction:column!important;overflow:hidden!important;width:210mm!important;height:296.8mm!important;min-height:296.8mm!important;padding:13mm 13mm 11mm!important;box-shadow:none!important;margin:0!important}'
        '.paper.tldr-page{padding:10mm 11mm 8.5mm!important}'
        '.paper .page-content{display:flex!important;flex-direction:column!important;flex:1!important;min-height:0!important;}'
        '.sheet:not(.tldr-page)>.running,.sheet>footer{display:flex!important;}'
        '.tldr-page>.running{display:none!important;}'
        '#report-header,#report-footer{display:none!important;}'
    )
    screen_override = (
        '<style id="webview-screen-preview">'
        '@media screen{'
        'html,body{background:#E8EDF3!important;padding:14px 12px!important;width:auto!important;overflow-x:auto!important;}'
        'main.design-version{transform-origin:top center;}'
        '.paper,body.visual .paper{display:flex!important;flex-direction:column!important;overflow:hidden!important;margin:0 auto 20px!important;'
        'width:210mm!important;min-height:297mm!important;height:auto!important;padding:13mm 13mm 11mm!important;'
        'box-shadow:0 10px 28px rgba(15,23,42,.15)!important;'
        'border-radius:3px;box-sizing:border-box;}'
        '.paper:not(.divider-page),body.visual .paper:not(.divider-page){background:#fff!important;}'
        '.paper.tldr-page{padding:10mm 11mm 8.5mm!important;}'
        'body.visual .paper{width:297mm!important;min-height:209.8mm!important;padding:10mm 12mm 9mm!important;}'
        'body.visual .paper.tldr-page{padding:8mm 10mm 7mm!important;}'
        'body.visual .paper.divider-page{padding:0!important;}'
        '.paper .page-content{display:flex!important;flex-direction:column!important;flex:1!important;min-height:0!important;}'
        '.sheet:not(.tldr-page)>.running,.sheet>footer{display:flex!important;}'
        'body.visual .divider-page>.running,.tldr-page>.running{display:none!important;}'
        '#report-header,#report-footer{display:none!important;}'
        '}'
        '@media print{'
        'main.design-version{zoom:1!important;}'
        f'{print_rules}'
        '}'
        '</style>'
        '<script>'
        '(function(){'
        f'var BASE_W={page_width_px};'
        'var mode="fit",custom=1.0;'
        'function apply(){'
        'var el=document.querySelector("main.design-version");'
        'if(!el)return;'
        'if(mode==="fit"){'
        'var avail=Math.max(320,document.documentElement.clientWidth-40);'
        'el.style.zoom=String(Math.min(1.12,Math.max(0.35,avail/BASE_W)));'
        '}else{el.style.zoom=String(custom);}'
        '}'
        'window.addEventListener("load",apply);'
        'window.addEventListener("resize",function(){if(mode==="fit")apply();});'
        'window.addEventListener("message",function(ev){'
        'var d=ev.data||{};'
        'if(d.type==="set-zoom"){'
        'mode=d.mode==="custom"?"custom":"fit";'
        'if(typeof d.factor==="number")custom=Math.min(2.0,Math.max(0.4,d.factor));'
        'apply();'
        '}'
        '});'
        '})();'
        '</script>'
    )
    return html.replace('</head>', screen_override + '</head>', 1)


def _make_serializable(obj):
    if isinstance(obj, dict):
        return {str(k): _make_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_make_serializable(v) for v in obj]
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


class SidecarEngine:
    def __init__(self, data_dir: Path | None = None, workspace_dir: Path | None = None):
        self.workspace_dir = Path(workspace_dir or Path(__file__).resolve().parent).resolve()
        self.data_dir = Path(data_dir or data_directory()).resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.library_path = self.data_dir / 'period_library.json'
        self.profile_path = self.data_dir / 'app_profile.json'

        self.library = self._load_library_safe()
        has_existing = bool(self.library.records or self.library.finals)
        self.profile, self.needs_setup_wizard = load_profile(
            self.profile_path, has_existing_data=has_existing
        )
        if not self.library.scope_id:
            self.library.scope_id = self.profile.scope_id

        self.current_file: str = ''
        self.preview_period: str = ''
        self.parsed_metadata: dict = {}
        self.extracted_data: dict = {}
        self.pemilih_awal_dict: dict[str, int] = {}
        self.summary_stats: dict = {}
        self.analysis_result: dict | None = None
        self.current_final_id: str | None = None
        self.current_saved_draft: bool = False

        self._autoload_initial()

    def _load_library_safe(self) -> PeriodLibrary:
        try:
            return PeriodLibrary(self.library_path)
        except Exception as exc:
            logging.warning('Gagal memuat period_library (%s); mencoba salinan cadangan atau mulai kosong.', exc)
            prev = self.library_path.with_name(self.library_path.stem + '.previous.json')
            if prev.exists():
                try:
                    return PeriodLibrary(prev)
                except Exception:
                    pass
            broken = self.library_path.with_suffix('.corrupt.json')
            try:
                if self.library_path.exists() and not broken.exists():
                    self.library_path.replace(broken)
            except OSError:
                pass
            return PeriodLibrary(self.library_path)

    def _active_region_names(self) -> list[str]:
        prof = self.profile or default_profile()
        extracted_names = list((self.extracted_data or {}).get('aktif', {}).keys())
        if prof.auto_detect_regions and extracted_names:
            return extracted_names
        if extracted_names and prof.expected_regions:
            return match_region_list(extracted_names, prof.expected_regions)
        if prof.expected_regions:
            return list(prof.expected_regions)
        return [kec for kec, _ in core.DEFAULT_KECAMATAN]

    def _default_baseline_for_regions(self, regions: list[str], period: str | None = None) -> dict[str, int]:
        if period:
            prev = previous_period(period)
            prev_final = self.library.final_snapshot(prev)
            if prev_final:
                per_kec = prev_final.get('summary', {}).get('per_kec', {})
                return {r: int(per_kec.get(r, {}).get('total_kpu', 0) or 0) for r in regions}
        if (self.profile.scope_id if self.profile else '') == 'kab_tojo_una_una':
            default_map = dict(core.DEFAULT_KECAMATAN)
            return {r: int(default_map.get(r, 0)) for r in regions}
        return {r: 0 for r in regions}

    def _autoload_initial(self):
        period = self.library.active
        record = self.library.primary_record(period) if period else None
        if period and (
            self.library.is_final(period)
            or (period in self.library.reopened and self.library.can_use_final_seed(period))
            or (record and self.library.status(record) == 'Siap')
        ):
            self._activate_period(period)
            return

        # Fallback: load first ready primary record if active is missing
        ready = self.library.selected_records()
        if ready:
            self._activate_period(ready[-1]['period'])
            return

        # Empty library: load workspace sample MHTML if present as non-destructive preview
        sample = self.workspace_dir / 'SIDALIH PASCA PEMUTAKHIRAN.mhtml'
        if sample.is_file():
            try:
                meta, tables_raw = core.parse_sidalih_file(str(sample))
                extracted = core.extract_sidalih_tables(tables_raw)
                if extracted.get('aktif'):
                    self.current_file = str(sample)
                    self.preview_period = period_from_text(meta.get('tahapan') or meta.get('periode')) or '2026-3'
                    self.parsed_metadata = meta
                    self.extracted_data = extracted
                    regions = self._active_region_names()
                    self.pemilih_awal_dict = self._default_baseline_for_regions(regions)
                    self._recalculate()
            except Exception as exc:
                logging.warning('Gagal memuat contoh MHTML awal: %s', exc)

    def _activate_period(self, period: str):
        final = self.library.final_snapshot(period)
        record = self.library.primary_record(period)
        locked = self.library.is_final(period)
        use_final_seed = locked or (period in self.library.reopened and self.library.can_use_final_seed(period))

        if use_final_seed and final:
            self.extracted_data = copy.deepcopy(final['extracted_data'])
            self.pemilih_awal_dict = copy.deepcopy(final['pemilih_awal_dict'])
            self.parsed_metadata = copy.deepcopy(final.get('parsed_metadata') or {})
            self.current_file = final['source']['path']
            self.current_final_id = final['id'] if locked else None
            self.current_saved_draft = not locked
            self.preview_period = ''
        elif record and self.library.status(record) == 'Siap':
            meta, tables_raw = core.parse_sidalih_file(record['path'])
            self.extracted_data = core.extract_sidalih_tables(tables_raw)
            self.parsed_metadata = meta
            self.current_file = record['path']
            self.current_final_id = None
            self.current_saved_draft = False
            self.preview_period = ''
            regions = self._active_region_names()
            saved_base = self.library.baselines.get(period)
            if isinstance(saved_base, dict) and saved_base:
                self.pemilih_awal_dict = {r: int(saved_base.get(r, 0) or 0) for r in regions}
            else:
                self.pemilih_awal_dict = self._default_baseline_for_regions(regions, period)
        else:
            raise ValueError(f'Sumber data untuk {period_label(period)} belum siap.')

        self.library.active = period
        self.library.save()
        self._recalculate()

    def _build_history(self) -> list[dict]:
        periods = sorted(
            set(self.library.finals.keys()) | set(self.library.primary.keys())
        )
        items = []
        regions = self._active_region_names()
        for p in periods:
            if self.library.is_final(p):
                snap = self.library.final_snapshot(p)
                if snap and snap.get('analysis'):
                    item = copy.deepcopy(snap['analysis'])
                    item.setdefault('period', p)
                    item.setdefault('state', 'Final')
                    items.append(item)
                    continue
            if p == self.library.active and not self.preview_period and self.summary_stats:
                items.append(
                    analysis_from_summary(
                        self.summary_stats,
                        p,
                        self.current_file,
                        state='Draf',
                        extracted_data=self.extracted_data,
                    )
                )
                continue
            rec = self.library.primary_record(p)
            if rec and self.library.status(rec) == 'Siap':
                try:
                    _, tables_raw = core.parse_sidalih_file(rec['path'])
                    ext = core.extract_sidalih_tables(tables_raw)
                    base = self.library.baselines.get(p) or self._default_baseline_for_regions(regions, p)
                    summ = build_summary(ext, base, regions)
                    items.append(
                        analysis_from_summary(
                            summ, p, rec['path'], state='Draf', extracted_data=ext
                        )
                    )
                except Exception:
                    pass
        if self.preview_period and self.summary_stats and all(it.get('period') != self.preview_period for it in items):
            items.append(
                analysis_from_summary(
                    self.summary_stats,
                    self.preview_period,
                    self.current_file,
                    state='Pratinjau',
                    extracted_data=self.extracted_data,
                )
            )
            items.sort(key=lambda it: it.get('period') or '')
        return items

    def _recalculate(self):
        if not self.extracted_data:
            self.summary_stats = {}
            self.analysis_result = None
            return
        regions = self._active_region_names()
        self.summary_stats = build_summary(self.extracted_data, self.pemilih_awal_dict, regions)
        history = self._build_history()
        active_p = self.library.active if not self.preview_period else None
        prev_final = self.library.final_snapshot(previous_period(active_p)) if active_p else None
        baseline_src = self.library.baseline_sources.get(active_p, {}) if active_p else {'kind': 'preview'}
        revisions = []
        if active_p and self.library.finals.get(active_p):
            revisions = self.library.finals[active_p]
        self.analysis_result = analyze(
            self.summary_stats,
            self.extracted_data,
            history,
            previous_final=prev_final,
            baseline_source=baseline_src,
            forecasts=self.library.forecasts,
            finals=self.library.finals,
            revisions=revisions,
        )

    def _active_period_code(self) -> str:
        if self.preview_period:
            return self.preview_period
        return self.library.active or ''

    def _active_period_label(self) -> str:
        code = self._active_period_code()
        if not code:
            return 'Belum ada periode'
        lbl = period_label(code)
        if self.preview_period:
            return f'{lbl} (Contoh / Pratinjau)'
        if self.library.is_final(code):
            snap = self.library.final_snapshot(code)
            rev = snap['revision'] if snap else 1
            return f'{lbl} · Final v{rev}'
        return f'{lbl} · Draf'

    def _report_context(self) -> dict:
        code = self._active_period_code()
        if self.preview_period:
            return {
                'status': 'Pratinjau',
                'source_name': Path(self.current_file).name if self.current_file else 'Contoh',
                'final_history': [],
            }
        locked = bool(code and self.library.is_final(code))
        snap = self.library.final_snapshot(code) if code else None
        return {
            'status': 'Final' if locked else 'Draf',
            'revision': snap['revision'] if snap else None,
            'finalized_at': snap.get('finalized_at') if snap else None,
            'source_name': Path(self.current_file).name if self.current_file else 'Berkas sumber',
            'final_history': [
                {'period': p, 'revision': vs[-1]['revision'], 'finalized_at': vs[-1].get('finalized_at')}
                for p, vs in sorted(self.library.finals.items())
                if vs
            ],
        }

    def _state_payload(self) -> dict:
        prof_dict = self.profile.to_dict()
        prof_dict['is_provinsi'] = self.profile.is_provinsi
        prof_dict['scope_title'] = self.profile.scope_title
        prof_dict['scope_lower'] = self.profile.scope_lower

        periods_list = []
        for rec in self.library.records:
            p = rec['period']
            is_final = self.library.is_final(p)
            snap = self.library.final_snapshot(p)
            is_primary = self.library.primary.get(p) == rec['id']
            periods_list.append({
                'id': rec['id'],
                'period': p,
                'period_label': period_label(p),
                'revision': rec['revision'],
                'path': rec['path'],
                'filename': Path(rec['path']).name,
                'added_at': rec.get('added_at'),
                'status': self.library.status(rec),
                'is_primary': is_primary,
                'is_active': (not self.preview_period) and self.library.active == p and is_primary,
                'is_final': is_final,
                'is_reopened': p in self.library.reopened,
                'final_revision': snap['revision'] if snap else None,
                'final_tot_kpu': snap['summary']['tot_kpu'] if snap else None,
            })

        # Ensure finalized periods without a matching record row are still represented
        known_periods = {item['period'] for item in periods_list}
        for p, versions in sorted(self.library.finals.items()):
            if p not in known_periods and versions:
                snap = versions[-1]
                periods_list.append({
                    'id': snap['source']['record_id'],
                    'period': p,
                    'period_label': period_label(p),
                    'revision': f"Final v{snap['revision']}",
                    'path': snap['source']['path'],
                    'filename': Path(snap['source']['path']).name,
                    'added_at': snap['source'].get('added_at') or snap.get('finalized_at'),
                    'status': 'Arsip Final',
                    'is_primary': True,
                    'is_active': (not self.preview_period) and self.library.active == p,
                    'is_final': self.library.is_final(p),
                    'is_reopened': p in self.library.reopened,
                    'final_revision': snap['revision'],
                    'final_tot_kpu': snap['summary']['tot_kpu'],
                })

        active_code = self._active_period_code()
        district_notes = {}
        if active_code and self.summary_stats:
            for reg in self.summary_stats.get('per_kec', {}):
                district_notes[reg] = self.library.get_district_note(active_code, reg)

        sec_list = analysis_sections(self.analysis_result) if self.analysis_result else []
        sec_text = analysis_as_text(self.analysis_result) if self.analysis_result else ''
        history = self._build_history() if self.summary_stats else []
        regions = self._active_region_names()
        volatility = (
            core.calculate_volatility_dataset(self.summary_stats, history, regions)
            if self.summary_stats else {}
        )
        final_history = []
        if active_code and self.library.finals.get(active_code):
            for snap in reversed(self.library.finals[active_code]):
                final_history.append({
                    'id': snap.get('id'),
                    'revision': snap.get('revision'),
                    'finalized_at': snap.get('finalized_at'),
                    'tot_kpu': snap.get('summary', {}).get('tot_kpu', 0),
                    'note': snap.get('note', ''),
                    'source_path': snap.get('source', {}).get('path', ''),
                    'reopened_reason': (snap.get('reopened_from') or {}).get('reason', ''),
                })

        presets = {
            'kabupaten': [p.to_dict() for p in list_presets('kabupaten')],
            'provinsi': [p.to_dict() for p in list_presets('provinsi')],
        }

        can_finalize = bool(
            self.summary_stats
            and not self.preview_period
            and self.library.active
            and not self.library.is_final(self.library.active)
        )

        return _make_serializable({
            'app_name': APP_NAME,
            'version': APP_VERSION,
            'build_channel': BUILD_CHANNEL,
            'update_repo': DEFAULT_UPDATE_REPO,
            'release_date': RELEASE_DATE,
            'data_dir': str(self.data_dir),
            'profile': prof_dict,
            'presets': presets,
            'periods': periods_list,
            'active_period': active_code,
            'active_period_label': self._active_period_label(),
            'is_preview': bool(self.preview_period),
            'is_final': bool(not self.preview_period and self.library.active and self.library.is_final(self.library.active)),
            'is_reopened': bool(not self.preview_period and self.library.active in self.library.reopened),
            'can_finalize': can_finalize,
            'current_file': self.current_file,
            'parsed_metadata': self.parsed_metadata,
            'baseline': self.pemilih_awal_dict,
            'baseline_source': self.library.baseline_sources.get(active_code, {}) if active_code and not self.preview_period else {'kind': 'preview'},
            'previous_final_available': bool(active_code and not self.preview_period and self.library.final_snapshot(previous_period(active_code))),
            'summary': self.summary_stats,
            'volatility': volatility,
            'final_history': final_history,
            'analysis': self.analysis_result,
            'analysis_sections': sec_list,
            'analysis_text': sec_text,
            'history': history,
            'district_notes': district_notes,
            'followup_statuses': list(FOLLOWUP_STATUSES),
            'report_designs': [{'key': k, 'label': v[0], 'description': v[1]} for k, v in DESIGNS.items()],
            'report_sections': [{'key': k, 'label': lbl, 'default': dflt} for k, lbl, dflt in REPORT_SECTIONS],
        })

    # --- JSON-RPC Methods ---
    def rpc_ping(self, _params: dict) -> dict:
        return {
            'ok': True,
            'version': APP_VERSION,
            'python_version': sys.version.split()[0],
            'data_dir': str(self.data_dir),
        }

    def rpc_get_state(self, _params: dict) -> dict:
        return self._state_payload()

    def rpc_import_file(self, params: dict) -> dict:
        path = str(params.get('path') or '').strip()
        if not path or not os.path.isfile(path):
            raise ValueError('Berkas yang dipilih tidak ditemukan.')
        lower = path.lower()
        if lower.endswith(('.pdpb', '.json')):
            payload = json.loads(Path(path).read_text(encoding='utf-8'))
            extracted = payload.get('extracted_data') or {}
            if not extracted.get('aktif'):
                raise ValueError('Berkas salinan data (.pdpb/.json) tidak memuat tabel pemilih aktif.')
            self.extracted_data = extracted
            self.parsed_metadata = payload.get('parsed_metadata') or {}
            self.current_file = path
            self.preview_period = payload.get('period') or period_from_text(Path(path).stem) or '2026-3'
            regions = self._active_region_names()
            base = payload.get('pemilih_awal_dict') or self._default_baseline_for_regions(regions)
            self.pemilih_awal_dict = {r: int(base.get(r, 0) or 0) for r in regions}
            self._recalculate()
            return self._state_payload()

        meta, tables_raw = core.parse_sidalih_file(path)
        extracted = core.extract_sidalih_tables(tables_raw)
        if not extracted.get('aktif'):
            raise ValueError('Berkas tidak memuat tabel pemilih aktif Sidalih.')

        period = str(params.get('period') or '').strip()
        if not period:
            period = (
                period_from_text(meta.get('tahapan') or meta.get('periode'))
                or period_from_text(Path(path).name)
                or f"{core.datetime.now().year}-{(core.datetime.now().month - 1) // 3 + 1}"
            )
        revision = str(params.get('revision') or Path(path).stem).strip()
        record, _added = self.library.add(path, period, revision)
        if params.get('set_active', True):
            self.library.primary[period] = record['id']
            if period not in self.library.baselines:
                prev_final = self.library.final_snapshot(previous_period(period))
                regions = match_region_list(list(extracted['aktif'].keys()), self.profile.expected_regions)
                if prev_final:
                    seed = {r: int(prev_final['summary']['per_kec'].get(r, {}).get('total_kpu', 0) or 0) for r in regions}
                    self.library.baselines[period] = seed
                    self.library.baseline_sources[period] = {
                        'kind': 'final',
                        'period': previous_period(period),
                        'final_id': prev_final['id'],
                        'revision': prev_final['revision'],
                    }
                else:
                    seed = self._default_baseline_for_regions(regions, period)
                    if any(seed.values()):
                        self.library.baselines[period] = seed
                        self.library.baseline_sources[period] = {'kind': 'default'}
            self.library.save()
            self._activate_period(period)
        else:
            self.library.save()
        return self._state_payload()

    def rpc_select_period(self, params: dict) -> dict:
        period = str(params.get('period') or '').strip()
        record_id = str(params.get('record_id') or '').strip()
        if record_id:
            rec = self.library.get(record_id)
            if not rec:
                raise ValueError('Entri berkas tidak ditemukan di pustaka.')
            period = rec['period']
            if not self.library.is_final(period):
                self.library.primary[period] = record_id
        if not period:
            raise ValueError('Pilih periode yang akan ditampilkan.')
        self._activate_period(period)
        return self._state_payload()

    def rpc_remove_record(self, params: dict) -> dict:
        record_id = str(params.get('record_id') or '').strip()
        if not record_id:
            raise ValueError('ID berkas tidak valid.')
        self.library.remove(record_id)
        if self.library.active:
            try:
                self._activate_period(self.library.active)
            except Exception:
                self.extracted_data = {}
                self.summary_stats = {}
                self.analysis_result = None
        else:
            self.extracted_data = {}
            self.summary_stats = {}
            self.analysis_result = None
            self._autoload_initial()
        return self._state_payload()

    def rpc_set_baseline(self, params: dict) -> dict:
        values = params.get('values')
        if not isinstance(values, dict) or not values:
            raise ValueError('Data pemilih awal tidak valid.')
        cleaned = {}
        for k, v in values.items():
            iv = int(v)
            if iv < 0:
                raise ValueError(f'Angka pemilih awal {k} tidak boleh negatif.')
            cleaned[str(k)] = iv
        if sum(cleaned.values()) <= 0:
            raise ValueError('Total pemilih awal harus lebih dari nol.')

        period = str(params.get('period') or (self.library.active if not self.preview_period else '')).strip()
        if period:
            self.library.set_baseline(period, cleaned, params.get('source') or {'kind': 'manual'})
        self.pemilih_awal_dict = cleaned
        self._recalculate()
        return self._state_payload()

    def rpc_use_previous_final_baseline(self, params: dict) -> dict:
        period = str(params.get('period') or self.library.active or '').strip()
        if not period or self.preview_period:
            raise ValueError('Impor berkas periode terlebih dahulu.')
        prev = previous_period(period)
        final = self.library.final_snapshot(prev)
        if not final:
            raise ValueError(f'Arsip final {period_label(prev)} belum tersedia.')
        regions = self._active_region_names()
        values = {r: int(final['summary']['per_kec'].get(r, {}).get('total_kpu', 0) or 0) for r in regions}
        source = {'kind': 'final', 'period': prev, 'final_id': final['id'], 'revision': final['revision']}
        self.library.set_baseline(period, values, source)
        self.pemilih_awal_dict = values
        self._recalculate()
        return self._state_payload()

    def _render_manual_sidalih_html(
        self,
        period: str,
        revision: str,
        rows: list[dict],
        *,
        include_baru_ubah: bool,
        include_tms: bool,
        include_disabilitas: bool,
    ) -> str:
        unit_label = html_escape(self.profile.sub_unit_label or 'Kecamatan')
        region_title = html_escape(self.profile.region_name or 'Kabupaten/Kota')
        plabel = html_escape(period_label(period))
        rev_label = html_escape(revision)

        def _table(headers: list[str], body_rows: list[list[object]], total_row: list[object]) -> str:
            head_html = ''.join(f'<th>{html_escape(h)}</th>' for h in headers)
            body_html = ''.join(
                '<tr>' + ''.join(f'<td>{html_escape(str(cell))}</td>' for cell in row) + '</tr>'
                for row in body_rows
            )
            tot_html = '<tr>' + ''.join(f'<td>{html_escape(str(cell))}</td>' for cell in total_row) + '</tr>'
            return f'<table><thead><tr>{head_html}</tr></thead><tbody>{body_html}{tot_html}</tbody></table>'

        aktif_body = [[r['region'], r['tps'], r['lk'], r['pr'], r['total']] for r in rows]
        aktif_tot = [
            'TOTAL',
            sum(r['tps'] for r in rows),
            sum(r['lk'] for r in rows),
            sum(r['pr'] for r in rows),
            sum(r['total'] for r in rows),
        ]
        parts = [
            f'<!doctype html><html lang="id"><head><meta charset="utf-8">'
            f'<title>Input Manual PDPB {plabel}</title></head><body>',
            f'<p>Tahapan yang berlangsung saat ini: PDPB {plabel} ({rev_label})</p>',
            f'<p>LOKASI: {region_title}</p>',
            _table([unit_label, 'TPS', 'Laki-laki', 'Perempuan', 'Jumlah'], aktif_body, aktif_tot),
        ]

        if include_baru_ubah:
            bu_body = [
                [r['region'], r['baru_lk'], r['baru_pr'], r['ubah_lk'], r['ubah_pr'], r['total_baru'], r['total_ubah']]
                for r in rows
            ]
            bu_tot = [
                'TOTAL',
                sum(r['baru_lk'] for r in rows),
                sum(r['baru_pr'] for r in rows),
                sum(r['ubah_lk'] for r in rows),
                sum(r['ubah_pr'] for r in rows),
                sum(r['total_baru'] for r in rows),
                sum(r['total_ubah'] for r in rows),
            ]
            parts.append(
                _table(
                    [unit_label, 'Baru Laki-laki', 'Baru Perempuan', 'Ubah Laki-laki', 'Ubah Perempuan', 'Total Baru', 'Total Ubah'],
                    bu_body,
                    bu_tot,
                )
            )

        if include_tms:
            tms_body = [[r['region'], *r['tms'], r['tms_total']] for r in rows]
            tms_tot = ['TOTAL', *[sum(r['tms'][i] for r in rows) for i in range(8)], sum(r['tms_total'] for r in rows)]
            parts.append(
                _table(
                    [unit_label, 'Meninggal', 'Ganda', 'Di Bawah Umur', 'Pindah Domisili', 'WNA', 'TNI', 'Polri', 'TPS Tidak Sesuai', 'Total TMS'],
                    tms_body,
                    tms_tot,
                )
            )

        if include_disabilitas:
            dis_body = [[r['region'], *r['disabilitas']] for r in rows]
            dis_tot = ['TOTAL', *[sum(r['disabilitas'][i] for r in rows) for i in range(6)]]
            parts.append(
                _table(
                    [unit_label, 'Fisik', 'Intelektual', 'Mental', 'Sensorik Wicara', 'Sensorik Rungu', 'Sensorik Netra'],
                    dis_body,
                    dis_tot,
                )
            )

        parts.append('</body></html>')
        return '\n'.join(parts)

    def rpc_add_manual_period(self, params: dict) -> dict:
        period = str(params.get('period') or '').strip()
        if not re.fullmatch(r'20\d{2}-[1-4]', period):
            raise ValueError('Periode tidak valid. Pilih tahun dan triwulan yang benar (format YYYY-Q).')
        if self.library.is_final(period):
            raise ValueError('Periode ini sudah berstatus Final. Buka perbaikan terlebih dahulu di halaman Arsip jika ingin memperbaruinya.')

        revision = str(params.get('revision') or '').strip() or 'Input Manual'
        raw_rows = params.get('rows')
        if not isinstance(raw_rows, list) or not raw_rows:
            raise ValueError('Data wilayah tidak boleh kosong.')

        include_baru_ubah = bool(params.get('include_baru_ubah', False))
        include_tms = bool(params.get('include_tms', False))
        include_disabilitas = bool(params.get('include_disabilitas', False))
        set_active = bool(params.get('set_active', False))
        apply_as_active_baseline = bool(params.get('apply_as_active_baseline', False))

        def _non_neg_int(val, label: str) -> int:
            if isinstance(val, bool):
                raise ValueError(f'Angka {label} harus berupa bilangan bulat.')
            try:
                num = int(val)
            except (TypeError, ValueError) as exc:
                raise ValueError(f'Angka {label} tidak valid.') from exc
            if num < 0:
                raise ValueError(f'Angka {label} tidak boleh negatif.')
            return num

        parsed_rows: list[dict] = []
        seen_regions: set[str] = set()
        for item in raw_rows:
            if not isinstance(item, dict):
                raise ValueError('Format baris wilayah tidak valid.')
            reg_name = ' '.join(str(item.get('region') or '').strip().upper().split())
            if not reg_name:
                raise ValueError('Nama wilayah tidak boleh kosong.')
            if reg_name in seen_regions:
                raise ValueError(f'Nama wilayah ganda: {reg_name}.')
            seen_regions.add(reg_name)

            tps = _non_neg_int(item.get('tps', 0), f'TPS {reg_name}')
            lk = _non_neg_int(item.get('lk', 0), f'Laki-laki {reg_name}')
            pr = _non_neg_int(item.get('pr', 0), f'Perempuan {reg_name}')
            total = lk + pr
            if total > 0 and tps <= 0:
                raise ValueError(f'Jumlah TPS untuk {reg_name} harus lebih dari 0 karena terdapat pemilih aktif.')

            baru_lk = _non_neg_int(item.get('baru_lk', 0), f'Baru Laki-laki {reg_name}') if include_baru_ubah else 0
            baru_pr = _non_neg_int(item.get('baru_pr', 0), f'Baru Perempuan {reg_name}') if include_baru_ubah else 0
            ubah_lk = _non_neg_int(item.get('ubah_lk', 0), f'Ubah Laki-laki {reg_name}') if include_baru_ubah else 0
            ubah_pr = _non_neg_int(item.get('ubah_pr', 0), f'Ubah Perempuan {reg_name}') if include_baru_ubah else 0

            raw_tms = item.get('tms') if include_tms else [0] * 8
            if not isinstance(raw_tms, list) or len(raw_tms) < 8:
                raw_tms = list(raw_tms or []) + [0] * max(0, 8 - len(raw_tms or []))
            tms_vals = [_non_neg_int(raw_tms[i], f'TMS kolom {i + 1} {reg_name}') for i in range(8)]

            raw_dis = item.get('disabilitas') if include_disabilitas else [0] * 6
            if not isinstance(raw_dis, list) or len(raw_dis) < 6:
                raw_dis = list(raw_dis or []) + [0] * max(0, 6 - len(raw_dis or []))
            dis_vals = [_non_neg_int(raw_dis[i], f'Disabilitas kolom {i + 1} {reg_name}') for i in range(6)]

            parsed_rows.append({
                'region': reg_name,
                'tps': tps,
                'lk': lk,
                'pr': pr,
                'total': total,
                'baru_lk': baru_lk,
                'baru_pr': baru_pr,
                'ubah_lk': ubah_lk,
                'ubah_pr': ubah_pr,
                'total_baru': baru_lk + baru_pr,
                'total_ubah': ubah_lk + ubah_pr,
                'tms': tms_vals,
                'tms_total': sum(tms_vals),
                'disabilitas': dis_vals,
            })

        if sum(r['total'] for r in parsed_rows) <= 0:
            raise ValueError('Total pemilih aktif keseluruhan harus lebih dari nol.')

        html_doc = self._render_manual_sidalih_html(
            period,
            revision,
            parsed_rows,
            include_baru_ubah=include_baru_ubah,
            include_tms=include_tms,
            include_disabilitas=include_disabilitas,
        )
        manual_dir = self.data_dir / 'manual_periods'
        manual_dir.mkdir(parents=True, exist_ok=True)
        target_path = manual_dir / f'manual_{period}_{uuid.uuid4().hex[:8]}.html'
        target_path.write_text(html_doc, encoding='utf-8')

        _, tables_raw = core.parse_sidalih_file(str(target_path))
        extracted = core.extract_sidalih_tables(tables_raw)
        if not extracted.get('aktif'):
            target_path.unlink(missing_ok=True)
            raise ValueError('Berkas input manual gagal diverifikasi sebagai tabel Sidalih.')

        record, _added = self.library.add(str(target_path), period, revision)
        self.library.primary[period] = record['id']

        if include_baru_ubah and include_tms:
            manual_base = {r['region']: max(0, r['total'] - r['total_baru'] + r['tms_total']) for r in parsed_rows}
        else:
            manual_base = {r['region']: r['total'] for r in parsed_rows}
        self.library.baselines[period] = manual_base
        self.library.baseline_sources[period] = {'kind': 'manual'}

        if apply_as_active_baseline and self.summary_stats:
            active_p = self.library.active if not self.preview_period else None
            if not active_p or not self.library.is_final(active_p):
                active_regions = self._active_region_names()
                norm_totals = {re.sub(r'[^A-Z0-9]', '', r['region']): r['total'] for r in parsed_rows}
                applied_base = {
                    reg: norm_totals.get(re.sub(r'[^A-Z0-9]', '', reg.upper()), int(self.pemilih_awal_dict.get(reg, 0) or 0))
                    for reg in active_regions
                }
                if active_p and not set_active:
                    self.library.set_baseline(active_p, applied_base, {'kind': 'manual_period', 'period': period})
                if not set_active:
                    self.pemilih_awal_dict = applied_base

        self.library.save()
        if set_active:
            self._activate_period(period)
        else:
            self._recalculate()
        return self._state_payload()

    @staticmethod
    def _normalize_captured_fragments(params: dict) -> list[dict]:
        raw_frags = params.get('fragments')
        fragments: list[dict] = []
        if isinstance(raw_frags, list) and raw_frags:
            for item in raw_frags:
                if isinstance(item, dict) and str(item.get('html') or '').strip():
                    fragments.append({
                        'html': str(item.get('html') or ''),
                        'url': str(item.get('url') or '').strip(),
                        'title': str(item.get('title') or '').strip(),
                    })
        elif str(params.get('html') or '').strip():
            fragments.append({
                'html': str(params.get('html') or ''),
                'url': str(params.get('url') or '').strip(),
                'title': str(params.get('title') or '').strip(),
            })
        if not fragments:
            raise ValueError('Belum ada konten HTML Sidalih yang ditangkap.')
        return fragments

    @staticmethod
    def _classify_sidalih_table_header(header_text: str) -> str | None:
        header = ' '.join((header_text or '').lower().split())
        if 'ubah' in header and 'baru' in header:
            return 'baru_ubah'
        if 'fisik' in header and 'mental' in header:
            return 'disabilitas'
        if 'meninggal' in header and 'ganda' in header:
            return 'tms'
        if 'tps' in header and ('lk' in header or 'laki' in header):
            return 'aktif'
        return None

    def _merge_captured_fragments(self, fragments: list[dict]) -> tuple[str, dict, dict]:
        import tempfile
        from bs4 import BeautifulSoup

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            if len(fragments) == 1:
                frag = fragments[0]
                tmp_file = tmp_root / 'capture_0.html'
                tmp_file.write_text(frag['html'], encoding='utf-8')
                meta, tables_raw = core.parse_sidalih_file(str(tmp_file))
                extracted = core.extract_sidalih_tables(tables_raw)
                comment = f"<!-- Captured from Sidalih: {html_escape(frag['url'])} -->\n"
                return comment + frag['html'], meta, extracted

            merged_meta = {'tahapan': '', 'lokasi': ''}
            table_slots: dict[str, str] = {}
            extra_tables: list[str] = []
            source_urls: list[str] = []

            for idx, frag in enumerate(fragments):
                if frag['url'] and frag['url'] not in source_urls:
                    source_urls.append(frag['url'])
                tmp_file = tmp_root / f'capture_{idx}.html'
                tmp_file.write_text(frag['html'], encoding='utf-8')
                meta, _tables_raw = core.parse_sidalih_file(str(tmp_file))
                if meta.get('tahapan') and not merged_meta['tahapan']:
                    merged_meta['tahapan'] = meta['tahapan']
                if meta.get('lokasi') and not merged_meta['lokasi']:
                    merged_meta['lokasi'] = meta['lokasi']

                soup = BeautifulSoup(frag['html'], 'html.parser')
                for t in soup.find_all('table'):
                    first_tr = t.find('tr')
                    if not first_tr:
                        continue
                    hdr = ' '.join(c.get_text(' ', strip=True) for c in first_tr.find_all(['th', 'td']))
                    tkey = self._classify_sidalih_table_header(hdr)
                    if tkey:
                        table_slots[tkey] = str(t)
                    elif str(t) not in extra_tables:
                        extra_tables.append(str(t))

            ordered_tables = [table_slots[k] for k in ('aktif', 'tms', 'baru_ubah', 'disabilitas') if k in table_slots]
            if not ordered_tables:
                ordered_tables = extra_tables

            tahapan_line = merged_meta['tahapan'] or 'PDPB'
            lokasi_line = merged_meta['lokasi'] or self.profile.region_name
            combined_html = '\n'.join([
                f'<!-- Captured and merged from {len(fragments)} Sidalih tabs: {html_escape(", ".join(source_urls))} -->',
                '<!doctype html><html lang="id"><head><meta charset="utf-8">',
                '<title>Rekap Tangkapan Sidalih</title></head><body>',
                f'<p>Tahapan yang berlangsung saat ini: {html_escape(tahapan_line)}</p>',
                f'<p>LOKASI: {html_escape(lokasi_line)}</p>',
                *ordered_tables,
                '</body></html>',
            ])
            merged_file = tmp_root / 'merged.html'
            merged_file.write_text(combined_html, encoding='utf-8')
            final_meta, final_tables = core.parse_sidalih_file(str(merged_file))
            final_extracted = core.extract_sidalih_tables(final_tables)
            return combined_html, final_meta, final_extracted

    def rpc_preview_captured_html(self, params: dict) -> dict:
        fragments = self._normalize_captured_fragments(params)
        _html_doc, meta, extracted = self._merge_captured_fragments(fragments)

        tables_summary = {}
        for key in ('aktif', 'tms', 'baru_ubah', 'disabilitas'):
            rows_map = extracted.get(key) or {}
            tables_summary[key] = {'found': bool(rows_map), 'count': len(rows_map)}

        aktif_rows = extracted.get('aktif') or {}
        baru_rows = extracted.get('baru_ubah') or {}
        tms_rows = extracted.get('tms') or {}

        tot_kpu = sum(int(r.get('total', 0) or 0) for r in aktif_rows.values() if isinstance(r, dict))
        tot_tps = sum(int(r.get('tps', 0) or 0) for r in aktif_rows.values() if isinstance(r, dict))
        tot_baru = sum(int(r.get('total_baru', 0) or 0) for r in baru_rows.values() if isinstance(r, dict))
        tot_tms = sum(
            int(r[8]) if isinstance(r, list) and len(r) > 8 else 0
            for r in tms_rows.values()
        )

        titles_joined = ' '.join(f.get('title', '') for f in fragments)
        detected_period = (
            period_from_text(meta.get('tahapan'))
            or period_from_text(titles_joined)
            or f'{core.datetime.now().year}-{(core.datetime.now().month - 1) // 3 + 1}'
        )
        issues = (extracted.get('_quality') or {}).get('issues') or []

        return _make_serializable({
            'ready': bool(aktif_rows and tot_kpu > 0),
            'tables': tables_summary,
            'tot_kpu': tot_kpu,
            'tot_tps': tot_tps,
            'tot_baru': tot_baru,
            'tot_tms': tot_tms,
            'detected_period': detected_period,
            'detected_period_label': period_label(detected_period),
            'detected_lokasi': meta.get('lokasi') or '',
            'quality_issues': issues[:8],
            'fragment_count': len(fragments),
            'source_urls': [f.get('url', '') for f in fragments if f.get('url')],
        })

    def rpc_import_captured_html(self, params: dict) -> dict:
        period = str(params.get('period') or '').strip()
        if not re.fullmatch(r'20\d{2}-[1-4]', period):
            raise ValueError('Periode tidak valid. Pilih tahun dan triwulan (format YYYY-Q).')
        if self.library.is_final(period):
            raise ValueError('Periode ini sudah berstatus Final. Buka perbaikan terlebih dahulu di halaman Arsip.')

        fragments = self._normalize_captured_fragments(params)
        combined_html, _meta, extracted = self._merge_captured_fragments(fragments)
        if not extracted.get('aktif'):
            raise ValueError('Halaman yang ditangkap belum memuat tabel Pemilih Aktif Sidalih.')

        revision = str(params.get('revision') or '').strip() or 'Sidalih Live'
        captured_dir = self.data_dir / 'captured_sidalih'
        captured_dir.mkdir(parents=True, exist_ok=True)
        target_path = captured_dir / f'sidalih_{period}_{uuid.uuid4().hex[:8]}.html'
        target_path.write_text(combined_html, encoding='utf-8')

        record, _added = self.library.add(str(target_path), period, revision)
        set_active = bool(params.get('set_active', True))
        self.library.primary[period] = record['id']

        if period not in self.library.baselines:
            prev_final = self.library.final_snapshot(previous_period(period))
            regions = match_region_list(list(extracted['aktif'].keys()), self.profile.expected_regions)
            if prev_final:
                seed = {r: int(prev_final['summary']['per_kec'].get(r, {}).get('total_kpu', 0) or 0) for r in regions}
                self.library.baselines[period] = seed
                self.library.baseline_sources[period] = {
                    'kind': 'final',
                    'period': previous_period(period),
                    'final_id': prev_final['id'],
                    'revision': prev_final['revision'],
                }
            else:
                seed = self._default_baseline_for_regions(regions, period)
                if any(seed.values()):
                    self.library.baselines[period] = seed
                    self.library.baseline_sources[period] = {'kind': 'default'}

        self.library.save()
        if set_active:
            self._activate_period(period)
        else:
            self._recalculate()
        return self._state_payload()

    def rpc_finalize_period(self, params: dict) -> dict:
        period = str(params.get('period') or self.library.active or '').strip()
        if not period or self.preview_period:
            raise ValueError('Simpan atau impor berkas periode ke pustaka sebelum menetapkan final.')
        if period not in self.library.baselines and self.pemilih_awal_dict:
            self.library.set_baseline(period, self.pemilih_awal_dict, {'kind': 'manual'})
        note = str(params.get('note') or '')
        source_kind = 'final_archive' if self.current_saved_draft else 'file'
        self.library.finalize(
            period,
            self.extracted_data,
            self.pemilih_awal_dict,
            self.summary_stats,
            self.parsed_metadata,
            note=note,
            source_kind=source_kind,
        )
        self._activate_period(period)
        return self._state_payload()

    def rpc_reopen_period(self, params: dict) -> dict:
        period = str(params.get('period') or self.library.active or '').strip()
        reason = str(params.get('reason') or '').strip()
        if not period:
            raise ValueError('Pilih periode yang akan dibuka perbaikannya.')
        self.library.reopen(period, reason)
        self._activate_period(period)
        return self._state_payload()

    def rpc_save_district_notes(self, params: dict) -> dict:
        period = str(params.get('period') or self._active_period_code()).strip()
        notes_map = params.get('notes_map') or {}
        if not period:
            raise ValueError('Periode belum aktif.')
        self.library.set_district_notes_bulk(period, notes_map)
        return self._state_payload()

    def rpc_recalc_sampling(self, params: dict) -> dict:
        if not self.summary_stats or not self.analysis_result:
            raise ValueError('Belum ada data aktif untuk menghitung alokasi uji petik.')
        total_samples = max(1, min(5000, int(params.get('total_samples', 120))))
        plan = stratified_sampling_plan(
            self.summary_stats,
            self.analysis_result.get('priorities', []),
            self.analysis_result.get('tms_screening', {}),
            self.analysis_result.get('tps_capacity', {}),
            total_samples=total_samples,
        )
        return _make_serializable(plan)

    def rpc_get_comparison(self, params: dict) -> dict:
        history = self._build_history()
        if len(history) < 2:
            vol = core.calculate_volatility_dataset(
                self.summary_stats, history, self._active_region_names()
            ) if self.summary_stats else {}
            return _make_serializable({
                'ready': False,
                'history': history,
                'volatility': vol,
            })

        periods = [h['period'] for h in history]
        start_p = str(params.get('start_period') or periods[0])
        end_p = str(params.get('end_period') or periods[-1])
        s_idx = periods.index(start_p) if start_p in periods else 0
        e_idx = periods.index(end_p) if end_p in periods else len(periods) - 1
        if s_idx > e_idx:
            s_idx, e_idx = e_idx, s_idx
        if s_idx == e_idx:
            e_idx = min(len(periods) - 1, s_idx + 1)
            if s_idx == e_idx and s_idx > 0:
                s_idx -= 1
        slice_data = history[s_idx:e_idx + 1]
        base_d, target_d = slice_data[0], slice_data[-1]
        d_aktif = target_d['total_kpu'] - base_d['total_kpu']
        pct_growth = (d_aktif / base_d['total_kpu'] * 100) if base_d['total_kpu'] > 0 else 0.0
        q_first = analysis_quarter(base_d) or 0
        q_last = analysis_quarter(target_d) or 0
        cqgr = (((target_d['total_kpu'] / base_d['total_kpu']) ** (1.0 / max(1, q_last - q_first))) - 1.0) * 100 if base_d['total_kpu'] > 0 else 0.0

        y_vals = [d['total_kpu'] for d in slice_data]
        slope, intercept, r2, s_yx = core.calculate_ols_regression(list(range(len(y_vals))), y_vals)
        proj = projection_scenarios(slope, intercept, s_yx, len(y_vals))

        comp_regions = list(target_d.get('per_kec', {}).keys()) or self._active_region_names()
        deltas = []
        for kec in comp_regions:
            kb = base_d.get('per_kec', {}).get(kec, {})
            kt = target_d.get('per_kec', {}).get(kec, {})
            ab, at = kb.get('aktif', 0), kt.get('aktif', 0)
            dk = at - ab
            tps_t = kt.get('tps', 0)
            deltas.append({
                'region': kec,
                'aktif_base': ab,
                'aktif_target': at,
                'delta_aktif': dk,
                'pct': (dk / ab * 100) if ab > 0 else 0.0,
                'baru_base': kb.get('baru', 0),
                'baru_target': kt.get('baru', 0),
                'tms_base': kb.get('tms', 0),
                'tms_target': kt.get('tms', 0),
                'dis_base': kb.get('disabilitas', 0),
                'dis_target': kt.get('disabilitas', 0),
                'tps': tps_t,
                'beban_target': (at / tps_t) if tps_t > 0 else 0.0,
            })

        vol = core.calculate_volatility_dataset(self.summary_stats, slice_data, comp_regions)
        return _make_serializable({
            'ready': True,
            'base_label': base_d.get('label', base_d.get('period')),
            'target_label': target_d.get('label', target_d.get('period')),
            'slice': slice_data,
            'd_aktif': d_aktif,
            'pct_growth': pct_growth,
            'cqgr': cqgr,
            'd_baru': target_d['tot_baru'] - base_d['tot_baru'],
            'd_tms': target_d['tot_tms'] - base_d['tot_tms'],
            'd_dis': target_d['tot_disabilitas'] - base_d['tot_disabilitas'],
            'projection': {
                'r2': r2,
                'lower_1': proj[0], 'moderate_1': proj[1], 'upper_1': proj[2],
                'lower_2': proj[3], 'moderate_2': proj[4], 'upper_2': proj[5],
            },
            'deltas': deltas,
            'volatility': vol,
        })

    def _compute_projection_tuple(self, history: list[dict]):
        if len(history) < 2:
            return None
        actual = [d['total_kpu'] for d in history]
        slope, intercept, _, residual = core.calculate_ols_regression(list(range(len(actual))), actual)
        return projection_scenarios(slope, intercept, residual, len(actual))

    def rpc_get_report_html(self, params: dict) -> dict:
        if not self.summary_stats:
            raise ValueError('Belum ada data aktif untuk membuat pratinjau laporan.')
        design = str(params.get('design') or 'editorial')
        if design not in DESIGNS:
            design = 'editorial'
        non_stage = bool(params.get('non_stage', True))
        include_dividers = bool(params.get('include_dividers', False))
        included_sections = params.get('included_sections')
        if isinstance(included_sections, list):
            included_sections = set(included_sections)
        history = self._build_history()
        regions = self._active_region_names()
        vol = core.calculate_volatility_dataset(self.summary_stats, history, regions)
        proj = self._compute_projection_tuple(history)
        period_lbl = self._active_period_label()
        from report_content import build_html

        html = build_html(
            self.summary_stats,
            vol,
            period_lbl,
            design,
            history=history,
            projection=proj,
            non_stage=non_stage,
            analysis=self.analysis_result,
            report_context=self._report_context(),
            include_sampling=(included_sections is None),
            included_sections=included_sections,
            profile=self.profile,
            include_dividers=include_dividers,
        )
        font_base_url = str(params.get('font_base_url') or '').strip() or None
        html = _inline_file_uris(html, font_base_url=font_base_url)
        html = _screen_friendly_report_html(html, design)
        text = core.generate_laporan_eksekutif_text(
            self.summary_stats,
            period_lbl,
            app_profile=self.profile,
            is_non_tahapan=non_stage,
            analysis_result=self.analysis_result,
            regions=regions,
        )
        return {'html': html, 'text': text, 'design': design, 'period_label': period_lbl}

    def rpc_export_excel(self, params: dict) -> dict:
        if not self.summary_stats:
            raise ValueError('Belum ada data aktif untuk diekspor ke Excel.')
        dest = str(params.get('destination') or '').strip()
        if not dest:
            raise ValueError('Lokasi penyimpanan Excel belum ditentukan.')
        core.export_excel_workbook(
            dest,
            self.summary_stats,
            self.extracted_data,
            self.pemilih_awal_dict,
            self._active_period_label(),
            app_profile=self.profile,
            current_file=self.current_file,
            regions=self._active_region_names(),
        )
        return {'ok': True, 'path': dest}

    def rpc_export_docx(self, params: dict) -> dict:
        if not self.summary_stats:
            raise ValueError('Belum ada data aktif untuk diekspor ke Word.')
        dest = str(params.get('destination') or '').strip()
        if not dest:
            raise ValueError('Lokasi penyimpanan Word belum ditentukan.')
        import gc
        import tempfile

        non_stage = bool(params.get('non_stage', True))
        history = self._build_history()
        periode_lbl = self._active_period_label()
        regions = self._active_region_names()
        chart_paths: dict = {}
        proj_metrics = None
        can_project = False

        with tempfile.TemporaryDirectory() as temp_dir:
            plt_mod = None
            try:
                import matplotlib
                matplotlib.use('Agg')
                import matplotlib.pyplot as plt_mod  # type: ignore[no-redef]
                chart_paths, proj_metrics, can_project = core.generate_report_diagrams_files(
                    self.summary_stats,
                    temp_dir,
                    app_profile=self.profile,
                    timeline_datasets=history,
                    periode_label=periode_lbl,
                    require_consecutive_periods=True,
                )
            except ImportError:
                proj_tuple = self._compute_projection_tuple(history)
                if proj_tuple:
                    proj_metrics = (
                        0, 0, 0, 0,
                        proj_tuple[0], proj_tuple[1], proj_tuple[2],
                        proj_tuple[3], proj_tuple[4], proj_tuple[5],
                    )
                    can_project = True
                else:
                    proj_metrics = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
                    can_project = False
            finally:
                if plt_mod is not None:
                    try:
                        plt_mod.close('all')
                    except Exception:
                        pass
                gc.collect()

            if proj_metrics is None:
                proj_metrics = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

            core.build_python_docx_file(
                dest,
                self.summary_stats,
                chart_paths,
                proj_metrics,
                periode_lbl,
                app_profile=self.profile,
                is_non_tahapan=non_stage,
                analysis_result=self.analysis_result,
                report_projection_available=can_project,
                regions=regions,
            )
        return {'ok': True, 'path': dest}

    def rpc_export_saran_docx(self, params: dict) -> dict:
        if not self.summary_stats:
            raise ValueError('Belum ada data aktif untuk membuat Surat Saran (.docx).')
        dest = str(params.get('destination') or '').strip()
        if not dest:
            raise ValueError('Lokasi penyimpanan Surat Saran belum ditentukan.')
        non_stage = bool(params.get('non_stage', True))
        mode_txt = (
            'Non-Tahapan (Pemutakhiran Berkelanjutan)'
            if non_stage
            else f'Tahapan Pemilihan ({self.profile.sub_supervisor_label})'
        )
        code = self._active_period_code()
        notes = {}
        if code:
            for reg in self.summary_stats.get('per_kec', {}):
                notes[reg] = self.library.get_district_note(code, reg)
        from saran_docx import build_saran_perbaikan_docx

        build_saran_perbaikan_docx(
            dest,
            self.summary_stats,
            self.analysis_result,
            self._active_period_label(),
            mode_txt,
            district_notes=notes,
            profile=self.profile,
        )
        return {'ok': True, 'path': dest}

    def rpc_backup_periods(self, params: dict) -> dict:
        dest = str(params.get('destination') or '').strip()
        if not dest:
            raise ValueError('Lokasi berkas cadangan belum ditentukan.')
        if not self.library.path.exists():
            raise ValueError('Belum ada arsip periode yang tersimpan untuk dicadangkan.')
        from period_backup import create_backup

        res = create_backup(self.library, dest)
        return _make_serializable({'ok': True, 'path': dest, **res})

    def rpc_restore_backup(self, params: dict) -> dict:
        src = str(params.get('path') or '').strip()
        if not src or not os.path.isfile(src):
            raise ValueError('Berkas cadangan (.zip) tidak ditemukan.')
        from period_backup import inspect_backup, restore_backup

        info = inspect_backup(src)
        self.library = restore_backup(src, self.library.path)
        self.extracted_data = {}
        self.summary_stats = {}
        self.analysis_result = None
        self.preview_period = ''
        self._autoload_initial()
        return _make_serializable({'info': info, 'state': self._state_payload()})

    def rpc_update_profile(self, params: dict) -> dict:
        raw = params.get('profile')
        if not isinstance(raw, dict):
            raise ValueError('Data profil lembaga tidak valid.')
        prof = AppProfile.from_dict(raw)
        save_profile(prof, self.profile_path)
        self.profile = prof
        self.library.scope_id = prof.scope_id
        try:
            self.library.save()
        except Exception:
            pass
        if self.extracted_data:
            regions = self._active_region_names()
            if not self.pemilih_awal_dict or set(self.pemilih_awal_dict) != set(regions):
                self.pemilih_awal_dict = self._default_baseline_for_regions(regions, self.library.active if not self.preview_period else None)
            self._recalculate()
        return self._state_payload()

    def rpc_save_snapshot(self, params: dict) -> dict:
        if not self.extracted_data:
            raise ValueError('Belum ada data aktif untuk disimpan sebagai salinan.')
        dest = str(params.get('destination') or '').strip()
        if not dest:
            raise ValueError('Lokasi penyimpanan salinan data belum ditentukan.')
        payload = {
            'version': 1,
            'period': self._active_period_code(),
            'parsed_metadata': self.parsed_metadata,
            'extracted_data': self.extracted_data,
            'pemilih_awal_dict': self.pemilih_awal_dict,
        }
        Path(dest).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        return {'ok': True, 'path': dest}

    def rpc_get_final_history(self, params: dict) -> dict:
        period = str(params.get('period') or self.library.active or '').strip()
        versions = self.library.finals.get(period, []) if period else []
        entries = []
        for snap in reversed(versions):
            entries.append({
                'id': snap.get('id'),
                'revision': snap.get('revision'),
                'finalized_at': snap.get('finalized_at'),
                'tot_kpu': snap.get('summary', {}).get('tot_kpu', 0),
                'note': snap.get('note', ''),
                'source_path': snap.get('source', {}).get('path', ''),
                'reopened_reason': (snap.get('reopened_from') or {}).get('reason', ''),
            })
        return _make_serializable({'period': period, 'entries': entries})

    def _collect_revision_sources(self) -> list[dict]:
        items: list[dict] = []
        for period in sorted(self.library.finals):
            for final in self.library.finals[period]:
                items.append({
                    'id': f"final:{final['id']}",
                    'label': f"{period_label(period)} · Final v{final['revision']}",
                    'data': final['extracted_data'],
                })
        for rec in sorted(self.library.records, key=lambda r: (r['period'], r['revision'])):
            if self.library.status(rec) == 'Siap':
                items.append({
                    'id': f"rec:{rec['id']}",
                    'label': f"{period_label(rec['period'])} · Draf {rec['revision']} ({Path(rec['path']).name})",
                    'path': rec['path'],
                })
        if not items and self.extracted_data:
            items.append({
                'id': 'active:preview',
                'label': f"{self._active_period_label()} (Aktif)",
                'data': self.extracted_data,
            })
        return items

    def _resolve_source_extracted(self, item: dict) -> dict:
        if 'data' in item:
            return item['data'] or {}
        path = item.get('path', '')
        if path and os.path.isfile(path):
            _, tables_raw = core.parse_sidalih_file(path)
            return core.extract_sidalih_tables(tables_raw)
        return {}

    def rpc_compare_revisions(self, params: dict) -> dict:
        sources = self._collect_revision_sources()
        source_meta = [{'id': s['id'], 'label': s['label']} for s in sources]
        if not sources:
            return {'sources': [], 'headers': [], 'rows': [], 'changed_count': 0, 'total_regions': 0}
        id_a = str(params.get('source_a') or '')
        id_b = str(params.get('source_b') or '')
        item_a = next((s for s in sources if s['id'] == id_a), sources[max(0, len(sources) - 2)])
        item_b = next((s for s in sources if s['id'] == id_b), sources[-1])
        data_a = self._resolve_source_extracted(item_a)
        data_b = self._resolve_source_extracted(item_b)
        mode = str(params.get('table_mode') or 'aktif')
        unit_lbl = self.profile.sub_unit_label or 'Kecamatan'
        regions = sorted(set(data_a.get('aktif', {})) | set(data_b.get('aktif', {})))

        rows = []
        changed = 0
        if mode == 'aktif':
            fields = [('TPS', 'tps'), ('Laki-laki', 'lk'), ('Perempuan', 'pr'), ('Total Aktif', 'total')]
            headers = [unit_lbl] + [f"{lbl} (A → B / Δ)" for lbl, _ in fields]
            for reg in regions:
                ra, rb = data_a.get('aktif', {}).get(reg, {}), data_b.get('aktif', {}).get(reg, {})
                cells = [{'text': reg, 'delta': 0}]
                has_diff = False
                for _, key in fields:
                    va, vb = ra.get(key, 0), rb.get(key, 0)
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    cells.append({'text': f"{format_angka(va)} → {format_angka(vb)} ({signed_angka(d) if d else '0'})", 'delta': d})
                if has_diff:
                    changed += 1
                rows.append(cells)
        elif mode == 'tms':
            headers = [unit_lbl] + [f"{name} (Δ)" for name in TMS_NAMES] + ['Total TMS (A → B / Δ)']
            for reg in regions:
                ra = data_a.get('tms', {}).get(reg, [0] * 9)
                rb = data_b.get('tms', {}).get(reg, [0] * 9)
                cells = [{'text': reg, 'delta': 0}]
                has_diff = False
                for i in range(8):
                    va = ra[i] if i < len(ra) else 0
                    vb = rb[i] if i < len(rb) else 0
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    cells.append({'text': f"{format_angka(vb)} ({signed_angka(d)})" if d else f"{format_angka(vb)}", 'delta': d})
                ta, tb = sum(ra[:8]), sum(rb[:8])
                dt = tb - ta
                if dt != 0:
                    has_diff = True
                cells.append({'text': f"{format_angka(ta)} → {format_angka(tb)} ({signed_angka(dt) if dt else '0'})", 'delta': dt})
                if has_diff:
                    changed += 1
                rows.append(cells)
        elif mode == 'baru_ubah':
            fields = [
                ('Baru Lk', 'baru_lk'), ('Baru Pr', 'baru_pr'), ('Total Baru', 'total_baru'),
                ('Ubah Lk', 'ubah_lk'), ('Ubah Pr', 'ubah_pr'), ('Total Ubah', 'total_ubah'),
            ]
            headers = [unit_lbl] + [f"{lbl} (A → B / Δ)" for lbl, _ in fields]
            for reg in regions:
                ra = data_a.get('baru_ubah', {}).get(reg, {})
                rb = data_b.get('baru_ubah', {}).get(reg, {})
                cells = [{'text': reg, 'delta': 0}]
                has_diff = False
                for _, key in fields:
                    va, vb = ra.get(key, 0), rb.get(key, 0)
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    cells.append({'text': f"{format_angka(va)} → {format_angka(vb)} ({signed_angka(d) if d else '0'})", 'delta': d})
                if has_diff:
                    changed += 1
                rows.append(cells)
        else:
            headers = [unit_lbl] + [f"{name} (Δ)" for name in DIS_NAMES] + ['Total Disabilitas (A → B / Δ)']
            for reg in regions:
                ra = data_a.get('disabilitas', {}).get(reg, [0] * 7)
                rb = data_b.get('disabilitas', {}).get(reg, [0] * 7)
                cells = [{'text': reg, 'delta': 0}]
                has_diff = False
                for i in range(6):
                    va = ra[i] if i < len(ra) else 0
                    vb = rb[i] if i < len(rb) else 0
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    cells.append({'text': f"{format_angka(vb)} ({signed_angka(d)})" if d else f"{format_angka(vb)}", 'delta': d})
                ta, tb = sum(ra[:6]), sum(rb[:6])
                dt = tb - ta
                if dt != 0:
                    has_diff = True
                cells.append({'text': f"{format_angka(ta)} → {format_angka(tb)} ({signed_angka(dt) if dt else '0'})", 'delta': dt})
                if has_diff:
                    changed += 1
                rows.append(cells)

        return _make_serializable({
            'sources': source_meta,
            'source_a': item_a['id'],
            'source_b': item_b['id'],
            'label_a': item_a['label'],
            'label_b': item_b['label'],
            'headers': headers,
            'rows': rows,
            'changed_count': changed,
            'total_regions': len(regions),
        })

    def rpc_export_sampling_excel(self, params: dict) -> dict:
        if not self.summary_stats or not self.analysis_result:
            raise ValueError('Belum ada data aktif untuk mengekspor rencana uji petik.')
        dest = str(params.get('destination') or '').strip()
        if not dest:
            raise ValueError('Lokasi penyimpanan Excel uji petik belum ditentukan.')
        total_samples = max(1, min(5000, int(params.get('total_samples', 120))))
        plan = stratified_sampling_plan(
            self.summary_stats,
            self.analysis_result.get('priorities', []),
            self.analysis_result.get('tms_screening', {}),
            self.analysis_result.get('tps_capacity', {}),
            total_samples=total_samples,
        )
        import openpyxl
        from openpyxl.styles import Alignment, Font, PatternFill

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Alokasi Uji Petik'
        unit_lbl = self.profile.sub_unit_label or 'Kecamatan'
        ws.append([f'Rencana Alokasi Sampel Uji Petik Berstrata ({self._active_period_label()})'])
        ws.append([f'Target Total: {plan["total_samples"]} responden · Baru: {plan["tot_sample_baru"]} · TMS: {plan["tot_sample_tms"]} · Ubah: {plan["tot_sample_ubah"]}'])
        ws.append([])
        headers = ['No', unit_lbl, 'Prioritas', 'Bobot (%)', 'Total Sampel', 'Sampel Baru', 'Sampel TMS', 'Sampel Ubah', 'Fokus Lapangan']
        ws.append(headers)
        hdr_fill = PatternFill('solid', fgColor='162C51')
        hdr_font = Font(bold=True, color='FFFFFF')
        for cell in ws[4]:
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
        for idx, row in enumerate(plan.get('rows', []), 1):
            ws.append([
                idx,
                row['region'],
                row['status'],
                round(float(row['weight_share']), 2),
                int(row['total_sample']),
                int(row['sample_baru']),
                int(row['sample_tms']),
                int(row['sample_ubah']),
                row['focus'],
            ])
        ws.append(['', 'TOTAL', '', 100.0, plan['total_samples'], plan['tot_sample_baru'], plan['tot_sample_tms'], plan['tot_sample_ubah'], ''])
        for col in ws.columns:
            max_len = max((len(str(c.value or '')) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(54, max(12, max_len + 3))
        wb.save(dest)
        return {'ok': True, 'path': dest}

    # --- App Updater RPCs ---
    def _updater_config_path(self) -> Path:
        return self.data_dir / 'updater_settings.json'

    def _updater_state_dir(self) -> Path:
        path = self.data_dir / 'updater'
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _updater_install_context(self) -> dict:
        host_exe = str(os.getenv('PDPB_HOST_EXE') or '').strip()
        host_pid_raw = str(os.getenv('PDPB_HOST_PID') or '').strip()
        try:
            host_pid = int(host_pid_raw) if host_pid_raw else None
        except ValueError:
            host_pid = None

        if os.getenv('PDPB_HOST_PORTABLE') == '1' and host_exe:
            mode = 'portable'
            app_dir = Path(host_exe).resolve().parent
        elif detect_install_mode() == 'portable':
            mode = 'portable'
            app_dir = Path(host_exe).resolve().parent if host_exe else app_install_dir()
        else:
            mode = 'unpacked'
            app_dir = self.workspace_dir

        return {
            'mode': mode,
            'app_dir': app_dir,
            'host_exe': host_exe,
            'host_pid': host_pid,
        }

    def _load_updater_config(self, app_dir: Path | None = None) -> UpdateConfig:
        cfg = load_update_config(app_dir=app_dir or self._updater_install_context()['app_dir'])
        cfg_file = self._updater_config_path()
        if cfg_file.is_file():
            try:
                raw = json.loads(cfg_file.read_text(encoding='utf-8'))
                if isinstance(raw, dict):
                    if isinstance(raw.get('repo'), str) and raw['repo'].strip():
                        cfg.repo = raw['repo'].strip()
                    if isinstance(raw.get('manifest_url'), str):
                        cfg.manifest_url = raw['manifest_url'].strip()
                    if isinstance(raw.get('token'), str):
                        cfg.token = raw['token'].strip()
                    if 'auto_check' in raw:
                        cfg.auto_check = bool(raw['auto_check'])
            except Exception:
                pass
        return cfg

    def _save_updater_config(self, cfg: UpdateConfig) -> None:
        cfg_file = self._updater_config_path()
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            'repo': (cfg.repo or DEFAULT_UPDATE_REPO).strip(),
            'manifest_url': (cfg.manifest_url or '').strip(),
            'token': (cfg.token or '').strip(),
            'auto_check': bool(cfg.auto_check),
        }
        tmp_path = cfg_file.with_suffix('.tmp')
        tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        tmp_path.replace(cfg_file)

    @staticmethod
    def _serialize_update_info(info: UpdateInfo | None) -> dict | None:
        if info is None:
            return None
        return {
            'version': info.version,
            'tag': info.tag,
            'published_at': info.published_at,
            'notes': info.notes,
            'mode': info.mode,
            'asset_name': info.asset_name,
            'download_url': info.download_url,
            'local_path': info.local_path,
            'sha256': info.sha256,
            'size_bytes': info.size_bytes,
            'source_kind': info.source_kind,
            'is_newer': bool(info.is_newer),
        }

    def rpc_get_updater_info(self, params: dict) -> dict:
        ctx = self._updater_install_context()
        app_dir: Path = ctx['app_dir']
        cfg = self._load_updater_config(app_dir)
        git_repo = is_git_checkout(app_dir)
        consume = bool(params.get('consume_receipt', False))
        last_result = consume_last_update_result(state_dir=self._updater_state_dir()) if consume else None
        return _make_serializable({
            'current_version': APP_VERSION,
            'release_date': RELEASE_DATE,
            'build_channel': BUILD_CHANNEL,
            'default_repo': DEFAULT_UPDATE_REPO,
            'install_mode': ctx['mode'],
            'install_dir': str(app_dir),
            'is_git_checkout': git_repo,
            'git_is_dirty': git_is_dirty(app_dir) if git_repo else False,
            'auto_check_disabled_by_env': os.getenv('PDPB_DISABLE_AUTO_UPDATE_CHECK') == '1',
            'config': {
                'repo': cfg.repo,
                'manifest_url': cfg.manifest_url,
                'auto_check': bool(cfg.auto_check),
                'has_token': bool(cfg.token),
            },
            'last_result': last_result,
        })

    def rpc_save_updater_config(self, params: dict) -> dict:
        ctx = self._updater_install_context()
        cfg = self._load_updater_config(ctx['app_dir'])
        if 'repo' in params:
            repo_val = str(params.get('repo') or '').strip()
            cfg.repo = repo_val or DEFAULT_UPDATE_REPO
        if 'manifest_url' in params:
            cfg.manifest_url = str(params.get('manifest_url') or '').strip()
        if 'auto_check' in params:
            cfg.auto_check = bool(params.get('auto_check'))
        if bool(params.get('clear_token', False)):
            cfg.token = ''
        elif isinstance(params.get('token'), str) and params['token'].strip():
            cfg.token = params['token'].strip()
        self._save_updater_config(cfg)
        return self.rpc_get_updater_info({})

    def rpc_check_for_updates(self, params: dict) -> dict:
        ctx = self._updater_install_context()
        cfg = self._load_updater_config(ctx['app_dir'])
        if 'repo' in params and str(params.get('repo') or '').strip():
            cfg.repo = str(params['repo']).strip()
        if 'manifest_url' in params:
            cfg.manifest_url = str(params.get('manifest_url') or '').strip()
        if isinstance(params.get('token'), str) and params['token'].strip():
            cfg.token = params['token'].strip()
        try:
            res = check_for_updates(cfg, current_version=APP_VERSION, mode=ctx['mode'])
        except UpdateError as exc:
            raise ValueError(str(exc)) from exc
        return _make_serializable({
            'current_version': res.current_version,
            'mode': res.mode,
            'update_available': bool(res.update_available),
            'info': self._serialize_update_info(res.info),
            'checked_at': res.checked_at,
            'source_label': res.source_label,
        })

    def rpc_inspect_update_zip(self, params: dict) -> dict:
        zip_path = str(params.get('path') or '').strip()
        if not zip_path:
            raise ValueError('Pilih berkas paket pembaruan (.zip) terlebih dahulu.')
        ctx = self._updater_install_context()
        try:
            info = inspect_local_zip(zip_path, current_version=APP_VERSION, mode=ctx['mode'])
        except UpdateError as exc:
            raise ValueError(str(exc)) from exc
        return _make_serializable({
            'current_version': APP_VERSION,
            'mode': ctx['mode'],
            'update_available': bool(info.is_newer),
            'info': self._serialize_update_info(info),
            'checked_at': core.datetime.now().isoformat(timespec='seconds'),
            'source_label': Path(zip_path).name,
        })

    def rpc_apply_update(self, params: dict) -> dict:
        ctx = self._updater_install_context()
        app_dir: Path = ctx['app_dir']
        mode = ctx['mode']
        force_dirty = bool(params.get('force_dirty', False))

        if mode == 'unpacked' and is_git_checkout(app_dir) and git_is_dirty(app_dir) and not force_dirty:
            raise ValueError(
                'Repositori Git pengembangan memiliki perubahan lokal yang belum di-commit. '
                'Commit atau stash terlebih dahulu sebelum menerapkan pembaruan agar pekerjaan tidak tertimpa.'
            )

        cfg = self._load_updater_config(app_dir)
        local_zip = str(params.get('local_zip') or '').strip()
        raw_info = params.get('info')

        try:
            if local_zip:
                info = inspect_local_zip(local_zip, current_version=APP_VERSION, mode=mode)
            elif isinstance(raw_info, dict) and raw_info.get('version'):
                info = UpdateInfo(
                    version=str(raw_info['version']),
                    tag=str(raw_info.get('tag') or f"v{raw_info['version']}"),
                    published_at=str(raw_info.get('published_at') or ''),
                    notes=str(raw_info.get('notes') or ''),
                    mode=str(raw_info.get('mode') or mode),
                    asset_name=str(raw_info.get('asset_name') or ''),
                    download_url=str(raw_info.get('download_url') or ''),
                    local_path=str(raw_info.get('local_path') or ''),
                    sha256=str(raw_info.get('sha256') or ''),
                    size_bytes=int(raw_info.get('size_bytes') or 0),
                    source_kind=str(raw_info.get('source_kind') or 'github'),
                    is_newer=bool(raw_info.get('is_newer', True)),
                )
            else:
                res = check_for_updates(cfg, current_version=APP_VERSION, mode=mode)
                if not res.info:
                    raise UpdateError('Informasi paket pembaruan tidak ditemukan.')
                info = res.info

            state_dir = self._updater_state_dir()
            staged = stage_update(
                info,
                staging_root=state_dir / 'staging',
                token=cfg.token,
            )
            launch_update_helper(
                staged,
                app_dir=app_dir,
                state_dir=state_dir,
                current_version=APP_VERSION,
                parent_pid=ctx['host_pid'],
                relaunch=True,
                wait_for_completion=False,
                entry_exe=ctx['host_exe'] or None,
            )
        except UpdateError as exc:
            raise ValueError(str(exc)) from exc

        return {
            'ok': True,
            'should_exit': True,
            'to_version': staged.info.version,
            'mode': staged.mode,
        }

    def dispatch(self, method: str, params: dict | None = None):
        handler = getattr(self, f'rpc_{method}', None)
        if handler is None:
            raise KeyError(f'Metode tidak dikenal: {method}')
        return handler(params or {})


def main(argv=None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description='PDPB Bawaslu JSON-RPC stdio sidecar')
    parser.add_argument('--data-dir', default=None, help='Override writable data directory')
    parser.add_argument('--workspace-dir', default=None, help='Workspace directory containing report_assets/')
    args = parser.parse_args(argv)

    engine = SidecarEngine(
        data_dir=Path(args.data_dir) if args.data_dir else None,
        workspace_dir=Path(args.workspace_dir) if args.workspace_dir else None,
    )

    while True:
        raw_line = sys.stdin.readline()
        if not raw_line:
            break
        line = raw_line.strip()
        if not line:
            continue
        req_id = None
        try:
            req = json.loads(line)
            req_id = req.get('id')
            method = str(req.get('method') or '')
            params = req.get('params') or {}
            result = engine.dispatch(method, params)
            resp = {'jsonrpc': '2.0', 'id': req_id, 'result': result}
        except Exception as exc:
            logging.debug('RPC error: %s\n%s', exc, traceback.format_exc())
            resp = {
                'jsonrpc': '2.0',
                'id': req_id,
                'error': {'code': -32000, 'message': str(exc)},
            }
        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
        sys.stdout.flush()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
