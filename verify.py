"""
Unified Khata verification tool.

Runs khata document extraction + plot layout extraction, matches on plot_number,
and cross-validates boundaries (N/S/E/W) and dimensions between the two sources.

Usage examples:
    # Both images — run full pipeline
    python verify.py --khata data/input/khata.jpg --layout Khata-Digitalisation-main/2D/images/UseThis.png

    # Pre-extracted JSONs (skip re-running OCR)
    python verify.py --khata-json khata_out.json --layout-json plot_adjacency_data.json

    # Khata image + pre-extracted layout JSON
    python verify.py --khata data/input/khata.jpg --layout-json plot_adjacency_data.json

    # Override which plot number to look up (if extraction missed it)
    python verify.py --khata data/input/khata.jpg --layout-json plot_adjacency_data.json --plot-number 5
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Non-interactive matplotlib BEFORE any plot_core import so plt.show() is a no-op
import matplotlib
matplotlib.use("Agg")

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Khata-Digitalisation-main" / "2D"))


# ---------------------------------------------------------------------------
# Normalization helpers
# ---------------------------------------------------------------------------

def _norm_boundary(value) -> tuple:
    """
    Return (canonical, display) for a boundary value.
    "Road" / "ರಸ್ತೆ"  → ("road", "Road")
    "Plot 456" / 456    → (456, 456)
    """
    if value is None:
        return (None, None)
    if isinstance(value, (int, float)):
        return (int(value), int(value))
    s = str(value).strip()
    road_tokens = {"road", "road side", "roadside", "ರಸ್ತೆ", "ರೋಡ್", "street"}
    if s.lower() in road_tokens or any(t in s.lower() for t in road_tokens):
        return ("road", "Road")
    nums = re.findall(r"\d+", s)
    if nums:
        return (int(nums[0]), int(nums[0]))
    return (s.lower(), s)


def _boundaries_match(khata_val, layout_val) -> bool:
    ka, _ = _norm_boundary(khata_val)
    la, _ = _norm_boundary(layout_val)
    return ka is not None and la is not None and ka == la


def _parse_dims(text: str) -> tuple[int | None, int | None]:
    """Parse "12 x 18 ft" → (12, 18). Returns (None, None) if unparseable."""
    if not text:
        return (None, None)
    m = re.search(r"(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)", str(text))
    if m:
        return (round(float(m.group(1))), round(float(m.group(2))))
    return (None, None)


def _plot_number_from_khata(fields: dict) -> int | None:
    """Extract an integer plot number from khata fields."""
    for key in ("plot_number", "site_number"):
        val = fields.get(key)
        if val:
            nums = re.findall(r"\d+", str(val))
            if nums:
                return int(nums[0])
    return None


# ---------------------------------------------------------------------------
# Core comparison
# ---------------------------------------------------------------------------

def compare(khata_fields: dict, plot_data: dict, target_plot_number: int | None = None) -> dict:
    """
    Cross-validate khata_fields (flat dict of field→value strings) against
    plot_data (the dict from plot_adjacency_data.json, keyed by plot number).
    """
    plot_num = target_plot_number or _plot_number_from_khata(khata_fields)
    if plot_num is None:
        return {
            "error": "Could not determine plot number from khata fields.",
            "hint": "Pass --plot-number explicitly, or make sure plot_number/site_number is extracted.",
            "khata_fields": khata_fields,
        }

    layout_plot = plot_data.get(str(plot_num)) or plot_data.get(plot_num)

    result: dict = {
        "plot_number": plot_num,
        "found_in_layout": layout_plot is not None,
        "owner_info": {
            k: khata_fields[k]
            for k in ("owner_name", "father_name", "khata_number", "ward_number",
                      "village", "district", "taluk", "address", "property_use",
                      "survey_number", "hobli", "registration_date")
            if khata_fields.get(k)
        },
    }

    if layout_plot is None:
        result["error"] = f"Plot {plot_num} not found in layout data ({len(plot_data)} plots detected)."
        result["available_plots"] = sorted(int(k) for k in plot_data.keys())
        return result

    # --- Boundary comparison ---
    boundaries: dict = {}
    for direction in ("north", "south", "east", "west"):
        kv = khata_fields.get(direction)
        lv = layout_plot.get("adjacent", {}).get(direction)
        _, kd = _norm_boundary(kv)
        _, ld = _norm_boundary(lv)
        match = _boundaries_match(kv, lv)
        boundaries[direction] = {
            "khata": kd,
            "layout": ld,
            "match": match,
        }

    # --- Dimension comparison ---
    dims: dict = {}
    khata_dim_str = khata_fields.get("dimensions")
    layout_ew = layout_plot.get("dimension", {}).get("east-west")
    layout_ns = layout_plot.get("dimension", {}).get("north-south")

    if khata_dim_str:
        d1, d2 = _parse_dims(khata_dim_str)
        if d1 is not None and d2 is not None:
            # Assign orientation: whichever parsed value is closer to the layout value
            if layout_ew is not None and layout_ns is not None:
                if abs(d1 - layout_ew) + abs(d2 - layout_ns) <= abs(d2 - layout_ew) + abs(d1 - layout_ns):
                    khata_ew, khata_ns = d1, d2
                else:
                    khata_ew, khata_ns = d2, d1
            else:
                khata_ew, khata_ns = d1, d2

            dims["east_west"] = {
                "khata": khata_ew,
                "layout": layout_ew,
                "match": layout_ew is not None and khata_ew == layout_ew,
            }
            dims["north_south"] = {
                "khata": khata_ns,
                "layout": layout_ns,
                "match": layout_ns is not None and khata_ns == layout_ns,
            }
        else:
            dims["raw"] = {"khata": khata_dim_str, "layout_ew": layout_ew, "layout_ns": layout_ns, "match": False}
    elif layout_ew is not None or layout_ns is not None:
        dims["east_west"] = {"khata": None, "layout": layout_ew, "match": False}
        dims["north_south"] = {"khata": None, "layout": layout_ns, "match": False}

    result["verification"] = {"boundaries": boundaries, "dimensions": dims}

    # --- Summary ---
    all_checks = list(boundaries.values()) + [v for v in dims.values() if "match" in v]
    total = len(all_checks)
    matched = sum(1 for c in all_checks if c.get("match"))
    missing = sum(1 for c in all_checks if c.get("khata") is None or c.get("layout") is None)
    mismatched = total - matched - missing

    result["summary"] = {
        "score": f"{matched}/{total}",
        "matched": matched,
        "mismatched": mismatched,
        "missing_data": missing,
    }

    return result


# ---------------------------------------------------------------------------
# Runners
# ---------------------------------------------------------------------------

def _run_khata(image_path: str) -> dict:
    from src.extractor import extract
    print(f"[khata] Extracting fields from {image_path} ...")
    fields_raw = extract(image_path)
    return {k: v.value for k, v in fields_raw.items() if v.value}


def _run_layout(image_path: str) -> dict:
    from plot_core import analyze_plots_with_ocr
    print(f"[layout] Analyzing plot layout from {image_path} ...")
    print("         (EasyOCR initialises on first run — may take ~30 s)")
    return analyze_plots_with_ocr(image_path)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Cross-validate a khata document against a plot layout image."
    )
    src = p.add_argument_group("Khata source (pick one)")
    src_ex = src.add_mutually_exclusive_group(required=True)
    src_ex.add_argument("--khata", metavar="IMAGE", help="Khata document image path")
    src_ex.add_argument("--khata-json", metavar="JSON", help="Pre-extracted khata fields JSON")

    lay = p.add_argument_group("Layout source (pick one)")
    lay.add_argument("--layout", metavar="IMAGE", help="Plot layout image path")
    lay.add_argument("--layout-json", metavar="JSON", help="Pre-extracted plot_adjacency JSON")

    p.add_argument("--plot-number", type=int, metavar="N",
                   help="Plot number to look up (overrides auto-detection)")
    p.add_argument("--output", metavar="FILE", help="Write result JSON to this file")
    return p


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    if not args.layout and not args.layout_json:
        parser.error("Provide --layout or --layout-json")

    # Resolve khata fields
    if args.khata_json:
        with open(args.khata_json) as f:
            khata_fields = json.load(f)
    else:
        khata_fields = _run_khata(args.khata)

    # Resolve layout data
    if args.layout_json:
        with open(args.layout_json) as f:
            plot_data = json.load(f)
    else:
        plot_data = _run_layout(args.layout)

    result = compare(khata_fields, plot_data, target_plot_number=args.plot_number)

    output_str = json.dumps(result, indent=2, ensure_ascii=False)
    print(output_str)

    if args.output:
        Path(args.output).write_text(output_str, encoding="utf-8")
        print(f"\n[saved → {args.output}]", file=sys.stderr)


if __name__ == "__main__":
    main()
