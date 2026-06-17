package dz.cnas.echifa.audit.controller;

import dz.cnas.echifa.audit.model.AuditLog;
import dz.cnas.echifa.audit.service.AuditService;
import dz.cnas.echifa.common.dto.response.ApiResponse;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@Tag(name = "Audit", description = "Consultation des journaux d'audit — accès réservé aux administrateurs")
@RestController
@RequestMapping("/api/audit")
@RequiredArgsConstructor
@SecurityRequirement(name = "Bearer")
public class AuditController {

    private final AuditService auditService;

    @Operation(
            summary = "Tous les logs d'audit",
            description = "Retourne l'ensemble des entrées d'audit, toutes actions et tous utilisateurs confondus, triés par date décroissante."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Logs retournés"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "403", description = "Accès refusé — rôle ADMINISTRATEUR requis")
    })
    @GetMapping
    public ResponseEntity<ApiResponse<Page<AuditLog>>> getAll(
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "50") int size) {
        return ResponseEntity.ok(ApiResponse.success(auditService.getAll(page, size)));
    }

    @Operation(
            summary = "Logs d'un utilisateur",
            description = "Retourne toutes les actions effectuées par un utilisateur donné, triées par date décroissante."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Logs retournés"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Aucun log pour cet utilisateur")
    })
    @GetMapping("/utilisateur/{userId}")
    public ResponseEntity<ApiResponse<Page<AuditLog>>> getByUser(
            @Parameter(description = "Identifiant MongoDB de l'utilisateur") @PathVariable String userId,
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "20") int size) {
        return ResponseEntity.ok(
                ApiResponse.success(auditService.getByUtilisateur(userId, page, size)));
    }

    @Operation(
            summary = "Historique d'une demande",
            description = "Retourne la chronologie complète de toutes les actions effectuées sur une demande donnée " +
                    "(soumission, analyse IA, décision agent, notification, etc.)."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Historique retourné"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Aucun log pour cette demande")
    })
    @GetMapping("/demande/{demandeId}")
    public ResponseEntity<ApiResponse<Page<AuditLog>>> getByDemande(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String demandeId,
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "20") int size) {
        return ResponseEntity.ok(
                ApiResponse.success(auditService.getByDemande(demandeId, page, size)));
    }

    @Operation(
            summary = "Logs par type d'action",
            description = "Filtre les logs par type d'action. Exemples : `DEMANDE_SOUMISE`, `DECISION_PRISE`, `UTILISATEUR_CREE`, `CONNEXION`."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Logs filtrés retournés"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "400", description = "Type d'action inconnu")
    })
    @GetMapping("/action/{action}")
    public ResponseEntity<ApiResponse<Page<AuditLog>>> getByAction(
            @Parameter(description = "Type d'action (ex: DEMANDE_SOUMISE, DECISION_PRISE)") @PathVariable String action,
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "20") int size) {
        return ResponseEntity.ok(
                ApiResponse.success(auditService.getByAction(action, page, size)));
    }
}