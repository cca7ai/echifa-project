package dz.cnas.echifa.common.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Schema(description = "Données d'inscription pour un assuré. Les agents et admins sont créés via POST /api/auth/admin/users.")
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class InscriptionRequest {

    @Schema(description = "Numéro d'affiliation CNAS", example = "123456789012")
    @NotBlank(message = "Le numéro d'affiliation est obligatoire")
    private String numeroAffiliation;

    @Schema(description = "Nom de famille en caractères latins", example = "DUPONT")
    @NotBlank(message = "Le nom (latin) est obligatoire")
    private String nomLatin;

    @Schema(description = "Nom de famille en arabe (optionnel)", example = "دوبون")
    private String nomAr;

    @Schema(description = "Prénom en caractères latins", example = "Ahmed")
    @NotBlank(message = "Le prénom (latin) est obligatoire")
    private String prenomLatin;

    @Schema(description = "Prénom en arabe (optionnel)", example = "أحمد")
    private String prenomAr;

    @Schema(description = "Adresse email", example = "ahmed.dupont@example.com")
    @NotBlank(message = "L'email est obligatoire")
    @Email(message = "Format d'email invalide")
    private String email;

    @Schema(description = "Mot de passe (min. 8 caractères)", example = "MonMotDePasse123")
    @NotBlank(message = "Le mot de passe est obligatoire")
    @Size(min = 8, message = "Le mot de passe doit contenir au moins 8 caractères")
    private String motDePasse;

    @Schema(description = "Date de naissance au format yyyy-MM-dd", example = "1985-06-15")
    @NotNull(message = "La date de naissance est obligatoire")
    private String dateNaissance;

    @Schema(description = "Adresse postale (optionnelle)", example = "12 Rue des Martyrs, Alger")
    private String adresse;

    @Schema(description = "Numéro de téléphone (optionnel)", example = "0555123456")
    private String telephone;

    @Schema(description = "Numéro du document d'identité (CIN ou passeport)", example = "123456789")
    @NotBlank(message = "Le numéro d'identité est obligatoire")
    private String numeroIdentite;
}