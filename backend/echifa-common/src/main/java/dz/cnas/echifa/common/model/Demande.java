package dz.cnas.echifa.common.model;

import dz.cnas.echifa.common.enums.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.index.Indexed;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * Core domain document — represents a complete e-Chifa card request.
 *
 * Placed in echifa-common so it can be shared between:
 *   - echifa-ingestion (creates demandes)
 *   - echifa-validation (reads and updates demandes)
 *
 * All binary files are stored in MinIO — only the object key (chemin_fichier)
 * is persisted here. A full document weighs ~3-5 KB.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Document(collection = "demandes")
@CompoundIndex(name = "idx_statut_date", def = "{'statut': 1, 'date_soumission': 1}")
@CompoundIndex(name = "idx_assure_date", def = "{'assure_id': 1, 'date_soumission': -1}")
public class Demande {

    @Id
    private String id;

    @Indexed(unique = true)
    @Field("numero_suivi")
    private String numeroSuivi;

    @Field("assure_id")
    private String assureId;

    @Field("date_soumission")
    private Instant dateSoumission;

    @Field("date_traitement")
    private Instant dateTraitement;

    @Builder.Default
    private StatutDemande statut = StatutDemande.EN_ATTENTE;

    @Field("motif_rejet")
    private String motifRejet;

    @Field("score_global")
    private Double scoreGlobal;

    @Field("traitee_par")
    private String traiteePar;

    @Field("donnees_formulaire")
    private DonneesFormulaire donneesFormulaire;

    @Builder.Default
    private List<DocumentInfo> documents = new ArrayList<>();

    @Builder.Default
    private List<PhotoInfo> photos = new ArrayList<>();

    @Field("resultat_analyse_ia")
    private ResultatAnalyseIA resultatAnalyseIa;

    // ═══════════════════════════════════════════
    // EMBEDDED SUB-DOCUMENTS
    // ═══════════════════════════════════════════

    @Data @Builder @NoArgsConstructor @AllArgsConstructor
    public static class DonneesFormulaire {
        @Field("nom_latin")   private String nomLatin;
        @Field("nom_ar")      private String nomAr;
        @Field("prenom_latin") private String prenomLatin;
        @Field("prenom_ar")   private String prenomAr;
        @Field("date_naissance") private String dateNaissance;
        @Field("numero_identite") private String numeroIdentite;
        private String adresse;
        private String telephone;
    }

    @Data @Builder @NoArgsConstructor @AllArgsConstructor
    public static class DocumentInfo {
        @Field("type_document")      private TypeDocument typeDocument;
        @Field("type_declare")       private String typeDeclare;
        @Field("chemin_fichier")     private String cheminFichier;
        @Field("date_telechargement") private Instant dateTelechargement;
        private Long taille;
        private String format;
        private Boolean valide;
    }

    @Data @Builder @NoArgsConstructor @AllArgsConstructor
    public static class PhotoInfo {
        @Field("chemin_fichier")     private String cheminFichier;
        @Field("type_photo")         private TypePhoto typePhoto;
        @Field("date_telechargement") private Instant dateTelechargement;
        private Long taille;
        private String format;
        @Field("visage_detecte")     private Boolean visageDetecte;
    }

    @Data @Builder @NoArgsConstructor @AllArgsConstructor
    public static class ResultatAnalyseIA {
        @Field("date_analyse")              private Instant dateAnalyse;
        @Field("score_similarite_faciale")  private Double scoreSimilariteFaciale;
        @Field("score_verification")        private Double scoreVerification;
        @Field("score_confiance_global")    private Double scoreConfianceGlobal;
        private DecisionFlag decision;
        @Field("duree_traitement_ms")       private Integer dureeTraitementMs;
        @Field("donnees_extraites")         private DonneesExtraites donneesExtraites;
        @Builder.Default
        private List<Anomalie> anomalies = new ArrayList<>();
    }

    @Data @Builder @NoArgsConstructor @AllArgsConstructor
    public static class DonneesExtraites {
        @Field("nom_latin")        private String nomLatin;
        @Field("nom_ar")           private String nomAr;
        @Field("prenom_latin")     private String prenomLatin;
        @Field("prenom_ar")        private String prenomAr;
        @Field("date_naissance")   private String dateNaissance;
        @Field("date_expiration")  private String dateExpiration;
        @Field("numero_identite")  private String numeroIdentite;
        private String nationalite;
        @Field("confiance_ocr")    private Double confianceOcr;
    }

    @Data @Builder @NoArgsConstructor @AllArgsConstructor
    public static class Anomalie {
        private String code;
        @Field("champ_concerne")   private String champConcerne;
        private Severite severite;
        private String description;
        @Field("valeur_attendue")  private String valeurAttendue;
        @Field("valeur_trouvee")   private String valeurTrouvee;
    }
}
