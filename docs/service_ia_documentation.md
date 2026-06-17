# Documentation Technique — Service IA E-Chifa
## Système Intelligent de Vérification d'Identité

**Projet** : E-Chifa — CNAS (Caisse Nationale des Assurances Sociales)  
**Version** : 1.0  
**Technologie principale** : Python 3.10 / FastAPI  
**Auteur** : DMSI — Direction de la Modernisation des Systèmes d'Information

---

## Table des matières

1. [Vue d'ensemble](#1-vue-densemble)
2. [Architecture du service](#2-architecture-du-service)
3. [Environnement de développement](#3-environnement-de-développement)
4. [Datasets utilisés](#4-datasets-utilisés)
5. [Pipeline ML — 10 Stages](#5-pipeline-ml--10-stages)
6. [Formule de scoring et décision](#6-formule-de-scoring-et-décision)
7. [API exposée](#7-api-exposée)
8. [Configuration et paramètres admin](#8-configuration-et-paramètres-admin)
9. [Déploiement](#9-déploiement)
10. [Bibliothèques et dépendances](#10-bibliothèques-et-dépendances)
11. [Limitations v1 et évolutions v2](#11-limitations-v1-et-évolutions-v2)

---

## 1. Vue d'ensemble

Le service IA E-Chifa est un microservice Python indépendant qui automatise la vérification des dossiers de demande de carte e-Chifa. Il est appelé par le backend Spring Boot via une API REST après réception d'un dossier complet.

### Rôle dans l'architecture globale

```
Assuré → Frontend Angular → Backend Spring Boot → Service IA FastAPI
                                    ↑                      ↓
                              Base de données         JSON résultat
                               MongoDB/Redis        (score + décision)
```

### Ce que le service fait

Pour chaque dossier reçu, le service :
1. Vérifie que la photo contient bien un visage
2. Identifie le type du document d'identité
3. Extrait les informations textuelles du document (OCR + NER)
4. Extrait la photo du document et la compare au selfie
5. Croise les données extraites avec celles du formulaire et de la base CNAS
6. Calcule un score de confiance global et retourne une décision

### Décisions possibles

| Décision | Signification |
|---|---|
| `valid` | Dossier validé automatiquement (score ≥ 0.85, aucune anomalie critique) |
| `rejected` | Dossier rejeté automatiquement (score < 0.30 ou mauvaise qualité) |
| `manual_review` | Dossier envoyé en vérification manuelle par un agent CNAS |

---

## 2. Architecture du service

### Structure des fichiers

```
model/
├── app/
│   ├── main.py                    # Point d'entrée FastAPI, lifespan
│   ├── config.py                  # Configuration centralisée (Pydantic Settings)
│   ├── api/
│   │   ├── routes/
│   │   │   └── verification.py    # Route POST /api/v1/verify
│   │   └── schemas/
│   │       ├── requests.py        # VerificationRequest (Pydantic)
│   │       └── responses.py       # VerificationResponse (Pydantic)
│   ├── core/
│   │   ├── pipeline.py            # Orchestrateur des 10 stages
│   │   ├── preprocessing.py       # Stage 1 — prétraitement images
│   │   ├── face_detection.py      # Stage 2 — détection visage selfie
│   │   ├── document_classifier.py # Stage 3 — classification document
│   │   ├── ocr_engine.py          # Stage 5 — extraction texte OCR
│   │   ├── ner_extractor.py       # Stage 6 — extraction champs NER
│   │   ├── face_extraction.py     # Stage 7 — extraction visage document
│   │   ├── face_matching.py       # Stage 8 — comparaison faciale
│   │   ├── identity_verifier.py   # Stage 9 — vérification d'identité
│   │   └── scoring.py             # Stage 10 — score de confiance
│   ├── models/
│   │   └── registry.py            # Chargement et gestion des modèles
│   └── utils/
│       └── image_utils.py         # Décodage base64, utilitaires image
├── weights/
│   ├── best_classifier.pth        # Poids MobileNetV3-Large entraîné
│   └── classifier_config.json     # Configuration du classificateur
├── scripts/
│   ├── test_final.py              # Test end-to-end (un dossier)
│   ├── test_batch.py              # Test batch (N dossiers)
│   └── debug_ocr_local.py         # Diagnostic OCR
└── training/
    └── notebooks/                 # Notebooks Kaggle/Colab d'entraînement
```

### Initialisation au démarrage

Au démarrage du serveur (FastAPI lifespan), le service :
1. Charge le `ModelRegistry` : MTCNN, MobileNetV3, EasyOCR, ArcFace
2. Initialise le `VerificationPipeline` (singleton partagé)
3. Expose les endpoints REST

---

## 3. Environnement de développement

| Outil | Usage |
|---|---|
| **Kaggle Notebooks** (GPU T4/P100) | Entraînement classification, comparaison OCR, évaluation NER |
| **Google Colab** (GPU T4) | Face extraction, face matching (InsightFace nécessitait un environnement propre) |
| **Machine locale** | Pipeline de production, scripts de test, intégration FastAPI |
| **MLflow** | Tracking des expériences d'entraînement (hyperparamètres, métriques, courbes) |
| **Docker** | Conteneurisation du service ML |

---

## 4. Datasets utilisés

### 4.1 Entraînement

| Dataset | Source Kaggle | Usage | Volume |
|---|---|---|---|
| **MIDV-500 filtered** | `cheickahmedcoulibaly/midv500-filtered` | Entraînement classificateur de documents | ~2550 images, 50 types, 10 pays |

**Split MIDV-500** : 80% train / 10% validation / 10% test — split hybride au sein de chaque source pour éviter le data leakage entre frames d'un même clip.

### 4.2 Évaluation et test

| Dataset | Source Kaggle | Usage | Volume |
|---|---|---|---|
| **Synthetic Passports** | `unidpro/synthetic-passports-dataset` | Test OCR + NER + face matching | 15 passeports synthétiques |
| **Passport Annotations** | `cheickahmedcoulibaly/synthetic-passport-annotations` | Ground truth NER (champs textuels) | 17 fichiers JSON annotés manuellement |
| **MIDV-500 Annotations** | `cheickahmedcoulibaly/midv500-annotations-passport` | Évaluation généralisation NER | 15 fichiers JSON annotés manuellement |
| **LFW (Labeled Faces in the Wild)** | `jessicali9530/lfw-dataset` | Paires négatives pour évaluation face matching | ~13 000 images |
| **Passport Faces** | `cheickahmedcoulibaly/passport-faces` | Visages extraits des passeports synthétiques | 15 crops 160×160px |
| **Generated Data** | `cheickahmedcoulibaly/generated-data` | Données form + CNAS simulées | 17 paires JSON |

### 4.3 Données algériennes (test final)

Générées manuellement pour les tests de validation :
- 2 passeports algériens synthétiques
- 1 carte d'identité nationale recto-verso
- 1 permis de conduire recto-verso
- Portraits associés
- Ground truth JSON pour chaque document

### 4.4 Outil d'annotation

Script Python `annotate_documents.py` — affiche chaque image, invite à saisir les champs via terminal (nom, prénom, date, numéro, etc.). Résultats sauvegardés en JSON avec horodatage.

---

## 5. Pipeline ML — 10 Stages

### Vue d'ensemble du pipeline

```
Input (photo + document + form_data + cnas_data)
    │
    ├─► [Stage 1]  Prétraitement images
    ├─► [Stage 2]  Détection visage (selfie) ──────── GATE: no face → STOP
    ├─► [Stage 3]  Classification document
    ├─► [Stage 4]  Vérification cohérence ─────────── GATE: invalid doc → STOP
    ├─► [Stage 5]  OCR (extraction texte)
    ├─► [Stage 6]  NER (extraction champs structurés)
    ├─► [Stage 7]  Extraction visage (document)
    ├─► [Stage 8]  Face Matching (selfie ↔ doc ↔ CNAS)
    ├─► [Stage 9]  Vérification identité (doc ↔ form ↔ CNAS)
    └─► [Stage 10] Confidence Scoring → décision
```

---

### Stage 1 — Prétraitement (`preprocessing.py`)

**Objectif** : préparer les images pour les modèles en améliorant leur qualité et en standardisant leur format.

**Mode photo** (selfie) :
- Redimensionnement
- CLAHE (Contrast Limited Adaptive Histogram Equalization, clipLimit=2.0, tileGridSize=8×8)

**Mode document** :
1. Correction d'orientation (rotation 90° si hauteur > largeur × 1.3)
2. Débruitage NLM (Non-Local Means) — préserve les contours du texte
3. Deskewing par **Transformée de Hough** — détecte les lignes dominantes, corrige l'inclinaison (plus robuste que minAreaRect)
4. Redimensionnement avec padding blanc (ratio préservé, cible 1024×1024)
5. CLAHE
6. **Binarisation adaptative Gaussienne** (blockSize=25, C=10) — gère les éclairages non uniformes
7. Morphologie : fermeture puis ouverture noyau 2×2

**Évaluation de qualité** : variance du Laplacien (netteté), luminosité moyenne, écart-type (contraste) → `QualityReport` avec seuils paramétrables.

**Bibliothèque principale** : OpenCV (`cv2`)

---

### Stage 2 — Détection de visage sur selfie (`face_detection.py`)

**Objectif** : vérifier qu'un visage est présent sur la photo selfie et en extraire le crop.

**Modèles testés** :
- MTCNN (facenet-pytorch)
- YOLO
- OpenCV Haar Cascades

**Modèle retenu : MTCNN**

Justification : fournit les **landmarks faciaux** (5 points : yeux, nez, coins de bouche) utilisés pour l'alignement. Bonne précision sur visages non contraints (selfies de téléphone).

**Configuration production** :
```python
keep_all=True
min_face_size=20
thresholds=[0.9, 0.9, 0.9]
device='cuda' ou 'cpu'
```

**Comportement gate** : visage non détecté → arrêt immédiat du pipeline, retour d'une réponse `success=False` avec `decision_flag="rejected"`. Couvre le motif CNAS n°1 "Absence photo".

**Bibliothèque** : `facenet-pytorch`

---

### Stage 3 — Classification de documents (`document_classifier.py`)

**Objectif** : identifier automatiquement le type du document parmi `carte_identite`, `passeport`, `permis_conduire`.

**Dataset** : MIDV-500 filtré — 50 types de documents de 10 pays, ~2550 images.

**Évolution v1 → v2** :
- v1 (4 classes avec "autre") : F1 = 0.63 — échec dû à classe "autre" non apprennable + overfitting
- v2 (3 classes) : suppression classe "autre" gérée par seuil de confiance, split hybride, early stopping

**Modèles comparés** (v2, 20 epochs, GPU T4 Kaggle, fine-tuning deux phases) :

| Modèle | Accuracy | F1 | Inférence | Taille |
|---|---|---|---|---|
| EfficientNet-B0 | 76.5% | 76.5% | 10.6ms | 15.6MB |
| ResNet-50 | 72.2% | 72.6% | 7.1ms | 90.0MB |
| **MobileNetV3-Large** | **78.3%** | **78.1%** | 8.3ms | 16.2MB ★ |

**Modèle retenu : MobileNetV3-Large**

Fine-tuning deux phases :
- Phase 1 (25% epochs) : tête uniquement gelée
- Phase 2 (75% epochs) : backbone complet avec LR × 0.01

Augmentation : rotation 15°, perspective 0.25, color jitter, random erasing, blur Gaussien.

**Poids sauvegardés** : `weights/best_classifier.pth` + `weights/classifier_config.json`

**Bibliothèques** : `PyTorch`, `timm`

---

### Stage 4 — Vérification de cohérence (`pipeline.py`)

**Objectif** : valider que le document est bien une pièce d'identité reconnue.

**Logique (pas de ML)** :
- Si `confidence < CLASSIFICATION_CONFIDENCE` (seuil admin, défaut 0.85) → pipeline terminé (document invalide : facture, photo aléatoire, etc.)
- Si `declared_type ≠ predicted_type` avec confiance suffisante → anomalie medium, pipeline continue (utilisateur peut avoir sélectionné le mauvais type)

---

### Stage 5 — OCR (`ocr_engine.py`)

**Objectif** : extraire le texte brut du document d'identité.

**Prétraitement spécifique OCR** :
- Upscaling si `max(h,w) < 2000px` (performances meilleures avec caractères ≥ 40px)

**Dataset d'évaluation** : 15 passeports synthétiques annotés (ground truth textuel par champ).

**Moteurs comparés** :

| Moteur | Field Accuracy | Chars extraits | Temps/image |
|---|---|---|---|
| Tesseract (raw) | 76.9% | 1951 | 36 717ms |
| Tesseract (preprocessed) | 76.9% | 508 | 7 000ms |
| **EasyOCR** | **96.8%** | 1066 | 5 255ms ★ |
| PaddleOCR | Non évalué (incompatibilité API v5) | — | — |

**Moteur retenu : EasyOCR**

**Stratégie bilingue** (Arabic incompatible avec French dans EasyOCR) :
- `Reader(['fr', 'en'])` → texte latin
- `Reader(['ar', 'en'])` → texte arabe

Résultats fusionnés. Retourne texte brut + détections avec bounding boxes et position Y (`y_pct`) pour le NER.

**Bibliothèque** : `easyocr`

---

### Stage 6 — NER (`ner_extractor.py`)

**Objectif** : extraire les champs structurés depuis le texte OCR brut.

**Approches comparées** (sur 15 passeports synthétiques annotés) :

| Approche | Accuracy globale |
|---|---|
| Hybrid v1 (regex + keyword proximity) | 39.4% |
| Zone-Based (zones fixes y%) | 50.3% |
| MRZ Only | 16.2% |
| Combined | 46.0% |
| **Combined v2 (best-per-field)** | **76.4%** ★ |

**Approche retenue : Combined v2 — stratégie best-per-field**

| Champ | Méthode | Accuracy |
|---|---|---|
| date_naissance | Regex (DD/MM/YYYY, formats flexibles) | 96% |
| date_expiration | Regex + tri par année | 99% |
| date_emission | Regex + tri par année | 89% |
| numero | Regex `[A-Z]\d{2}[A-Z0-9]\d{4,6}` | 85% |
| nationalite | Regex après label | 86% |
| nom | Zone-Based adaptatif (label → valeur) | 78% |
| prenom | Zone-Based adaptatif | 77% |
| nom_arabe | Zone-Based arabe (Unicode \u0600-\u06FF) | 69% |
| prenom_arabe | Zone-Based arabe | 54% |
| sexe | Zone-Based y=56-60% | 60% |
| lieu_naissance | Zone-Based après label | 47% |

**MRZ en fallback uniquement** (caractères `<` mal lus par OCR limitent la fiabilité).

**Test de généralisation** (15 passeports MIDV-500 multi-pays) :
- Combined v2 zones adaptatives : 30.1% (vs 76.4% sur dataset uniforme)
- Cause : layouts variables entre pays (y_pct des noms : 15-28% sur MIDV vs 50-56% sur synthétiques)

**Justification du choix rule-based** : pas de données algériennes annotées disponibles en v1. Approche déterministe, debuggable, sans GPU à l'inférence. DONUT/LayoutLMv3 identifiés comme évolution v2 (nécessite 200-500 documents algériens annotés).

**Bibliothèques** : `re` (Python standard), `numpy`

---

### Stage 7 — Extraction de visage du document (`face_extraction.py`)

**Objectif** : extraire la photo imprimée sur le document d'identité pour la comparaison faciale.

**Particularité** : visage imprimé = plus petit (10-15% de l'image), qualité dégradée, entouré de texte et motifs de sécurité.

**Modèles comparés** (100 images MIDV-500, Google Colab GPU T4) :

| Détecteur | Taux détection | Confiance moy. | Vitesse |
|---|---|---|---|
| MTCNN Standard | 78.0% | 0.95 | 85ms |
| **MTCNN Sensitive** | **94.0%** | **0.98** | **112ms** ★ |
| RetinaFace (InsightFace) | 91.0% | 0.96 | 145ms |

**Modèle retenu : MTCNN Sensitive**

Configuration optimisée pour petits visages imprimés :
```python
min_face_size=15
thresholds=[0.4, 0.5, 0.5]
factor=0.6
```

M�thode `extract_aligned()` : alignement facial par landmarks (rotation selon axe yeux) → améliore la qualité des embeddings ArcFace.

**Bibliothèque** : `facenet-pytorch`

---

### Stage 8 — Face Matching (`face_matching.py`)

**Objectif** : comparer les visages de 3 sources pour vérifier qu'il s'agit de la même personne.

**Comparaison 3 voies** :
1. Selfie ↔ Photo document (toujours effectuée)
2. Selfie ↔ Photo CNAS (si photo disponible en base)
3. Document ↔ Photo CNAS (si photo disponible en base)

Score final = moyenne des comparaisons disponibles.

**Dataset d'évaluation** (Google Colab, ~250 paires) :
- Paires positives : template vs capture du même document MIDV-500
- Paires négatives intra : documents MIDV-500 différents
- Paires négatives cross-dataset : MIDV-500 vs LFW

**Modèles comparés** :

| Modèle | AUC | Accuracy | Seuil optimal | Vitesse |
|---|---|---|---|---|
| **ArcFace (InsightFace)** | **1.000** | **99.6%** | **0.17** | **47ms** ★ |
| FaceNet512 (DeepFace) | 0.943 | 91.2% | 0.35 | 120ms |
| VGG-Face (DeepFace) | 0.921 | 89.8% | 0.40 | 95ms |

**Modèle retenu : ArcFace via InsightFace**

- Embeddings **512 dimensions**
- Métrique : **similarité cosinus**
- Score moyen paires positives (même personne) : ~0.92
- Score moyen paires négatives (personnes différentes) : ~0.05
- Seuil optimal : **0.17** (paramétrable admin)

**Bibliothèques** : `insightface`, `onnxruntime-gpu`

---

### Stage 9 — Vérification d'identité (`identity_verifier.py`)

**Objectif** : croiser les données de 3 sources pour détecter les incohérences.

**Sources comparées** :
1. Données extraites du document (NER output)
2. Données saisies par l'assuré dans le formulaire
3. Données de référence de la base CNAS

**Logique rule-based** — poids par champ :

| Champ | Poids | Méthode de comparaison |
|---|---|---|
| nom | 20% | Normalisation (accents, casse, tirets) + SequenceMatcher ≥ 0.85 |
| date_naissance | 20% | Normalisation séparateurs (/, -, .) |
| prenom | 15% | Idem nom |
| numero_identite | 15% | Suppression espaces/tirets + SequenceMatcher ≥ 0.90 |
| sexe | 10% | Comparaison stricte M/F |
| nationalite | 5% | Fuzzy match |
| date_expiration | 5% | Normalisation séparateurs |
| complétude | 15% | Fraction de champs renseignés |

**Statuts de similarité** :

| Statut | Score | Condition |
|---|---|---|
| `match` | 1.0 | Identique après normalisation |
| `close_match` | [0.85, 1.0[ | Légère variation (OCR, casse) |
| `mismatch` | < 0.85 | Incohérence significative |
| `one_missing` | 0.5 | Champ absent dans une source |

**Motifs CNAS couverts** : n°6 (conflit prénom), n°7 (conflit date naissance), n°10 (conflit nom).

**Bibliothèques** : `difflib` (Python standard), `unicodedata` (Python standard)

---

### Stage 10 — Confidence Scoring (`scoring.py`)

Voir section 6 pour le détail de la formule.

---

## 6. Formule de scoring et décision

### Score global

$$S_{global} = \sum_{i=1}^{5} w_i \cdot s_i$$

### Composantes et poids

| Composante | Poids | Source |
|---|---|---|
| Face match | 30% | Score ArcFace Stage 8 |
| Vérification identité | 30% | Score Stage 9 |
| Complétude champs | 15% | Champs NER extraits / 8 champs attendus |
| Qualité document | 15% | Confiance classificateur − pénalités anomalies |
| Classification | 10% | Confiance brute MobileNetV3 |

### Calcul qualité document

$$s_{qualite} = \max\left(0,\ s_{classif} - 0.15 \times n_{critiques} - 0.05 \times n_{moyennes}\right)$$

### Règle de décision

$$\text{décision} = \begin{cases} \text{valid} & \text{si } S \geq 0.85 \text{ ET } n_{critiques} = 0 \\ \text{rejected} & \text{si } S < 0.30 \text{ OU qualité haute sévérité} \\ \text{manual\_review} & \text{sinon, OU si } n_{critiques} \geq 2 \end{cases}$$

### Motifs CNAS couverts par le scoring

| Motif CNAS | Traitement pipeline |
|---|---|
| n°1 Absence photo | Gate Stage 2 → rejet immédiat |
| n°3 Mauvaise qualité | Stage 1 qualité haute sévérité → rejet direct |
| n°6 Conflit prénom | Stage 9 → anomalie high → score réduit |
| n°7 Conflit date naissance | Stage 9 → anomalie high → score réduit |
| n°10 Conflit nom | Stage 9 → anomalie high → score réduit |
| n°2 Code barre | Hors scope v1 (évolution v2) |
| n°4,5,8,9,11,12 | Logique métier backend (hors scope ML) |

---

## 7. API exposée

### Endpoint principal

```
POST /api/v1/verify
Host: localhost:8000
Content-Type: application/json
```

**Corps de la requête** :

```json
{
  "dossier_id": "ECH-2026-00347",
  "photo_base64": "<base64 de la photo selfie>",
  "document_base64": "<base64 du document d'identité scanné>",
  "declared_document_type": "passeport",
  "form_data": {
    "nom_latin": "BENALI",
    "prenom_latin": "Ahmed",
    "nom_arabe": "بن علي",
    "prenom_arabe": "أحمد",
    "date_naissance": "1990-05-15",
    "numero_identite": "L78123456",
    "nationalite": "Algérienne",
    "adresse": "12 Rue Didouche Mourad, Alger",
    "numero_affiliation": "AFF-2026-001234"
  },
  "cnas_data": {
    "nom_latin": "BENALI",
    "prenom_latin": "Ahmed",
    "nom_arabe": "بن علي",
    "prenom_arabe": "أحمد",
    "date_naissance": "1990-05-15",
    "numero_affiliation": "AFF-2026-001234",
    "photo_url": null,
    "statut": "actif"
  }
}
```

**Valeurs `declared_document_type`** : `"carte_identite"`, `"passeport"`, `"permis_conduire"`

**Réponse success** :

```json
{
  "dossier_id": "ECH-2026-00347",
  "success": true,
  "face_detection": {
    "face_detected": true,
    "confidence": 0.998,
    "bbox": [120, 45, 310, 290]
  },
  "classification": {
    "predicted_type": "passeport",
    "confidence": 0.923,
    "matches_declared": true
  },
  "extracted_data": {
    "nom": "BENALI",
    "prenom": "Ahmed",
    "date_naissance": "15/05/1990",
    "numero_identite": "L78123456",
    "nationalite": "Algérienne",
    "sexe": "M",
    "date_expiration": "15/05/2030",
    "lieu_naissance": "Alger"
  },
  "face_match_score": 0.92,
  "verification_score": 0.88,
  "global_confidence_score": 0.87,
  "decision_flag": "valid",
  "anomalies": [],
  "processing_time_ms": 3450.5
}
```

**Réponse échec pipeline** (ex: aucun visage détecté) :

```json
{
  "dossier_id": "ECH-2026-00347",
  "success": false,
  "face_detection": {"face_detected": false, "confidence": 0.0, "bbox": null},
  "classification": {"predicted_type": "unknown", "confidence": 0.0, "matches_declared": false},
  "extracted_data": {},
  "face_match_score": 0.0,
  "verification_score": 0.0,
  "global_confidence_score": 0.0,
  "decision_flag": "rejected",
  "anomalies": [
    {
      "field": "face_detection",
      "type": "pipeline_error",
      "message": "Aucun visage détecté sur la photo fournie",
      "severity": "high"
    }
  ],
  "processing_time_ms": 1240.0
}
```

### Endpoint health check

```
GET /api/v1/health
```

Réponse :
```json
{"status": "ok", "version": "1.0.0"}
```

### Documentation interactive

```
GET /docs      → Swagger UI
GET /redoc     → ReDoc
```

### Port

| Environnement | Port |
|---|---|
| Développement local | 8000 |
| Docker (interne) | 8000 |
| Docker (exposé) | Configurable via docker-compose |

---

## 8. Configuration et paramètres admin

Tous les paramètres sont définis dans `model/app/config.py` et modifiables via le fichier `.env` **sans modifier le code**.

```bash
# Environnement
ENV=development
PROJECT_NAME=echifa-ml
DEBUG=False

# Chemins modèles
MODEL_WEIGHTS_PATH=./weights

# MinIO (stockage photos CNAS)
MINIO_ENDPOINT=http://minio:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET_DOCUMENTS=documents
MINIO_BUCKET_PHOTOS=photos

# Seuils pipeline (paramétrables admin CNAS)
FACE_DETECTION_CONFIDENCE=0.95
FACE_MATCH_THRESHOLD=0.17
CLASSIFICATION_CONFIDENCE=0.85
AUTO_VALIDATION_THRESHOLD=0.85
AUTO_REJECTION_THRESHOLD=0.30

# Logs
LOG_LEVEL=INFO
```

### Justification des seuils par défaut

| Paramètre | Valeur | Justification |
|---|---|---|
| `FACE_MATCH_THRESHOLD` | 0.17 | Déterminé empiriquement sur benchmark MIDV-500+LFW (AUC=1.000, accuracy=99.6%) |
| `AUTO_VALIDATION_THRESHOLD` | 0.85 | Un dossier parfait obtient ~0.97 — 0.85 laisse une marge pour les variations normales |
| `AUTO_REJECTION_THRESHOLD` | 0.30 | En dessous = échec sur plusieurs composantes majeures simultanément |
| `CLASSIFICATION_CONFIDENCE` | 0.85 | En dessous = document non reconnu comme pièce d'identité valide |

---

## 9. Déploiement

### Lancement en développement

```bash
cd echifa/model
source echifaenv/bin/activate      # Linux/Mac
echifaenv\Scripts\activate          # Windows

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Docker

```bash
# Build
docker build -t echifa-ml-service .

# Run
docker run -p 8000:8000 \
  -e AUTO_VALIDATION_THRESHOLD=0.85 \
  -e FACE_MATCH_THRESHOLD=0.17 \
  -v ./weights:/app/weights \
  echifa-ml-service
```

### Docker Compose (avec le backend Spring Boot)

```yaml
services:
  ia-service:
    build: ./model
    ports:
      - "8000:8000"
    volumes:
      - ./model/weights:/app/weights
    environment:
      - AUTO_VALIDATION_THRESHOLD=0.85
      - AUTO_REJECTION_THRESHOLD=0.30
      - FACE_MATCH_THRESHOLD=0.17
    networks:
      - echifa-network

  backend:
    # Spring Boot
    depends_on:
      - ia-service
    environment:
      - IA_SERVICE_URL=http://ia-service:8000
    networks:
      - echifa-network
```

### Temps de traitement

| Condition | Temps estimé |
|---|---|
| GPU (CUDA) | 2-5 secondes/dossier |
| CPU uniquement | 15-40 secondes/dossier |

**Timeout recommandé** côté Spring Boot : **60 secondes**

---

## 10. Bibliothèques et dépendances

```txt
# Framework API
fastapi>=0.100.0
uvicorn[standard]>=0.23.0
pydantic>=2.0.0
pydantic-settings>=2.0.0

# Deep Learning
torch>=2.0.0
torchvision>=0.15.0
timm>=0.9.0

# Face Detection & Matching
facenet-pytorch>=2.5.0
insightface>=0.7.0
onnxruntime-gpu>=1.15.0

# OCR
easyocr>=1.7.0

# Vision par ordinateur
opencv-python>=4.8.0
Pillow>=10.0.0

# Données
numpy>=1.24.0
scikit-learn>=1.3.0

# Logging
loguru>=0.7.0
```

---

## 11. Limitations v1 et évolutions v2

### Limitations actuelles (v1)

| Limitation | Impact | Cause |
|---|---|---|
| Classificateur entraîné sur MIDV-500 uniquement | Domain shift sur documents synthétiques et algériens | Pas de données algériennes réelles disponibles |
| NER calibré sur passeports synthétiques | Généralisation partielle (30% sur MIDV multi-pays) | Layouts variés entre pays, manque de données annotées |
| Pas de vérification code-barre (motif CNAS n°2) | Validation incomplète | Hors scope v1 |
| Photo CNAS non chargée depuis MinIO | Face matching 2-voies au lieu de 3-voies | Infrastructure MinIO non disponible en v1 |

### Évolutions prévues (v2)

| Évolution | Prérequis |
|---|---|
| Réentraîner le classificateur sur documents algériens réels | 500+ images annotées CNAS |
| NER basé sur DONUT ou LayoutLMv3 | 200-500 documents algériens annotés |
| Intégration MinIO pour photo CNAS | Infrastructure déployée |
| Vérification code-barre | Spécifications format CNAS |
| GPU dédié en production | Infrastructure CNAS |

---

*Document généré dans le cadre du projet e-Chifa — CNAS Algeria*  
*Service IA développé avec FastAPI, PyTorch, InsightFace, EasyOCR*
