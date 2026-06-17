package dz.cnas.echifa.common.dto.response;

import dz.cnas.echifa.common.enums.DecisionFlag;
import dz.cnas.echifa.common.enums.Severite;
import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.enums.TypeDocument;
import dz.cnas.echifa.common.enums.TypePhoto;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;
import java.util.List;

/**
 * Full demande representation returned to the frontend.
 * Used by both the Assuré (tracking) and Agent (review) interfaces.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class DemandeResponse {

    private String id;
    private String numeroSuivi;
    private String assureId;
    private Instant dateSoumission;
    private Instant dateTraitement;
    private StatutDemande statut;
    private String motifRejet;
    private Double scoreGlobal;

    private DonneesFormulaireDto donneesFormulaire;
    private List<DocumentDto> documents;
    private List<PhotoDto> photos;
    private ResultatAnalyseDto resultatAnalyseIa;

    // ── Nested DTOs ──

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class DonneesFormulaireDto {
        private String nomLatin;
        private String nomAr;
        private String prenomLatin;
        private String prenomAr;
        private String dateNaissance;
        private String numeroIdentite;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class DocumentDto {
        private TypeDocument typeDocument;
        private String typeDeclare;
        private Instant dateTelechargement;
        private Long taille;
        private String format;
        private Boolean valide;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class PhotoDto {
        private TypePhoto typePhoto;
        private Instant dateTelechargement;
        private Long taille;
        private String format;
        private Boolean visageDetecte;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class ResultatAnalyseDto {
        private Instant dateAnalyse;
        private Double scoreSimilariteFaciale;
        private Double scoreVerification;
        private Double scoreConfianceGlobal;
        private DecisionFlag decision;
        private Integer dureeTraitementMs;
        private DonneesExtraitesDto donneesExtraites;
        private List<AnomalieDto> anomalies;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class DonneesExtraitesDto {
        private String nomLatin;
        private String prenomLatin;
        private String dateNaissance;
        private String numeroIdentite;
        private String nationalite;
        private String dateExpiration;
        private Double confianceOcr;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class AnomalieDto {
        private String code;
        private String champConcerne;
        private Severite severite;
        private String description;
        private String valeurAttendue;
        private String valeurTrouvee;
    }
}
