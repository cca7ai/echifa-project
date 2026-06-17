package dz.cnas.echifa.validation.controller;

import dz.cnas.echifa.common.dto.response.ApiResponse;
import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.validation.model.ConfigurationSeuils;
import dz.cnas.echifa.validation.repository.DemandeRepository;
import dz.cnas.echifa.validation.service.DecisionService;
import dz.cnas.echifa.validation.repository.ConfigurationSeuilsRepository;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;

import java.time.Instant;

@Tag(name = "Administration — Seuils IA", description = "Configuration des seuils de décision du pipeline IA — accès réservé aux administrateurs")
@RestController
@RequestMapping("/api/admin")
@RequiredArgsConstructor
@SecurityRequirement(name = "Bearer")
public class AdminController {

    private final DecisionService decisionService;
    private final ConfigurationSeuilsRepository configRepository;
    private final DemandeRepository demandeRepository;
    private final dz.cnas.echifa.validation.service.IAClientService iaClientService;

    @Operation(summary = "Statistiques globales du tableau de bord admin")
    @GetMapping("/stats")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getStats() {
        long total      = demandeRepository.count();
        long valAuto    = demandeRepository.countByStatut(StatutDemande.VALIDEE_AUTOMATIQUEMENT);
        long valManuel  = demandeRepository.countByStatut(StatutDemande.VALIDEE_MANUELLEMENT);
        long rejetAuto  = demandeRepository.countByStatut(StatutDemande.REJETEE_AUTOMATIQUEMENT);
        long rejetManuel= demandeRepository.countByStatut(StatutDemande.REJETEE_MANUELLEMENT);
        long enAttente  = demandeRepository.countByStatutIn(List.of(
                StatutDemande.EN_ATTENTE,
                StatutDemande.EN_ATTENTE_TRAITEMENT_MANUEL,
                StatutDemande.EN_COURS_ANALYSE,
                StatutDemande.EN_ATTENTE_COMPLEMENTS));

        Instant debutJour = Instant.now().truncatedTo(ChronoUnit.DAYS);
        long aujourd = demandeRepository.countByStatutInAndDateTraitementBetween(
                List.of(StatutDemande.values()), debutJour, Instant.now());

        double tauxAuto = total > 0 ? Math.round((valAuto * 100.0) / total) : 0;

        Map<String, Object> stats = Map.of(
                "totalDemandes",        total,
                "valideesAuto",         valAuto,
                "validesManuellement",  valManuel,
                "rejetees",             rejetAuto + rejetManuel,
                "enAttente",            enAttente,
                "tauxValidationAuto",   tauxAuto,
                "demandesAujourdHui",   aujourd
        );

        return ResponseEntity.ok(ApiResponse.success(stats));
    }

    @Operation(
            summary = "Lire les seuils actifs",
            description = "Retourne la configuration de seuils actuellement active. Ces seuils déterminent les scores minimaux " +
                    "de similarité faciale, de vérification OCR et de confiance globale pour la décision automatique du pipeline IA."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Configuration active retournée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "401", description = "Token JWT absent ou expiré"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "403", description = "Accès refusé — rôle ADMINISTRATEUR requis")
    })
    @GetMapping("/seuils")
    public ResponseEntity<ApiResponse<ConfigurationSeuils>> getSeuils() {
        return ResponseEntity.ok(
                ApiResponse.success(decisionService.getSeuilsActifs()));
    }

    @Operation(
            summary = "Mettre à jour les seuils",
            description = "Remplace la configuration de seuils active. L'ancienne configuration est désactivée (historique conservé). " +
                    "Chaque champ numérique représente un score entre 0.0 et 1.0. " +
                    "Un seuil plus élevé est plus strict (moins de faux positifs, plus de révisions manuelles)."
    )
    @ApiResponses({
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "200", description = "Seuils mis à jour — nouvelle configuration retournée"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "400", description = "Données invalides (valeurs hors [0.0, 1.0])"),
            @io.swagger.v3.oas.annotations.responses.ApiResponse(responseCode = "403", description = "Accès refusé — rôle ADMINISTRATEUR requis")
    })
    @PutMapping("/seuils")
    public ResponseEntity<ApiResponse<ConfigurationSeuils>> updateSeuils(
            @RequestBody ConfigurationSeuils newConfig,
            @Parameter(description = "ID de l'administrateur (injecté par la Gateway)", required = true)
            @RequestHeader("X-User-Id") String adminId) {

        configRepository.findByActifTrue()
                .ifPresent(current -> {
                    current.setActif(false);
                    configRepository.save(current);
                });

        newConfig.setActif(true);
        newConfig.setDateModification(Instant.now());
        newConfig.setModifiePar(adminId);
        newConfig.setId(null);
        ConfigurationSeuils saved = configRepository.save(newConfig);
        iaClientService.pushConfig(saved);

        return ResponseEntity.ok(ApiResponse.success("Seuils mis à jour", saved));
    }
}