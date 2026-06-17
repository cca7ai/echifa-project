package dz.cnas.echifa.common.dto.request;

import dz.cnas.echifa.common.enums.RoleUtilisateur;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Schema(description = "Données pour la création d'un Agent CNAS ou Administrateur. Réservé aux administrateurs.")
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class CreateUtilisateurRequest {

    @Schema(description = "Nom de famille en caractères latins", example = "BENALI")
    @NotBlank(message = "Le nom (latin) est obligatoire")
    private String nomLatin;

    @Schema(description = "Nom de famille en arabe (optionnel)", example = "بن علي")
    private String nomAr;

    @Schema(description = "Prénom en caractères latins", example = "Karim")
    @NotBlank(message = "Le prénom (latin) est obligatoire")
    private String prenomLatin;

    @Schema(description = "Prénom en arabe (optionnel)", example = "كريم")
    private String prenomAr;

    @Schema(description = "Adresse email professionnelle", example = "k.benali@cnas.dz")
    @NotBlank(message = "L'email est obligatoire")
    @Email(message = "Format d'email invalide")
    private String email;

    @Schema(description = "Mot de passe initial (min. 8 caractères) — l'agent devra le changer à la première connexion", example = "MotDePasseTemp123")
    @NotBlank(message = "Le mot de passe est obligatoire")
    @Size(min = 8, message = "Le mot de passe doit contenir au moins 8 caractères")
    private String motDePasse;

    @Schema(description = "Rôle attribué", example = "AGENT_CNAS", allowableValues = {"AGENT_CNAS", "ADMINISTRATEUR"})
    @NotNull(message = "Le rôle est obligatoire")
    private RoleUtilisateur role;

    @Schema(description = "Matricule CNAS (requis pour AGENT_CNAS)", example = "AG-2024-00042")
    private String matricule;

    @Schema(description = "Agence d'affectation (requis pour AGENT_CNAS)", example = "Agence Alger Centre")
    private String agence;

    @Schema(description = "Niveau d'accès (requis pour ADMINISTRATEUR)", example = "SUPER_ADMIN")
    private String niveauAcces;
}