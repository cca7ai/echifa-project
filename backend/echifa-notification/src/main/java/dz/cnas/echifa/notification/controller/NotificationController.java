package dz.cnas.echifa.notification.controller;

import dz.cnas.echifa.common.dto.response.ApiResponse;
import dz.cnas.echifa.notification.model.Notification;
import dz.cnas.echifa.notification.service.ArchivageService;
import dz.cnas.echifa.notification.service.NotificationService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@Tag(name = "Notifications", description = "Boîte de réception des notifications utilisateur")
@RestController
@RequestMapping("/api/notifications")
@RequiredArgsConstructor
@SecurityRequirement(name = "Bearer")
public class NotificationController {

    private final NotificationService notificationService;

    @Operation(
            summary = "Boîte de réception",
            description = "Retourne la liste paginée des notifications de l'utilisateur connecté, triées par date décroissante. " +
                    "Les notifications sont créées par Kafka lors des changements de statut des demandes."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Notifications retournées"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré")
    })
    @GetMapping
    public ResponseEntity<ApiResponse<Page<Notification>>> getNotifications(
            @Parameter(description = "ID de l'utilisateur (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String userId,
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "20") int size) {
        return ResponseEntity.ok(
                ApiResponse.success(notificationService.getNotifications(userId, page, size)));
    }

    @Operation(
            summary = "Compteur de non-lues",
            description = "Retourne le nombre de notifications non lues. Utilisé pour afficher le badge dans l'interface."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Compteur retourné dans `data.nonLues`"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré")
    })
    @GetMapping("/count")
    public ResponseEntity<ApiResponse<Map<String, Long>>> getUnreadCount(
            @Parameter(description = "ID de l'utilisateur (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String userId) {
        long count = notificationService.countNonLues(userId);
        return ResponseEntity.ok(ApiResponse.success(Map.of("nonLues", count)));
    }

    @Operation(
            summary = "Marquer une notification comme lue",
            description = "Marque une notification spécifique comme lue. Le compteur de non-lues est mis à jour en conséquence."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Notification marquée comme lue"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Notification introuvable")
    })
    @PatchMapping("/{id}/lue")
    public ResponseEntity<ApiResponse<Void>> marquerCommeLue(
            @Parameter(description = "Identifiant MongoDB de la notification") @PathVariable String id) {
        notificationService.marquerCommeLue(id);
        return ResponseEntity.ok(ApiResponse.success("Notification marquée comme lue", null));
    }

    @Operation(
            summary = "Tout marquer comme lu",
            description = "Marque toutes les notifications de l'utilisateur comme lues. Remet le compteur à zéro."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Toutes les notifications marquées comme lues"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré")
    })
    @PatchMapping("/lues")
    public ResponseEntity<ApiResponse<Void>> marquerToutesCommeLues(
            @Parameter(description = "ID de l'utilisateur (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String userId) {
        notificationService.marquerToutesCommeLues(userId);
        return ResponseEntity.ok(ApiResponse.success("Toutes les notifications marquées comme lues", null));
    }
    //L'injection
    private final ArchivageService archivageService;

    //l'endpoint
    @PostMapping("/admin/archiver")
    public ResponseEntity<ApiResponse<String>> archiverManuellement() {
        archivageService.archiverManuellement();
        return ResponseEntity.ok(
                ApiResponse.success("Archivage déclenché manuellement", null));
    }
}