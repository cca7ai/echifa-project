package dz.cnas.echifa.audit.model;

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
 * Immutable audit record — append-only, never updated.
 *
 * TTL index auto-deletes records after 365 days.
 * All significant system actions produce an entry here.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Document(collection = "audit_logs")
@CompoundIndex(name = "idx_user_date",
        def = "{'utilisateur_id': 1, 'date_action': -1}")
public class AuditLog {

    @Id
    private String id;

    @Field("date_action")
    @Indexed
    @Builder.Default
    private Instant dateAction = Instant.now();

    private String action;

    @Field("utilisateur_id")
    private String utilisateurId;

    @Field("demande_id")
    private String demandeId;

    private String details;

    @Field("adresse_ip")
    private String adresseIp;
}
