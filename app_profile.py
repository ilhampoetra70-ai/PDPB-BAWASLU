"""Institutional profile, Sulawesi Tengah multi-region catalog, and region normalization."""
from dataclasses import asdict, dataclass, field
import json
import logging
import os
from pathlib import Path
import re
import tempfile

from app_paths import data_directory

LEGACY_TOUNA_ADDRESS = "Jl. Merdeka Kompleks Perkantoran Bumi Mas Uemalingku, Ampana"
DEFAULT_PROV_DIVISION = "Divisi Pencegahan, Partisipasi Masyarakat, dan Hubungan Masyarakat"
DEFAULT_KAB_DIVISION = "Divisi Hukum, Pencegahan, Partisipasi Masyarakat, dan Hubungan Masyarakat"

_NON_ALNUM_RE = re.compile(r"[^A-Z0-9]+")


def normalize_region_key(name: str) -> str:
    """Normalize region names so 'TOLI TOLI' == 'TOLITOLI' and 'TOJO UNA UNA' == 'TOJO UNA-UNA'."""
    return _NON_ALNUM_RE.sub("", (name or "").upper())


def regions_match(actual_names, expected_names) -> bool:
    """Compare two collections of region names using normalized alphanumeric keys."""
    actual = {normalize_region_key(n) for n in (actual_names or []) if normalize_region_key(n)}
    expected = {normalize_region_key(n) for n in (expected_names or []) if normalize_region_key(n)}
    return bool(actual) and actual == expected


def match_region_list(extracted_names, expected_regions) -> list[str]:
    """Order extracted Sidalih region names by preset order, preserving Sidalih spelling."""
    extracted = [str(n).strip() for n in (extracted_names or []) if str(n).strip()]
    if not extracted:
        return list(expected_regions or [])
    by_key = {}
    for name in extracted:
        key = normalize_region_key(name)
        if key and key not in by_key:
            by_key[key] = name
    ordered = []
    seen_keys = set()
    for exp in (expected_regions or []):
        key = normalize_region_key(exp)
        if key in by_key and key not in seen_keys:
            ordered.append(by_key[key])
            seen_keys.add(key)
    for name in extracted:
        key = normalize_region_key(name)
        if key not in seen_keys:
            ordered.append(name)
            seen_keys.add(key)
    return ordered


@dataclass
class AppProfile:
    scope_id: str = "kab_tojo_una_una"
    level: str = "kabupaten"  # 'provinsi' | 'kabupaten' | 'kota'
    region_name: str = "Tojo Una-Una"
    institution_full: str = "Badan Pengawas Pemilihan Umum Kabupaten Tojo Una-Una"
    institution_short: str = "Bawaslu Kab. Tojo Una-Una"
    institution_line2: str = "Kabupaten Tojo Una-Una"
    partner_kpu: str = "KPU Kabupaten Tojo Una-Una"
    division_name: str = DEFAULT_KAB_DIVISION
    signing_city: str = "Ampana"
    office_address: str = ""
    letter_code: str = "K.ST-10"
    legal_basis_article: str = "Pasal 101"
    sub_unit_label: str = "Kecamatan"
    sub_unit_plural: str = "kecamatan"
    sub_supervisor_label: str = "Panwaslu Kecamatan"
    expected_regions: list[str] = field(default_factory=list)
    auto_detect_regions: bool = False
    configured: bool = True
    schema_version: int = 1

    @property
    def is_provinsi(self) -> bool:
        return (self.level or "").lower() == "provinsi"

    @property
    def scope_title(self) -> str:
        lvl = (self.level or "kabupaten").lower()
        if lvl == "provinsi":
            return "Provinsi"
        if lvl == "kota":
            return "Kota"
        return "Kabupaten"

    @property
    def scope_lower(self) -> str:
        return self.scope_title.lower()

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AppProfile":
        if not isinstance(data, dict):
            return default_profile()
        base = preset_profile(str(data.get("scope_id") or "kab_tojo_una_una"))
        merged = base.to_dict()
        for key, value in data.items():
            if key in merged and value is not None:
                if key == "expected_regions":
                    merged[key] = [str(item).strip().upper() for item in value if str(item).strip()]
                elif key in ("auto_detect_regions", "configured"):
                    merged[key] = bool(value)
                elif key == "schema_version":
                    merged[key] = int(value)
                else:
                    merged[key] = str(value)
        return cls(**merged)


def _make_kab_preset(
    scope_id: str,
    region_name: str,
    signing_city: str,
    kecamatan_list: list[str],
    *,
    level: str = "kabupaten",
    letter_code: str = "K.ST-XX",
    office_address: str = "",
) -> AppProfile:
    title = "Kota" if level == "kota" else "Kabupaten"
    short_prefix = "Kota" if level == "kota" else "Kab."
    return AppProfile(
        scope_id=scope_id,
        level=level,
        region_name=region_name,
        institution_full=f"Badan Pengawas Pemilihan Umum {title} {region_name}",
        institution_short=f"Bawaslu {short_prefix} {region_name}",
        institution_line2=f"{title} {region_name}",
        partner_kpu=f"KPU {title} {region_name}",
        division_name=DEFAULT_KAB_DIVISION,
        signing_city=signing_city,
        office_address=office_address,
        letter_code=letter_code,
        legal_basis_article="Pasal 101",
        sub_unit_label="Kecamatan",
        sub_unit_plural="kecamatan",
        sub_supervisor_label="Panwaslu Kecamatan",
        expected_regions=list(kecamatan_list),
        auto_detect_regions=False,
        configured=True,
    )


SULTENG_PRESETS: dict[str, AppProfile] = {
    "prov_sulteng": AppProfile(
        scope_id="prov_sulteng",
        level="provinsi",
        region_name="Sulawesi Tengah",
        institution_full="Badan Pengawas Pemilihan Umum Provinsi Sulawesi Tengah",
        institution_short="Bawaslu Prov. Sulteng",
        institution_line2="Provinsi Sulawesi Tengah",
        partner_kpu="KPU Provinsi Sulawesi Tengah",
        division_name=DEFAULT_PROV_DIVISION,
        signing_city="Palu",
        office_address="",
        letter_code="ST",
        legal_basis_article="Pasal 97",
        sub_unit_label="Kabupaten/Kota",
        sub_unit_plural="kabupaten/kota",
        sub_supervisor_label="Bawaslu Kabupaten/Kota",
        expected_regions=[
            "BANGGAI",
            "POSO",
            "DONGGALA",
            "TOLI TOLI",
            "BUOL",
            "MOROWALI",
            "BANGGAI KEPULAUAN",
            "PARIGI MOUTONG",
            "TOJO UNA UNA",
            "SIGI",
            "BANGGAI LAUT",
            "MOROWALI UTARA",
            "KOTA PALU",
        ],
        auto_detect_regions=False,
        configured=True,
    ),
    "kab_banggai": _make_kab_preset(
        "kab_banggai",
        "Banggai",
        "Luwuk",
        [
            "BALANTAK", "BALANTAK SELATAN", "BALANTAK UTARA", "BATUI", "BATUI SELATAN",
            "BUALEMO", "BUNTA", "KINTOM", "LAMALA", "LOBU",
            "LUWUK", "LUWUK SELATAN", "LUWUK TIMUR", "LUWUK UTARA", "MANTOH",
            "MASAMA", "MOILONG", "NAMBO", "NUHON", "PAGIMANA",
            "SIMPANG RAYA", "TOILI", "TOILI BARAT", "TOILI JAYA",
        ],
    ),
    "kab_banggai_kepulauan": _make_kab_preset(
        "kab_banggai_kepulauan",
        "Banggai Kepulauan",
        "Salakan",
        [
            "BUKO", "BUKO SELATAN", "BULAGI", "BULAGI SELATAN",
            "BULAGI UTARA", "LIANG", "PELING TENGAH", "TINANGKUNG",
            "TINANGKUNG SELATAN", "TINANGKUNG UTARA", "TOTIKUM", "TOTIKUM SELATAN",
        ],
    ),
    "kab_banggai_laut": _make_kab_preset(
        "kab_banggai_laut",
        "Banggai Laut",
        "Banggai",
        [
            "BANGGAI", "BANGGAI SELATAN", "BANGGAI TENGAH", "BANGGAI UTARA",
            "BANGKURUNG", "BOKAN KEPULAUAN", "LABOBO",
        ],
    ),
    "kab_buol": _make_kab_preset(
        "kab_buol",
        "Buol",
        "Buol",
        [
            "BIAU", "BOKAT", "BUKAL", "BUNOBOGU", "GADUNG", "KARAMAT",
            "LAKEA", "MOMUNU", "PALELEH", "PALELEH BARAT", "TILOAN",
        ],
    ),
    "kab_donggala": _make_kab_preset(
        "kab_donggala",
        "Donggala",
        "Banawa",
        [
            "BALAESANG", "BALAESANG TANJUNG", "BANAWA", "BANAWA SELATAN",
            "BANAWA TENGAH", "DAMPELAS", "LABUAN", "PINEMBANI",
            "RIO PAKAVA", "SINDUE", "SINDUE TOBATA", "SINDUE TOMBUSABORA",
            "SIRENJA", "SOJOL", "SOJOL UTARA", "TANANTOVEA",
        ],
    ),
    "kab_morowali": _make_kab_preset(
        "kab_morowali",
        "Morowali",
        "Bungku Tengah",
        [
            "BAHODOPI", "BUMI RAYA", "BUNGKU BARAT", "BUNGKU PESISIR",
            "BUNGKU SELATAN", "BUNGKU TENGAH", "BUNGKU TIMUR",
            "MENUI KEPULAUAN", "WITAPONDA",
        ],
    ),
    "kab_morowali_utara": _make_kab_preset(
        "kab_morowali_utara",
        "Morowali Utara",
        "Kolonodale",
        [
            "BUNGKU UTARA", "LEMBO", "LEMBO RAYA", "MAMOSALATO", "MORI ATAS",
            "MORI UTARA", "PETASIA", "PETASIA BARAT", "PETASIA TIMUR", "SOYO JAYA",
        ],
    ),
    "kab_parigi_moutong": _make_kab_preset(
        "kab_parigi_moutong",
        "Parigi Moutong",
        "Parigi",
        [
            "AMPIBABO", "BALINGGI", "BOLANO", "BOLANO LAMBUNU", "KASIMBAR",
            "MEPANGA", "MOUTONG", "ONGKA MALINO", "PALASA", "PARIGI",
            "PARIGI BARAT", "PARIGI SELATAN", "PARIGI TENGAH", "PARIGI UTARA",
            "SAUSU", "SIDOAN", "SINIU", "TAOPA", "TINOMBO",
            "TINOMBO SELATAN", "TOMINI", "TORIBULU", "TORUE",
        ],
    ),
    "kab_poso": _make_kab_preset(
        "kab_poso",
        "Poso",
        "Poso",
        [
            "LAGE", "LORE BARAT", "LORE PEORE", "LORE SELATAN", "LORE TENGAH",
            "LORE TIMUR", "LORE UTARA", "PAMONA BARAT", "PAMONA PUSELEMBA",
            "PAMONA SELATAN", "PAMONA TENGGARA", "PAMONA TIMUR", "PAMONA UTARA",
            "POSO KOTA", "POSO KOTA SELATAN", "POSO KOTA UTARA",
            "POSO PESISIR", "POSO PESISIR SELATAN", "POSO PESISIR UTARA",
        ],
    ),
    "kab_sigi": _make_kab_preset(
        "kab_sigi",
        "Sigi",
        "Sigi Biromaru",
        [
            "DOLO", "DOLO BARAT", "DOLO SELATAN", "GUMBASA", "KINOVARO",
            "KULAWI", "KULAWI SELATAN", "LINDU", "MARAWOLA", "MARAWOLA BARAT",
            "NOKILALAKI", "PALOLO", "PIPIKORO", "SIGI BIROMARU", "TANAMBULAVA",
        ],
    ),
    "kab_tojo_una_una": _make_kab_preset(
        "kab_tojo_una_una",
        "Tojo Una-Una",
        "Ampana",
        [
            "UNA UNA", "TOGEAN", "WALEA KEPULAUAN", "AMPANA TETE",
            "AMPANA KOTA", "ULUBONGKA", "TOJO BARAT", "TOJO",
            "WALEA BESAR", "RATOLINDO", "BATUDAKA", "TALATAKO",
        ],
        letter_code="K.ST-10",
    ),
    "kab_tolitoli": _make_kab_preset(
        "kab_tolitoli",
        "Tolitoli",
        "Tolitoli",
        [
            "BAOLAN", "BASIDONDO", "DAKO PEMEAN", "DAMPAL SELATAN",
            "DAMPAL UTARA", "DONDO", "GALANG", "LAMPASIO",
            "OGODEIDE", "TOLITOLI UTARA",
        ],
    ),
    "kota_palu": _make_kab_preset(
        "kota_palu",
        "Palu",
        "Palu",
        [
            "MANTIKULORE", "PALU BARAT", "PALU SELATAN", "PALU TIMUR",
            "PALU UTARA", "TATANGA", "TAWAELI", "ULUJADI",
        ],
        level="kota",
    ),
}


def list_presets(level: str | None = None) -> list[AppProfile]:
    """Return ordered preset profiles, optionally filtered by 'provinsi' or 'kabupaten'/'kota'."""
    items = list(SULTENG_PRESETS.values())
    if level == "provinsi":
        return [preset_profile(p.scope_id) for p in items if p.level == "provinsi"]
    if level in ("kabupaten", "kabkota"):
        return [preset_profile(p.scope_id) for p in items if p.level != "provinsi"]
    return [preset_profile(p.scope_id) for p in items]


def preset_profile(scope_id: str) -> AppProfile:
    """Return a fresh copy of a preset AppProfile."""
    template = SULTENG_PRESETS.get(scope_id) or SULTENG_PRESETS["kab_tojo_una_una"]
    return AppProfile(**asdict(template))


def default_profile() -> AppProfile:
    """Backward-compatible default profile (Kabupaten Tojo Una-Una with legacy address)."""
    prof = preset_profile("kab_tojo_una_una")
    prof.office_address = LEGACY_TOUNA_ADDRESS
    return prof


def profile_path() -> Path:
    return data_directory() / "profile.json"


def load_profile(path: Path | None = None, *, has_existing_data: bool = False) -> tuple[AppProfile, bool]:
    """Load saved institutional profile; migrate legacy Tojo Una-Una installs cleanly."""
    target = Path(path) if path is not None else profile_path()
    if target.is_file():
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            prof = AppProfile.from_dict(raw)
            return prof, (not prof.configured)
        except Exception as exc:
            logging.getLogger(__name__).warning("Gagal membaca profile.json (%s): %s", target, exc)
    if has_existing_data:
        return default_profile(), False
    fresh = default_profile()
    fresh.configured = False
    return fresh, True


def save_profile(profile: AppProfile, path: Path | None = None) -> Path:
    """Atomically write profile.json to disk."""
    target = Path(path) if path is not None else profile_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(profile.to_dict(), ensure_ascii=False, indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix=".profile_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def detect_scope_from_lokasi(lokasi_text: str) -> str | None:
    """Infer preset scope_id from Sidalih 'LOKASI:' metadata if unambiguous."""
    key = normalize_region_key(lokasi_text)
    if not key:
        return None
    # Check longer / more specific Kab/Kota names first (e.g. BANGGAIKEPULAUAN before BANGGAI,
    # and before SULAWESITENGAH so "SULAWESI TENGAH - KOTA PALU" resolves to kota_palu).
    candidates = sorted(
        (p for p in SULTENG_PRESETS.values() if p.scope_id != "prov_sulteng"),
        key=lambda p: len(normalize_region_key(p.region_name)),
        reverse=True,
    )
    for prof in candidates:
        if normalize_region_key(prof.region_name) in key:
            return prof.scope_id
    if "SULAWESITENGAH" in key:
        return "prov_sulteng"
    return None
