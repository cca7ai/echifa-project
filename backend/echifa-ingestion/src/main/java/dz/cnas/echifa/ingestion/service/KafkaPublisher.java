package dz.cnas.echifa.ingestion.service;

import dz.cnas.echifa.common.event.DemandeSoumiseEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

/**
 * Publishes domain events to Kafka topics.
 *
 * Why Kafka between services instead of direct REST calls?
 * - Decoupling: ingestion doesn't need to know about validation's availability
 * - Resilience: if validation is down, the message waits in the topic
 * - Scalability: multiple validation consumers can process in parallel
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class KafkaPublisher {

    private static final String TOPIC_DEMANDE_SOUMISE = "demande.soumise";

    private final KafkaTemplate<String, Object> kafkaTemplate;

    /**
     * Publishes a "demande submitted" event.
     * The key is the demande ID — ensures all events for the same demande
     * go to the same partition (ordered processing per demande).
     */
    public void publishDemandeSoumise(DemandeSoumiseEvent event) {
        kafkaTemplate.send(TOPIC_DEMANDE_SOUMISE, event.getDemandeId(), event)
                .whenComplete((result, ex) -> {
                    if (ex != null) {
                        log.error("Failed to publish event for demande {}: {}",
                                event.getNumeroSuivi(), ex.getMessage());
                    } else {
                        log.info("Event published: demande.soumise [{}] → partition {}",
                                event.getNumeroSuivi(),
                                result.getRecordMetadata().partition());
                    }
                });
    }
}
