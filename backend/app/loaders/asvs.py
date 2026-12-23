import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.config import DEFAULT_ASVS_FILENAME
from app.loaders.base import find_standard_file

_CACHED_ASVS_DATA: Optional[Dict[str, Any]] = None

def get_asvs_json_path() -> Path:
    return find_standard_file(DEFAULT_ASVS_FILENAME, "ASVS_JSON_PATH")

def load_asvs_data() -> Dict[str, Any]:
    global _CACHED_ASVS_DATA
    if _CACHED_ASVS_DATA is None:
        path = get_asvs_json_path()
        with open(path, "r", encoding="utf-8") as f:
            _CACHED_ASVS_DATA = json.load(f)
    return _CACHED_ASVS_DATA

def get_all_chapters() -> List[Dict[str, Any]]:
    data = load_asvs_data()
    return [
        {
            "shortcode": chap.get("Shortcode"),
            "ordinal": chap.get("Ordinal"),
            "name": chap.get("Name"),
            "short_name": chap.get("ShortName"),
            "section_count": len(chap.get("Items", [])),
        }
        for chap in data.get("Requirements", [])
    ]

def get_all_requirements() -> List[Dict[str, Any]]:
    """Returns all requirements across all 17 chapters of OWASP ASVS 5.0.0."""
    data = load_asvs_data()
    all_reqs = []
    for chap in data.get("Requirements", []):
        chap_code = chap.get("Shortcode")
        chap_name = chap.get("Name")
        for sec in chap.get("Items", []):
            sec_name = sec.get("Name")
            for req in sec.get("Items", []):
                all_reqs.append({
                    "requirement_id": req.get("Shortcode"),
                    "chapter_code": chap_code,
                    "chapter_name": chap_name,
                    "section_name": sec_name,
                    "description": req.get("Description"),
                    "level": req.get("L", "1"),
                })
    return all_reqs

