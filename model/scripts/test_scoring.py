"""
Test script for Confidence Scoring (Stage 10).

Usage:
    cd echifa/model
    python scripts/test_scoring.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.scoring import ConfidenceScorer


def main():
    scorer = ConfidenceScorer()

    tests = [
        {
            "name": "Dossier parfait — validation automatique",
            "params": {
                "face_match_score": 0.95,
                "verification_score": 0.98,
                "classification_confidence": 0.97,
                "ocr_field_count": 10,
                "ocr_total_fields": 11,
                "anomalies": [],
            },
        },
        {
            "name": "Dossier correct avec petites erreurs OCR",
            "params": {
                "face_match_score": 0.88,
                "verification_score": 0.82,
                "classification_confidence": 0.91,
                "ocr_field_count": 8,
                "ocr_total_fields": 11,
                "anomalies": [
                    {"field": "prenom", "severity": "low", "status": "close_match"},
                ],
            },
        },
        {
            "name": "Visage non concordant — fraude potentielle",
            "params": {
                "face_match_score": 0.12,
                "verification_score": 0.90,
                "classification_confidence": 0.95,
                "ocr_field_count": 9,
                "ocr_total_fields": 11,
                "anomalies": [
                    {"field": "face_match", "severity": "high", "status": "mismatch"},
                ],
            },
        },
        {
            "name": "Données incohérentes — nom/date différents",
            "params": {
                "face_match_score": 0.85,
                "verification_score": 0.35,
                "classification_confidence": 0.92,
                "ocr_field_count": 7,
                "ocr_total_fields": 11,
                "anomalies": [
                    {"field": "nom", "severity": "high", "status": "mismatch"},
                    {"field": "date_naissance", "severity": "high", "status": "mismatch"},
                ],
            },
        },
        {
            "name": "Document illisible — extraction partielle",
            "params": {
                "face_match_score": 0.90,
                "verification_score": 0.40,
                "classification_confidence": 0.60,
                "ocr_field_count": 3,
                "ocr_total_fields": 11,
                "anomalies": [
                    {"field": "document_quality", "severity": "medium", "status": "low_quality"},
                ],
            },
        },
        {
            "name": "Pas de visage détecté sur le document",
            "params": {
                "face_match_score": None,
                "verification_score": 0.85,
                "classification_confidence": 0.88,
                "ocr_field_count": 8,
                "ocr_total_fields": 11,
                "anomalies": [
                    {"field": "document_face", "severity": "high", "status": "not_detected"},
                ],
                "face_detected_on_document": False,
            },
        },
        {
            "name": "Dossier catastrophique — rejet automatique",
            "params": {
                "face_match_score": 0.05,
                "verification_score": 0.15,
                "classification_confidence": 0.40,
                "ocr_field_count": 2,
                "ocr_total_fields": 11,
                "anomalies": [
                    {"field": "face_match", "severity": "high", "status": "mismatch"},
                    {"field": "nom", "severity": "high", "status": "mismatch"},
                    {"field": "document_type", "severity": "high", "status": "low_confidence"},
                ],
            },
        },
    ]

    for test in tests:
        print(f"\n{'='*60}")
        print(f"  {test['name']}")
        print(f"{'='*60}")

        result = scorer.compute(**test["params"])

        # Decision with color
        decision_display = {
            "validee_automatiquement": "✓ VALIDÉE AUTOMATIQUEMENT",
            "rejetee_automatiquement": "✗ REJETÉE AUTOMATIQUEMENT",
            "en_attente_traitement_manuel": "⏳ EN ATTENTE DE TRAITEMENT MANUEL",
        }

        print(f"\n  Score global:  {result.global_score:.3f}")
        print(f"  Décision:      {decision_display.get(result.decision, result.decision)}")
        print(f"  Anomalies:     {result.anomaly_count} ({result.critical_anomaly_count} critiques)")

        print(f"\n  Composantes:")
        for comp, score in result.components.items():
            weight = scorer.WEIGHTS.get(comp, 0)
            contribution = score * weight
            bar = '█' * int(score * 20)
            print(f"    {comp:25s}: {score:.2f} × {weight:.0%} = {contribution:.3f}  {bar}")


if __name__ == "__main__":
    main()
