# E-Chifa — Mapping Diagramme de Classes → MongoDB

## Vue d'ensemble des collections

```
┌─────────────────────────────────────────────────────────────────┐
│                        echifa_db                                │
├──────────────────────┬──────────────────────────────────────────┤
│  Collection          │  Mapped From (UML)                      │
├──────────────────────┼──────────────────────────────────────────┤
│  utilisateurs        │  Utilisateur + Assure + AgentCNAS       │
│                      │  + Administrateur + QuestionSecrete      │
├──────────────────────┼──────────────────────────────────────────┤
│  demandes            │  Demande + Document[] + Photo[]          │
│                      │  + ResultatAnalyseIA + Anomalie[]        │
│                      │  + DonneesExtraites + donnees_formulaire │
├──────────────────────┼──────────────────────────────────────────┤
│  donnees_cnas        │  DonneesCNAS                             │
├──────────────────────┼──────────────────────────────────────────┤
│  notifications       │  Notification                            │
├──────────────────────┼──────────────────────────────────────────┤
│  audit_logs          │  AuditLog                                │
├──────────────────────┼──────────────────────────────────────────┤
│  configuration_seuils│  ConfigurationSeuils                     │
└──────────────────────┴──────────────────────────────────────────┘
```

## Décisions d'architecture

### Pourquoi une seule collection `utilisateurs` ?

Le diagramme UML montre un héritage : Assure, AgentCNAS, et Administrateur
étendent Utilisateur. En MongoDB, 3 stratégies sont possibles :

| Stratégie | Avantage | Inconvénient |
|---|---|---|
| Collection par classe | Schéma strict par type | Login impossible sans connaître le rôle |
| **Collection unique + discriminateur** | Login universel, requêtes simples | Champs optionnels selon le rôle |
| Collections séparées + collection parent | Normalisation | Joins (lookups) coûteux |

**Choix : collection unique** avec le champ `role` comme discriminateur.
Le service d'authentification fait un seul `findOne({email})` sans savoir le rôle à l'avance.

### Pourquoi embedder tout dans `demandes` ?

Une demande est l'unité atomique de travail. Quand un agent ouvre un dossier, il a besoin de :
- Les documents uploadés (métadonnées)
- Les photos
- Le résultat d'analyse IA
- Les anomalies détectées
- Les données extraites par OCR

Tout cela en **une seule requête**. Avec des collections séparées, il faudrait
5-6 lookups (joins) par consultation de dossier. L'embedding élimine ce problème.

**Limite connue :** un document MongoDB ne peut pas dépasser 16 MB. Ici ce n'est
pas un problème car on stocke les **chemins MinIO** des fichiers, pas les fichiers eux-mêmes.

## Structure des documents

### utilisateurs (role = ASSURE)

```json
{
  "_id": ObjectId("..."),
  "nom_latin": "Benmoussa",
  "nom_ar": "بن موسى",
  "prenom_latin": "Ahmed",
  "prenom_ar": "أحمد",
  "email": "ahmed.benmoussa@email.com",
  "mot_de_passe": "$2a$10$...",
  "role": "ASSURE",
  "date_creation": ISODate("2024-01-15"),
  "actif": true,
  "numero_affiliation": "12345678901",
  "date_naissance": ISODate("1990-05-20"),
  "adresse": "123 Rue Didouche Mourad, Alger",
  "telephone": "+213555123456",
  "numero_identite": "1234567890",
  "questions_secretes": [
    {
      "question": "Nom de votre première école ?",
      "reponse_hashee": "$2a$10$..."
    }
  ]
}
```

### demandes (document complet après analyse IA)

```json
{
  "_id": ObjectId("..."),
  "numero_suivi": "ECH-2024-000042",
  "assure_id": ObjectId("ref_to_utilisateur"),
  "date_soumission": ISODate("2024-06-15T10:30:00Z"),
  "date_traitement": ISODate("2024-06-15T10:30:08Z"),
  "statut": "VALIDEE_AUTOMATIQUEMENT",
  "motif_rejet": null,
  "score_global": 0.91,
  "traitee_par": null,

  "donnees_formulaire": {
    "nom_latin": "Benmoussa",
    "prenom_latin": "Ahmed",
    "date_naissance": "1990-05-20",
    "numero_identite": "1234567890"
  },

  "documents": [
    {
      "type_document": "CARTE_IDENTITE",
      "type_declare": "CARTE_IDENTITE",
      "chemin_fichier": "documents/ECH-2024-000042/carte_identite.jpg",
      "date_telechargement": ISODate("2024-06-15T10:30:00Z"),
      "taille": NumberLong(245000),
      "format": "image/jpeg",
      "valide": true
    }
  ],

  "photos": [
    {
      "chemin_fichier": "photos/ECH-2024-000042/selfie.jpg",
      "type_photo": "SELFIE_ASSURE",
      "date_telechargement": ISODate("2024-06-15T10:30:00Z"),
      "taille": NumberLong(180000),
      "format": "image/jpeg",
      "visage_detecte": true
    },
    {
      "chemin_fichier": "photos/ECH-2024-000042/photo_document.jpg",
      "type_photo": "PHOTO_DOCUMENT",
      "date_telechargement": ISODate("2024-06-15T10:30:05Z"),
      "taille": NumberLong(95000),
      "format": "image/jpeg",
      "visage_detecte": true
    }
  ],

  "resultat_analyse_ia": {
    "date_analyse": ISODate("2024-06-15T10:30:08Z"),
    "score_similarite_faciale": 0.94,
    "score_verification": 0.88,
    "score_confiance_global": 0.91,
    "decision": "VALIDE",
    "duree_traitement_ms": 3200,

    "donnees_extraites": {
      "nom_latin": "BENMOUSSA",
      "prenom_latin": "AHMED",
      "date_naissance": "20.05.1990",
      "numero_identite": "1234567890",
      "nationalite": "ALGERIENNE",
      "date_expiration": "15.03.2029",
      "confiance_ocr": 0.92
    },

    "anomalies": []
  }
}
```

### demandes (avec anomalies → traitement manuel)

```json
{
  "...": "...",
  "statut": "EN_ATTENTE_TRAITEMENT_MANUEL",
  "score_global": 0.62,

  "resultat_analyse_ia": {
    "score_similarite_faciale": 0.71,
    "score_verification": 0.55,
    "score_confiance_global": 0.62,
    "decision": "REVISION_MANUELLE",
    "duree_traitement_ms": 4100,

    "donnees_extraites": {
      "nom_latin": "BENMOUSSA",
      "prenom_latin": "AHMED",
      "date_naissance": "20.05.1990",
      "numero_identite": "1234567899",
      "confiance_ocr": 0.78
    },

    "anomalies": [
      {
        "code": "ID_NUMBER_MISMATCH",
        "champ_concerne": "numero_identite",
        "severite": "CRITIQUE",
        "description": "Le numéro d'identité extrait ne correspond pas au formulaire",
        "valeur_attendue": "1234567890",
        "valeur_trouvee": "1234567899"
      },
      {
        "code": "FACE_MATCH_LOW",
        "champ_concerne": "photo",
        "severite": "AVERTISSEMENT",
        "description": "Score de similarité faciale en dessous du seuil",
        "valeur_attendue": "≥ 0.75",
        "valeur_trouvee": "0.71"
      }
    ]
  }
}
```

## Index Strategy

| Collection | Index | Purpose |
|---|---|---|
| utilisateurs | `{email: 1}` unique | Login lookup |
| utilisateurs | `{numero_affiliation: 1}` unique/partial | Assure lookup |
| utilisateurs | `{matricule: 1}` unique/partial | Agent lookup |
| demandes | `{numero_suivi: 1}` unique | Tracking number search |
| demandes | `{assure_id: 1, date_soumission: -1}` | "My requests" page |
| demandes | `{statut: 1, date_soumission: 1}` | Agent queue (manual review) |
| demandes | `{traitee_par: 1}` | Agent workload tracking |
| notifications | `{destinataire_id: 1, lue: 1, date_envoi: -1}` | Inbox query |
| audit_logs | `{date_action: -1}` | Recent activity |
| audit_logs | `{utilisateur_id: 1, date_action: -1}` | User activity history |

## Kafka Topics

| Topic | Producer | Consumer | Purpose |
|---|---|---|---|
| `demande.soumise` | Service Ingestion | Service IA Client | New request submitted |
| `demande.analyse.lancee` | Service IA Client | Service Audit | IA analysis started |
| `demande.analyse.terminee` | Service IA Client | Service Validation | IA result ready |
| `demande.decision.prise` | Service Validation | Service Notification | Decision made |
| `notification.envoyee` | Service Notification | Service Audit | Notification sent |
| `audit.log` | All services | Service Audit | Centralized audit logging |

## Infrastructure Access (Dev)

| Service | URL | Credentials |
|---|---|---|
| MongoDB | `localhost:27017` | `echifa_app` / `echifa_app_2024` |
| Redis | `localhost:6379` | password: `echifa_redis_2024` |
| MinIO Console | `http://localhost:9001` | `echifa_minio` / `echifa_minio_2024` |
| MinIO API | `http://localhost:9000` | same |
| Kafka | `localhost:9092` | — |
| Kafka UI | `http://localhost:8090` | — |
| Mongo Express | `http://localhost:8081` | — |
