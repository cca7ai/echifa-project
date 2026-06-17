package dz.cnas.echifa.common.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Schema(description = "Identifiants de connexion")
@Data
@NoArgsConstructor
@AllArgsConstructor
public class LoginRequest {

    @Schema(description = "Adresse email de l'utilisateur", example = "assure.dupont@example.com")
    @NotBlank(message = "L'email est obligatoire")
    @Email(message = "Format d'email invalide")
    private String email;

    @Schema(description = "Mot de passe (min. 8 caractères)", example = "MonMotDePasse123")
    @NotBlank(message = "Le mot de passe est obligatoire")
    private String motDePasse;
}