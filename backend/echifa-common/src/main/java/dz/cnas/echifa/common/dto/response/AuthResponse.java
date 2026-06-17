package dz.cnas.echifa.common.dto.response;

import dz.cnas.echifa.common.enums.RoleUtilisateur;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Schema(description = "Réponse retournée après une connexion ou inscription réussie")
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AuthResponse {

    @Schema(description = "Token JWT à inclure dans l'en-tête Authorization: Bearer <token>", example = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...")
    private String token;

    @Schema(description = "Identifiant MongoDB de l'utilisateur", example = "64b3f2a1c9e4b12a3d456789")
    private String userId;

    @Schema(description = "Adresse email de l'utilisateur", example = "ahmed.dupont@example.com")
    private String email;

    @Schema(description = "Nom complet pour affichage (Prénom Nom)", example = "Ahmed DUPONT")
    private String nomComplet;

    @Schema(description = "Rôle de l'utilisateur — détermine les permissions", example = "ASSURE")
    private RoleUtilisateur role;
}