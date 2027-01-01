import os
import json
import re

# ─── CONFIG ────────────────────────────────────────────────────────────────
_settings_path = os.path.join(os.path.dirname(__file__), "settings.json")

# ─── UTILITY TO STRIP JS-STYLE COMMENTS ────────────────────────────────────
def _strip_json_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"//.*", "", text)
    return text

# ─── LOADED CACHE ──────────────────────────────────────────────────────────
_loaded_cfg = None

# ─── PUBLIC API ────────────────────────────────────────────────────────────
def settingsRetrieve(aspect: str):
    global _loaded_cfg
    if _loaded_cfg is None:
        try:
            raw = open(_settings_path, "r", encoding="utf-8").read()
            clean = _strip_json_comments(raw)
            _loaded_cfg = json.loads(clean)
        except (FileNotFoundError, json.JSONDecodeError):
            _loaded_cfg = {}

    return _loaded_cfg.get(aspect)