#!/usr/bin/env python3
"""
Whitehacks 2026 - "Complied" CSV -> .inject JSON converter
==========================================================

Reads the compiled registration CSV (one row per person) and writes
`output.json`, a JSON array ready to feed into the Discord bot's `.inject`
command.

CSV columns (in order):

    Team Name | Full Name | School | Email | Phone Number |
    Dietary Requirements | Attending Sponsor Day? | Tele Handle |
    Discord Handle | Non-Tech? | Remarks | Sent Confirmation? | Attendance

A few columns are renamed so the keys line up with what `.inject` expects:

    Tele Handle    -> Telegram
    Discord Handle -> Discord
    Phone Number   -> Phone

Email and Discord are required for verification, so if either is missing or
malformed it is written as JSON `null`. That keeps the person in the data
(so they can be chased up) while clearly flagging what's missing.

`Sent Confirmation?` and `Attendance` are stored as booleans (true/false).

Usage:
    python convert.py                 # auto-detects the single .csv in this folder
    python convert.py path/to.csv     # explicit file
    python convert.py --force         # overwrite output.json without prompting
"""

from __future__ import annotations

import csv
import json
import re
import sys
from argparse import ArgumentParser
from pathlib import Path

# ─── Config ──────────────────────────────────────────────────────────────────

OUTPUT_FILE = "output.json"

# Normalized CSV header  ->  output JSON key
HEADER_TO_KEY = {
    "team name":              "Team Name",
    "full name":              "Full Name",
    "school":                 "School",
    "email":                  "Email",
    "email address":          "Email",
    "phone number":           "Phone",
    "phone":                  "Phone",
    "dietary requirements":   "Dietary Requirements",
    "attending sponsor day?": "Attending Sponsor Day?",
    "attending sponsor day":  "Attending Sponsor Day?",
    "tele handle":            "Telegram",
    "telegram handle":        "Telegram",
    "telegram":               "Telegram",
    "discord handle":         "Discord",
    "discord":                "Discord",
    "non-tech?":              "Non-Tech?",
    "non tech?":              "Non-Tech?",
    "non-tech":               "Non-Tech?",
    "remarks":                "Remarks",
    "sent confirmation?":     "Sent Confirmation?",
    "sent confirmation":      "Sent Confirmation?",
    "attendance":             "Attendance",
}

# Order of keys in each output object.
OUTPUT_KEYS = [
    "Team Name",
    "Full Name",
    "School",
    "Email",
    "Phone",
    "Dietary Requirements",
    "Attending Sponsor Day?",
    "Telegram",
    "Discord",
    "Non-Tech?",
    "Remarks",
    "Sent Confirmation?",
    "Attendance",
]

# Keys that should be emitted as booleans.
BOOLEAN_KEYS = {"Sent Confirmation?", "Attendance"}

# Values that mean "blank / not applicable".
NIL_VALUES = {"", "nil", "n.a", "n/a", "na", "none", "-", "null",
              "not applicable", "not provided"}

EMAIL_RE = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")


# ─── Cell helpers ──────────────────────────────────────────────────────────────

def normalize_header(value) -> str:
    """Lowercase + collapse whitespace so headers match reliably."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip().lower())


def looks_like_formula(value) -> bool:
    """Detect a spreadsheet formula that leaked into the CSV as literal text
    (e.g. "=countif('Complied'!J2"). Leading +65 phone numbers stay safe
    because the char after +/- must be a letter."""
    t = str(value or "").strip()
    if not t:
        return False
    if t[0] == "=":
        return True
    if t[0] == "@" and "(" in t:
        return True
    if t[0] in "+-" and len(t) > 1 and t[1].isalpha():
        return True
    return False


def clean_text(value) -> str | None:
    """Strip a cell to text; None if empty, a nil-marker, or a stray formula."""
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in NIL_VALUES:
        return None
    if looks_like_formula(text):
        return None
    return text or None


def clean_phone(value) -> str | None:
    """Phone as a string, dropping any trailing '.0' from spreadsheet exports."""
    text = clean_text(value)
    if text is None:
        return None
    if re.fullmatch(r"\d+\.0", text):
        text = text[:-2]
    return text


def valid_email(value) -> str | None:
    """Lowercased email if it looks valid, else None (flagged)."""
    text = clean_text(value)
    if text is None:
        return None
    text = text.lower()
    return text if EMAIL_RE.match(text) else None


def to_bool(value) -> bool:
    """TRUE/Yes/1 -> True, everything else -> False."""
    if value is None:
        return False
    return str(value).strip().lower() in {"true", "yes", "y", "1"}


# ─── CSV reading ───────────────────────────────────────────────────────────────

def read_csv(path: Path) -> list[list[str]]:
    """Read the CSV, tolerating the non-UTF-8 (cp1252) export encoding."""
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with open(path, encoding=encoding, newline="") as f:
                return list(csv.reader(f))
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"[ERROR] Could not decode {path.name} with any known encoding.")


def build_column_map(header_row) -> dict[str, int]:
    """Map output key -> column index based on the header row."""
    col_map: dict[str, int] = {}
    for idx, header in enumerate(header_row):
        key = HEADER_TO_KEY.get(normalize_header(header))
        if key and key not in col_map:
            col_map[key] = idx
    return col_map


def cell(row, col_map, key):
    """Raw cell value for an output key, or None if that column is absent."""
    idx = col_map.get(key)
    if idx is None or idx >= len(row):
        return None
    return row[idx]


# ─── File discovery ────────────────────────────────────────────────────────────

def autodetect_csv() -> Path:
    here = Path(__file__).resolve().parent
    csvs = sorted(here.glob("*.csv"))
    if not csvs:
        raise SystemExit("[ERROR] No .csv file found in this folder. Pass one explicitly.")
    if len(csvs) > 1:
        listing = "\n".join(f"  - {p.name}" for p in csvs)
        raise SystemExit(f"[ERROR] Multiple .csv files found - pass the one you want:\n{listing}")
    return csvs[0]


def confirm_overwrite(path: Path, force: bool) -> bool:
    """Return True if it's OK to (over)write `path`."""
    if not path.exists() or force:
        return True
    answer = input(f"\n'{path.name}' already exists. Overwrite it? [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


# ─── Core extraction ───────────────────────────────────────────────────────────

def extract(rows: list[list[str]]):
    if not rows:
        raise SystemExit("[ERROR] CSV is empty.")

    col_map = build_column_map(rows[0])
    if "Full Name" not in col_map:
        raise SystemExit(
            "[ERROR] Could not find a 'Full Name' column.\n"
            f"        Headers seen: {[normalize_header(h) for h in rows[0]]}"
        )

    participants = []
    flagged_email = []
    flagged_discord = []
    needs_fix = []
    skipped_blank = 0

    for line_no, row in enumerate(rows[1:], start=2):
        raw_name = cell(row, col_map, "Full Name")

        # A formula leaked into the Name cell. Don't emit a participant with a
        # broken name — report it (with identifying info) so the source sheet
        # can be corrected and re-run.
        if looks_like_formula(raw_name):
            needs_fix.append({
                "line":     line_no,
                "bad_name": str(raw_name).strip()[:50],
                "team":     clean_text(cell(row, col_map, "Team Name")),
                "email":    clean_text(cell(row, col_map, "Email")),
                "telegram": clean_text(cell(row, col_map, "Telegram")),
                "discord":  clean_text(cell(row, col_map, "Discord")),
            })
            continue

        name = clean_text(raw_name)
        if not name:
            skipped_blank += 1
            continue

        entry = {key: clean_text(cell(row, col_map, key)) for key in OUTPUT_KEYS}
        entry["Full Name"] = name
        entry["Email"] = valid_email(cell(row, col_map, "Email"))
        entry["Discord"] = clean_text(cell(row, col_map, "Discord"))
        entry["Phone"] = clean_phone(cell(row, col_map, "Phone"))
        for key in BOOLEAN_KEYS:
            entry[key] = to_bool(cell(row, col_map, key))

        if entry["Email"] is None:
            flagged_email.append(name)
        if entry["Discord"] is None:
            flagged_discord.append(name)

        participants.append(entry)

    return participants, flagged_email, flagged_discord, skipped_blank, needs_fix, col_map


# ─── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = ArgumentParser(description="Convert the compiled registration CSV into output.json.")
    parser.add_argument("csv", nargs="?", help="Path to the CSV (default: the single .csv in this folder).")
    parser.add_argument("--output", default=OUTPUT_FILE, help=f"Output path (default: {OUTPUT_FILE}).")
    parser.add_argument("--force", action="store_true", help="Overwrite the output file without prompting.")
    args = parser.parse_args()

    csv_path = Path(args.csv) if args.csv else autodetect_csv()
    if not csv_path.exists():
        raise SystemExit(f"[ERROR] File not found: {csv_path}")

    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = Path(__file__).resolve().parent / output_path

    if not confirm_overwrite(output_path, args.force):
        print("Aborted - existing output.json left untouched.")
        sys.exit(0)

    rows = read_csv(csv_path)
    participants, flagged_email, flagged_discord, skipped_blank, needs_fix, col_map = extract(rows)

    output_path.write_text(
        json.dumps(participants, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # ── Report ──
    print(f"\nSource   : {csv_path.name}")
    print(f"Columns  : matched {len(col_map)} of {len(OUTPUT_KEYS)} expected fields")
    missing = [k for k in OUTPUT_KEYS if k not in col_map]
    if missing:
        print(f"           (no column for: {', '.join(missing)})")
    print("-" * 56)
    print(f"Participants written : {len(participants)}")
    print(f"Blank rows skipped   : {skipped_blank}")
    print(f"Flagged - no valid email   : {len(flagged_email)}")
    for n in flagged_email:
        print(f"    - {n}")
    print(f"Flagged - no valid discord : {len(flagged_discord)}")
    for n in flagged_discord:
        print(f"    - {n}")
    if needs_fix:
        print("-" * 56)
        print(f"!! EXCLUDED - broken name (formula in source) : {len(needs_fix)}")
        print("   Fix the Full Name in the source sheet, then re-run.")
        for r in needs_fix:
            ident = " / ".join(filter(None, [
                f"team={r['team']}" if r['team'] else "",
                f"email={r['email']}" if r['email'] else "",
                f"tele={r['telegram']}" if r['telegram'] else "",
                f"discord={r['discord']}" if r['discord'] else "",
            ]))
            print(f"    - line {r['line']}: bad name {r['bad_name']!r}  ({ident})")
    print("-" * 56)
    print(f"Wrote {len(participants)} entries -> {output_path}")


if __name__ == "__main__":
    main()
