package dz.cnas.echifa.validation.service;

import dz.cnas.echifa.common.enums.DecisionFlag;
import dz.cnas.echifa.common.enums.Severite;
import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.event.DecisionPriseEvent;
import dz.cnas.echifa.common.model.Demande;
import dz.cnas.echifa.validation.model.ConfigurationSeuils;
import dz.cnas.echifa.validation.repository.ConfigurationSeuilsRepository;
import dz.cnas.echifa.validation.repository.DemandeRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * Core decision engine.
 *
 * Translates the IA score into a business decision using configured thresholds,
 * persists the result in MongoDB, and publishes a Kafka event.
 *
 *   score >= seuilValidationAuto  → VALIDEE_AUTOMATIQUEMENT
 *   score <  seuilRejetAuto       → REJETEE_AUTOMATIQUEMENT
 *   between                       → EN_ATTENTE_TRAITEMENT_MANUEL
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class DecisionService {

    private final DemandeRepository demandeRepository;
    private final ConfigurationSeuilsRepository configRepository;
    private final KafkaTemplate<String, Object> kafkaTemplate;

    private static final String TOPIC_DECISION = "demande.decision.prise";

    public void traiterResultatIA(Demande demande, IAClientService.IAResponse iaResponse) {
        ConfigurationSeuils seuils = getSeuilsActifs();

        double score = iaResponse.getGlobalConfidenceScore() != null
                ? iaResponse.getGlobalConfidenceScore() : 0.0;

        StatutDemande nouveauStatut;
        DecisionFlag decision;
        String motifRejet = null;

        if (score >= seuils.getSeuilValidationAuto()) {
            nouveauStatut = StatutDemande.VALIDEE_AUTOMATIQUEMENT;
            decision = DecisionFlag.VALIDE;
        } else if (score < seuils.getSeuilRejetAuto()) {
            nouveauStatut = StatutDemande.REJETEE_AUTOMATIQUEMENT;
            decision = DecisionFlag.REJETE;
            motifRejet = String.format("Score insuffisant: %.0f%%", score * 100);
        } else {
            nouveauStatut = StatutDemande.EN_ATTENTE_TRAITEMENT_MANUEL;
            decision = DecisionFlag.REVISION_MANUELLE;
        }

        log.info("Decision for {}: {} (score={})", demande.getNumeroSuivi(), nouveauStatut, score);

        // Build embedded IA result
        Demande.ResultatAnalyseIA resultat = Demande.ResultatAnalyseIA.builder()
                .dateAnalyse(Instant.now())
                .scoreSimilariteFaciale(iaResponse.getFaceSimilarityScore())
                .scoreVerification(iaResponse.getVerificationScore())
                .scoreConfianceGlobal(score)
                .decision(decision)
                .dureeTraitementMs(iaResponse.getProcessingTimeMs())
                .donneesExtraites(mapExtraites(iaResponse))
                .anomalies(mapAnomalies(iaResponse))
                .build();

        demande.setStatut(nouveauStatut);
        demande.setScoreGlobal(score);
        demande.setMotifRejet(motifRejet);
        demande.setDateTraitement(Instant.now());
        demande.setResultatAnalyseIa(resultat);
        demandeRepository.save(demande);

        kafkaTemplate.send(TOPIC_DECISION, demande.getId(),
                DecisionPriseEvent.builder()
                        .demandeId(demande.getId())
                        .numeroSuivi(demande.getNumeroSuivi())
                        .assureId(demande.getAssureId())
                        .nouveauStatut(nouveauStatut)
                        .decision(decision)
                        .scoreGlobal(score)
                        .motifRejet(motifRejet)
                        .dateDecision(Instant.now())
                        .build());
    }

    public ConfigurationSeuils getSeuilsActifs() {
        return configRepository.findByActifTrue()
                .orElseGet(() -> ConfigurationSeuils.builder().build());
    }

    private Demande.DonneesExtraites mapExtraites(IAClientService.IAResponse ia) {
    if (ia == null || ia.getExtracted_data() == null) return null;
    IAClientService.IAResponse.ExtractedData ex = ia.getExtracted_data();
    return Demande.DonneesExtraites.builder()
            .nomLatin(ex.getNom())
            .prenomLatin(ex.getPrenom())
            .dateNaissance(ex.getDate_naissance())
            .numeroIdentite(ex.getNumero_identite())
            .nationalite(ex.getNationalite())
            .dateExpiration(ex.getDate_expiration())
            .confianceOcr(ia.getVerification_score())
            .build();
    }

    private List<Demande.Anomalie> mapAnomalies(IAClientService.IAResponse ia) {
    if (ia == null || ia.getAnomalies() == null) return new ArrayList<>();
    return ia.getAnomalies().stream()
            .map(a -> Demande.Anomalie.builder()
                    .code(a.getType())
                    .champConcerne(a.getField())
                    .severite(parseSeverite(a.getSeverity()))
                    .description(a.getMessage())
                    .build())
            .toList();
    }

    private Severite parseSeverite(String s) {
    if (s == null) return Severite.INFO;
    return switch (s.toLowerCase()) {
        case "high", "critique"         -> Severite.CRITIQUE;
        case "medium", "avertissement"  -> Severite.AVERTISSEMENT;
        default                         -> Severite.INFO;
    };
    }
}
