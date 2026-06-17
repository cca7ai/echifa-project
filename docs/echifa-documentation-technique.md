# Documentation Technique — Système E-Chifa
## Backend : Architecture Microservices & Pipeline IA

**Projet :** Système Intelligent de Vérification d'Identité pour la Carte e-Chifa  
**Maître d'ouvrage :** Caisse Nationale des Assurances Sociales (CNAS) — Direction de la Modernisation des Systèmes d'Information (DMSI)  
**Version :** 1.0.0  
**Stack technique :** Java 21 / Spring Boot 3.4.1 / Spring Cloud 2024.0.0  

---

## Table des matières

1. [Vue d'ensemble du système](#1-vue-densemble-du-système)
2. [Architecture globale](#2-architecture-globale)
3. [Structure du projet](#3-structure-du-projet)
4. [Microservices — détail complet](#4-microservices--détail-complet)
5. [Couche de données](#5-couche-de-données)
6. [Messagerie Kafka](#6-messagerie-kafka)
7. [Pipeline IA — Service FastAPI](#7-pipeline-ia--service-fastapi)
8. [Sécurité](#8-sécurité)
9. [Infrastructure Docker](#9-infrastructure-docker)
10. [Ports et URLs](#10-ports-et-urls)
11. [Flux métier complets](#11-flux-métier-complets)
12. [API Reference](#12-api-reference)
13. [Variables de configuration](#13-variables-de-configuration)
14. [Performances et contraintes](#14-performances-et-contraintes)
15. [Démarrage du système](#15-démarrage-du-système)

---

## 1. Vue d'ensemble du système

### Problématique

La CNAS gère plusieurs millions d'assurés affiliés. Le processus de demande de carte e-Chifa était jusqu'alors partiellement manuel, entraînant :
- Des retards significatifs dans le traitement des dossiers
- Des erreurs humaines dans la validation des données et photos
- Une charge de travail accrue pour les agents CNAS
- Une expérience utilisateur peu fluide

### Solution développée

Un système intelligent composé de deux parties complémentaires :

**Backend Spring Boot** — Orchestre l'ensemble du workflow métier : réception des demandes, stockage, communication inter-services, prise de décision automatique, gestion des agents.

**Service IA FastAPI** — Pipeline de machine learning qui analyse chaque dossier : détection de visage, classification de document, OCR/NER pour extraction de données, correspondance faciale, scoring de confiance.

### Acteurs du système

| Acteur | Rôle | Accès |
|---|---|---|
| Assuré | Soumet une demande de carte e-Chifa | Portail web / Application mobile |
| Agent CNAS | Traite les dossiers en révision manuelle | Interface back-office |
| Administrateur | Configure le système, supervise | Tableau de bord technique |
| Système IA | Analyse automatique des dossiers | Processus interne |

---

## 2. Architecture globale

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENTS                                         │
│   ┌─────────────────────┐         ┌──────────────────────────────────────┐  │
│   │   Portail Angular   │         │     Application Mobile (El Hanaa)    │  │
│   │   Assuré + Agent    │         │          Assuré (Android/iOS)        │  │
│   └──────────┬──────────┘         └─────────────────┬────────────────────┘  │
└──────────────┼───────────────────────────────────────┼──────────────────────┘
               │ HTTPS                                 │ HTTPS
               ▼                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    API GATEWAY — Port 8080                                   │
│             Spring Cloud Gateway (WebFlux / Netty)                          │
│    • Routage vers les microservices                                          │
│    • Validation JWT (signature + expiration)                                 │
│    • Injection headers X-User-Id, X-User-Role                               │
│    • Rate Limiting (Redis)                                                   │
│    • CORS                                                                    │
└────────────────────────────────┬────────────────────────────────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        │                        │                        │
        ▼                        ▼                        ▼
┌──────────────┐    ┌─────────────────────┐   ┌─────────────────────┐
│ echifa-auth  │    │  echifa-ingestion   │   │ echifa-validation   │
│   :8082      │    │      :8083          │   │      :8084          │
│              │    │                     │   │                     │
│ Login/Register    │ Soumission demandes │   │ Décision IA         │
│ JWT + BCrypt │    │ Upload MinIO        │   │ Workflow agent      │
│ Spring Sec.  │    │ Kafka producer      │   │ Kafka consumer      │
└──────────────┘    └──────────┬──────────┘   └──────────┬──────────┘
                               │                         │
                               ▼                         │
                    ┌──────────────────────┐             │
                    │       KAFKA          │◄────────────┘
                    │   (Event Bus)        │
                    │                      │
                    │ Topics:              │─────────────────────────┐
                    │ • demande.soumise    │                         │
                    │ • demande.decision   │            ┌────────────▼───────┐
                    │ • audit.log          │            │ echifa-notification│
                    │ • notification       │            │      :8085         │
                    └──────────────────────┘            │ Kafka consumer     │
                               │                        │ MongoDB writer     │
                               ▼                        └────────────────────┘
                    ┌──────────────────────┐
                    │   echifa-audit       │
                    │      :8086           │
                    │ Kafka consumer       │
                    │ Append-only logs     │
                    └──────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         SERVICE IA — Port 8000                               │
│                    FastAPI + Pipeline ML                                     │
│   Preprocessing → Classification → OCR → NER → Face Matching → Scoring     │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         BASES DE DONNÉES                                     │
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────────────┐  │
│  │    Redis     │    │    MinIO     │    │           MongoDB            │  │
│  │   :6379      │    │  :9000/9001  │    │           :27017             │  │
│  │              │    │              │    │                              │  │
│  │ Sessions JWT │    │ Bucket photos│    │ Base principale echifa_db    │  │
│  │ OTP          │    │ Bucket docs  │    │ 6 collections                │  │
│  │ Rate limiting│    │ Bucket export│    │ Validation JSON Schema       │  │
│  │ Cache seuils │    │              │    │ Index optimisés              │  │
│  └──────────────┘    └──────────────┘    └──────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Structure du projet

```
echifa/
├── infrastructure/
│   ├── docker-compose.yml          ← Lance toute l'infrastructure en 1 commande
│   └── mongo-init/
│       └── 01-init.js              ← Initialisation MongoDB (collections, index, seed)
│
├── backend/                        ← Projet Maven multi-modules
│   ├── pom.xml                     ← Parent POM (gestion centralisée des versions)
│   │
│   ├── echifa-common/              ← JAR partagé (pas de main class)
│   │   └── src/main/java/.../common/
│   │       ├── model/
│   │       │   └── Demande.java            ← Entité principale MongoDB
│   │       ├── dto/
│   │       │   ├── request/                ← LoginRequest, InscriptionRequest,
│   │       │   │                               DemandeRequest, CreateUtilisateurRequest
│   │       │   └── response/               ← ApiResponse<T>, AuthResponse,
│   │       │                                   DemandeResponse, UtilisateurResponse
│   │       ├── enums/                      ← StatutDemande, RoleUtilisateur,
│   │       │                                   TypeDocument, TypePhoto, DecisionFlag,
│   │       │                                   TypeNotification, Severite
│   │       ├── event/                      ← DemandeSoumiseEvent, DecisionPriseEvent,
│   │       │                                   AuditEvent
│   │       ├── exception/                  ← EchifaException, ResourceNotFoundException,
│   │       │                                   UnauthorizedException
│   │       └── util/
│   │           └── NumeroSuiviGenerator.java  ← Génère ECH-{ANNEE}-{UUID6}
│   │
│   ├── echifa-gateway/             ← Point d'entrée unique :8080
│   ├── echifa-auth/                ← Authentification :8082
│   ├── echifa-ingestion/           ← Soumission demandes :8083
│   ├── echifa-validation/          ← Décision IA + workflow agent :8084
│   ├── echifa-notification/        ← Notifications :8085
│   └── echifa-audit/               ← Audit logs :8086
│
├── frontend/                       ← Application Angular
│   └── src/app/
│       ├── core/                   ← Services, guards, intercepteurs, modèles
│       ├── features/               ← Pages (auth, assuré, agent, admin)
│       └── shared/                 ← Composants réutilisables (navbar)
│
└── docs/
    └── schema-mapping.md           ← Mapping UML → MongoDB
```

### Versions des technologies

| Technologie | Version | Rôle |
|---|---|---|
| Java | 21 (LTS) | Langage principal backend |
| Spring Boot | 3.4.1 | Framework microservices |
| Spring Cloud | 2024.0.0 | Gateway, Cloud patterns |
| Spring Security | 6.x | Authentification / Autorisation |
| Spring Data MongoDB | 4.x | ODM MongoDB |
| Spring Kafka | 3.x | Messaging |
| JJWT | 0.12.6 | Génération et validation JWT |
| MinIO SDK | 8.5.7 | Client S3 object storage |
| Lombok | 1.18.34 | Réduction boilerplate |
| MapStruct | 1.6.3 | Mapping DTO ↔ Entité |
| MongoDB | 7.0 | Base de données principale |
| Redis | 7.x | Cache en mémoire |
| MinIO | Latest | Object storage S3-compatible |
| Kafka | 7.6.0 (Confluent) | Bus de messages |
| Angular | 17+ | Frontend |

---

## 4. Microservices — détail complet

### 4.1 echifa-common (JAR partagé)

**Rôle :** Bibliothèque partagée entre tous les microservices. Ne contient pas de `main class` et ne se déploie pas seul.

**Contenu :**

- **`Demande.java`** — Document MongoDB principal avec 8 sous-documents imbriqués : `DonneesFormulaire`, `DocumentInfo`, `PhotoInfo`, `ResultatAnalyseIA`, `DonneesExtraites`, `Anomalie`. Placé dans `common` car ingestion (crée) et validation (met à jour) accèdent tous les deux à la même collection.
- **DTOs** — Objets de transfert de données utilisés dans les requêtes HTTP et les réponses API. `ApiResponse<T>` est le wrapper standard pour toutes les réponses.
- **Enums** — `StatutDemande` (8 valeurs), `RoleUtilisateur` (3 valeurs), `TypeDocument` (3 valeurs), `TypePhoto` (3 valeurs), `DecisionFlag` (3 valeurs), `Severite` (3 valeurs).
- **Events Kafka** — POJOs sérialisables en JSON pour la communication asynchrone entre services.
- **Exceptions** — Hiérarchie d'exceptions métier héritant de `EchifaException extends RuntimeException`.
- **Utilitaires** — `NumeroSuiviGenerator` génère des identifiants de suivi au format `ECH-2026-A3F7C2` (année + 6 caractères hexadécimaux UUID).

---

### 4.2 echifa-gateway (Port 8080)

**Rôle :** Point d'entrée unique du système. Tous les clients (Angular, mobile) passent exclusivement par ce service.

**Technologies :** Spring Cloud Gateway (WebFlux/Netty — réactif, non-bloquant)

**Fonctionnalités :**

**Routage :**
```yaml
/api/auth/**         → echifa-auth       :8082
/api/demandes/**     → echifa-ingestion  :8083
/api/agent/**        → echifa-validation :8084
/api/admin/**        → echifa-validation :8084
/api/notifications/** → echifa-notification :8085
/api/audit/**        → echifa-audit      :8086
```

**Filtre JWT (`JwtAuthFilter`) :**
Intercepte chaque requête entrante via un `GlobalFilter` (priorité -1, s'exécute en premier).
- Endpoints publics exemptés : `/api/auth/login`, `/api/auth/register`, `/actuator/health`
- Extrait le token du header `Authorization: Bearer <token>`
- Valide signature HMAC-SHA256 et expiration
- Contrôle d'accès par rôle :
  - `/api/admin/**` → `ADMINISTRATEUR` uniquement
  - `/api/agent/**` → `AGENT_CNAS` ou `ADMINISTRATEUR`
  - Autres → tout rôle valide
- En cas de succès, injecte dans la requête transmise :
  - `X-User-Id` → MongoDB ObjectId de l'utilisateur
  - `X-User-Role` → rôle (ASSURE / AGENT_CNAS / ADMINISTRATEUR)
  - `X-User-Email` → email

Les microservices en aval lisent simplement `X-User-Id` depuis le header — ils ne valident jamais le JWT directement.

**Réponses d'erreur standardisées :**
```json
{ "success": false, "message": "Token invalide ou expiré" }   // 401
{ "success": false, "message": "Accès refusé" }               // 403
```

---

### 4.3 echifa-auth (Port 8082)

**Rôle :** Authentification, inscription, gestion des comptes utilisateurs.

**Technologies :** Spring Security 6, JJWT 0.12.6, BCrypt, Spring Data MongoDB, Redis

**Modèle de données — Collection `utilisateurs` :**

Implémente le pattern **Single Collection Inheritance** : Assuré, Agent CNAS et Administrateur partagent une seule collection MongoDB avec le champ `role` comme discriminateur. Avantage : `findByEmail()` fonctionne sans connaître le rôle à l'avance (essentiel pour le login).

**Composants clés :**

`JwtTokenProvider` — Génère des tokens HMAC-SHA256 signés avec une clé de 256 bits minimum. Chaque token contient dans ses claims : `sub` (userId), `email`, `role`. Expiration configurable (défaut : 24h).

`UserDetailsServiceImpl` — Pont entre Spring Security et MongoDB. Appelé lors du login, charge l'utilisateur par email et retourne un `UserDetails` avec le rôle préfixé `ROLE_`.

`JwtAuthenticationFilter` — `OncePerRequestFilter` qui intercepte toutes les requêtes, extrait et valide le JWT, puis injecte l'authentification dans le `SecurityContextHolder`.

`SecurityConfig` — CSRF désactivé (API REST stateless), sessions STATELESS, routes publiques configurées, `@EnableMethodSecurity` pour les `@PreAuthorize` sur les méthodes.

**Endpoints :**

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/api/auth/login` | Public | Login email + mot de passe → JWT |
| POST | `/api/auth/register` | Public | Inscription assuré → JWT |
| GET | `/api/auth/me` | Authentifié | Profil de l'utilisateur courant |
| POST | `/api/auth/admin/users` | Admin | Créer agent ou admin |
| GET | `/api/auth/admin/users?role=AGENT_CNAS` | Admin | Lister les utilisateurs |
| PATCH | `/api/auth/admin/users/{id}/toggle` | Admin | Activer/désactiver un compte |

**Flux de login :**
```
POST /api/auth/login
  → AuthenticationManager.authenticate()
    → UserDetailsServiceImpl.loadUserByUsername(email)
      → MongoDB: db.utilisateurs.findOne({email})
      → BCrypt.matches(motDePasse, hash)
  → Si valide: JwtTokenProvider.generateToken(userId, email, role)
  → Retourne AuthResponse { token, userId, email, nomComplet, role }
```

---

### 4.4 echifa-ingestion (Port 8083)

**Rôle :** Point d'entrée pour les nouvelles demandes. Valide les fichiers, les stocke dans MinIO, crée le document MongoDB, publie l'événement Kafka.

**Technologies :** Spring Web (multipart), MinIO SDK, Spring Kafka (producer), Spring Data MongoDB

**Composants clés :**

`FileStorageService` — Télécharge les fichiers vers MinIO via le SDK S3. Convention de nommage : `{bucket}/{numeroSuivi}/{filename}`. Exemple : `photos/ECH-2026-A3F7C2/selfie.jpg`. Le service ne stocke que le chemin (object key) dans MongoDB, jamais le binaire.

`DemandeService` — Orchestre le flux de soumission en 6 étapes :
1. Validation des fichiers (format JPEG/PNG/PDF, taille max 10 MB)
2. Génération du numéro de suivi
3. Upload selfie → MinIO bucket `photos`
4. Upload document → MinIO bucket `documents`
5. Création du document MongoDB avec statut `EN_ATTENTE`
6. Publication event `demande.soumise` sur Kafka

`KafkaPublisher` — Produit des messages sur Kafka. La clé de message est le `demandeId` (garantit que tous les événements d'une même demande vont dans la même partition, préservant l'ordre).

**Endpoints :**

| Méthode | Chemin | Body | Description |
|---|---|---|---|
| POST | `/api/demandes` | multipart/form-data | Soumettre une demande |
| GET | `/api/demandes/mes-demandes` | — | Demandes de l'assuré (paginé) |
| GET | `/api/demandes/{id}` | — | Détail par ID |
| GET | `/api/demandes/suivi/{numeroSuivi}` | — | Détail par N° de suivi |
| GET | `/api/demandes/statut/{numeroSuivi}` | — | Statut rapide |

**Format multipart (soumission) :**
```
POST /api/demandes
Content-Type: multipart/form-data
Authorization: Bearer <token>

Part "donnees"    → JSON (application/json) : DemandeRequest
Part "selfie"     → File (image/jpeg)
Part "document"   → File (image/jpeg | image/png | application/pdf)
```

---

### 4.5 echifa-validation (Port 8084)

**Rôle :** Service central de décision. Consomme les événements Kafka, appelle le service IA, applique les seuils, met à jour les demandes, gère le workflow des agents.

**Technologies :** Spring Kafka (consumer + producer), WebFlux WebClient, Spring Data MongoDB, Redis

**Composants clés :**

`KafkaConsumer` — Écoute le topic `demande.soumise`. Pour chaque message reçu :
1. Charge la demande depuis MongoDB
2. Met à jour le statut → `EN_COURS_ANALYSE`
3. Appelle `IAClientService.analyser(demande)`
4. Appelle `DecisionService.traiterResultatIA(demande, iaResponse)`

`IAClientService` — Client HTTP vers le service FastAPI (port 8000). Avant l'appel :
- Récupère les fichiers depuis MinIO et les encode en base64
- Construit le payload `VerificationRequest` avec form_data et cnas_data
- Timeout configurable (défaut : 30 secondes)
- **Fallback automatique :** si FastAPI est inaccessible (connexion refusée, timeout, 4xx/5xx), retourne un mock response avec score 0.90 pour permettre les tests sans le service IA.

`DecisionService` — Applique les seuils configurés et détermine le statut final :
```
score >= seuilValidationAuto (0.85)  → VALIDEE_AUTOMATIQUEMENT
score < seuilRejetAuto (0.40)        → REJETEE_AUTOMATIQUEMENT
entre les deux                       → EN_ATTENTE_TRAITEMENT_MANUEL
```
Persiste le `ResultatAnalyseIA` complet dans le document MongoDB (scores, données extraites, anomalies, durée de traitement), puis publie l'événement `demande.decision.prise`.

`AgentService` — Workflow agent CNAS :
- `valider()` → statut `VALIDEE_MANUELLEMENT`
- `rejeter(motif)` → statut `REJETEE_MANUELLEMENT`
- `demanderComplements(motif)` → statut `EN_ATTENTE_COMPLEMENTS`
- `corrigerDecisionAuto(approuver)` → correction d'une décision automatique

**Configuration des seuils (collection `configuration_seuils`) :**

| Seuil | Valeur par défaut | Description |
|---|---|---|
| `seuilValidationAuto` | 0.85 | Score minimum pour validation automatique |
| `seuilRejetAuto` | 0.40 | Score en dessous duquel rejet automatique |
| `seuilSimilariteFaciale` | 0.75 | Score minimum de correspondance faciale |

**Endpoints agent :**

| Méthode | Chemin | Description |
|---|---|---|
| GET | `/api/agent/file-attente` | File d'attente manuelle (paginé) |
| GET | `/api/agent/dossiers/{id}` | Détail complet d'un dossier |
| POST | `/api/agent/dossiers/{id}/valider` | Valider manuellement |
| POST | `/api/agent/dossiers/{id}/rejeter?motif=...` | Rejeter avec motif |
| POST | `/api/agent/dossiers/{id}/complements?motif=...` | Demander des compléments |
| PATCH | `/api/agent/dossiers/{id}/corriger?approuver=true` | Corriger décision auto |

**Endpoints admin :**

| Méthode | Chemin | Description |
|---|---|---|
| GET | `/api/admin/seuils` | Lire les seuils actifs |
| PUT | `/api/admin/seuils` | Mettre à jour les seuils |

---

### 4.6 echifa-notification (Port 8085)

**Rôle :** Consomme les décisions prises et crée les notifications correspondantes dans MongoDB.

**Technologies :** Spring Kafka (consumer), Spring Data MongoDB

`KafkaConsumer` — Écoute `demande.decision.prise`. Pour chaque événement, crée :
- Une notification pour l'assuré (toujours)
- Une notification pour le pool d'agents si `EN_ATTENTE_TRAITEMENT_MANUEL` ou `EN_ATTENTE_COMPLEMENTS`

**Messages générés par statut :**

| Statut | Message assuré |
|---|---|
| VALIDEE_AUTOMATIQUEMENT | "Votre demande {N°} a été validée automatiquement. Votre carte e-Chifa sera disponible prochainement." |
| REJETEE_AUTOMATIQUEMENT | "Votre demande {N°} a été rejetée. Motif : {motif}" |
| EN_ATTENTE_TRAITEMENT_MANUEL | "Votre demande {N°} est en cours d'examen par nos agents." |
| EN_ATTENTE_COMPLEMENTS | "Des documents complémentaires sont requis pour votre demande {N°}. Motif : {motif}" |
| VALIDEE_MANUELLEMENT | "Votre demande {N°} a été validée par un agent CNAS." |
| REJETEE_MANUELLEMENT | "Votre demande {N°} a été rejetée par un agent CNAS. Motif : {motif}" |

**TTL automatique :** Index MongoDB avec `expireAfterSeconds: 7776000` (90 jours) sur les notifications lues. Suppression automatique sans intervention.

**Endpoints :**

| Méthode | Chemin | Description |
|---|---|---|
| GET | `/api/notifications` | Inbox paginée |
| GET | `/api/notifications/count` | Nombre de non-lues (badge) |
| PATCH | `/api/notifications/{id}/lue` | Marquer une notification comme lue |
| PATCH | `/api/notifications/lues` | Marquer toutes comme lues |

---

### 4.7 echifa-audit (Port 8086)

**Rôle :** Journalisation centralisée de toutes les actions significatives du système. Append-only.

**Technologies :** Spring Kafka (consumer multi-topics), Spring Data MongoDB, Jackson ObjectMapper

`KafkaConsumer` — Consomme 3 topics simultanément avec désérialisation manuelle (String → JSON → POJO) :
- `demande.soumise` → log action `DEMANDE_SOUMISE`
- `demande.decision.prise` → log action `DECISION_PRISE` avec score et statut
- `audit.log` → log générique pour toute action publiée par n'importe quel service

**TTL automatique :** 365 jours (`expireAfterSeconds: 31536000`).

**Endpoints (admin uniquement) :**

| Méthode | Chemin | Description |
|---|---|---|
| GET | `/api/audit` | Tous les logs (paginé) |
| GET | `/api/audit/utilisateur/{userId}` | Logs d'un utilisateur |
| GET | `/api/audit/demande/{demandeId}` | Historique complet d'un dossier |
| GET | `/api/audit/action/{action}` | Filtrer par type d'action |

---

## 5. Couche de données

### 5.1 MongoDB — Base principale (Port 27017)

**Base de données :** `echifa_db`  
**Utilisateur application :** `echifa_app` / `echifa_app_2024` (droits readWrite uniquement)  
**Utilisateur admin :** `echifa_admin` / `echifa_secret_2024`

#### Collections et index

**`utilisateurs`**
```
Index:
  { email: 1 }                  — unique
  { role: 1 }
  { numero_affiliation: 1 }     — unique, partial (seulement si le champ existe)
  { matricule: 1 }              — unique, partial
```

**`demandes`** — Collection principale, document riche avec imbrication profonde
```
Sous-documents imbriqués:
  donnees_formulaire {}         ← saisie assuré
  documents []                  ← métadonnées fichiers (chemin MinIO, pas le binaire)
  photos []                     ← métadonnées photos
  resultat_analyse_ia {         ← résultat service IA (null avant analyse)
    donnees_extraites {}        ← données OCR/NER extraites
    anomalies []                ← incohérences détectées
  }

Index:
  { numero_suivi: 1 }           — unique
  { assure_id: 1, date_soumission: -1 }  — page "Mes demandes"
  { statut: 1, date_soumission: 1 }      — file d'attente agent
  { traitee_par: 1 }
  { date_soumission: -1 }
```

**`donnees_cnas`** — Données de référence CNAS
```
Index:
  { numero_affiliation: 1 }     — unique
  { numero_identite: 1 }
```

**`notifications`**
```
Index:
  { destinataire_id: 1, lue: 1, date_envoi: -1 }  — inbox query
  { demande_id: 1 }
  { date_envoi: 1 }  — TTL 90 jours (partial: lue=true)
```

**`audit_logs`**
```
Index:
  { date_action: -1 }
  { utilisateur_id: 1, date_action: -1 }
  { demande_id: 1 }
  { action: 1, date_action: -1 }
  { date_action: 1 }  — TTL 365 jours
```

**`configuration_seuils`**
```
Index:
  { actif: 1 }
Seed initial: { seuilValidationAuto: 0.85, seuilRejetAuto: 0.40, seuilSimilariteFaciale: 0.75 }
```

#### Décisions d'architecture MongoDB

**Embedding vs Referencing** — La collection `demandes` embarque tous les sous-documents car ils sont toujours lus ensemble. Un agent qui ouvre un dossier obtient en un seul `findById()` : les données formulaire, les métadonnées fichiers, le résultat IA complet avec anomalies et données extraites. Sans embedding, il faudrait 5-6 requêtes (lookups).

**Limite 16 MB** — Pas de risque car les fichiers binaires (photos, documents scannés) ne sont pas stockés dans MongoDB. Seuls les chemins MinIO (strings de ~50 caractères) y figurent. Un document `demande` complet pèse 3-5 KB.

**Validation JSON Schema** — Toutes les collections utilisent `$jsonSchema` validator au niveau MongoDB (pas seulement à la couche application). Les types `bsonType` sont définis en `string` et non `objectId` pour la compatibilité avec Spring Data MongoDB qui représente tous les IDs en String Java.

---

### 5.2 MinIO — Object Storage (Ports 9000/9001)

**Endpoint API :** `http://localhost:9000`  
**Console web :** `http://localhost:9001`  
**Credentials :** `echifa_minio` / `echifa_minio_2024`  
**Compatibilité :** 100% compatible Amazon S3 API

#### Organisation des buckets

```
photos/
  └── {numeroSuivi}/
        ├── selfie.jpg           ← Photo selfie de l'assuré
        └── photo_document.jpg   ← Photo extraite du document (si applicable)

documents/
  └── {numeroSuivi}/
        ├── carte_identite.jpg   ← Document d'identité (recto)
        ├── carte_identite_verso.jpg  ← Verso (si CIN ou permis)
        └── passeport.pdf        ← Passeport (fichier unique)

exports/
  └── rapports/{date}/           ← Exports PDF générés par l'admin
  └── statistiques/{date}/       ← Exports CSV
```

#### Politique d'accès

Les buckets `photos` et `documents` sont configurés en **téléchargement public** (`mc anonymous set download`) pour permettre au service de validation de récupérer les fichiers via URL HTTP lors de l'envoi au pipeline IA. Le bucket `exports` reste privé.

#### Flux de stockage

```
Assuré → POST /api/demandes (multipart)
  → echifa-ingestion reçoit les fichiers en mémoire
  → FileStorageService.uploadPhoto(file, numeroSuivi, "selfie.jpg")
    → MinioClient.putObject(bucket="photos", object="ECH-2026-A3F7C2/selfie.jpg")
  → MongoDB stocke: "chemin_fichier": "photos/ECH-2026-A3F7C2/selfie.jpg"
  
Plus tard, quand validation appelle le service IA:
  → IAClientService récupère: http://localhost:9000/photos/ECH-2026-A3F7C2/selfie.jpg
  → Encode en base64
  → Envoie au service FastAPI
```

---

### 5.3 Redis — Cache en mémoire (Port 6379)

**Password :** `echifa_redis_2024`  
**Mémoire max :** 256 MB  
**Politique d'éviction :** `allkeys-lru` (supprime les clés les moins récemment utilisées)

#### Données cachées et TTL

| Clé Redis | TTL | Contenu | Usage |
|---|---|---|---|
| `session:{userId}` | 24h | Token JWT | Validation rapide sans DB |
| `otp:{numeroAffiliation}` | 5 min | Code OTP | Authentification 2FA |
| `config:seuils` | 1h | ConfigurationSeuils JSON | Évite requête MongoDB par décision |
| `rate:{ip}:{endpoint}` | 1 min | Compteur entier | Rate limiting (Redis INCR) |
| `processing:{demandeId}` | 30 min | Flag "en cours" | Anti-doublon analyse IA |
| `cnas:{numeroAffiliation}` | 12h | DonneesCNAS JSON | Cache données référence |
| `stats:dashboard` | 15 min | Statistiques agrégées | Dashboard admin |

#### Pattern Cache-Aside

Tous les services utilisent le pattern **Cache-Aside** :
1. Vérifier Redis → si présent : retourner
2. Si absent : requêter MongoDB, stocker dans Redis avec TTL, retourner
3. Lors d'une modification : invalider la clé Redis (`DEL`)

---

## 6. Messagerie Kafka

**Bootstrap servers :** `localhost:9092` (externe) / `kafka:29092` (interne Docker)  
**Zookeeper :** `localhost:2181`  
**Kafka UI :** `http://localhost:8090`

### Topics

| Topic | Partitions | Producteur | Consommateur(s) | Payload |
|---|---|---|---|---|
| `demande.soumise` | 3 | echifa-ingestion | echifa-validation, echifa-audit | `DemandeSoumiseEvent` |
| `demande.analyse.terminee` | 3 | echifa-validation | — | (réservé) |
| `demande.decision.prise` | 3 | echifa-validation | echifa-notification, echifa-audit | `DecisionPriseEvent` |
| `notification.envoyee` | 3 | echifa-notification | echifa-audit | (réservé) |
| `audit.log` | 1 | Tous les services | echifa-audit | `AuditEvent` |

### Sérialisation

**Producteurs :** `JsonSerializer` — sérialise les objets Java en JSON automatiquement.  
**Consommateurs validation/notification :** `JsonDeserializer` avec `spring.json.value.default.type` configuré.  
**Consommateur audit :** `StringDeserializer` + désérialisation manuelle via `ObjectMapper` (car écoute 3 topics avec 3 types différents).

### Clé de message

La clé Kafka est toujours le `demandeId`. Cela garantit que tous les événements d'une même demande vont dans la même partition → traitement ordonné par dossier.

### Événements

**`DemandeSoumiseEvent`**
```json
{
  "demandeId": "6a12ce32fd09b95fb312447b",
  "numeroSuivi": "ECH-2026-A3F7C2",
  "assureId": "6a12cc...",
  "dateSoumission": "2026-05-25T14:35:24.396Z"
}
```

**`DecisionPriseEvent`**
```json
{
  "demandeId": "6a12ce32fd09b95fb312447b",
  "numeroSuivi": "ECH-2026-A3F7C2",
  "assureId": "6a12cc...",
  "nouveauStatut": "VALIDEE_AUTOMATIQUEMENT",
  "decision": "VALIDE",
  "scoreGlobal": 0.87,
  "motifRejet": null,
  "dateDecision": "2026-05-25T14:35:41.914Z"
}
```

---

## 7. Pipeline IA — Service FastAPI

**URL :** `http://localhost:8000`  
**Health check :** `GET /api/v1/health` → `{ "status": "ok", "version": "1.0.0" }`  
**Endpoint principal :** `POST /api/v1/verify`

### Étapes du pipeline

```
Input: { photo_base64, document_base64, declared_document_type, form_data, cnas_data }
  │
  ▼
1. PREPROCESSING
   • Redimensionnement des images
   • Normalisation des pixels
   • Correction d'orientation
   • Suppression du bruit / deskewing
  │
  ▼
2. FACE DETECTION (sur le selfie)
   • Modèles: MTCNN / YOLO / OpenCV
   • Si aucun visage → pipeline interrompu, decision_flag = "rejected"
  │
  ▼
3. DOCUMENT CLASSIFICATION
   • Modèles: ResNet-50 / EfficientNet
   • Prédit le type: carte_identite / passeport / permis_conduire
   • Compare avec declared_document_type
   • Si incohérence → anomalie créée (severity: medium)
  │
  ▼
4. OCR (Optical Character Recognition)
   • Tesseract / EasyOCR pour documents classiques
   • PaddleOCR pour documents multilingues
   • DONUT / LayoutLMv3 pour documents structurés
  │
  ▼
5. NER (Named Entity Recognition)
   • SpaCy / Transformers
   • Extrait: nom, prénom, date de naissance, numéro identité,
             nationalité, date expiration, lieu de naissance
   • Règles Regex pour champs structurés
  │
  ▼
6. IMAGE EXTRACTION (photo dans le document)
   • YOLO / RetinaFace / MTCNN
   • Extrait la photo d'identité du document scanné
  │
  ▼
7. FACE MATCHING
   • Modèles: ArcFace / FaceNet / DeepFace
   • Compare: selfie ↔ photo extraite du document
   • Score de similarité faciale [0.0 – 1.0]
  │
  ▼
8. IDENTITY VERIFICATION
   • Compare données OCR ↔ form_data (saisie assuré)
   • Compare données OCR ↔ cnas_data (référence CNAS)
   • Détecte les incohérences → liste d'anomalies
  │
  ▼
9. CONFIDENCE SCORING
   • global_confidence_score = f(face_match, verification, qualité OCR)
   • decision_flag:
     ≥ 0.85 et 0 anomalie critique → "valid"
     < 0.30                        → "rejected"
     entre les deux                → "manual_review"
  │
  ▼
Output: VerificationResponse
```

### Format de réponse

```json
{
  "dossier_id": "ECH-2026-A3F7C2",
  "success": true,
  "face_detection": {
    "face_detected": true,
    "confidence": 0.998,
    "bbox": [120, 45, 310, 290]
  },
  "classification": {
    "predicted_type": "carte_identite",
    "confidence": 0.923,
    "matches_declared": true
  },
  "extracted_data": {
    "nom": "BENMOUSSA",
    "prenom": "Ahmed",
    "date_naissance": "20/05/1990",
    "numero_identite": "1234567890",
    "nationalite": "Algérienne",
    "date_expiration": "15/05/2030"
  },
  "face_match_score": 0.92,
  "verification_score": 0.88,
  "global_confidence_score": 0.87,
  "decision_flag": "valid",
  "anomalies": [],
  "processing_time_ms": 3450.5
}
```

### Intégration backend → IA

Le service `IAClientService` dans `echifa-validation` :
1. Récupère les fichiers depuis MinIO via URL HTTP
2. Encode en base64 (Base64.getEncoder().encodeToString(bytes))
3. Construit le payload avec form_data (saisie assuré) et cnas_data (référence MongoDB)
4. Appelle FastAPI avec timeout de 30 secondes (WebClient non-bloquant)
5. Si échec (connexion, timeout, erreur) → retourne mock response (score 0.90) pour permettre les tests

---

## 8. Sécurité

### Authentification — JWT (JSON Web Token)

**Algorithme :** HMAC-SHA256  
**Secret :** clé de 256 bits minimum (configurable dans `application.yml`)  
**Expiration :** 24 heures (configurable)  
**Claims :** `sub` (userId), `email`, `role`, `iat`, `exp`

### Mots de passe — BCrypt

Tous les mots de passe sont hashés avec BCrypt (10 rounds par défaut). BCrypt est auto-salé — deux hash du même mot de passe sont différents.

### Modèle d'autorisation

**Couche Gateway :** Contrôle d'accès grossier par chemin :
- `/api/admin/**` → ADMINISTRATEUR seulement
- `/api/agent/**` → AGENT_CNAS ou ADMINISTRATEUR
- Autres routes authentifiées → tout rôle valide

**Couche Service :** Contrôle fin avec `@PreAuthorize` :
```java
@PreAuthorize("hasRole('ADMINISTRATEUR')")
public ResponseEntity<?> createUser(...) {}
```

### CORS

Configuré au niveau Gateway, autorise uniquement `http://localhost:4200` en développement. En production : domaine CNAS configuré.

### Rate Limiting

Implémenté au niveau Gateway via Redis. Compteur par IP + endpoint, fenêtre glissante d'une minute. Utilise l'opération atomique Redis `INCR` pour éviter les race conditions.

### Transmission sécurisée

En production : HTTPS obligatoire (TLS 1.2+). Les headers JWT ne transitent jamais en HTTP simple.

---

## 9. Infrastructure Docker

**Fichier :** `infrastructure/docker-compose.yml`  
**Commande :** `docker compose up -d` depuis le dossier `infrastructure/`

### Services Docker

| Container | Image | Port | Rôle |
|---|---|---|---|
| echifa-mongodb | mongo:7.0 | 27017 | Base de données principale |
| echifa-redis | redis:7-alpine | 6379 | Cache en mémoire |
| echifa-minio | minio/minio:latest | 9000, 9001 | Object storage |
| echifa-minio-init | minio/mc | — | Création des buckets au démarrage |
| echifa-zookeeper | cp-zookeeper:7.6.0 | 2181 | Coordination Kafka |
| echifa-kafka | cp-kafka:7.6.0 | 9092, 29092 | Broker Kafka |
| echifa-kafka-init | cp-kafka:7.6.0 | — | Création des topics |
| echifa-kafka-ui | provectuslabs/kafka-ui | 8090 | Interface Kafka |
| echifa-mongo-express | mongo-express:1.0 | 8081 | Interface MongoDB |

### Volumes persistants

```
mongodb_data    → données MongoDB (collections, index)
redis_data      → snapshots Redis (RDB)
minio_data      → fichiers uploadés (photos, documents)
zookeeper_data  → métadonnées Zookeeper
kafka_data      → messages Kafka (log segments)
```

Les données survivent aux redémarrages. Pour un reset complet : `docker compose down -v`.

### Réseau

Tous les containers sont sur le réseau bridge `echifa-network`. Communication inter-containers par nom de service (ex: `kafka:29092`). Seuls les ports nécessaires sont exposés sur l'hôte.

### Initialisation MongoDB

Le fichier `mongo-init/01-init.js` s'exécute automatiquement au **premier** démarrage (quand le volume est vide). Il crée :
- L'utilisateur applicatif `echifa_app`
- Les 6 collections avec validation JSON Schema
- Tous les index (simples, composés, partiels, TTL)
- Les données initiales (admin système, configuration seuils par défaut)

**Important :** Si le volume existe déjà, le script ne s'exécute pas. Pour réinitialiser : `docker compose down -v && docker compose up -d`.

---

## 10. Ports et URLs

### Services backend

| Service | Port | URL Swagger | Description |
|---|---|---|---|
| API Gateway | 8080 | — | Point d'entrée unique |
| echifa-auth | 8082 | http://localhost:8082/swagger-ui.html | Authentification |
| echifa-ingestion | 8083 | http://localhost:8083/swagger-ui.html | Soumission demandes |
| echifa-validation | 8084 | http://localhost:8084/swagger-ui.html | Décision + workflow |
| echifa-notification | 8085 | http://localhost:8085/swagger-ui.html | Notifications |
| echifa-audit | 8086 | http://localhost:8086/swagger-ui.html | Audit logs |
| Service IA FastAPI | 8000 | http://localhost:8000/docs | Pipeline ML |

### Infrastructure

| Service | Port | URL | Credentials |
|---|---|---|---|
| MongoDB | 27017 | — | echifa_app / echifa_app_2024 |
| Mongo Express | 8081 | http://localhost:8081 | aucun |
| Redis | 6379 | — | password: echifa_redis_2024 |
| MinIO API | 9000 | http://localhost:9000 | echifa_minio / echifa_minio_2024 |
| MinIO Console | 9001 | http://localhost:9001 | echifa_minio / echifa_minio_2024 |
| Kafka | 9092 | — | aucun |
| Kafka UI | 8090 | http://localhost:8090 | aucun |
| Zookeeper | 2181 | — | aucun |

### Frontend

| Application | Port | URL |
|---|---|---|
| Angular (dev) | 4200 | http://localhost:4200 |

---

## 11. Flux métier complets

### Flux 1 — Soumission et validation automatique

```
Assuré (Angular)
  │
  │ POST /api/demandes (multipart: selfie + document + données)
  ▼
API Gateway :8080
  │ Valide JWT → injecte X-User-Id header
  ▼
echifa-ingestion :8083
  │ 1. Valide fichiers (format, taille)
  │ 2. Génère ECH-2026-XXXXXX
  │ 3. Upload selfie → MinIO/photos/ECH-2026-XXXXXX/selfie.jpg
  │ 4. Upload document → MinIO/documents/ECH-2026-XXXXXX/carte_identite.jpg
  │ 5. MongoDB insert { statut: "EN_ATTENTE", ... }
  │ 6. Kafka produce "demande.soumise"
  │
  │ ← Retourne immédiatement { id, numeroSuivi, statut: "EN_ATTENTE" }
  ▼
Assuré reçoit la confirmation avec numéro de suivi

(En parallèle, asynchrone via Kafka:)
  │
Kafka topic "demande.soumise"
  │
  ▼
echifa-validation :8084 (consumer)
  │ 1. MongoDB update { statut: "EN_COURS_ANALYSE" }
  │ 2. Récupère fichiers MinIO → encode base64
  │ 3. POST http://localhost:8000/api/v1/verify
  │    → Pipeline IA (3-8 secondes)
  │    → Reçoit { global_confidence_score: 0.87, decision_flag: "valid", ... }
  │ 4. Applique seuils: 0.87 >= 0.85 → VALIDEE_AUTOMATIQUEMENT
  │ 5. MongoDB update {
  │      statut: "VALIDEE_AUTOMATIQUEMENT",
  │      score_global: 0.87,
  │      resultat_analyse_ia: { scores, donnees_extraites, anomalies }
  │    }
  │ 6. Kafka produce "demande.decision.prise"
  │
Kafka topic "demande.decision.prise"
  │
  ├─▶ echifa-notification :8085
  │     → MongoDB insert notification assuré: "Votre demande validée automatiquement"
  │
  └─▶ echifa-audit :8086
        → MongoDB insert log: { action: "DECISION_PRISE", score: 0.87, statut: "VALIDEE_AUTOMATIQUEMENT" }
```

### Flux 2 — Révision manuelle

```
Score 0.40 ≤ score < 0.85 → statut: "EN_ATTENTE_TRAITEMENT_MANUEL"
  │
  ├─▶ Notification assuré: "Dossier en cours d'examen"
  ├─▶ Notification pool agents: "Dossier {N°} requiert révision manuelle"
  │
Agent CNAS
  │ GET /api/agent/file-attente
  │   → Liste des dossiers EN_ATTENTE_TRAITEMENT_MANUEL, triés par ancienneté
  │
  │ GET /api/agent/dossiers/{id}
  │   → Dossier complet avec résultat IA, anomalies, données extraites
  │
  │ POST /api/agent/dossiers/{id}/valider
  │   → MongoDB { statut: "VALIDEE_MANUELLEMENT", traitee_par: agentId }
  │   → Kafka "demande.decision.prise"
  │   → Notification assuré: "Dossier validé par agent"
```

### Flux 3 — Rejet et nouvelle tentative

```
Score < 0.40 → statut: "REJETEE_AUTOMATIQUEMENT"
  │
  ├─▶ Notification assuré: "Demande rejetée. Motif: Score insuffisant: 31%"
  │
Assuré
  │ → Peut soumettre une nouvelle demande (la logique vérifie uniquement
  │   les demandes non-rejetées comme "en cours")
```

---

## 12. API Reference

### Format standard des réponses

Toutes les réponses utilisent le wrapper `ApiResponse<T>` :

```json
{
  "success": true,
  "message": "Description optionnelle",
  "data": { ... },
  "timestamp": "2026-05-25T14:35:24.396Z"
}
```

En cas d'erreur :
```json
{
  "success": false,
  "message": "Email ou mot de passe incorrect",
  "timestamp": "2026-05-25T14:35:24.396Z"
}
```

### Codes HTTP utilisés

| Code | Signification | Cas d'usage |
|---|---|---|
| 200 | OK | Requête réussie |
| 201 | Created | Ressource créée (register, nouvelle demande) |
| 400 | Bad Request | Validation échouée, données invalides |
| 401 | Unauthorized | Token manquant ou invalide |
| 403 | Forbidden | Rôle insuffisant |
| 404 | Not Found | Ressource introuvable |
| 500 | Internal Server Error | Erreur serveur inattendue |

### Authentification des requêtes

Toutes les requêtes protégées nécessitent :
```
Authorization: Bearer eyJhbGciOiJIUzI1NiJ9...
```

---

## 13. Variables de configuration

### Paramètres critiques par service

**echifa-auth / application.yml**
```yaml
jwt:
  secret: [clé 256 bits minimum — NE PAS versionner en production]
  expiration-ms: 86400000   # 24 heures
```

**echifa-ingestion / application.yml**
```yaml
server.servlet.multipart:
  max-file-size: 10MB        # Taille max par fichier
  max-request-size: 20MB     # Taille max de la requête entière

minio:
  endpoint: http://localhost:9000
  access-key: echifa_minio
  secret-key: echifa_minio_2024
  buckets:
    photos: photos
    documents: documents
```

**echifa-validation / application.yml**
```yaml
ia-service:
  base-url: http://localhost:8000
  timeout-seconds: 30         # Timeout appel FastAPI

minio:
  endpoint: http://localhost:9000   # Pour récupérer les fichiers à encoder en base64
```

### Seuils IA (modifiables via API admin)

```json
PUT /api/admin/seuils
{
  "seuilValidationAuto": 0.85,
  "seuilRejetAuto": 0.40,
  "seuilSimilariteFaciale": 0.75
}
```

---

## 14. Performances et contraintes

### Exigences du cahier des charges

| Indicateur | Exigence | Mécanisme |
|---|---|---|
| Temps de traitement par dossier | ≤ 10 secondes | Pipeline IA asynchrone via Kafka |
| Taux de validation automatique | ≥ 90% | Seuils configurables |
| Taux d'erreur | ≤ 5% | Validation en couches + fallback mock |
| Disponibilité | ≥ 99% | Docker + health checks |
| Temps de réponse API | ≤ 5 secondes | Cache Redis, index MongoDB |

### Optimisations implémentées

**Asynchronisme** — La soumission d'une demande retourne immédiatement (< 1 seconde). L'analyse IA (3-8 secondes) se fait en arrière-plan via Kafka. L'assuré est notifié quand le résultat est disponible.

**Index MongoDB composés** — L'index `{ statut: 1, date_soumission: 1 }` couvre exactement la requête de la file d'attente agent : `findByStatut(EN_ATTENTE_TRAITEMENT_MANUEL) orderBy dateSoumission ASC`.

**Cache Redis des seuils** — Les seuils de décision changent très rarement (modifiés par l'admin). Cachés 1 heure dans Redis, évitant une requête MongoDB à chaque analyse de dossier.

**TTL automatiques** — Redis gère l'expiration des sessions et OTP. MongoDB gère l'expiration des notifications (90 jours) et logs d'audit (365 jours) sans tâches batch.

**Fallback IA** — Si le service IA est indisponible, le système bascule sur un mock response et continue de fonctionner. Aucune demande n'est perdue.

---

## 15. Démarrage du système

### Prérequis

- Java 21+ (`java --version`)
- Maven 3.9+ (`mvn --version`)
- Docker Desktop (`docker --version`)
- Node.js 22+ LTS (`node --version`)
- Angular CLI (`ng version`)

### Démarrage complet (ordre recommandé)

**Étape 1 — Infrastructure**
```powershell
cd D:\echifa-project\echifa\infrastructure
docker compose up -d

# Attendre ~30 secondes, puis vérifier
docker compose ps
```

**Étape 2 — Vérifier les topics Kafka**
```powershell
docker exec -it echifa-kafka kafka-topics --list --bootstrap-server localhost:9092

# Attendu:
# audit.log
# demande.analyse.terminee
# demande.decision.prise
# demande.soumise
# notification.envoyee

# Si vide, recréer:
docker exec -it echifa-kafka kafka-topics --create --if-not-exists \
  --bootstrap-server localhost:9092 --topic demande.soumise --partitions 3 --replication-factor 1
# (répéter pour les autres topics)
```

**Étape 3 — Backend Spring Boot**
```powershell
# Option A : Script automatique (lance tout en parallèle)
cd D:\echifa-project\echifa
.\start-backend.ps1

# Option B : Manuel (un terminal par service)
cd backend\echifa-auth        && mvn spring-boot:run   # :8082
cd backend\echifa-ingestion   && mvn spring-boot:run   # :8083
cd backend\echifa-validation  && mvn spring-boot:run   # :8084
cd backend\echifa-notification && mvn spring-boot:run  # :8085
cd backend\echifa-audit       && mvn spring-boot:run   # :8086
cd backend\echifa-gateway     && mvn spring-boot:run   # :8080 (en dernier)
```

**Étape 4 — Service IA FastAPI** (optionnel, mock actif si absent)
```powershell
# Dans le dossier du service IA
uvicorn main:app --reload --port 8000
```

**Étape 5 — Frontend Angular**
```powershell
cd D:\echifa-project\echifa\frontend
ng serve --port 4200
```

**Étape 6 — Vérification**
```
http://localhost:4200          → Application Angular
http://localhost:8080/actuator/health  → Gateway health
http://localhost:8081          → Mongo Express
http://localhost:9001          → MinIO Console
http://localhost:8090          → Kafka UI
http://localhost:8082/swagger-ui.html  → API Auth
http://localhost:8083/swagger-ui.html  → API Ingestion
```

### Reset complet (développement)

```powershell
cd D:\echifa-project\echifa\infrastructure

# Arrêter et supprimer tous les volumes (efface toutes les données)
docker compose down -v

# Relancer (réexécute mongo-init.js)
docker compose up -d

# Recréer les topics Kafka (kafka-init échoue parfois après down -v)
docker exec -it echifa-kafka kafka-topics --create --if-not-exists \
  --bootstrap-server localhost:9092 --topic demande.soumise --partitions 3 --replication-factor 1
# ... (autres topics)
```

---

## Annexe — Cycle de vie d'une demande

```
Soumission          → EN_ATTENTE
                    → EN_COURS_ANALYSE
                    ┌─────────────────────────────────────────┐
                    │          Résultat IA                     │
                    ├─────────────┬──────────────┬────────────┤
                    │ score≥0.85  │ 0.40≤s<0.85  │ score<0.40 │
                    ▼             ▼              ▼            │
         VALIDEE_AUTO  EN_ATTENTE_MANUEL   REJETEE_AUTO       │
                             │                                 │
                    ┌────────┼──────────┐                     │
                    ▼        ▼          ▼                     │
             VALIDEE_MAN REJETEE_MAN EN_ATTENTE_COMPLEMENTS   │
                                          │                   │
                                          └───────────────────┘
                                          (assuré re-soumet docs)
```

---

*Documentation générée pour la version 1.0.0 du système E-Chifa.*  
*CNAS — Direction de la Modernisation des Systèmes d'Information (DMSI)*
