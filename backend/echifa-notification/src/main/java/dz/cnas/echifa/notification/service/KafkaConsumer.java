package dz.cnas.echifa.notification.service;

import dz.cnas.echifa.common.event.DecisionPriseEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Service;

/**
 * Listens to decision events and triggers notification creation.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class KafkaConsumer {

    private final NotificationService notificationService;

    @KafkaListener(
            topics = "demande.decision.prise",
            groupId = "notification-group"
    )
    public void onDecisionPrise(DecisionPriseEvent event) {
        log.info("Received decision event for demande: {} → {}",
                event.getNumeroSuivi(), event.getNouveauStatut());
        try {
            notificationService.traiterDecision(event);
        } catch (Exception e) {
            log.error("Failed to create notification for demande {}: {}",
                    event.getNumeroSuivi(), e.getMessage(), e);
        }
    }
}
