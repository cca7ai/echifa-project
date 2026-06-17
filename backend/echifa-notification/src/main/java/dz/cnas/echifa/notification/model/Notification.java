package dz.cnas.echifa.notification.model;

import dz.cnas.echifa.common.enums.TypeNotification;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.index.Indexed;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

import java.time.Instant;

/**
 * A notification sent to a user (assuré or agent).
 *
 * Stored in its own collection because:
 * - Queried independently (inbox by user, not by demande)
 * - Volume can be very high (multiple per demande)
 * - TTL index auto-deletes read notifications after 90 days
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Document(collection = "notifications")
@CompoundIndex(name = "idx_dest_lue_date",
        def = "{'destinataire_id': 1, 'lue': 1, 'date_envoi': -1}")
public class Notification {

    @Id
    private String id;

    @Field("destinataire_id")
    private String destinataireId;

    @Field("demande_id")
    private String demandeId;

    @Field("numero_suivi")
    private String numeroSuivi;

    @Field("date_envoi")
    @Builder.Default
    private Instant dateEnvoi = Instant.now();

    @Field("type_notification")
    private TypeNotification typeNotification;

    private String contenu;

    @Builder.Default
    private boolean lue = false;
}
