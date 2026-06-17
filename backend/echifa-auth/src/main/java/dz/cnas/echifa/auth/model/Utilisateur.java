package dz.cnas.echifa.auth.model;

import dz.cnas.echifa.common.enums.RoleUtilisateur;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.Indexed;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

/**
 * Represents all user types in the system: Assuré, Agent CNAS, Administrateur.
 *
 * Uses the "Single Collection Inheritance" pattern — one MongoDB collection
 * with a discriminator field (role) that determines which fields are populated.
 *
 * Why? Authentication needs to find a user by email without knowing their role.
 * A single findByEmail query is simpler and faster than searching 3 collections.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Document(collection = "utilisateurs")
public class Utilisateur {

    @Id
    private String id;

    // ── Common fields (all roles) ──────────────────────────────

    @Field("nom_latin")
    private String nomLatin;

    @Field("nom_ar")
    private String nomAr;

    @Field("prenom_latin")
    private String prenomLatin;

    @Field("prenom_ar")
    private String prenomAr;

    @Indexed(unique = true)
    private String email;

    @Field("mot_de_passe")
    private String motDePasse;

    private RoleUtilisateur role;

    @Field("date_creation")
    @Builder.Default
    private Instant dateCreation = Instant.now();

    @Builder.Default
    private boolean actif = true;

    // ── Assuré-specific fields ─────────────────────────────────

    @Indexed(unique = true, sparse = true)
    @Field("numero_affiliation")
    private String numeroAffiliation;

    @Field("date_naissance")
    private LocalDate dateNaissance;

    private String adresse;
    private String telephone;

    @Field("numero_identite")
    private String numeroIdentite;

    @Field("questions_secretes")
    private List<QuestionSecrete> questionsSecretes;

    @Field("dernier_login")
    private Instant dernierLogin;

    // ── Agent CNAS-specific fields ─────────────────────────────

    @Indexed(unique = true, sparse = true)
    private String matricule;

    private String agence;

    // ── Administrateur-specific fields ─────────────────────────

    @Field("niveau_acces")
    private String niveauAcces;

    /**
     * Embedded sub-document for security questions.
     * Stored directly inside the utilisateur document (no separate collection).
     */
    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class QuestionSecrete {
        private String question;

        @Field("reponse_hashee")
        private String reponseHashee;
    }
}
