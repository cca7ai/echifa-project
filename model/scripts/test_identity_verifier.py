"""
Test script for Identity Verification (Stage 9).

Usage:
    cd echifa/model
    python scripts/test_identity_verifier.py
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.identity_verifier import IdentityVerifier


def main():
    verifier = IdentityVerifier()

    # ================================================================
    # TEST 1: Perfect match (all fields identical)
    # ================================================================
    print(f"\n{'='*60}")
    print(f"  TEST 1: Perfect match")
    print(f"{'='*60}")

    extracted = {
        "nom": "BENALI",
        "prenom": "Ahmed",
        "date_naissance": "15/05/1990",
        "numero_identite": "123456789",
        "nationalite": "Algérienne",
        "sexe": "M",
        "lieu_naissance": "Alger",
    }
    form_data = {
        "nom": "BENALI",
        "prenom": "Ahmed",
        "date_naissance": "15/05/1990",
        "numero_identite": "123456789",
        "nationalite": "Algérienne",
        "sexe": "M",
    }

    result = verifier.verify(extracted, form_data)
    print_result(result)

    # ================================================================
    # TEST 2: Minor OCR errors (close match)
    # ================================================================
    print(f"\n{'='*60}")
    print(f"  TEST 2: Minor OCR errors")
    print(f"{'='*60}")

    extracted_ocr = {
        "nom": "BENALl",          # l instead of I (OCR error)
        "prenom": "Ahrned",        # rn instead of m
        "date_naissance": "15/05/1990",
        "numero_identite": "1234567B9",  # B instead of 8
        "nationalite": "Algérienne",
        "sexe": "M",
    }

    result = verifier.verify(extracted_ocr, form_data)
    print_result(result)

    # ================================================================
    # TEST 3: Suspicious mismatch (possible fraud)
    # ================================================================
    print(f"\n{'='*60}")
    print(f"  TEST 3: Suspicious mismatch")
    print(f"{'='*60}")

    extracted_fraud = {
        "nom": "KHELIFI",           # Different name
        "prenom": "Karim",           # Different first name
        "date_naissance": "22/08/1985",  # Different date
        "numero_identite": "987654321",  # Different number
        "sexe": "M",
    }

    result = verifier.verify(extracted_fraud, form_data)
    print_result(result)

    # ================================================================
    # TEST 4: Three-way comparison (with CNAS data)
    # ================================================================
    print(f"\n{'='*60}")
    print(f"  TEST 4: Three-way (document + form + CNAS)")
    print(f"{'='*60}")

    cnas_data = {
        "nom": "BENALI",
        "prenom": "Ahmed",
        "date_naissance": "15/05/1990",
        "numero_identite": "123456789",
        "nationalite": "Algérienne",
        "sexe": "M",
        "adresse": "12 Rue Didouche Mourad, Alger",
    }

    result = verifier.verify(extracted, form_data, cnas_data)
    print_result(result)

    # ================================================================
    # TEST 5: Missing fields
    # ================================================================
    print(f"\n{'='*60}")
    print(f"  TEST 5: Missing fields in extraction")
    print(f"{'='*60}")

    extracted_partial = {
        "nom": "BENALI",
        "date_naissance": "15/05/1990",
    }

    result = verifier.verify(extracted_partial, form_data)
    print_result(result)

    # ================================================================
    # TEST 6: Date format differences
    # ================================================================
    print(f"\n{'='*60}")
    print(f"  TEST 6: Date format differences")
    print(f"{'='*60}")

    extracted_dates = {
        "nom": "BENALI",
        "prenom": "Ahmed",
        "date_naissance": "15-05-1990",    # Dash separator
        "numero_identite": "123456789",
        "sexe": "M",
    }

    result = verifier.verify(extracted_dates, form_data)
    print_result(result)


def print_result(result):
    """Pretty-print a VerificationResult."""
    print(f"\n  Overall score: {result.score:.2f}")
    print(f"  Doc vs Form:   {result.doc_vs_form_score:.2f}")
    if result.doc_vs_cnas_score is not None:
        print(f"  Doc vs CNAS:   {result.doc_vs_cnas_score:.2f}")
    if result.form_vs_cnas_score is not None:
        print(f"  Form vs CNAS:  {result.form_vs_cnas_score:.2f}")

    print(f"  Anomalies:     {len(result.anomalies)}")

    if result.comparisons:
        print(f"\n  {'Field':20s} {'Source':25s} {'Value A':20s} {'Value B':20s} {'Score':>6s} {'Status'}")
        print(f"  {'-'*20} {'-'*25} {'-'*20} {'-'*20} {'-'*6} {'-'*12}")
        for c in result.comparisons:
            source = f"{c['source_a']} vs {c['source_b']}"
            val_a = str(c['value_a'] or '—')[:18]
            val_b = str(c['value_b'] or '—')[:18]
            icon = '✓' if c['status'] == 'match' else '~' if c['status'] == 'close_match' else '✗'
            print(f"  {c['field']:20s} {source:25s} {val_a:20s} {val_b:20s} {c['score']:>5.2f} {icon} {c['status']}")

    if result.anomalies:
        print(f"\n  Anomalies détectées:")
        for a in result.anomalies:
            print(f"    [{a['severity']:6s}] {a.get('message', a['status'])}")


if __name__ == "__main__":
    main()
