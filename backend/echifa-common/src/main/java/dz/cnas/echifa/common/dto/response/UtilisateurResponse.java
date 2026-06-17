package dz.cnas.echifa.common.dto.response;

import dz.cnas.echifa.common.enums.RoleUtilisateur;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

/**
 * Safe user representation — never exposes the password hash.
 * Used for admin user listings and profile endpoints.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class UtilisateurResponse {

    private String id;
    private String nomLatin;
    private String nomAr;
    private String prenomLatin;
    private String prenomAr;
    private String email;
    private RoleUtilisateur role;
    private Instant dateCreation;
    private boolean actif;

    // Assuré fields
    private String numeroAffiliation;
    private String telephone;

    // Agent fields
    private String matricule;
    private String agence;

    // Admin fields
    private String niveauAcces;

    private Instant dernierLogin;
}
