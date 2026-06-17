// =============================================================================
// E-Chifa MongoDB Initialization Script
// Run automatically on first startup via docker-entrypoint-initdb.d
//
// Maps the UML class diagram to MongoDB collections with:
//   - JSON Schema validation (data integrity at DB level)
//   - Indexes (query performance)
//   - Initial seed data (admin user, default thresholds)
// =============================================================================

db = db.getSiblingDB('echifa_db');

// Create an application-level user (not root)
db.createUser({
  user: "echifa_app",
  pwd: "echifa_app_2024",
  roles: [
    { role: "readWrite", db: "echifa_db" }
  ]
});

print("✅ Application user created");

// =============================================================================
// COLLECTION 1: utilisateurs
// =============================================================================
// Strategy: Single collection with discriminator field "role"
// Maps: Utilisateur, Assure, AgentCNAS, Administrateur
// Why single collection? Simplifies auth queries (login doesn't know role upfront)
// and MongoDB handles polymorphism well with flexible schemas.
// =============================================================================

db.createCollection("utilisateurs", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["nom_latin", "prenom_latin", "email", "mot_de_passe", "role", "date_creation", "actif"],
      properties: {
        // ── Common fields (Utilisateur) ──
        nom_latin:     { bsonType: "string", description: "Last name in Latin characters" },
        nom_ar:        { bsonType: "string", description: "Last name in Arabic" },
        prenom_latin:  { bsonType: "string", description: "First name in Latin characters" },
        prenom_ar:     { bsonType: "string", description: "First name in Arabic" },
        email:         { bsonType: "string", description: "Unique email address" },
        mot_de_passe:  { bsonType: "string", description: "BCrypt hashed password" },
        role: {
          enum: ["ASSURE", "AGENT_CNAS", "ADMINISTRATEUR"],
          description: "Discriminator: determines which extra fields apply"
        },
        date_creation: { bsonType: "date" },
        actif:         { bsonType: "bool" },

        // ── Assure-specific fields ──
        numero_affiliation: { bsonType: "string", description: "CNAS affiliation number" },
        date_naissance:     { bsonType: "date" },
        adresse:            { bsonType: "string" },
        telephone:          { bsonType: "string" },
        numero_identite:    { bsonType: "string" },
        questions_secretes: {
          bsonType: "array",
          description: "Security questions (embedded, max 2-3)",
          items: {
            bsonType: "object",
            required: ["question", "reponse_hashee"],
            properties: {
              question:        { bsonType: "string" },
              reponse_hashee:  { bsonType: "string" }
            }
          }
        },

        // ── AgentCNAS-specific fields ──
        matricule: { bsonType: "string", description: "Agent employee ID" },
        agence:    { bsonType: "string", description: "CNAS regional office" },

        // ── Administrateur-specific fields ──
        niveau_acces: { bsonType: "string", description: "Access level" }
      }
    }
  }
});

// Indexes for utilisateurs
db.utilisateurs.createIndex({ "email": 1 }, { unique: true });
db.utilisateurs.createIndex({ "role": 1 });
db.utilisateurs.createIndex({ "numero_affiliation": 1 }, {
  unique: true,
  partialFilterExpression: { numero_affiliation: { $exists: true } }
});
db.utilisateurs.createIndex({ "matricule": 1 }, {
  unique: true,
  partialFilterExpression: { matricule: { $exists: true } }
});

print("✅ Collection 'utilisateurs' created with indexes");


// =============================================================================
// COLLECTION 2: demandes
// =============================================================================
// This is the CORE collection — the richest document in the system.
// Embeds: documents[], photo, resultat_analyse_ia (with anomalies + extracted data)
//
// Why embed everything? A "demande" is the unit of work. Every API call that
// fetches a demande needs its documents, photo, and IA result together.
// Embedding avoids N+1 queries and keeps reads atomic.
// =============================================================================

db.createCollection("demandes", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["numero_suivi", "date_soumission", "statut", "assure_id"],
      properties: {

        // ── Core fields ──
        numero_suivi:    { bsonType: "string", description: "Tracking number (e.g. ECH-2024-000001)" },
        assure_id:       { bsonType: "stringdocker compose ps\n", description: "Reference to utilisateurs collection" },
        date_soumission: { bsonType: "date" },
        date_traitement: { bsonType: ["date", "null"] },
        statut: {
          enum: [
            "EN_ATTENTE",
            "EN_COURS_ANALYSE",
            "VALIDEE_AUTOMATIQUEMENT",
            "REJETEE_AUTOMATIQUEMENT",
            "EN_ATTENTE_TRAITEMENT_MANUEL",
            "VALIDEE_MANUELLEMENT",
            "REJETEE_MANUELLEMENT",
            "EN_ATTENTE_COMPLEMENTS"
          ]
        },
        motif_rejet:  { bsonType: ["string", "null"] },
        score_global:  { bsonType: ["double", "null"] },
        traitee_par:  { bsonType: ["objectId", "null"], description: "AgentCNAS who handled it" },

        // ── Embedded: Documents (identity card, passport, etc.) ──
        documents: {
          bsonType: "array",
          items: {
            bsonType: "object",
            required: ["type_document", "chemin_fichier", "date_telechargement"],
            properties: {
              type_document: {
                enum: ["CARTE_IDENTITE", "PASSEPORT", "PERMIS_CONDUIRE"]
              },
              type_declare: { bsonType: "string", description: "What the user selected in the form" },
              chemin_fichier: { bsonType: "string", description: "MinIO object key" },
              date_telechargement: { bsonType: "date" },
              taille:  { bsonType: "long", description: "File size in bytes" },
              format:  { bsonType: "string", description: "MIME type or extension" },
              valide:  { bsonType: ["bool", "null"] }
            }
          }
        },

        // ── Embedded: Photo(s) ──
        photos: {
          bsonType: "array",
          items: {
            bsonType: "object",
            required: ["chemin_fichier", "type_photo"],
            properties: {
              chemin_fichier: { bsonType: "string", description: "MinIO object key" },
              type_photo: {
                enum: ["SELFIE_ASSURE", "PHOTO_DOCUMENT", "PHOTO_REFERENCE_CNAS"]
              },
              date_telechargement: { bsonType: "date" },
              taille:  { bsonType: "long" },
              format:  { bsonType: "string" },
              visage_detecte: { bsonType: ["bool", "null"] }
            }
          }
        },

        // ── Embedded: Formulaire data (what the user typed) ──
        donnees_formulaire: {
          bsonType: "object",
          description: "Data entered by the assure in the submission form",
          properties: {
            nom_latin:     { bsonType: "string" },
            nom_ar:        { bsonType: "string" },
            prenom_latin:  { bsonType: "string" },
            prenom_ar:     { bsonType: "string" },
            date_naissance: { bsonType: "string" },
            numero_identite: { bsonType: "string" },
            adresse:       { bsonType: "string" },
            telephone:     { bsonType: "string" }
          }
        },

        // ── Embedded: IA Analysis Result ──
        resultat_analyse_ia: {
          bsonType: ["object", "null"],
          description: "Populated after the IA service processes the demande",
          properties: {
            date_analyse:             { bsonType: "date" },
            score_similarite_faciale: { bsonType: "double" },
            score_verification:       { bsonType: "double" },
            score_confiance_global:   { bsonType: "double" },
            decision: {
              enum: ["VALIDE", "REJETE", "REVISION_MANUELLE"]
            },
            duree_traitement_ms: { bsonType: "int" },

            // Sub-embedded: extracted data from OCR + NER
            donnees_extraites: {
              bsonType: ["object", "null"],
              properties: {
                nom_latin:       { bsonType: "string" },
                nom_ar:          { bsonType: "string" },
                prenom_latin:    { bsonType: "string" },
                prenom_ar:       { bsonType: "string" },
                date_naissance:  { bsonType: "string" },
                date_expiration: { bsonType: "string" },
                numero_identite: { bsonType: "string" },
                nationalite:     { bsonType: "string" },
                confiance_ocr:   { bsonType: "double" }
              }
            },

            // Sub-embedded: anomalies detected
            anomalies: {
              bsonType: "array",
              items: {
                bsonType: "object",
                properties: {
                  code:            { bsonType: "string", description: "e.g. NOM_MISMATCH, FACE_LOW_SCORE" },
                  champ_concerne:  { bsonType: "string" },
                  severite:        { enum: ["INFO", "AVERTISSEMENT", "CRITIQUE"] },
                  description:     { bsonType: "string" },
                  valeur_attendue: { bsonType: "string" },
                  valeur_trouvee:  { bsonType: "string" }
                }
              }
            }
          }
        }
      }
    }
  }
});

// Indexes for demandes
db.demandes.createIndex({ "numero_suivi": 1 }, { unique: true });
db.demandes.createIndex({ "assure_id": 1, "date_soumission": -1 });
db.demandes.createIndex({ "statut": 1 });
db.demandes.createIndex({ "statut": 1, "date_soumission": 1 });  // Agent queue query
db.demandes.createIndex({ "traitee_par": 1 });
db.demandes.createIndex({ "date_soumission": -1 });

print("✅ Collection 'demandes' created with indexes");


// =============================================================================
// COLLECTION 3: donnees_cnas
// =============================================================================
// Reference data from the existing CNAS database.
// Kept separate because it's an external data source that gets synced.
// =============================================================================

db.createCollection("donnees_cnas", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["numero_affiliation"],
      properties: {
        numero_affiliation:  { bsonType: "string" },
        nom_latin:           { bsonType: "string" },
        nom_ar:              { bsonType: "string" },
        prenom_latin:        { bsonType: "string" },
        prenom_ar:           { bsonType: "string" },
        date_naissance:      { bsonType: "date" },
        numero_identite:     { bsonType: "string" },
        photo_reference:     { bsonType: "string", description: "MinIO key for reference photo" },
        statut_affiliation:  { bsonType: "string" }
      }
    }
  }
});

db.donnees_cnas.createIndex({ "numero_affiliation": 1 }, { unique: true });
db.donnees_cnas.createIndex({ "numero_identite": 1 });

print("✅ Collection 'donnees_cnas' created with indexes");


// =============================================================================
// COLLECTION 4: notifications
// =============================================================================
// Separate because: queried independently (inbox), potentially high volume,
// different access patterns than demandes (read by user, not by dossier).
// =============================================================================

db.createCollection("notifications", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["destinataire_id", "date_envoi", "type_notification", "contenu", "lue"],
      properties: {
        destinataire_id: { bsonType: "string" },
        demande_id: { bsonType: ["string", "null"], description: "Optional link to the demande" },
        date_envoi:       { bsonType: "date" },
        type_notification: {
          enum: [
            "VALIDATION_DEMANDE",
            "REJET_DEMANDE",
            "DEMANDE_COMPLEMENTS",
            "DOSSIER_EN_ATTENTE",
            "ALERTE_SYSTEME"
          ]
        },
        contenu: { bsonType: "string" },
        lue:     { bsonType: "bool" }
      }
    }
  }
});

db.notifications.createIndex({ "destinataire_id": 1, "lue": 1, "date_envoi": -1 });
db.notifications.createIndex({ "demande_id": 1 });
// TTL index: auto-delete read notifications after 90 days
//db.notifications.createIndex(
//  { "date_envoi": 1 },
//  { expireAfterSeconds: 7776000, partialFilterExpression: { lue: true } }
//);
db.notifications.createIndex({ "date_envoi": 1 });

print("✅ Collection 'notifications' created with indexes");

// Collection d'archive :
db.createCollection("notifications_archive", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["destinataire_id", "date_envoi", "type_notification", "contenu", "date_archivage"],
      properties: {
        destinataire_id:   { bsonType: "string" },
        demande_id:        { bsonType: ["string", "null"] },
        numero_suivi:      { bsonType: ["string", "null"] },
        date_envoi:        { bsonType: "date" },
        type_notification: { bsonType: "string" },
        contenu:           { bsonType: "string" },
        lue:               { bsonType: "bool" },
        date_archivage:    { bsonType: "date" }
      }
    }
  }
});

db.notifications_archive.createIndex({ "destinataire_id": 1, "date_envoi": -1 });
db.notifications_archive.createIndex({ "date_archivage": -1 });

print("✅ Collection 'notifications_archive' créée");

// =============================================================================
// COLLECTION 5: audit_logs
// =============================================================================
// Append-only log for compliance and traceability.
// TTL index for automatic cleanup after 1 year.
// =============================================================================

db.createCollection("audit_logs", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["date_action", "action", "utilisateur_id"],
      properties: {
        date_action:    { bsonType: "date" },
        action:         { bsonType: "string", description: "e.g. DEMANDE_SOUMISE, VALIDATION_MANUELLE" },
        utilisateur_id: { bsonType: "string" },
        demande_id:     { bsonType: ["string", "null"] },
        details:        { bsonType: "string" },
        adresse_ip:     { bsonType: "string" }
      }
    }
  }
});

db.audit_logs.createIndex({ "date_action": -1 });
db.audit_logs.createIndex({ "utilisateur_id": 1, "date_action": -1 });
db.audit_logs.createIndex({ "demande_id": 1 });
db.audit_logs.createIndex({ "action": 1, "date_action": -1 });

// TTL: auto-delete after 365 days
//db.audit_logs.createIndex({ "date_action": 1 }, { expireAfterSeconds: 31536000 });

print("✅ Collection 'audit_logs' created with indexes");


// =============================================================================
// COLLECTION 6: configuration_seuils
// =============================================================================
// Small collection (typically 1 active document) for threshold configuration.
// =============================================================================

db.createCollection("configuration_seuils", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["seuil_validation_auto", "seuil_rejet_auto", "seuil_similarite_faciale", "date_modification"],
      properties: {
        seuil_validation_auto:  { bsonType: "double", description: "Score >= this → auto-validated" },
        seuil_rejet_auto:       { bsonType: "double", description: "Score < this → auto-rejected" },
        seuil_similarite_faciale: { bsonType: "double", description: "Min face match score" },
        date_modification:      { bsonType: "date" },
        modifie_par: { bsonType: ["string", "null"] },
        actif:                  { bsonType: "bool" }
      }
    }
  }
});

db.configuration_seuils.createIndex({ "actif": 1 });

print("✅ Collection 'configuration_seuils' created");


// =============================================================================
// SEED DATA
// =============================================================================

// Default threshold configuration
db.configuration_seuils.insertOne({
  seuil_validation_auto: 0.85,
  seuil_rejet_auto: 0.40,
  seuil_similarite_faciale: 0.75,
  date_modification: new Date(),
  modifie_par: null,
  actif: true
});

print("✅ Default configuration seeded");

// Admin user (password: admin123 — change in production!)
// BCrypt hash of "admin123"
db.utilisateurs.insertOne({
  nom_latin: "Admin",
  nom_ar: "مدير",
  prenom_latin: "System",
  prenom_ar: "نظام",
  email: "admin@cnas.dz",
  mot_de_passe: "$2a$10$N9qo8uLOickgx2ZMRZoMyeIjZAgcfl7p92ldGxad68LJZdL17lhWy",
  role: "ADMINISTRATEUR",
  date_creation: new Date(),
  actif: true,
  niveau_acces: "SUPER_ADMIN"
});

print("✅ Admin user seeded");

print("");
print("══════════════════════════════════════════════════════");
print("  E-Chifa Database initialized successfully!");
print("  Collections: utilisateurs, demandes, donnees_cnas,");
print("               notifications, audit_logs,");
print("               configuration_seuils");
print("══════════════════════════════════════════════════════");
