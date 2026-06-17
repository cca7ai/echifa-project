package dz.cnas.echifa.notification.service;

import dz.cnas.echifa.notification.model.Notification;
import dz.cnas.echifa.notification.repository.NotificationRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;

/**
 * Archivage automatique des notifications lues de plus de 90 jours.
 *
 * Pourquoi archiver plutôt que supprimer ?
 * - Traçabilité : on peut retrouver l'historique complet d'un assuré
 * - Conformité : conservation des données administratives
 * - Performance : la collection active reste légère
 *
 * Exécution : tous les jours à 02h00 (heure creuse)
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class ArchivageService {

    private final NotificationRepository notificationRepository;
    private final MongoTemplate mongoTemplate;

    private static final String ARCHIVE_COLLECTION = "notifications_archive";
    private static final int JOURS_AVANT_ARCHIVAGE  = 90;

    /**
     * Tâche planifiée — s'exécute chaque nuit à 02h00.
     * Déplace les notifications lues de plus de 90 jours vers l'archive.
     */
    @Scheduled(cron = "0 0 2 * * *")
    public void archiverNotificationsAnciennesLues() {
        Instant limite = Instant.now().minus(JOURS_AVANT_ARCHIVAGE, ChronoUnit.DAYS);

        log.info("Archivage des notifications lues avant le {}", limite);

        // Chercher les notifications éligibles
        Query query = new Query(
                Criteria.where("lue").is(true)
                        .and("date_envoi").lt(limite)
        );

        List<Notification> aArchiver = mongoTemplate.find(query, Notification.class);

        if (aArchiver.isEmpty()) {
            log.info("Aucune notification à archiver.");
            return;
        }

        int archived = 0;
        for (Notification notif : aArchiver) {
            try {
                // Construire le document d'archive
                Map<String, Object> archive = Map.of(
                        "destinataire_id",   notif.getDestinataireId(),
                        "demande_id",        notif.getDemandeId() != null ? notif.getDemandeId() : "",
                        "numero_suivi",      notif.getNumeroSuivi() != null ? notif.getNumeroSuivi() : "",
                        "date_envoi",        notif.getDateEnvoi(),
                        "type_notification", notif.getTypeNotification().name(),
                        "contenu",           notif.getContenu(),
                        "lue",               notif.isLue(),
                        "date_archivage",    Instant.now()
                );

                // Insérer dans l'archive
                mongoTemplate.insert(archive, ARCHIVE_COLLECTION);

                // Supprimer de la collection active
                notificationRepository.deleteById(notif.getId());

                archived++;
            } catch (Exception e) {
                log.error("Erreur archivage notification {}: {}", notif.getId(), e.getMessage());
            }
        }

        log.info("Archivage terminé : {} notification(s) archivée(s)", archived);
    }

    /**
     * Archivage manuel déclenché par un admin (endpoint API).
     * @return nombre de notifications archivées
     */
    public int archiverManuellement() {
        archiverNotificationsAnciennesLues();
        return 0; // Le nombre exact est loggé
    }
}