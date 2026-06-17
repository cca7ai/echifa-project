package dz.cnas.echifa.audit.service;

import dz.cnas.echifa.audit.model.AuditLog;
import dz.cnas.echifa.audit.repository.AuditLogRepository;
import dz.cnas.echifa.common.event.AuditEvent;
import dz.cnas.echifa.common.event.DecisionPriseEvent;
import dz.cnas.echifa.common.event.DemandeSoumiseEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class AuditService {

    private final AuditLogRepository auditLogRepository;

    // ── Event handlers (called by KafkaConsumer) ──────────────────

    public void logDemandeSoumise(DemandeSoumiseEvent event) {
        save(AuditLog.builder()
                .action("DEMANDE_SOUMISE")
                .utilisateurId(event.getAssureId())
                .demandeId(event.getDemandeId())
                .details("Demande soumise: " + event.getNumeroSuivi())
                .build());
    }

    public void logDecisionPrise(DecisionPriseEvent event) {
        save(AuditLog.builder()
                .action("DECISION_PRISE")
                .utilisateurId(event.getAssureId())
                .demandeId(event.getDemandeId())
                .details(String.format("Décision: %s | Score: %.2f | Statut: %s",
                        event.getDecision(),
                        event.getScoreGlobal() != null ? event.getScoreGlobal() : 0.0,
                        event.getNouveauStatut()))
                .build());
    }

    public void logGeneric(AuditEvent event) {
        save(AuditLog.builder()
                .action(event.getAction())
                .utilisateurId(event.getUtilisateurId())
                .demandeId(event.getDemandeId())
                .details(event.getDetails())
                .adresseIp(event.getAdresseIp())
                .dateAction(event.getDateAction())
                .build());
    }

    // ── Query methods (for AuditController) ──────────────────────

    public Page<AuditLog> getByUtilisateur(String userId, int page, int size) {
        return auditLogRepository.findByUtilisateurIdOrderByDateActionDesc(
                userId, PageRequest.of(page, size));
    }

    public Page<AuditLog> getByDemande(String demandeId, int page, int size) {
        return auditLogRepository.findByDemandeIdOrderByDateActionDesc(
                demandeId, PageRequest.of(page, size));
    }

    public Page<AuditLog> getByAction(String action, int page, int size) {
        return auditLogRepository.findByActionOrderByDateActionDesc(
                action, PageRequest.of(page, size));
    }

    public Page<AuditLog> getAll(int page, int size) {
        return auditLogRepository.findAll(PageRequest.of(page, size));
    }

    // ── Private ───────────────────────────────────────────────────

    private void save(AuditLog auditLog) {
        auditLogRepository.save(auditLog);
        log.info("Audit: [{}] demande={} user={}",
                auditLog.getAction(), auditLog.getDemandeId(), auditLog.getUtilisateurId());
    }
}
