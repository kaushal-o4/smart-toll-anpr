"""Offline evaluation of the plate-recognition stage (for the project report).

Two ways to run it::

    # 1. Real data: folder of plate (or vehicle) images + labels.csv (filename,plate)
    python -m ai_module.evaluate --images data/plates --labels data/plates/labels.csv

    # 2. Simulation: synthetic noisy OCR strings -> measures the cleanup/validator
    python -m ai_module.evaluate --simulate 1000

Metrics
-------
* **Exact-match accuracy** - % of plates where the final normalised text equals
  the ground truth exactly (what matters for billing the right vehicle).
* **Character accuracy**   - 1 - (Levenshtein edit distance / label length),
  averaged; gives partial credit and shows how close the OCR is.
* **Valid-format rate**    - % of predictions passing the Indian plate regex.
* **Avg latency (ms)**     - mean processing time per image.

For real images EasyOCR (yolov8 mode) is required; reported metrics are shown
both *raw* (OCR output only cleaned) and *corrected* (after positional OCR
confusion fixes), demonstrating the value of the validator.
"""

from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys
import time
from typing import Dict, List, Optional, Tuple

from .plate_validator import clean_plate, is_valid_plate, normalize_plate


def levenshtein(a: str, b: str) -> int:
    """Classic dynamic-programming edit distance (insert / delete / substitute = 1)."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def char_accuracy(pred: str, truth: str) -> float:
    """Character-level accuracy in [0, 1]."""
    if not truth:
        return 1.0 if not pred else 0.0
    return max(0.0, 1.0 - levenshtein(pred, truth) / len(truth))


def compute_metrics(pairs: List[Tuple[str, str]], latencies_ms: List[float]) -> Dict[str, float]:
    """``pairs`` = [(prediction, ground_truth)] -> metrics dict."""
    n = len(pairs) or 1
    return {
        "samples": len(pairs),
        "exact_match_acc": round(100.0 * sum(p == t for p, t in pairs) / n, 2),
        "char_acc": round(100.0 * sum(char_accuracy(p, t) for p, t in pairs) / n, 2),
        "valid_format_rate": round(100.0 * sum(is_valid_plate(p) for p, _ in pairs) / n, 2),
        "avg_latency_ms": round(statistics.mean(latencies_ms), 3) if latencies_ms else 0.0,
    }


def format_table(rows: Dict[str, Dict[str, float]]) -> str:
    """Render ``{stage: metrics}`` as a Markdown table (paste straight into the report)."""
    cols = ["samples", "exact_match_acc", "char_acc", "valid_format_rate", "avg_latency_ms"]
    head = "| Stage | Samples | Exact match (%) | Char acc (%) | Valid format (%) | Avg latency (ms) |"
    sep = "|---|---:|---:|---:|---:|---:|"
    lines = [head, sep]
    for name, m in rows.items():
        lines.append("| " + name + " | " + " | ".join(str(m[c]) for c in cols) + " |")
    return "\n".join(lines)


def evaluate_simulation(n: int = 1000, seed: int = 42, noise_rate: float = 0.5) -> Dict[str, Dict[str, float]]:
    """Generate ``n`` ground-truth plates, corrupt some like an OCR engine, and score the cleanup."""
    from .simulator import TrafficSimulator

    sim = TrafficSimulator(seed=seed, include_images=False)
    raw_pairs, fixed_pairs, raw_lat, fixed_lat = [], [], [], []
    for _ in range(n):
        truth = sim.random_plate()
        noisy = sim.add_ocr_noise(truth) if sim.rng.random() < noise_rate else truth
        t0 = time.perf_counter()
        raw = clean_plate(noisy)
        raw_lat.append((time.perf_counter() - t0) * 1000)
        t0 = time.perf_counter()
        fixed = normalize_plate(noisy)
        fixed_lat.append((time.perf_counter() - t0) * 1000)
        raw_pairs.append((raw, truth))
        fixed_pairs.append((fixed, truth))
    return {
        "OCR text (cleaned only)": compute_metrics(raw_pairs, raw_lat),
        "After positional correction": compute_metrics(fixed_pairs, fixed_lat),
    }


def evaluate_images(images_dir: str, labels_csv: str, full_vehicle: bool = False) -> Dict[str, Dict[str, float]]:
    """Run EasyOCR (and plate localisation if ``full_vehicle``) on labelled images."""
    import cv2

    from .config import AIConfig
    from .plate_detector import PlateDetector
    from .plate_reader import PlateReader

    cfg = AIConfig()
    reader = PlateReader(cfg).load()
    pdet = PlateDetector(cfg) if full_vehicle else None
    raw_pairs, fixed_pairs, lat = [], [], []
    with open(labels_csv, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.reader(fh) if r and not r[0].lower().startswith("file")]
    for fname, label in rows:
        img = cv2.imread(os.path.join(images_dir, fname))
        if img is None:
            print(f"skip unreadable {fname}", file=sys.stderr)
            continue
        t0 = time.perf_counter()
        target = img
        if pdet is not None:
            found = pdet.detect(img)
            if found:
                (x1, y1, x2, y2), _ = found
                target = img[y1:y2, x1:x2]
        text, _ = reader.read(target)
        lat.append((time.perf_counter() - t0) * 1000)
        truth = clean_plate(label)
        raw_pairs.append((clean_plate(text), truth))
        fixed_pairs.append((normalize_plate(text), truth))
    return {
        "EasyOCR raw": compute_metrics(raw_pairs, lat),
        "EasyOCR + validator": compute_metrics(fixed_pairs, lat),
    }


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="python -m ai_module.evaluate", description=__doc__.split("\n")[0])
    p.add_argument("--images", help="folder with plate/vehicle images")
    p.add_argument("--labels", help="CSV with columns filename,plate")
    p.add_argument("--full-vehicle", action="store_true", help="images are vehicle crops: localise the plate first")
    p.add_argument("--simulate", type=int, default=0, help="evaluate N synthetic noisy plates instead")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", help="optional path to save the Markdown table")
    args = p.parse_args(argv)

    if args.images and args.labels:
        rows = evaluate_images(args.images, args.labels, args.full_vehicle)
    else:
        rows = evaluate_simulation(args.simulate or 1000, args.seed)
    table = format_table(rows)
    print(table)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(table + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
