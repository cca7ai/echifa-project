package dz.cnas.echifa.common.event;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

/**
 * Published to Kafka topic "demande.soumise" when an assuré submits a new request.
 * Consumed by echifa-validation to trigger IA analysis.
 *
 * Why a dedicated event class instead of sending the full Demande?
 * - Loose coupling: the consumer doesn't need to know the full Demande structure
 * - Only the fields needed to trigger the next step are included
 * - Smaller payload = faster Kafka serialization
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class DemandeSoumiseEvent {

    private String demandeId;
    private String numeroSuivi;
    private String assureId;
    private Instant dateSoumission;
}
