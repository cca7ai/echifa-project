package dz.cnas.echifa.validation.service;

import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.event.DemandeSoumiseEvent;
import dz.cnas.echifa.common.model.Demande;
import dz.cnas.echifa.validation.repository.DemandeRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Service;

/**
 * Kafka consumer — the entry point for the validation pipeline.
 *
 * Listens on "demande.soumise" → triggered when ingestion saves a new demande.
 * Orchestrates: status update → IA call → decision → Kafka event.
 *
 * Why async (Kafka) instead of sync (REST call from ingestion)?
 * If analysis takes 5+ seconds, the assuré's HTTP request would time out.
 * Kafka decouples submission from analysis: the assuré gets an immediate
 * response with a tracking number, and analysis happens in the background.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class KafkaConsumer {

    private final DemandeRepository demandeRepository;
    private final IAClientService iaClientService;
    private final DecisionService decisionService;

    @KafkaListener(
            topics = "demande.soumise",
            groupId = "validation-group",
            containerFactory = "kafkaListenerContainerFactory"
    )
    public void onDemandeSoumise(DemandeSoumiseEvent event) {
        log.info("Received demande.soumise event: {}", event.getNumeroSuivi());

        try {
            // 1. Fetch the full demande from MongoDB
            Demande demande = demandeRepository.findById(event.getDemandeId())
                    .orElse(null);

            if (demande == null) {
                log.error("Demande not found in MongoDB: {}", event.getDemandeId());
                return;
            }

            // 2. Update status to "in analysis"
            demande.setStatut(StatutDemande.EN_COURS_ANALYSE);
            demandeRepository.save(demande);

            // 3. Call IA service (with mock fallback)
            IAClientService.IAResponse iaResponse = iaClientService.analyser(demande);

            // 4. Apply decision and update MongoDB + publish Kafka event
            decisionService.traiterResultatIA(demande, iaResponse);

        } catch (Exception e) {
            log.error("Error processing demande {}: {}", event.getNumeroSuivi(), e.getMessage(), e);
            // In production: send to a dead-letter topic for retry
        }
    }
}
