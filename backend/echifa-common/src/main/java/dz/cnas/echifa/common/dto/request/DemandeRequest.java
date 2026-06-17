package dz.cnas.echifa.common.dto.request;

import dz.cnas.echifa.common.enums.TypeDocument;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Schema(description = "Données du formulaire de demande (partie JSON du multipart). Les fichiers selfie et document sont envoyés séparément.")
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class DemandeRequest {

    @Schema(description = "Type du document d'identité fourni", example = "CARTE_NATIONALE_IDENTITE")
    @NotNull(message = "Le type de document est obligatoire")
    private TypeDocument typeDocument;

    @Schema(description = "Nom de famille en caractères latins (tel qu'il apparaît sur le document)", example = "DUPONT")
    @NotBlank(message = "Le nom est obligatoire")
    private String nomLatin;

    @Schema(description = "Nom de famille en arabe (optionnel)", example = "دوبون")
    private String nomAr;

    @Schema(description = "Prénom en caractères latins", example = "Ahmed")
    @NotBlank(message = "Le prénom est obligatoire")
    private String prenomLatin;

    @Schema(description = "Prénom en arabe (optionnel)", example = "أحمد")
    private String prenomAr;

    @Schema(description = "Date de naissance au format yyyy-MM-dd", example = "1985-06-15")
    @NotBlank(message = "La date de naissance est obligatoire")
    private String dateNaissance;

    @Schema(description = "Numéro du document d'identité", example = "123456789")
    @NotBlank(message = "Le numéro d'identité est obligatoire")
    private String numeroIdentite;

    @Schema(description = "Adresse postale (optionnelle)", example = "12 Rue des Martyrs, Alger")
    private String adresse;

    @Schema(description = "Numéro de téléphone (optionnel)", example = "0555123456")
    private String telephone;
}