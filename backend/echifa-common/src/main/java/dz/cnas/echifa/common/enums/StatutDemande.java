package dz.cnas.echifa.common.enums;

/**
 * Cycle de vie complet d'une demande de carte e-Chifa.
 */
public enum StatutDemande {
    EN_ATTENTE,
    EN_COURS_ANALYSE,
    VALIDEE_AUTOMATIQUEMENT,
    REJETEE_AUTOMATIQUEMENT,
    EN_ATTENTE_TRAITEMENT_MANUEL,
    VALIDEE_MANUELLEMENT,
    REJETEE_MANUELLEMENT,
    EN_ATTENTE_COMPLEMENTS
}
