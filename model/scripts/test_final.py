"""
Test final du pipeline E-Chifa via FastAPI.

Usage:
    cd echifa/model

    python scripts/test_final.py \
        --photo     path/to/selfie.jpg \
        --document  path/to/passeport.jpg \
        --form      path/to/14_form.json \
        --cnas      path/to/14_cnas.json \
        --doc_type  passeport

    # Offline (sans serveur)
    python scripts/test_final.py --photo ... --document ... --form ... --cnas ... --offline
"""

import sys
import json
import base64
import argparse
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def encode_image(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_payload(args) -> dict:
    form = load_json(args.form)
    cnas = load_json(args.cnas)

    return {
        "dossier_id": f"TEST-{int(time.time())}",
        "photo_base64": encode_image(args.photo),
        "document_base64": encode_image(args.document),
        "declared_document_type": args.doc_type,
        "form_data": {
            "nom_latin":          form.get("nom_latin", ""),
            "prenom_latin":       form.get("prenom_latin", ""),
            "nom_arabe":          form.get("nom_arabe", ""),
            "prenom_arabe":       form.get("prenom_arabe", ""),
            "date_naissance":     form.get("date_naissance", ""),
            "numero_identite":    form.get("numero_identite", ""),
            "nationalite":        form.get("nationalite", ""),
            "adresse":            form.get("adresse", ""),
            "numero_affiliation": form.get("numero_affiliation", ""),
        },
        "cnas_data": {
            "nom_latin":          cnas.get("nom_latin", ""),
            "prenom_latin":       cnas.get("prenom_latin", ""),
            "nom_arabe":          cnas.get("nom_arabe", ""),
            "prenom_arabe":       cnas.get("prenom_arabe", ""),
            "date_naissance":     cnas.get("date_naissance", ""),
            "numero_affiliation": cnas.get("numero_affiliation", ""),
            "photo_url":          cnas.get("photo_url", None),
            "statut":             cnas.get("statut", "actif"),
        },
    }


def print_results(response: dict):
    """Affiche les résultats détaillés par stage."""

    SEP = "=" * 65
    SUB = "-" * 65

    print(f"\n{SEP}")
    print(f"  RÉSULTATS DU PIPELINE E-CHIFA")
    print(f"{SEP}")
    print(f"  Dossier    : {response.get('dossier_id')}")
    print(f"  Succès     : {response.get('success')}")
    print(f"  Durée      : {response.get('processing_time_ms', 0):.0f}ms")

    # ── Stage 2: Face Detection ──────────────────────────────────
    print(f"\n{SUB}")
    print(f"  [Stage 2] Détection de visage (selfie)")
    print(f"{SUB}")
    fd = response.get("face_detection", {})
    print(f"  Détecté    : {fd.get('face_detected')}")
    print(f"  Confiance  : {fd.get('confidence', 0):.3f}")
    if fd.get("bbox"):
        print(f"  Bbox       : {fd.get('bbox')}")
    if not fd.get("face_detected"):
        print(f"\n  ⛔ Pipeline terminé : aucun visage détecté")
        return

    # ── Stage 3: Classification ──────────────────────────────────
    print(f"\n{SUB}")
    print(f"  [Stage 3] Classification du document")
    print(f"{SUB}")
    cl = response.get("classification", {})
    print(f"  Type prédit    : {cl.get('predicted_type')}")
    print(f"  Confiance      : {cl.get('confidence', 0):.3f}")
    print(f"  Concordance    : {cl.get('matches_declared')}")

    # ── Stage 5+6: OCR + NER ────────────────────────────────────
    print(f"\n{SUB}")
    print(f"  [Stage 5+6] OCR + NER — Données extraites")
    print(f"{SUB}")
    ext = response.get("extracted_data", {})
    fields = [
        ("nom",             "Nom"),
        ("prenom",          "Prénom"),
        ("date_naissance",  "Date naissance"),
        ("numero_identite", "Numéro"),
        ("nationalite",     "Nationalité"),
        ("sexe",            "Sexe"),
        ("date_expiration", "Date expiration"),
        ("lieu_naissance",  "Lieu naissance"),
    ]
    extracted_count = 0
    for key, label in fields:
        val = ext.get(key)
        icon = "✓" if val else "✗"
        if val:
            extracted_count += 1
        print(f"  {icon} {label:20s}: {val or '—'}")
    print(f"\n  Champs extraits : {extracted_count}/8")

    # ── Stage 8: Face Matching ───────────────────────────────────
    print(f"\n{SUB}")
    print(f"  [Stage 8] Face Matching (ArcFace)")
    print(f"{SUB}")
    face_score = response.get("face_match_score", 0)
    face_match = face_score >= 0.17
    icon = "✓ MATCH" if face_match else "✗ NO MATCH"
    print(f"  Score ArcFace  : {face_score:.3f}")
    print(f"  Seuil          : 0.17")
    print(f"  Résultat       : {icon}")

    # ── Stage 9: Verification ────────────────────────────────────
    print(f"\n{SUB}")
    print(f"  [Stage 9] Vérification d'identité (doc ↔ form ↔ CNAS)")
    print(f"{SUB}")
    verif_score = response.get("verification_score", 0)
    print(f"  Score vérification : {verif_score:.3f}")

    # ── Stage 10: Scoring ────────────────────────────────────────
    print(f"\n{SUB}")
    print(f"  [Stage 10] Score de confiance global")
    print(f"{SUB}")
    global_score = response.get("global_confidence_score", 0)
    decision = response.get("decision_flag", "?")

    print(f"\n  Décomposition du score :")
    print(f"  {'Composante':30s} {'Valeur':>8s} {'Poids':>7s} {'Contribution':>13s}")
    print(f"  {'-'*30} {'-'*8} {'-'*7} {'-'*13}")

    weights = {
        "Face match":          (face_score,                     0.30),
        "Vérification":        (verif_score,                    0.30),
        "Complétude champs":   (extracted_count / 8,            0.15),
        "Qualité document":    (cl.get("confidence", 0),        0.15),
        "Classification":      (cl.get("confidence", 0),        0.10),
    }
    computed_total = 0.0
    for name, (val, w) in weights.items():
        contrib = val * w
        computed_total += contrib
        bar = "█" * int(val * 15)
        print(f"  {name:30s} {val:>7.3f} {w:>6.0%} {contrib:>12.3f}  {bar}")

    print(f"\n  Score global (calculé) : {computed_total:.3f}")
    print(f"  Score global (pipeline): {global_score:.3f}")

    # Decision
    decision_display = {
        "valid":         "✅ VALIDÉE AUTOMATIQUEMENT",
        "rejected":      "❌ REJETÉE AUTOMATIQUEMENT",
        "manual_review": "⏳ EN ATTENTE TRAITEMENT MANUEL",
    }
    print(f"\n  Seuil validation : 0.85")
    print(f"  Seuil rejet      : 0.30")
    print(f"\n  {'='*45}")
    print(f"  DÉCISION : {decision_display.get(decision, decision)}")
    print(f"  {'='*45}")

    # ── Anomalies ────────────────────────────────────────────────
    anomalies = response.get("anomalies", [])
    if anomalies:
        print(f"\n{SUB}")
        print(f"  Anomalies détectées ({len(anomalies)})")
        print(f"{SUB}")
        for a in anomalies:
            sev = a.get("severity", "?")
            icon = "🔴" if sev == "high" else "🟡" if sev == "medium" else "⚪"
            print(f"  {icon} [{sev:6s}] {a.get('field', '?'):20s} : {a.get('message', '')}")
    else:
        print(f"\n  Anomalies : aucune ✓")

    print(f"\n{SEP}\n")


def run_online(args):
    """Envoie la requête au serveur FastAPI."""
    import requests

    url = f"{args.url}/api/v1/verify"
    payload = build_payload(args)

    print(f"Envoi de la requête vers {url}...")
    print(f"  Photo    : {args.photo} ({Path(args.photo).stat().st_size / 1024:.0f} KB)")
    print(f"  Document : {args.document} ({Path(args.document).stat().st_size / 1024:.0f} KB)")
    print(f"  Type     : {args.doc_type}")

    t0 = time.time()
    resp = requests.post(url, json=payload, timeout=120)
    elapsed = (time.time() - t0) * 1000

    print(f"  HTTP {resp.status_code} — {elapsed:.0f}ms\n")

    if resp.status_code == 200:
        response = resp.json()
        print_results(response)

        # Sauvegarde JSON brut
        output_file = f"result_{Path(args.document).stem}.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(response, f, indent=2, ensure_ascii=False)
        print(f"  Réponse brute sauvegardée : {output_file}")
    else:
        print(f"ERREUR {resp.status_code}:")
        print(resp.text[:1000])


def run_offline(args):
    """Exécute le pipeline directement sans serveur HTTP."""
    import asyncio
    from app.models.registry import ModelRegistry
    from app.core.pipeline import VerificationPipeline
    from app.api.schemas.requests import (
        VerificationRequest, FormData, CNASData, DocumentType,
    )

    print("Chargement des modèles (30-60s au premier lancement)...")
    registry = ModelRegistry()
    registry.load_all()
    pipeline = VerificationPipeline(registry)
    print("✓ Pipeline prêt\n")

    form = load_json(args.form)
    cnas = load_json(args.cnas)

    doc_type_map = {
        "carte_identite": DocumentType.CARTE_IDENTITE,
        "passeport": DocumentType.PASSEPORT,
        "permis_conduire": DocumentType.PERMIS_CONDUIRE,
    }

    request = VerificationRequest(
        dossier_id=f"TEST-{int(time.time())}",
        photo_base64=encode_image(args.photo),
        document_base64=encode_image(args.document),
        declared_document_type=doc_type_map.get(args.doc_type, DocumentType.PASSEPORT),
        form_data=FormData(
            nom_latin=form.get("nom_latin", ""),
            prenom_latin=form.get("prenom_latin", ""),
            nom_arabe=form.get("nom_arabe", ""),
            prenom_arabe=form.get("prenom_arabe", ""),
            date_naissance=form.get("date_naissance", ""),
            numero_identite=form.get("numero_identite", ""),
            nationalite=form.get("nationalite", ""),
            adresse=form.get("adresse", ""),
            numero_affiliation=form.get("numero_affiliation", ""),
        ),
        cnas_data=CNASData(
            nom_latin=cnas.get("nom_latin", ""),
            prenom_latin=cnas.get("prenom_latin", ""),
            nom_arabe=cnas.get("nom_arabe", ""),
            prenom_arabe=cnas.get("prenom_arabe", ""),
            date_naissance=cnas.get("date_naissance", ""),
            numero_affiliation=cnas.get("numero_affiliation", ""),
            photo_url=cnas.get("photo_url"),
            statut=cnas.get("statut", "actif"),
        ),
    )

    print(f"Traitement : {args.photo} + {args.document}")
    response = asyncio.run(pipeline.run(request))
    print_results(response.model_dump())


def main():
    parser = argparse.ArgumentParser(description="Test final du pipeline E-Chifa")
    parser.add_argument("--photo",    required=True, help="Photo selfie de l'assuré")
    parser.add_argument("--document", required=True, help="Document d'identité")
    parser.add_argument("--form",     required=True, help="Fichier JSON form_data")
    parser.add_argument("--cnas",     required=True, help="Fichier JSON cnas_data")
    parser.add_argument("--doc_type", default="passeport",
                        choices=["carte_identite", "passeport", "permis_conduire"])
    parser.add_argument("--offline",  action="store_true",
                        help="Exécuter sans serveur HTTP")
    parser.add_argument("--url",      default="http://localhost:8000",
                        help="URL du serveur FastAPI")
    args = parser.parse_args()

    for path in [args.photo, args.document, args.form, args.cnas]:
        if not Path(path).exists():
            print(f"❌ Fichier introuvable : {path}")
            sys.exit(1)

    if args.offline:
        run_offline(args)
    else:
        run_online(args)


if __name__ == "__main__":
    main()
