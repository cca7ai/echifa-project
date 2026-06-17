package dz.cnas.echifa.validation.controller;

import dz.cnas.echifa.common.dto.response.ApiResponse;
import dz.cnas.echifa.common.model.Demande;
import dz.cnas.echifa.validation.dto.AgentStatsDto;
import dz.cnas.echifa.validation.dto.CorrectionsChampDto;
import dz.cnas.echifa.validation.model.DonneesCNAS;
import dz.cnas.echifa.validation.service.AgentService;
import io.minio.GetObjectArgs;
import io.minio.MinioClient;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.io.InputStream;

@Slf4j
@Tag(name = "Agent CNAS", description = "Opérations de révision et décision manuelle des dossiers par les agents CNAS")
@RestController
@RequestMapping("/api/agent")
@RequiredArgsConstructor
@SecurityRequirement(name = "Bearer")
public class AgentController {

    private final AgentService agentService;
    private final MinioClient  minioClient;

    @Operation(summary = "Statistiques du tableau de bord agent",
            description = "Retourne les compteurs agrégés : en attente, traitées aujourd'hui, validées et rejetées au total, temps moyen d'analyse IA.")
    @GetMapping("/stats")
    public ResponseEntity<ApiResponse<AgentStatsDto>> getStats() {
        return ResponseEntity.ok(ApiResponse.success(agentService.getStats()));
    }

    @Operation(summary = "Historique des dossiers traités",
            description = "Retourne les dossiers ayant un statut final (validés, rejetés, compléments), triés par date de traitement décroissante.")
    @GetMapping("/historique")
    public ResponseEntity<ApiResponse<Page<Demande>>> getHistorique(
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "50") int size) {
        return ResponseEntity.ok(ApiResponse.success(agentService.getHistorique(page, size)));
    }

    @Operation(
            summary = "File d'attente de révision",
            description = "Retourne les dossiers en attente de révision manuelle, triés par date de soumission croissante (plus anciens en premier)."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "File d'attente retournée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "403", description = "Accès refusé — rôle AGENT_CNAS requis")
    })
    @GetMapping("/file-attente")
    public ResponseEntity<ApiResponse<Page<Demande>>> getFileAttente(
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "20") int size) {
        return ResponseEntity.ok(ApiResponse.success(agentService.getFileAttente(page, size)));
    }

    @Operation(
            summary = "Détail d'un dossier",
            description = "Retourne le dossier complet d'une demande, incluant les résultats d'analyse IA, les documents, les photos et les données extraites par OCR."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Dossier retourné"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Demande introuvable")
    })
    @GetMapping("/dossiers/{id}")
    public ResponseEntity<ApiResponse<Demande>> getDossier(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id) {
        return ResponseEntity.ok(ApiResponse.success(agentService.getDossier(id)));
    }

    @Operation(
            summary = "Données CNAS de référence d'un dossier",
            description = "Retourne les données CNAS de référence associées au NIN du formulaire. " +
                    "Retourne 404 si aucune entrée n'existe dans la base CNAS pour ce NIN."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Données CNAS trouvées"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Aucune donnée CNAS pour ce NIN")
    })
    @GetMapping("/dossiers/{id}/cnas")
    public ResponseEntity<ApiResponse<DonneesCNAS>> getDonneesCnas(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id) {
        return agentService.getDonneesCnas(id)
                .map(data -> ResponseEntity.ok(ApiResponse.success(data)))
                .orElse(ResponseEntity.status(404)
                        .body(ApiResponse.error("Aucune donnée CNAS pour ce NIN")));
    }

    @Operation(
            summary = "Valider un dossier",
            description = "L'agent valide manuellement le dossier. Le statut passe à `VALIDE` et un événement Kafka est émis pour déclencher la notification de l'assuré."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Demande validée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Demande introuvable"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "409", description = "Demande déjà traitée")
    })
    @PostMapping("/dossiers/{id}/valider")
    public ResponseEntity<ApiResponse<Demande>> valider(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id,
            @Parameter(description = "ID de l'agent (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String agentId) {
        return ResponseEntity.ok(
                ApiResponse.success("Demande validée", agentService.valider(id, agentId)));
    }

    @Operation(
            summary = "Rejeter un dossier",
            description = "L'agent rejette manuellement le dossier avec un motif. Le statut passe à `REJETE`."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Demande rejetée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "400", description = "Motif de rejet manquant"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Demande introuvable"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "409", description = "Demande déjà traitée")
    })
    @PostMapping("/dossiers/{id}/rejeter")
    public ResponseEntity<ApiResponse<Demande>> rejeter(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id,
            @Parameter(description = "ID de l'agent (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String agentId,
            @Parameter(description = "Motif du rejet (affiché à l'assuré)", required = true)
            @RequestParam String motif) {
        return ResponseEntity.ok(
                ApiResponse.success("Demande rejetée", agentService.rejeter(id, agentId, motif)));
    }

    @Operation(
            summary = "Demander des compléments",
            description = "L'agent demande des documents ou informations complémentaires. Le statut passe à `COMPLEMENT_REQUIS`."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Compléments demandés"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Demande introuvable")
    })
    @PostMapping("/dossiers/{id}/complements")
    public ResponseEntity<ApiResponse<Demande>> demanderComplements(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id,
            @Parameter(description = "ID de l'agent (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String agentId,
            @Parameter(description = "Description des compléments attendus", required = true)
            @RequestParam String motif) {
        return ResponseEntity.ok(
                ApiResponse.success("Compléments demandés",
                        agentService.demanderComplements(id, agentId, motif)));
    }

    @Operation(summary = "Servir un fichier depuis MinIO",
            description = "Proxy sécurisé vers MinIO. Le paramètre `path` correspond au champ `cheminFichier` stocké en base (format : `bucket/objectKey`).")
    @GetMapping("/files")
    public ResponseEntity<byte[]> getFile(@RequestParam String path) {
        int slash = path.indexOf('/');
        if (slash < 0) return ResponseEntity.badRequest().build();
        String bucket = path.substring(0, slash);
        String object = path.substring(slash + 1);
        try (InputStream stream = minioClient.getObject(
                GetObjectArgs.builder().bucket(bucket).object(object).build())) {
            byte[] bytes = stream.readAllBytes();
            return ResponseEntity.ok()
                    .contentType(resolveMediaType(object))
                    .body(bytes);
        } catch (Exception e) {
            log.warn("File not found in MinIO: {}", path);
            return ResponseEntity.notFound().build();
        }
    }

    private MediaType resolveMediaType(String filename) {
        if (filename.endsWith(".png"))  return MediaType.IMAGE_PNG;
        if (filename.endsWith(".pdf"))  return MediaType.APPLICATION_PDF;
        if (filename.endsWith(".webp")) return MediaType.parseMediaType("image/webp");
        return MediaType.IMAGE_JPEG;
    }

    @Operation(
            summary = "Sauvegarder les corrections de champs",
            description = "Permet à l'agent de corriger les valeurs des champs formulaire et OCR. " +
                    "Disponible pour les dossiers en attente de traitement manuel et les dossiers auto-traités."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Corrections sauvegardées"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Demande introuvable"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "409", description = "Statut du dossier ne permet pas la modification")
    })
    @PatchMapping("/dossiers/{id}/corrections-champs")
    public ResponseEntity<ApiResponse<Demande>> sauvegarderCorrectionsChamps(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id,
            @RequestBody CorrectionsChampDto dto) {
        return ResponseEntity.ok(
                ApiResponse.success("Corrections sauvegardées",
                        agentService.sauvegarderCorrectionsChamps(id, dto)));
    }

    @Operation(
            summary = "Corriger la décision automatique",
            description = "Permet à l'agent de corriger la décision rendue par le pipeline IA (approuver ou rejeter). " +
                    "Utilisé quand la décision automatique est `REVUE_MANUELLE` ou erronée."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Décision corrigée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Demande introuvable")
    })
    @PatchMapping("/dossiers/{id}/corriger")
    public ResponseEntity<ApiResponse<Demande>> corrigerDecision(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id,
            @Parameter(description = "ID de l'agent (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String agentId,
            @Parameter(description = "`true` pour approuver, `false` pour rejeter", required = true)
            @RequestParam boolean approuver,
            @Parameter(description = "Motif de la correction (obligatoire si rejet)")
            @RequestParam(required = false) String motif) {
        return ResponseEntity.ok(
                ApiResponse.success("Décision corrigée",
                        agentService.corrigerDecisionAuto(id, agentId, approuver, motif)));
    }
}