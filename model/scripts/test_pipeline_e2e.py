"""
End-to-end pipeline test — sends real images to the FastAPI service.

Usage:
    # First, start the server in one terminal:
    cd echifa/model
    uvicorn app.main:app --host 0.0.0.0 --port 8000

    # Then, in another terminal:
    cd echifa/model

    # Basic test (photo + document)
    python scripts/test_pipeline_e2e.py --photo selfie.jpg --document passeport.jpg

    # Full test with all data
    python scripts/test_pipeline_e2e.py \
        --photo selfie.jpg \
        --document carte_identite.jpg \
        --doc_type carte_identite \
        --nom BENALI \
        --prenom Ahmed \
        --date_naissance 1990-05-15 \
        --numero 123456789

    # Test without server (offline mode — runs pipeline directly)
    python scripts/test_pipeline_e2e.py --photo selfie.jpg --document passeport.jpg --offline
"""

import sys
import json
import base64
import argparse
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")


def encode_image(image_path: str) -> str:
    """Read an image file and return its base64 encoding."""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def build_request(args) -> dict:
    """Build the verification request payload."""
    return {
        "dossier_id": f"TEST-{int(time.time())}",
        "photo_base64": encode_image(args.photo),
        "document_base64": encode_image(args.document),
        "declared_document_type": args.doc_type,
        "form_data": {
            "nom_latin": args.nom,
            "prenom_latin": args.prenom,
            "nom_arabe": args.nom_arabe,
            "prenom_arabe": args.prenom_arabe,
            "date_naissance": args.date_naissance,
            "numero_identite": args.numero,
            "nationalite": args.nationalite,
            "adresse": "",
            "numero_affiliation": args.affiliation,
        },
        "cnas_data": {
            "nom_latin": args.nom,
            "prenom_latin": args.prenom,
            "nom_arabe": args.nom_arabe,
            "prenom_arabe": args.prenom_arabe,
            "date_naissance": args.date_naissance,
            "numero_affiliation": args.affiliation,
            "photo_url": None,
            "statut": "actif",
        },
    }


def print_response(response: dict):
    """Pretty-print the verification response."""
    print(f"\n{'='*60}")
    print(f"  PIPELINE RESULT")
    print(f"{'='*60}")

    print(f"\n  Dossier:    {response.get('dossier_id', '?')}")
    print(f"  Success:    {response.get('success', False)}")
    print(f"  Time:       {response.get('processing_time_ms', 0):.0f}ms")

    # Decision
    decision = response.get("decision_flag", "?")
    score = response.get("global_confidence_score", 0)
    decision_icons = {
        "valid": "✓ VALIDÉE AUTOMATIQUEMENT",
        "rejected": "✗ REJETÉE AUTOMATIQUEMENT",
        "manual_review": "⏳ EN ATTENTE TRAITEMENT MANUEL",
    }
    print(f"\n  Score:      {score:.3f}")
    print(f"  Décision:   {decision_icons.get(decision, decision)}")

    # Face detection
    face = response.get("face_detection", {})
    print(f"\n  Face Detection:")
    print(f"    Detected:   {face.get('face_detected', False)}")
    print(f"    Confidence: {face.get('confidence', 0):.3f}")

    # Classification
    cls = response.get("classification", {})
    print(f"\n  Classification:")
    print(f"    Type:       {cls.get('predicted_type', '?')}")
    print(f"    Confidence: {cls.get('confidence', 0):.3f}")
    print(f"    Match:      {cls.get('matches_declared', False)}")

    # Extracted data
    ext = response.get("extracted_data", {})
    print(f"\n  Extracted Data:")
    for field, value in ext.items():
        if value:
            print(f"    {field:20s}: {value}")

    # Scores
    print(f"\n  Scores:")
    print(f"    Face match:     {response.get('face_match_score', 0):.3f}")
    print(f"    Verification:   {response.get('verification_score', 0):.3f}")
    print(f"    Global:         {response.get('global_confidence_score', 0):.3f}")

    # Anomalies
    anomalies = response.get("anomalies", [])
    if anomalies:
        print(f"\n  Anomalies ({len(anomalies)}):")
        for a in anomalies:
            sev = a.get("severity", "?")
            icon = "🔴" if sev == "high" else "🟡" if sev == "medium" else "⚪"
            print(f"    {icon} [{sev:6s}] {a.get('field', '?')}: {a.get('message', '')}")
    else:
        print(f"\n  Anomalies: aucune ✓")


def test_online(args):
    """Send request to running FastAPI server."""
    import requests as http_requests

    url = f"{args.url}/api/v1/verify"
    payload = build_request(args)

    print(f"Sending request to {url}...")
    print(f"  Photo:    {args.photo} ({Path(args.photo).stat().st_size / 1024:.0f} KB)")
    print(f"  Document: {args.document} ({Path(args.document).stat().st_size / 1024:.0f} KB)")

    t0 = time.time()
    resp = http_requests.post(url, json=payload, timeout=120)
    elapsed = (time.time() - t0) * 1000

    print(f"  HTTP Status: {resp.status_code} ({elapsed:.0f}ms total)")

    if resp.status_code == 200:
        response = resp.json()
        print_response(response)

        # Save raw response
        output_file = f"test_result_{int(time.time())}.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(response, f, indent=2, ensure_ascii=False)
        print(f"\n  Raw response saved to: {output_file}")
    else:
        print(f"\n  ERROR: {resp.status_code}")
        print(f"  {resp.text[:500]}")


def test_offline(args):
    """Run pipeline directly without HTTP server."""
    import asyncio
    from app.models.registry import ModelRegistry
    from app.core.pipeline import VerificationPipeline
    from app.api.schemas.requests import (
        VerificationRequest, FormData, CNASData, DocumentType,
    )

    print("Loading models (this takes 30-60 seconds on first run)...")
    registry = ModelRegistry()
    asyncio.run(registry.load_all())
    pipeline = VerificationPipeline(registry)
    print("✓ Pipeline ready\n")

    # Build request object
    doc_type_map = {
        "carte_identite": DocumentType.CARTE_IDENTITE,
        "passeport": DocumentType.PASSEPORT,
        "permis_conduire": DocumentType.PERMIS_CONDUIRE,
    }

    request = VerificationRequest(
        dossier_id=f"TEST-{int(time.time())}",
        photo_base64=encode_image(args.photo),
        document_base64=encode_image(args.document),
        declared_document_type=doc_type_map.get(args.doc_type, DocumentType.CARTE_IDENTITE),
        form_data=FormData(
            nom_latin=args.nom,
            prenom_latin=args.prenom,
            nom_arabe=args.nom_arabe,
            prenom_arabe=args.prenom_arabe,
            date_naissance=args.date_naissance,
            numero_identite=args.numero,
            nationalite=args.nationalite,
            adresse="",
            numero_affiliation=args.affiliation,
        ),
        cnas_data=CNASData(
            nom_latin=args.nom,
            prenom_latin=args.prenom,
            nom_arabe=args.nom_arabe,
            prenom_arabe=args.prenom_arabe,
            date_naissance=args.date_naissance,
            numero_affiliation=args.affiliation,
            photo_url=None,
            statut="actif",
        ),
    )

    print(f"Running pipeline on {args.photo} + {args.document}...")
    response = asyncio.run(pipeline.run(request))
    print_response(response.model_dump())


def main():
    parser = argparse.ArgumentParser(description="Test the full verification pipeline")

    # Required
    parser.add_argument("--photo", type=str, required=True, help="Path to selfie photo")
    parser.add_argument("--document", type=str, required=True, help="Path to identity document")

    # Document type
    parser.add_argument("--doc_type", type=str, default="passeport",
                        choices=["carte_identite", "passeport", "permis_conduire"],
                        help="Declared document type")

    # Form data (simulated)
    parser.add_argument("--nom", type=str, default="SPECIMEN", help="Nom de famille")
    parser.add_argument("--prenom", type=str, default="SPECIMEN", help="Prénom")
    parser.add_argument("--nom_arabe", type=str, default="عينة", help="Nom en arabe")
    parser.add_argument("--prenom_arabe", type=str, default="عينة", help="Prénom en arabe")
    parser.add_argument("--date_naissance", type=str, default="1990-01-01", help="Date de naissance")
    parser.add_argument("--numero", type=str, default="000000000", help="Numéro du document")
    parser.add_argument("--nationalite", type=str, default="Algérienne", help="Nationalité")
    parser.add_argument("--affiliation", type=str, default="AFF-000000", help="Numéro affiliation CNAS")

    # Mode
    parser.add_argument("--offline", action="store_true",
                        help="Run pipeline directly without HTTP server")
    parser.add_argument("--url", type=str, default="http://localhost:8000",
                        help="FastAPI server URL (online mode)")

    args = parser.parse_args()

    # Validate files exist
    if not Path(args.photo).exists():
        print(f"❌ Photo not found: {args.photo}")
        sys.exit(1)
    if not Path(args.document).exists():
        print(f"❌ Document not found: {args.document}")
        sys.exit(1)

    if args.offline:
        test_offline(args)
    else:
        test_online(args)


if __name__ == "__main__":
    main()
