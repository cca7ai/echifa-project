import { AuthResponse } from '../models/auth.model';
import { DemandeResponse, StatutDemande } from '../models/demande.model';
import { Notification } from '../models/notification.model';

// ═══════════════════════════════════════════════════════════
// UTILISATEUR CONNECTÉ
// ═══════════════════════════════════════════════════════════

export const MOCK_USER: AuthResponse = {
  token: 'mock-jwt-token',
  userId: 'user-001',
  email: 'ahmed@test.com',
  nomComplet: 'Ahmed Benmoussa',
  role: 'ASSURE'
};

export const MOCK_AGENT: AuthResponse = {
  token: 'mock-jwt-token-agent',
  userId: 'agent-001',
  email: 'agent@cnas.dz',
  nomComplet: 'Salah Mihoubi',
  role: 'AGENT_CNAS'
  //password123
};

export const MOCK_ADMIN: AuthResponse = {
  token: 'mock-jwt-token-admin',
  userId: 'admin-001',
  email: 'admin@cnas.dz',
  nomComplet: 'Nouria Benahmed',
  role: 'ADMINISTRATEUR'
  //password123
};

// ═══════════════════════════════════════════════════════════
// DEMANDES — couvre tous les cas possibles
// ═══════════════════════════════════════════════════════════

export const MOCK_DEMANDES: DemandeResponse[] = [


  // Cas 1 — Validée automatiquement avec résultat IA complet
  {
    id: 'dem-001',
    numeroSuivi: 'ECH-2026-A3F7C2',
    assureId: 'user-001',
    dateSoumission: '2026-05-25T10:30:00Z',
    dateTraitement: '2026-05-25T10:30:08Z',
    statut: 'VALIDEE_AUTOMATIQUEMENT',
    scoreGlobal: 0.91,
    donneesFormulaire: {
      nomLatin: 'Benmoussa',
      nomAr: 'بن موسى',
      prenomLatin: 'Ahmed',
      prenomAr: 'أحمد',
      dateNaissance: '1990-05-20',
      numeroIdentite: '1234567890'
    },
    documents: [{
      typeDocument: 'CARTE_IDENTITE',
      typeDeclare: 'CARTE_IDENTITE',
      dateTelechargement: '2026-05-25T10:30:00Z',
      taille: 245000,
      format: 'image/jpeg',
      valide: true
    }],
    photos: [{
      typePhoto: 'SELFIE_ASSURE',
      dateTelechargement: '2026-05-25T10:30:00Z',
      taille: 180000,
      format: 'image/jpeg',
      visageDetecte: true
    }],
    resultatAnalyseIa: {
      dateAnalyse: '2026-05-25T10:30:08Z',
      scoreSimilariteFaciale: 0.94,
      scoreVerification: 0.88,
      scoreConfianceGlobal: 0.91,
      decision: 'VALIDE',
      dureeTraitementMs: 3200,
      donneesExtraites: {
        nomLatin: 'BENMOUSSA',
        prenomLatin: 'AHMED',
        dateNaissance: '20/05/1990',
        numeroIdentite: '1234567890',
        nationalite: 'Algérienne',
        dateExpiration: '15/03/2029',
        confianceOcr: 0.93
      },
      anomalies: []
    }
  },

  // Cas 2 — En attente traitement manuel avec anomalies
  {
    id: 'dem-002',
    numeroSuivi: 'ECH-2026-B7D912',
    assureId: 'user-001',
    dateSoumission: '2026-05-24T14:20:00Z',
    dateTraitement: '2026-05-24T14:20:15Z',
    statut: 'EN_ATTENTE_TRAITEMENT_MANUEL',
    scoreGlobal: 0.62,
    donneesFormulaire: {
      nomLatin: 'Benmoussa',
      prenomLatin: 'Ahmed',
      dateNaissance: '1990-05-20',
      numeroIdentite: '1234567890'
    },
    documents: [{
      typeDocument: 'CARTE_IDENTITE',
      typeDeclare: 'CARTE_IDENTITE',
      dateTelechargement: '2026-05-24T14:20:00Z',
      taille: 210000,
      format: 'image/jpeg',
      valide: true
    }],
    photos: [{
      typePhoto: 'SELFIE_ASSURE',
      dateTelechargement: '2026-05-24T14:20:00Z',
      taille: 195000,
      format: 'image/jpeg',
      visageDetecte: true
    }],
    resultatAnalyseIa: {
      dateAnalyse: '2026-05-24T14:20:15Z',
      scoreSimilariteFaciale: 0.71,
      scoreVerification: 0.55,
      scoreConfianceGlobal: 0.62,
      decision: 'REVISION_MANUELLE',
      dureeTraitementMs: 4100,
      donneesExtraites: {
        nomLatin: 'BENMOUSSA',
        prenomLatin: 'AHMED',
        dateNaissance: '20/05/1990',
        numeroIdentite: '1234567899',
        nationalite: 'Algérienne',
        dateExpiration: '10/06/2028',
        confianceOcr: 0.78
      },
      anomalies: [
        {
          code: 'ID_NUMBER_MISMATCH',
          champConcerne: 'numero_identite',
          severite: 'CRITIQUE',
          description: 'Le numéro d\'identité extrait ne correspond pas au formulaire',
          valeurAttendue: '1234567890',
          valeurTrouvee: '1234567899'
        },
        {
          code: 'FACE_MATCH_LOW',
          champConcerne: 'photo',
          severite: 'AVERTISSEMENT',
          description: 'Score de similarité faciale en dessous du seuil',
          valeurAttendue: '≥ 0.75',
          valeurTrouvee: '0.71'
        }
      ]
    }
  },

  // Cas 3 — Rejetée automatiquement
  {
    id: 'dem-003',
    numeroSuivi: 'ECH-2026-C2E541',
    assureId: 'user-001',
    dateSoumission: '2026-05-23T09:15:00Z',
    dateTraitement: '2026-05-23T09:15:12Z',
    statut: 'REJETEE_AUTOMATIQUEMENT',
    scoreGlobal: 0.31,
    motifRejet: 'Score insuffisant: 31%. 1 anomalie critique détectée.',
    donneesFormulaire: {
      nomLatin: 'Benmoussa',
      prenomLatin: 'TEST3',
      dateNaissance: '1990-05-20',
      numeroIdentite: '0987654321'
    },
    documents: [{
      typeDocument: 'CARTE_IDENTITE',
      typeDeclare: 'CARTE_IDENTITE',
      dateTelechargement: '2026-05-23T09:15:00Z',
      taille: 180000,
      format: 'image/jpeg',
      valide: false
    }],
    photos: [{
      typePhoto: 'SELFIE_ASSURE',
      dateTelechargement: '2026-05-23T09:15:00Z',
      taille: 165000,
      format: 'image/jpeg',
      visageDetecte: true
    }],
    resultatAnalyseIa: {
      dateAnalyse: '2026-05-23T09:15:12Z',
      scoreSimilariteFaciale: 0.42,
      scoreVerification: 0.22,
      scoreConfianceGlobal: 0.31,
      decision: 'REJETE',
      dureeTraitementMs: 2800,
      donneesExtraites: {
        nomLatin: 'BENMOUSSA',
        prenomLatin: 'TEST',
        dateNaissance: '20/05/1990',
        numeroIdentite: '0987654322',
        nationalite: 'Algérienne',
        dateExpiration: '01/01/2027',
        confianceOcr: 0.55
      },
      anomalies: [
        {
          code: 'FACE_NO_MATCH',
          champConcerne: 'photo',
          severite: 'CRITIQUE',
          description: 'Le visage du selfie ne correspond pas à la photo du document',
          valeurAttendue: '≥ 0.75',
          valeurTrouvee: '0.42'
        },
        {
          code: 'ID_NUMBER_MISMATCH',
          champConcerne: 'numero_identite',
          severite: 'CRITIQUE',
          description: 'Numéro d\'identité incohérent',
          valeurAttendue: '0987654321',
          valeurTrouvee: '0987654322'
        }
      ]
    }
  },

  // Cas 4 — En attente (vient d'être soumise)
  {
    id: 'dem-004',
    numeroSuivi: 'ECH-2026-D4F123',
    assureId: 'user-001',
    dateSoumission: new Date().toISOString(),
    statut: 'EN_ATTENTE',
    donneesFormulaire: {
      nomLatin: 'Benmoussa',
      prenomLatin: 'Ahmed',
      dateNaissance: '1990-05-20',
      numeroIdentite: '1234567890'
    },
    documents: [{
      typeDocument: 'PASSEPORT',
      typeDeclare: 'PASSEPORT',
      dateTelechargement: new Date().toISOString(),
      taille: 310000,
      format: 'image/jpeg',
      valide: null
    }],
    photos: [{
      typePhoto: 'SELFIE_ASSURE',
      dateTelechargement: new Date().toISOString(),
      taille: 190000,
      format: 'image/jpeg',
      visageDetecte: null
    }],
  },

  // Cas 5 — En cours d'analyse
  {
    id: 'dem-005',
    numeroSuivi: 'ECH-2026-E9A456',
    assureId: 'user-001',
    dateSoumission: '2026-05-25T11:00:00Z',
    statut: 'EN_COURS_ANALYSE',
    donneesFormulaire: {
      nomLatin: 'Benmoussa',
      prenomLatin: 'Ahmed',
      dateNaissance: '1990-05-20',
      numeroIdentite: '1234567890'
    },
    documents: [],
    photos: []
  },

  // Cas 6 — Compléments requis
  {
    id: 'dem-006',
    numeroSuivi: 'ECH-2026-F1B789',
    assureId: 'user-001',
    dateSoumission: '2026-05-22T16:45:00Z',
    statut: 'EN_ATTENTE_COMPLEMENTS',
    motifRejet: 'La photo du document est illisible — veuillez fournir un scan de meilleure qualité.',
    scoreGlobal: 0.58,
    donneesFormulaire: {
      nomLatin: 'Benmoussa',
      prenomLatin: 'Ahmed',
      dateNaissance: '1990-05-20',
      numeroIdentite: '1234567890'
    },
    documents: [],
    photos: []
  }

];

// ═══════════════════════════════════════════════════════════
// NOTIFICATIONS
// ═══════════════════════════════════════════════════════════

export const MOCK_NOTIFICATIONS: Notification[] = [
  {
    id: 'notif-001',
    destinataireId: 'user-001',
    demandeId: 'dem-001',
    numeroSuivi: 'ECH-2026-A3F7C2',
    dateEnvoi: '2026-05-25T10:30:08Z',
    typeNotification: 'VALIDATION_DEMANDE',
    contenu: 'Votre demande ECH-2026-A3F7C2 a été validée automatiquement. Votre carte e-Chifa sera disponible prochainement.',
    lue: false
  },
  {
    id: 'notif-002',
    destinataireId: 'user-001',
    demandeId: 'dem-002',
    numeroSuivi: 'ECH-2026-B7D912',
    dateEnvoi: '2026-05-24T14:20:15Z',
    typeNotification: 'DOSSIER_EN_ATTENTE',
    contenu: 'Votre demande ECH-2026-B7D912 est en cours d\'examen par nos agents. Nous vous informerons dès qu\'une décision sera prise.',
    lue: false
  },
  {
    id: 'notif-003',
    destinataireId: 'user-001',
    demandeId: 'dem-003',
    numeroSuivi: 'ECH-2026-C2E541',
    dateEnvoi: '2026-05-23T09:15:12Z',
    typeNotification: 'REJET_DEMANDE',
    contenu: 'Votre demande ECH-2026-C2E541 a été rejetée automatiquement. Motif : Score insuffisant: 31%.',
    lue: true
  },
  {
    id: 'notif-004',
    destinataireId: 'user-001',
    demandeId: 'dem-006',
    numeroSuivi: 'ECH-2026-F1B789',
    dateEnvoi: '2026-05-22T17:00:00Z',
    typeNotification: 'DEMANDE_COMPLEMENTS',
    contenu: 'Des documents complémentaires sont requis pour votre demande ECH-2026-F1B789. Motif : La photo du document est illisible.',
    lue: true
  }
];

// ═══════════════════════════════════════════════════════════
// FILE D'ATTENTE AGENT
// ═══════════════════════════════════════════════════════════

export const MOCK_FILE_ATTENTE: DemandeResponse[] = [
  MOCK_DEMANDES[1], // dem-002 : EN_ATTENTE_TRAITEMENT_MANUEL avec anomalies
  {
    id: 'dem-007',
    numeroSuivi: 'ECH-2026-G5C234',
    assureId: 'user-002',
    dateSoumission: '2026-05-24T08:30:00Z',
    statut: 'EN_ATTENTE_TRAITEMENT_MANUEL',
    scoreGlobal: 0.67,
    donneesFormulaire: {
      nomLatin: 'Benali',
      prenomLatin: 'Fatima',
      dateNaissance: '1985-03-15',
      numeroIdentite: '9876543210'
    },
    documents: [{
      typeDocument: 'PASSEPORT',
      typeDeclare: 'PASSEPORT',
      dateTelechargement: '2026-05-24T08:30:00Z',
      taille: 290000,
      format: 'image/jpeg',
      valide: true
    }],
    photos: [{
      typePhoto: 'SELFIE_ASSURE',
      dateTelechargement: '2026-05-24T08:30:00Z',
      taille: 175000,
      format: 'image/jpeg',
      visageDetecte: true
    }],
    resultatAnalyseIa: {
      dateAnalyse: '2026-05-24T08:30:18Z',
      scoreSimilariteFaciale: 0.78,
      scoreVerification: 0.58,
      scoreConfianceGlobal: 0.67,
      decision: 'REVISION_MANUELLE',
      dureeTraitementMs: 5100,
      donneesExtraites: {
        nomLatin: 'BENALI',
        prenomLatin: 'FATIMA',
        dateNaissance: '15/03/1985',
        numeroIdentite: '9876543210',
        nationalite: 'Algérienne',
        dateExpiration: '20/08/2030',
        confianceOcr: 0.71
      },
      anomalies: [
        {
          code: 'OCR_LOW_CONFIDENCE',
          champConcerne: 'date_naissance',
          severite: 'AVERTISSEMENT',
          description: 'La date de naissance extraite a une faible confiance OCR',
          valeurAttendue: '1985-03-15',
          valeurTrouvee: '1985-08-15'
        }
      ]
    }
  },
  {
    id: 'dem-008',
    numeroSuivi: 'ECH-2026-H3K567',
    assureId: 'user-003',
    dateSoumission: '2026-05-23T15:45:00Z',
    statut: 'EN_ATTENTE_TRAITEMENT_MANUEL',
    scoreGlobal: 0.72,
    donneesFormulaire: {
      nomLatin: 'Meziane',
      prenomLatin: 'Karim',
      dateNaissance: '1978-11-28',
      numeroIdentite: '5566778899'
    },
    documents: [{
      typeDocument: 'PERMIS_CONDUIRE',
      typeDeclare: 'PERMIS_CONDUIRE',
      dateTelechargement: '2026-05-23T15:45:00Z',
      taille: 220000,
      format: 'image/jpeg',
      valide: true
    }],
    photos: [{
      typePhoto: 'SELFIE_ASSURE',
      dateTelechargement: '2026-05-23T15:45:00Z',
      taille: 188000,
      format: 'image/jpeg',
      visageDetecte: true
    }],
    resultatAnalyseIa: {
      dateAnalyse: '2026-05-23T15:45:22Z',
      scoreSimilariteFaciale: 0.82,
      scoreVerification: 0.64,
      scoreConfianceGlobal: 0.72,
      decision: 'REVISION_MANUELLE',
      dureeTraitementMs: 3900,
      donneesExtraites: {
        nomLatin: 'MEZIANE',
        prenomLatin: 'KARIM',
        dateNaissance: '28/11/1978',
        numeroIdentite: '5566778899',
        nationalite: 'Algérienne',
        dateExpiration: '05/02/2026',
        confianceOcr: 0.82
      },
      anomalies: [
        {
          code: 'DOCUMENT_EXPIRED',
          champConcerne: 'date_expiration',
          severite: 'CRITIQUE',
          description: 'Le document d\'identité est expiré',
          valeurAttendue: 'Date > 2026-05-23',
          valeurTrouvee: '05/02/2026'
        }
      ]
    }
  }
];

// ═══════════════════════════════════════════════════════════
// CONFIGURATION SEUILS
// ═══════════════════════════════════════════════════════════

export const MOCK_SEUILS = {
  seuilValidationAuto: 0.85,
  seuilRejetAuto: 0.40,
  seuilSimilariteFaciale: 0.75,
  dateModification: '2026-05-01T09:00:00Z',
  actif: true
};

// ═══════════════════════════════════════════════════════════
// STATISTIQUES DASHBOARD ADMIN
// ═══════════════════════════════════════════════════════════

export const MOCK_STATS = {
  totalDemandes: 1247,
  valideesAuto: 892,
  validesManuellement: 187,
  rejetees: 95,
  enAttente: 73,
  tauxValidationAuto: 87.3,
  tempsMoyenTraitement: 4.2,
  demandesAujourdHui: 38
};


export const MOCK_DONNEES_CNAS: Record<string, any> = {
  '1234567890': {
    numeroAffiliation: '12345678901',
    nomLatin:    'BENMOUSSA',
    nomAr:       'بن موسى',
    prenomLatin: 'AHMED',
    prenomAr:    'أحمد',
    dateNaissance:    '1990-05-20',
    numeroIdentite:   '1234567890',
    statutAffiliation: 'ACTIF',
    photoReference:   null
  },
  '9876543210': {
    numeroAffiliation: '98765432100',
    nomLatin:    'BENALI',
    nomAr:       'بن علي',
    prenomLatin: 'FATIMA',
    prenomAr:    'فاطمة',
    dateNaissance:    '1985-03-15',
    numeroIdentite:   '9876543210',
    statutAffiliation: 'ACTIF',
    photoReference:   null
  },
  '5566778899': {
    numeroAffiliation: '55667788990',
    nomLatin:    'MEZIANE',
    nomAr:       'مزيان',
    prenomLatin: 'KARIM',
    prenomAr:    'كريم',
    dateNaissance:    '1978-11-28',
    numeroIdentite:   '5566778899',
    statutAffiliation: 'ACTIF',
    photoReference:   null
  }
};

export const MOCK_UTILISATEURS = [
  {
    id: 'u-001',
    nomComplet: 'Salah Mihoubi',
    email: 'agent@cnas.dz',
    role: 'AGENT_CNAS',
    actif: true,
    dateCreation: '2026-01-15T09:00:00Z',
    dernierLogin: '2026-05-31T08:30:00Z'
  },
  {
    id: 'u-002',
    nomComplet: 'Fatima Benali',
    email: 'agent2@cnas.dz',
    role: 'AGENT_CNAS',
    actif: true,
    dateCreation: '2026-02-10T09:00:00Z',
    dernierLogin: '2026-05-30T14:20:00Z'
  },
  {
    id: 'u-003',
    nomComplet: 'Karim Meziane',
    email: 'agent3@cnas.dz',
    role: 'AGENT_CNAS',
    actif: false,
    dateCreation: '2026-01-20T09:00:00Z',
    dernierLogin: '2026-04-15T11:00:00Z'
  },
  {
    id: 'u-004',
    nomComplet: 'Admin DMSI',
    email: 'admin@cnas.dz',
    role: 'ADMINISTRATEUR',
    actif: true,
    dateCreation: '2026-01-01T09:00:00Z',
    dernierLogin: '2026-06-01T09:00:00Z'
  }
];

export const MOCK_AUDIT_LOGS = [
  {
    id: 'log-001',
    dateAction: '2026-05-31T10:30:00Z',
    action: 'DECISION_PRISE',
    utilisateurId: 'agent-001',
    demandeId: 'dem-001',
    details: 'Décision: VALIDE | Score: 0.91 | Statut: VALIDEE_AUTOMATIQUEMENT'
  },
  {
    id: 'log-002',
    dateAction: '2026-05-31T09:15:00Z',
    action: 'DEMANDE_SOUMISE',
    utilisateurId: 'user-001',
    demandeId: 'dem-004',
    details: 'Demande soumise: ECH-2026-D4F123'
  },
  {
    id: 'log-003',
    dateAction: '2026-05-30T16:45:00Z',
    action: 'DECISION_PRISE',
    utilisateurId: 'agent-001',
    demandeId: 'dem-002',
    details: 'Décision: REVISION_MANUELLE | Score: 0.62 | Statut: EN_ATTENTE_TRAITEMENT_MANUEL'
  },
  {
    id: 'log-004',
    dateAction: '2026-05-30T14:20:00Z',
    action: 'SEUILS_MODIFIES',
    utilisateurId: 'admin-001',
    demandeId: null,
    details: 'Seuil validation: 0.85 | Seuil rejet: 0.40'
  },
  {
    id: 'log-005',
    dateAction: '2026-05-29T11:00:00Z',
    action: 'COMPTE_CREE',
    utilisateurId: 'admin-001',
    demandeId: null,
    details: 'Compte créé pour agent3@cnas.dz (AGENT_CNAS)'
  }
];
