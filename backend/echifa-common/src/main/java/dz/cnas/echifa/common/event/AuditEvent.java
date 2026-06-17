package dz.cnas.echifa.common.event;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

/**
 * Published to "audit.log" by any service when a significant action occurs.
 * Consumed by echifa-audit which persists all events.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AuditEvent {
    private String action;
    private String utilisateurId;
    private String demandeId;
    private String details;
    private String adresseIp;
    @Builder.Default
    private Instant dateAction = Instant.now();
}
