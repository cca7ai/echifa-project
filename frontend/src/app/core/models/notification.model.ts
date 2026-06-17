export type TypeNotification =
  | 'VALIDATION_DEMANDE'
  | 'REJET_DEMANDE'
  | 'DEMANDE_COMPLEMENTS'
  | 'DOSSIER_EN_ATTENTE'
  | 'ALERTE_SYSTEME';

export interface Notification {
  id: string;
  destinataireId: string;
  demandeId?: string;
  numeroSuivi?: string;
  dateEnvoi: string;
  typeNotification: TypeNotification;
  contenu: string;
  lue: boolean;
}
