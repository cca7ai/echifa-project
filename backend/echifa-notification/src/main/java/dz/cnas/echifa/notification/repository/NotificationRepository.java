package dz.cnas.echifa.notification.repository;

import dz.cnas.echifa.notification.model.Notification;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface NotificationRepository extends MongoRepository<Notification, String> {

    /** Inbox: all notifications for a user, newest first. */
    Page<Notification> findByDestinataireIdOrderByDateEnvoiDesc(
            String destinataireId, Pageable pageable);

    /** Unread count badge. */
    long countByDestinataireIdAndLueFalse(String destinataireId);

    /** Mark all as read. */
    List<Notification> findByDestinataireIdAndLueFalse(String destinataireId);
}
