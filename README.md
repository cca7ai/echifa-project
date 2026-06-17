# E-Chifa — Système Intelligent de Vérification d'Identité

Système d'automatisation de la vérification et de la validation des demandes de carte e-Chifa pour la CNAS (Caisse Nationale des Assurances Sociales).

## Architecture

| Service | Technologie | Port | Description |
|---------|------------|------|-------------|
| Frontend | Angular | 4200 | Interface Assuré + Agent + Admin |
| Backend | Spring Boot | 8080 | API centrale, orchestration, auth |
| Model | FastAPI | 8000 | Pipeline ML de vérification |
| MongoDB | MongoDB 7.0 | 27017 | Base de données principale |
| Redis | Redis 7 | 6379 | Cache et sessions |
| MinIO | MinIO | 9000 | Stockage de fichiers (photos, documents) |
| Kafka | Kafka 3.7 | 9092 | Messaging asynchrone |

## Quick Start

```bash
# 1. Cloner le projet
git clone <repo-url> && cd echifa

# 2. Copier les variables d'environnement
cp .env.example .env

# 3. Lancer tous les services
make up

# 4. Vérifier le statut
curl http://localhost:8000/health
```

## Pipeline ML

Le service ML exécute un pipeline de vérification en 10 étapes :

1. **Preprocessing** — Resize, normalize, deskew
2. **Face Detection** — MTCNN
3. **Document Classification** — EfficientNet-B4
4. **Consistency Check** — Type déclaré vs prédit
5. **OCR** — Tesseract + EasyOCR
6. **NER** — SpaCy + Regex
7. **Face Extraction** — Extraction du visage du document
8. **Face Matching** — ArcFace / FaceNet
9. **Identity Verification** — Cross-check données
10. **Confidence Scoring** — Score global + décision

## Commandes utiles

```bash
make help          # Voir toutes les commandes
make model-up      # Démarrer uniquement le service ML
make model-logs    # Voir les logs du service ML
make test-model    # Lancer les tests ML
make mongo-shell   # Ouvrir un shell MongoDB
```

## Structure du projet

```
echifa/
├── frontend/          # Angular
├── backend/           # Spring Boot
├── model/             # FastAPI + ML Pipeline
│   ├── app/           # Code d'inférence (production)
│   ├── training/      # Code d'entraînement (dev)
│   ├── tests/         # Tests unitaires + intégration
│   └── weights/       # Poids des modèles (gitignored)
├── infra/             # Docker configs, scripts
└── docs/              # Documentation
```
