export type StatutDemande =
  | 'EN_ATTENTE'
  | 'EN_COURS_ANALYSE'
  | 'VALIDEE_AUTOMATIQUEMENT'
  | 'REJETEE_AUTOMATIQUEMENT'
  | 'EN_ATTENTE_TRAITEMENT_MANUEL'
  | 'VALIDEE_MANUELLEMENT'
  | 'REJETEE_MANUELLEMENT'
  | 'EN_ATTENTE_COMPLEMENTS';

export type TypeDocument = 'CARTE_IDENTITE' | 'PASSEPORT' | 'PERMIS_CONDUIRE';

export interface DemandeRequest {
  typeDocument: TypeDocument;
  nomLatin: string;
  nomAr?: string;
  prenomLatin: string;
  prenomAr?: string;
  dateNaissance: string;
  numeroIdentite: string;
  adresse?: string;
  telephone?: string;
}

export interface DonneesFormulaire {
  nomLatin: string;
  nomAr?: string;
  prenomLatin: string;
  prenomAr?: string;
  dateNaissance: string;
  numeroIdentite: string;
}

export interface AnomalieDto {
  code: string;
  champConcerne: string;
  severite: 'INFO' | 'AVERTISSEMENT' | 'CRITIQUE';
  description: string;
  valeurAttendue?: string;
  valeurTrouvee?: string;
}

export interface ResultatAnalyseDto {
  dateAnalyse: string;
  scoreSimilariteFaciale: number;
  scoreVerification: number;
  scoreConfianceGlobal: number;
  decision: 'VALIDE' | 'REJETE' | 'REVISION_MANUELLE';
  dureeTraitementMs: number;
  donneesExtraites?: {
    nomLatin: string;
    nomAr?: string;
    prenomLatin: string;
    dateNaissance: string;
    numeroIdentite: string;
    nationalite: string;
    dateExpiration: string;
    confianceOcr: number;
  };
  anomalies: AnomalieDto[];
}

export interface DemandeResponse {
  id: string;
  numeroSuivi: string;
  assureId: string;
  dateSoumission: string;
  dateTraitement?: string;
  statut: StatutDemande;
  motifRejet?: string;
  scoreGlobal?: number;
  donneesFormulaire?: DonneesFormulaire;
  documents?: any[];
  photos?: any[];
  resultatAnalyseIa?: ResultatAnalyseDto;
}

export interface PageResponse<T> {
  content: T[];
  totalElements: number;
  totalPages: number;
  number: number;
  size: number;
}
