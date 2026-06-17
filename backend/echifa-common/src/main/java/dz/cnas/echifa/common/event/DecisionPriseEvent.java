package dz.cnas.echifa.common.event;

import dz.cnas.echifa.common.enums.DecisionFlag;
import dz.cnas.echifa.common.enums.StatutDemande;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

/**
 * Published to "demande.decision.prise" after the decision engine
 * determines the outcome of an IA analysis.
 * Consumed by echifa-notification to alert the assuré and agent.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class DecisionPriseEvent {
    private String demandeId;
    private String numeroSuivi;
    private String assureId;
    private StatutDemande nouveauStatut;
    private DecisionFlag decision;
    private Double scoreGlobal;
    private String motifRejet;
    private Instant dateDecision;
}
