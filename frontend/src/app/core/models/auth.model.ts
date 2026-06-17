export interface LoginRequest {
  email: string;
  motDePasse: string;
}

export interface InscriptionRequest {
  numeroAffiliation: string;
  nomLatin: string;
  nomAr?: string;
  prenomLatin: string;
  prenomAr?: string;
  email: string;
  motDePasse: string;
  dateNaissance: string;
  adresse?: string;
  telephone?: string;
  numeroIdentite: string;
}

export interface AuthResponse {
  token: string;
  userId: string;
  email: string;
  nomComplet: string;
  role: 'ASSURE' | 'AGENT_CNAS' | 'ADMINISTRATEUR';
}

export interface ApiResponse<T> {
  success: boolean;
  message?: string;
  data?: T;
  timestamp?: string;
}
