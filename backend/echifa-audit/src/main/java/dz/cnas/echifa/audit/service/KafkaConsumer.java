package dz.cnas.echifa.audit.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import dz.cnas.echifa.common.event.AuditEvent;
import dz.cnas.echifa.common.event.DecisionPriseEvent;
import dz.cnas.echifa.common.event.DemandeSoumiseEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class KafkaConsumer {

    private final AuditService auditService;
    private final ObjectMapper objectMapper;

    @KafkaListener(topics = "demande.soumise", groupId = "audit-group")
    public void onDemandeSoumise(String payload) {
        try {
            DemandeSoumiseEvent event = objectMapper.readValue(payload, DemandeSoumiseEvent.class);
            auditService.logDemandeSoumise(event);
        } catch (Exception e) {
            log.error("Audit error for demande.soumise: {}", e.getMessage());
        }
    }

    @KafkaListener(topics = "demande.decision.prise", groupId = "audit-group")
    public void onDecisionPrise(String payload) {
        try {
            DecisionPriseEvent event = objectMapper.readValue(payload, DecisionPriseEvent.class);
            auditService.logDecisionPrise(event);
        } catch (Exception e) {
            log.error("Audit error for decision.prise: {}", e.getMessage());
        }
    }

    @KafkaListener(topics = "audit.log", groupId = "audit-group")
    public void onAuditLog(String payload) {
        try {
            AuditEvent event = objectMapper.readValue(payload, AuditEvent.class);
            auditService.logGeneric(event);
        } catch (Exception e) {
            log.error("Audit error for audit.log: {}", e.getMessage());
        }
    }
}