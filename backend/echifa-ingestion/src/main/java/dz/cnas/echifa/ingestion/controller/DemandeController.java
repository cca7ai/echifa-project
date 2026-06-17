package dz.cnas.echifa.ingestion.controller;

import dz.cnas.echifa.common.dto.request.DemandeRequest;
import dz.cnas.echifa.common.dto.response.ApiResponse;
import dz.cnas.echifa.common.dto.response.DemandeResponse;
import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.ingestion.service.DemandeService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@Tag(name = "Demandes", description = "Soumission et suivi des demandes de carte e-Chifa")
@RestController
@RequestMapping("/api/demandes")
@RequiredArgsConstructor
@SecurityRequirement(name = "Bearer")
public class DemandeController {

    private final DemandeService demandeService;

    @Operation(
            summary = "Soumettre une demande",
            description = "Soumet une nouvelle demande de carte e-Chifa. La requête est multipart : " +
                    "`donnees` (JSON), `selfie` (photo du demandeur), `document` (scan du document d'identité). " +
                    "L'ID utilisateur est transmis par l'en-tête `X-User-Id` (positionné par la Gateway après validation JWT)."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "201", description = "Demande soumise — numéro de suivi dans `data.numeroSuivi`"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "400", description = "Données manquantes ou fichiers invalides"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "413", description = "Fichier trop volumineux (max selfie 10 Mo, document 20 Mo)")
    })
    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<ApiResponse<DemandeResponse>> soumettreDemande(
            @Parameter(description = "ID de l'assuré (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String userId,
            @Valid @RequestPart("donnees") DemandeRequest request,
            @Parameter(description = "Photo selfie du demandeur (JPEG/PNG, max 10 Mo)")
            @RequestPart("selfie") MultipartFile selfie,
            @Parameter(description = "Scan du document d'identité (JPEG/PNG/PDF, max 20 Mo)")
            @RequestPart("document") MultipartFile document) {

        DemandeResponse response = demandeService.soumettreDemande(userId, request, selfie, document);
        return ResponseEntity
                .status(HttpStatus.CREATED)
                .body(ApiResponse.success("Demande soumise avec succès", response));
    }

    @Operation(
            summary = "Mes demandes",
            description = "Retourne la liste paginée des demandes de l'assuré connecté."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Liste paginée retournée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré")
    })
    @GetMapping("/mes-demandes")
    public ResponseEntity<ApiResponse<Page<DemandeResponse>>> getMesDemandes(
            @Parameter(description = "ID de l'assuré (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String userId,
            @Parameter(description = "Numéro de page (0-based)") @RequestParam(defaultValue = "0") int page,
            @Parameter(description = "Nombre d'éléments par page") @RequestParam(defaultValue = "10") int size) {

        Page<DemandeResponse> demandes = demandeService.getDemandesForAssure(userId, page, size);
        return ResponseEntity.ok(ApiResponse.success(demandes));
    }

    @Operation(
            summary = "Détail d'une demande par ID",
            description = "Retourne le dossier complet d'une demande, incluant les résultats d'analyse IA."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Dossier retourné"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Demande introuvable")
    })
    @GetMapping("/{id}")
    public ResponseEntity<ApiResponse<DemandeResponse>> getById(
            @Parameter(description = "Identifiant MongoDB de la demande") @PathVariable String id) {
        DemandeResponse response = demandeService.getById(id);
        return ResponseEntity.ok(ApiResponse.success(response));
    }

    @Operation(
            summary = "Suivi par numéro de suivi",
            description = "Retourne le dossier complet via le numéro de suivi affiché à l'assuré (ex: `ECH-20240101-000042`)."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Dossier retourné"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Numéro de suivi introuvable")
    })
    @GetMapping("/suivi/{numeroSuivi}")
    public ResponseEntity<ApiResponse<DemandeResponse>> getByNumeroSuivi(
            @Parameter(description = "Numéro de suivi (ex: ECH-20240101-000042)") @PathVariable String numeroSuivi) {
        DemandeResponse response = demandeService.getByNumeroSuivi(numeroSuivi);
        return ResponseEntity.ok(ApiResponse.success(response));
    }

    @Operation(
            summary = "Statut rapide",
            description = "Retourne uniquement le statut d'une demande (plus léger que le dossier complet). Utile pour un affichage de suivi en temps réel."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Statut retourné (EN_ATTENTE, EN_COURS, VALIDE, REJETE, COMPLEMENT_REQUIS)"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "404", description = "Numéro de suivi introuvable")
    })
    @GetMapping("/statut/{numeroSuivi}")
    public ResponseEntity<ApiResponse<StatutDemande>> getStatut(
            @Parameter(description = "Numéro de suivi") @PathVariable String numeroSuivi) {
        StatutDemande statut = demandeService.getStatut(numeroSuivi);
        return ResponseEntity.ok(ApiResponse.success(statut));
    }
}