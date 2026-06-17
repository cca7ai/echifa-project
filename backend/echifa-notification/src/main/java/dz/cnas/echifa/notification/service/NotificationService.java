package dz.cnas.echifa.notification.service;

import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.enums.TypeNotification;
import dz.cnas.echifa.common.event.DecisionPriseEvent;
import dz.cnas.echifa.notification.model.Notification;
import dz.cnas.echifa.notification.repository.NotificationRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;

/**
 * Creates and manages notifications.
 *
 * When a decision is taken on a demande, this service creates:
 * - One notification for the assuré (always)
 * - One notification for the assigned agent pool (if manual review needed)
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class NotificationService {

    private final NotificationRepository notificationRepository;

    /**
     * Called by KafkaConsumer when a demande.decision.prise event arrives.
     * Creates appropriate notifications based on the decision.
     */
    public void traiterDecision(DecisionPriseEvent event) {
        // Always notify the assuré
        creerNotificationAssure(event);

        // Notify agent pool if manual review is needed
        if (event.getNouveauStatut() == StatutDemande.EN_ATTENTE_TRAITEMENT_MANUEL
                || event.getNouveauStatut() == StatutDemande.EN_ATTENTE_COMPLEMENTS) {
            creerNotificationAgent(event);
        }
    }

    /** Return paginated inbox for a user. */
    public Page<Notification> getNotifications(String userId, int page, int size) {
        return notificationRepository
                .findByDestinataireIdOrderByDateEnvoiDesc(userId, PageRequest.of(page, size));
    }

    /** Unread badge count. */
    public long countNonLues(String userId) {
        return notificationRepository.countByDestinataireIdAndLueFalse(userId);
    }

    /** Mark a single notification as read. */
    public void marquerCommeLue(String notificationId) {
        notificationRepository.findById(notificationId).ifPresent(n -> {
            n.setLue(true);
            notificationRepository.save(n);
        });
    }

    /** Mark all of a user's notifications as read. */
    public void marquerToutesCommeLues(String userId) {
        List<Notification> nonLues =
                notificationRepository.findByDestinataireIdAndLueFalse(userId);
        nonLues.forEach(n -> n.setLue(true));
        notificationRepository.saveAll(nonLues);
        log.info("Marked {} notifications as read for user {}", nonLues.size(), userId);
    }

    // ── Private helpers ───────────────────────────────────────────

    private void creerNotificationAssure(DecisionPriseEvent event) {
        TypeNotification type = resolveTypeAssure(event.getNouveauStatut());
        String contenu = buildContenuAssure(event);

        Notification notif = Notification.builder()
                .destinataireId(event.getAssureId())
                .demandeId(event.getDemandeId())
                .numeroSuivi(event.getNumeroSuivi())
                .typeNotification(type)
                .contenu(contenu)
                .build();

        notificationRepository.save(notif);
        log.info("Notification created for assuré {} — demande {}",
                event.getAssureId(), event.getNumeroSuivi());
    }

    private void creerNotificationAgent(DecisionPriseEvent event) {
        // In a real system, this would target a specific agent or a shared inbox.
        // Here we use a well-known "agent-pool" ID that the agent frontend polls.
        String agentPoolId = "agent-pool";

        Notification notif = Notification.builder()
                .destinataireId(agentPoolId)
                .demandeId(event.getDemandeId())
                .numeroSuivi(event.getNumeroSuivi())
                .typeNotification(TypeNotification.DOSSIER_EN_ATTENTE)
                .contenu(String.format(
                        "Le dossier %s requiert une vérification manuelle.",
                        event.getNumeroSuivi()))
                .build();

        notificationRepository.save(notif);
        log.info("Agent pool notification created for demande {}", event.getNumeroSuivi());
    }

    private TypeNotification resolveTypeAssure(StatutDemande statut) {
        return switch (statut) {
            case VALIDEE_AUTOMATIQUEMENT, VALIDEE_MANUELLEMENT ->
                    TypeNotification.VALIDATION_DEMANDE;
            case REJETEE_AUTOMATIQUEMENT, REJETEE_MANUELLEMENT ->
                    TypeNotification.REJET_DEMANDE;
            case EN_ATTENTE_COMPLEMENTS ->
                    TypeNotification.DEMANDE_COMPLEMENTS;
            default ->
                    TypeNotification.DOSSIER_EN_ATTENTE;
        };
    }

    private String buildContenuAssure(DecisionPriseEvent event) {
        // Message templates per status
        Map<StatutDemande, String> templates = Map.of(
            StatutDemande.VALIDEE_AUTOMATIQUEMENT,
                "Votre demande %s a été validée automatiquement. Votre carte e-Chifa sera disponible prochainement.",
            StatutDemande.VALIDEE_MANUELLEMENT,
                "Votre demande %s a été validée par un agent CNAS. Votre carte e-Chifa sera disponible prochainement.",
            StatutDemande.REJETEE_AUTOMATIQUEMENT,
                "Votre demande %s a été rejetée. Motif : %s",
            StatutDemande.REJETEE_MANUELLEMENT,
                "Votre demande %s a été rejetée par un agent CNAS. Motif : %s",
            StatutDemande.EN_ATTENTE_TRAITEMENT_MANUEL,
                "Votre demande %s est en cours d'examen par nos agents. Nous vous informerons dès qu'une décision sera prise.",
            StatutDemande.EN_ATTENTE_COMPLEMENTS,
                "Des documents complémentaires sont requis pour votre demande %s. Motif : %s"
        );

        String template = templates.getOrDefault(event.getNouveauStatut(),
                "Le statut de votre demande %s a été mis à jour.");

        String motif = event.getMotifRejet() != null ? event.getMotifRejet() : "Non spécifié";

        // Some templates need the motif, others don't
        try {
            return String.format(template, event.getNumeroSuivi(), motif);
        } catch (java.util.MissingFormatArgumentException e) {
            return String.format(template, event.getNumeroSuivi());
        }
    }
}
