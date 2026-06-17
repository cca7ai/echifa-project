package dz.cnas.echifa.validation.model;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.Indexed;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import java.time.Instant;

/**
 * IA decision thresholds.
 * score >= seuilValidationAuto  → VALIDEE_AUTOMATIQUEMENT
 * score <  seuilRejetAuto       → REJETEE_AUTOMATIQUEMENT
 * between                       → EN_ATTENTE_TRAITEMENT_MANUEL
 */
@Data @Builder @NoArgsConstructor @AllArgsConstructor
@Document(collection = "configuration_seuils")
public class ConfigurationSeuils {
    @Id
    private String id;

    @Field("seuil_validation_auto")
    @Builder.Default private Double seuilValidationAuto = 0.70;  // score >= 70% → validation auto

    @Field("seuil_rejet_auto")
    @Builder.Default private Double seuilRejetAuto = 0.20;  // score < 20% → rejet auto

    @Field("seuil_similarite_faciale")
    @Builder.Default private Double seuilSimilariteFaciale = 0.75;

    // ── Poids du scoring global (doivent sommer à 1.0) ───────────────────────
    @Field("poids_correspondance_faciale")
    @Builder.Default private Double poidsCorrespondanceFaciale = 0.30;

    @Field("poids_verification_identite")
    @Builder.Default private Double poidsVerificationIdentite = 0.30;

    @Field("poids_completude")
    @Builder.Default private Double poidsCompletude = 0.15;

    @Field("poids_qualite_document")
    @Builder.Default private Double poidsQualiteDocument = 0.15;

    @Field("poids_classification")
    @Builder.Default private Double poidsClassification = 0.10;

    // ── Poids des champs d'identité (doivent sommer à 1.0) ───────────────────
    @Field("poids_champ_nom")
    @Builder.Default private Double poidsChampNom = 0.20;

    @Field("poids_champ_prenom")
    @Builder.Default private Double poidsChampPrenom = 0.15;

    @Field("poids_champ_date_naissance")
    @Builder.Default private Double poidsChampDateNaissance = 0.20;

    @Field("poids_champ_numero_identite")
    @Builder.Default private Double poidsChampNumeroIdentite = 0.15;

    @Field("poids_champ_nationalite")
    @Builder.Default private Double poidsChampNationalite = 0.05;

    @Field("poids_champ_sexe")
    @Builder.Default private Double poidsChampSexe = 0.10;

    @Field("poids_champ_date_expiration")
    @Builder.Default private Double poidsChampDateExpiration = 0.05;

    @Field("poids_champ_lieu_naissance")
    @Builder.Default private Double poidsChampLieuNaissance = 0.05;

    @Field("poids_champ_adresse")
    @Builder.Default private Double poidsChampAdresse = 0.05;

    @Field("date_modification")
    private Instant dateModification;

    @Field("modifie_par")
    private String modifiePar;

    @Indexed
    @Builder.Default private Boolean actif = true;
}
