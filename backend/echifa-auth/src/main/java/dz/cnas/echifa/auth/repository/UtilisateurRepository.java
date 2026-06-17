package dz.cnas.echifa.auth.repository;

import dz.cnas.echifa.auth.model.Utilisateur;
import dz.cnas.echifa.common.enums.RoleUtilisateur;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

/**
 * MongoDB repository for the 'utilisateurs' collection.
 *
 * Spring Data MongoDB generates the implementation at runtime
 * based on method names — no manual queries needed for standard operations.
 */
@Repository
public interface UtilisateurRepository extends MongoRepository<Utilisateur, String> {

    /**
     * Used by authentication: find user by email regardless of role.
     */
    Optional<Utilisateur> findByEmail(String email);

    /**
     * Used by Assuré login (alternative to email login).
     */
    Optional<Utilisateur> findByNumeroAffiliation(String numeroAffiliation);

    /**
     * Check if email is already taken (registration validation).
     */
    boolean existsByEmail(String email);

    /**
     * Check if affiliation number is already registered.
     */
    boolean existsByNumeroAffiliation(String numeroAffiliation);

    /**
     * Check if agent matricule is already registered.
     */
    boolean existsByMatricule(String matricule);

    /**
     * Check if at least one user with the given role exists (used for bootstrap guard).
     */
    boolean existsByRole(RoleUtilisateur role);

    /**
     * List users by role (e.g., list all agents for admin dashboard).
     */
    List<Utilisateur> findByRole(RoleUtilisateur role);

    /**
     * List active/inactive users by role.
     */
    List<Utilisateur> findByRoleAndActif(RoleUtilisateur role, boolean actif);
}
