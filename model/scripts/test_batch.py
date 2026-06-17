"""
Batch test — runs the pipeline on samples 1 to 15.

Usage:
    cd echifa/model
    python scripts/test_batch.py
    python scripts/test_batch.py --start 1 --end 15
    python scripts/test_batch.py --offline
"""

import sys
import subprocess
import argparse
import json
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main():
    parser = argparse.ArgumentParser(description="Batch test pipeline on samples 1-15")
    parser.add_argument("--start",   type=int, default=1,  help="First sample index")
    parser.add_argument("--end",     type=int, default=15, help="Last sample index")
    parser.add_argument("--offline", action="store_true",  help="Run without HTTP server")
    parser.add_argument("--url",     default="http://localhost:8000")
    parser.add_argument(
        "--base",
        default=r".\data\synthetic_passports",
        help="Base path to the synthetic_passports folder"
    )
    args = parser.parse_args()

    base = Path(args.base)
    results = []

    print(f"\n{'='*65}")
    print(f"  BATCH TEST — samples {args.start} to {args.end}")
    print(f"  Base: {base}")
    print(f"  Mode: {'offline' if args.offline else 'online'}")
    print(f"{'='*65}\n")

    for i in range(args.start, args.end + 1):
        photo    = base / "faces"  / f"{i}_face.jpg"
        # Find document: {i}.png or {i}.jpg
        document = None
        for ext in ['.png', '.jpg', '.jpeg']:
            candidate = base / "files" / f"{i}{ext}"
            if candidate.exists():
                document = candidate
                break
        form     = base / "data"   / f"{i}_form.json"
        cnas     = base / "data"   / f"{i}_cnas.json"

        # Check all files exist
        missing = []
        if not photo.exists():   missing.append(photo)
        if document is None:     missing.append(Path(f"{i}.png/.jpg (not found)"))
        if not form.exists():    missing.append(form)
        if not cnas.exists():    missing.append(cnas)
        if missing:
            print(f"  [{i:02d}] ⚠ Skipped — missing: {[p.name for p in missing]}")
            results.append({"sample": i, "status": "skipped", "missing": [str(p) for p in missing]})
            continue

        print(f"  [{i:02d}] Processing {document.name}...")

        cmd = [
            sys.executable, str(Path(__file__).parent / "test_final.py"),
            "--photo",    str(photo),
            "--document", str(document),
            "--form",     str(form),
            "--cnas",     str(cnas),
            "--doc_type", "passeport",
        ]
        if args.offline:
            cmd.append("--offline")
        else:
            cmd += ["--url", args.url]

        t0 = time.time()
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        elapsed = (time.time() - t0) * 1000

        output = proc.stdout

        # Parse key values from output
        def extract(line_prefix):
            if not output:
                return "?"
            for line in output.splitlines():
                if line_prefix in line:
                    parts = line.split(":")
                    return parts[-1].strip() if len(parts) >= 2 else "?"
            return "?"

        decision_raw = extract("DÉCISION")
        global_score = extract("Score global (pipeline)")
        face_score   = extract("Score ArcFace")
        verif_score  = extract("Score vérification")
        extracted    = extract("Champs extraits")

        # Decision icon
        if "VALIDÉE" in decision_raw:
            icon = "✅"
            decision = "validee"
        elif "REJETÉE" in decision_raw:
            icon = "❌"
            decision = "rejetee"
        else:
            icon = "⏳"
            decision = "manuel"

        print(f"       {icon} score={global_score}  face={face_score}  verif={verif_score}  fields={extracted}  ({elapsed:.0f}ms)")

        if proc.returncode != 0 and proc.stderr:
            print(f"       ⚠ stderr: {proc.stderr[:200]}")

        results.append({
            "sample":       i,
            "status":       "ok",
            "decision":     decision,
            "global_score": global_score,
            "face_score":   face_score,
            "verif_score":  verif_score,
            "fields":       extracted,
            "time_ms":      round(elapsed),
        })

    # ── Summary ──────────────────────────────────────────────────
    completed = [r for r in results if r["status"] == "ok"]
    skipped   = [r for r in results if r["status"] == "skipped"]

    validees  = [r for r in completed if r["decision"] == "validee"]
    manuels   = [r for r in completed if r["decision"] == "manuel"]
    rejetees  = [r for r in completed if r["decision"] == "rejetee"]

    print(f"\n{'='*65}")
    print(f"  SUMMARY — {len(completed)} samples processed, {len(skipped)} skipped")
    print(f"{'='*65}")
    print(f"\n  {'Sample':>8s}  {'Decision':>8s}  {'Global':>7s}  {'Face':>7s}  {'Verif':>7s}  {'Fields':>7s}")
    print(f"  {'-'*8}  {'-'*8}  {'-'*7}  {'-'*7}  {'-'*7}  {'-'*7}")
    for r in completed:
        icons = {"validee": "✅", "manuel": "⏳", "rejetee": "❌"}
        print(f"  {r['sample']:>8d}  {icons.get(r['decision'],'?'):>8s}  {r['global_score']:>7s}  "
              f"{r['face_score']:>7s}  {r['verif_score']:>7s}  {r['fields']:>7s}")

    print(f"\n  Décisions:")
    print(f"    ✅ Validées automatiquement : {len(validees)}")
    print(f"    ⏳ En attente manuel        : {len(manuels)}")
    print(f"    ❌ Rejetées automatiquement : {len(rejetees)}")

    # Save summary
    summary_path = Path("batch_results.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n  Résultats sauvegardés : {summary_path}")


if __name__ == "__main__":
    main()