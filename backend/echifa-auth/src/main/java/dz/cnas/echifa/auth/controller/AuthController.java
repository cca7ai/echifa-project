package dz.cnas.echifa.auth.controller;

import dz.cnas.echifa.auth.service.AuthService;
import dz.cnas.echifa.common.dto.request.CreateUtilisateurRequest;
import dz.cnas.echifa.common.dto.request.InscriptionRequest;
import dz.cnas.echifa.common.dto.request.LoginRequest;
import dz.cnas.echifa.common.dto.response.ApiResponse;
import dz.cnas.echifa.common.dto.response.AuthResponse;
import dz.cnas.echifa.common.dto.response.UtilisateurResponse;
import dz.cnas.echifa.common.enums.RoleUtilisateur;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@Tag(name = "Authentification", description = "Connexion, inscription et gestion des comptes utilisateurs")
@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
public class AuthController {

    private final AuthService authService;

    // ── PUBLIC ENDPOINTS ────────────────────────────────────────

    @Operation(
            summary = "Connexion",
            description = "Authentifie un utilisateur (Assuré, Agent ou Admin) et retourne un token JWT à utiliser dans l'en-tête `Authorization: Bearer <token>`."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Connexion réussie — token JWT dans `data.token`"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "400", description = "Données invalides (email manquant, format incorrect)"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Identifiants incorrects ou compte désactivé")
    })
    @PostMapping("/login")
    public ResponseEntity<ApiResponse<AuthResponse>> login(
            @Valid @RequestBody LoginRequest request) {

        AuthResponse response = authService.login(request);
        return ResponseEntity.ok(ApiResponse.success("Connexion réussie", response));
    }

    @Operation(
            summary = "Inscription Assuré",
            description = "Crée un nouveau compte Assuré (auto-inscription). Les agents et administrateurs sont créés exclusivement via `POST /api/auth/admin/users`."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "201", description = "Compte Assuré créé — token JWT retourné"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "400", description = "Données invalides ou manquantes"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "409", description = "Email ou numéro d'affiliation déjà utilisé")
    })
    @PostMapping("/register")
    public ResponseEntity<ApiResponse<AuthResponse>> register(
            @Valid @RequestBody InscriptionRequest request) {

        AuthResponse response = authService.register(request);
        return ResponseEntity
                .status(HttpStatus.CREATED)
                .body(ApiResponse.success("Inscription réussie", response));
    }

    /**
     * Bootstrap endpoint — crée le premier admin si aucun n'existe.
     * Retourne 409 si un admin existe déjà.
     * À désactiver après la mise en production.
     */
    @PostMapping("/bootstrap-admin")
    public ResponseEntity<ApiResponse<AuthResponse>> bootstrapAdmin(
            @RequestBody CreateUtilisateurRequest request) {

        AuthResponse response = authService.bootstrapAdmin(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success("Administrateur créé", response));
    }

    // ── AUTHENTICATED ENDPOINTS ─────────────────────────────────

    @Operation(
            summary = "Mon profil",
            description = "Retourne le profil complet de l'utilisateur authentifié. L'identité est extraite du token JWT."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Profil retourné"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token absent ou expiré")
    })
    @SecurityRequirement(name = "Bearer")
    @GetMapping("/me")
    public ResponseEntity<ApiResponse<UtilisateurResponse>> getProfile(
            Authentication authentication) {

        String userId = (String) authentication.getPrincipal();
        UtilisateurResponse response = authService.getProfile(userId);
        return ResponseEntity.ok(ApiResponse.success(response));
    }

    // ── ADMIN ENDPOINTS ─────────────────────────────────────────

    @Operation(
            summary = "Créer un utilisateur (Admin)",
            description = "Crée un compte Agent CNAS ou Administrateur. Réservé aux administrateurs."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "201", description = "Utilisateur créé"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "400", description = "Données invalides"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "403", description = "Accès refusé — rôle ADMINISTRATEUR requis"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "409", description = "Email déjà utilisé")
    })
    @SecurityRequirement(name = "Bearer")
    @PostMapping("/admin/users")
    @PreAuthorize("hasRole('ADMINISTRATEUR')")
    public ResponseEntity<ApiResponse<UtilisateurResponse>> createUser(
            @Valid @RequestBody CreateUtilisateurRequest request) {

        UtilisateurResponse response = authService.createUtilisateur(request);
        return ResponseEntity
                .status(HttpStatus.CREATED)
                .body(ApiResponse.success("Utilisateur créé", response));
    }

    @Operation(
            summary = "Lister les utilisateurs (Admin)",
            description = "Retourne la liste des utilisateurs filtrée par rôle. Par défaut retourne les agents CNAS."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Liste retournée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "403", description = "Accès refusé — rôle ADMINISTRATEUR requis")
    })
    @SecurityRequirement(name = "Bearer")
    @GetMapping("/admin/users")
    @PreAuthorize("hasRole('ADMINISTRATEUR')")
    public ResponseEntity<ApiResponse<List<UtilisateurResponse>>> listUsers(
            @Parameter(description = "Filtre par rôle : ASSURE, AGENT_CNAS ou ADMINISTRATEUR")
            @RequestParam(required = false) RoleUtilisateur role) {

        List<UtilisateurResponse> users;
        if (role != null) {
            users = authService.listByRole(role);
        } else {
            users = authService.listByRole(RoleUtilisateur.AGENT_CNAS);
        }
        return ResponseEntity.ok(ApiResponse.success(users));
    }

    @Operation(
            summary = "Activer / désactiver un utilisateur (Admin)",
            description = "Bascule le statut actif/inactif d'un utilisateur. Un utilisateur inactif ne peut plus se connecter."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Statut modifié"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "403", description = "Accès refusé — rôle ADMINISTRATEUR requis"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Utilisateur introuvable")
    })
    @SecurityRequirement(name = "Bearer")
    @PatchMapping("/admin/users/{id}/toggle")
    @PreAuthorize("hasRole('ADMINISTRATEUR')")
    public ResponseEntity<ApiResponse<UtilisateurResponse>> toggleUserActive(
            @Parameter(description = "Identifiant MongoDB de l'utilisateur") @PathVariable String id) {

        UtilisateurResponse response = authService.toggleActive(id);
        return ResponseEntity.ok(ApiResponse.success("Statut modifié", response));
    }
}