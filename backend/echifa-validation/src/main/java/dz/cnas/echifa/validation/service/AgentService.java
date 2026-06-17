package dz.cnas.echifa.validation.service;

import dz.cnas.echifa.common.enums.DecisionFlag;
import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.event.DecisionPriseEvent;
import dz.cnas.echifa.common.exception.EchifaException;
import dz.cnas.echifa.common.exception.ResourceNotFoundException;
import dz.cnas.echifa.common.model.Demande;
import dz.cnas.echifa.validation.dto.AgentStatsDto;
import dz.cnas.echifa.validation.dto.CorrectionsChampDto;
import dz.cnas.echifa.validation.model.DonneesCNAS;
import dz.cnas.echifa.validation.repository.DonneesCNASRepository;
import dz.cnas.echifa.validation.repository.DemandeRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.AggregationResults;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Handles agent CNAS workflows:
 * - Consulting the manual review queue
 * - Manually validating or rejecting a demande
 * - Requesting additional documents
 * - Overriding an automatic decision
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AgentService {

    private final DemandeRepository demandeRepository;
    private final DonneesCNASRepository donneesCNASRepository;
    private final MongoTemplate mongoTemplate;
    private final KafkaTemplate<String, Object> kafkaTemplate;

    private static final String TOPIC_DECISION = "demande.decision.prise";

    /**
     * Get the manual review queue — demandes awaiting agent action.
     */
    public Page<Demande> getFileAttente(int page, int size) {
        return demandeRepository.findByStatutOrderByDateSoumissionAsc(
                StatutDemande.EN_ATTENTE_TRAITEMENT_MANUEL,
                PageRequest.of(page, size));
    }

    /**
     * Aggregate stats for the agent dashboard.
     */
    public AgentStatsDto getStats() {
        Instant startOfDay = LocalDate.now(ZoneId.systemDefault())
                .atStartOfDay(ZoneId.systemDefault()).toInstant();
        Instant endOfDay = startOfDay.plus(1, ChronoUnit.DAYS);

        List<StatutDemande> traiteesStatuts = List.of(
                StatutDemande.VALIDEE_MANUELLEMENT, StatutDemande.REJETEE_MANUELLEMENT,
                StatutDemande.VALIDEE_AUTOMATIQUEMENT, StatutDemande.REJETEE_AUTOMATIQUEMENT);

        long enAttente          = demandeRepository.countByStatut(StatutDemande.EN_ATTENTE_TRAITEMENT_MANUEL);
        long traiteesAujourdhui = demandeRepository.countByStatutInAndDateTraitementBetween(
                traiteesStatuts, startOfDay, endOfDay);
        long valideesTotal      = demandeRepository.countByStatutIn(List.of(
                StatutDemande.VALIDEE_MANUELLEMENT, StatutDemande.VALIDEE_AUTOMATIQUEMENT));
        long rejeteesTotal      = demandeRepository.countByStatutIn(List.of(
                StatutDemande.REJETEE_MANUELLEMENT, StatutDemande.REJETEE_AUTOMATIQUEMENT));

        return new AgentStatsDto(enAttente, traiteesAujourdhui, valideesTotal, rejeteesTotal,
                computeAverageDureeMs());
    }

    /**
     * Get paginated history of treated demandes (most recent first).
     */
    public Page<Demande> getHistorique(int page, int size) {
        List<StatutDemande> statuts = List.of(
                StatutDemande.VALIDEE_MANUELLEMENT,
                StatutDemande.REJETEE_MANUELLEMENT,
                StatutDemande.VALIDEE_AUTOMATIQUEMENT,
                StatutDemande.REJETEE_AUTOMATIQUEMENT,
                StatutDemande.EN_ATTENTE_COMPLEMENTS);
        return demandeRepository.findByStatutInOrderByDateTraitementDesc(
                statuts, PageRequest.of(page, size));
    }

    /**
     * Get full demande details for agent review.
     */
    public Demande getDossier(String demandeId) {
        return demandeRepository.findById(demandeId)
                .orElseThrow(() -> new ResourceNotFoundException("Demande", demandeId));
    }

    /**
     * Fetch CNAS reference data for a demande, looked up by the NIN in the form.
     */
    public Optional<DonneesCNAS> getDonneesCnas(String demandeId) {
        Demande demande = getDossier(demandeId);
        String nin = demande.getDonneesFormulaire() != null
                ? demande.getDonneesFormulaire().getNumeroIdentite()
                : null;
        if (nin == null || nin.isBlank()) return Optional.empty();
        return donneesCNASRepository.findByNumeroIdentite(nin);
    }

    /**
     * Agent manually validates a demande.
     */
    public Demande valider(String demandeId, String agentId) {
        Demande demande = getDossierPourAction(demandeId);

        demande.setStatut(StatutDemande.VALIDEE_MANUELLEMENT);
        demande.setTraiteePar(agentId);
        demande.setDateTraitement(Instant.now());
        demandeRepository.save(demande);

        publishDecision(demande, DecisionFlag.VALIDE, null);
        log.info("Demande {} validated manually by agent {}", demande.getNumeroSuivi(), agentId);
        return demande;
    }

    /**
     * Agent manually rejects a demande with a reason.
     */
    public Demande rejeter(String demandeId, String agentId, String motif) {
        if (motif == null || motif.isBlank()) {
            throw new EchifaException("Un motif de rejet est obligatoire");
        }
        Demande demande = getDossierPourAction(demandeId);

        demande.setStatut(StatutDemande.REJETEE_MANUELLEMENT);
        demande.setTraiteePar(agentId);
        demande.setDateTraitement(Instant.now());
        demande.setMotifRejet(motif);
        demandeRepository.save(demande);

        publishDecision(demande, DecisionFlag.REJETE, motif);
        log.info("Demande {} rejected manually by agent {}", demande.getNumeroSuivi(), agentId);
        return demande;
    }

    /**
     * Agent requests additional documents from the assuré.
     */
    public Demande demanderComplements(String demandeId, String agentId, String motif) {
        Demande demande = getDossierPourAction(demandeId);

        demande.setStatut(StatutDemande.EN_ATTENTE_COMPLEMENTS);
        demande.setTraiteePar(agentId);
        demande.setMotifRejet(motif);
        demandeRepository.save(demande);

        kafkaTemplate.send("demande.decision.prise", demande.getId(),
                DecisionPriseEvent.builder()
                        .demandeId(demande.getId())
                        .numeroSuivi(demande.getNumeroSuivi())
                        .assureId(demande.getAssureId())
                        .nouveauStatut(StatutDemande.EN_ATTENTE_COMPLEMENTS)
                        .decision(DecisionFlag.REVISION_MANUELLE)
                        .motifRejet(motif)
                        .dateDecision(Instant.now())
                        .build());

        return demande;
    }

    /**
     * Agent corrects form/OCR field values (available for manual-wait and auto-processed dossiers).
     */
    public Demande sauvegarderCorrectionsChamps(String demandeId, CorrectionsChampDto dto) {
        Demande demande = getDossierPourAction(demandeId);

        if (dto.donneesFormulaire() != null) {
            Demande.DonneesFormulaire f = demande.getDonneesFormulaire();
            CorrectionsChampDto.DonneesFormulaireDto fd = dto.donneesFormulaire();
            if (fd.nomLatin()       != null) f.setNomLatin(fd.nomLatin());
            if (fd.nomAr()          != null) f.setNomAr(fd.nomAr());
            if (fd.prenomLatin()    != null) f.setPrenomLatin(fd.prenomLatin());
            if (fd.prenomAr()       != null) f.setPrenomAr(fd.prenomAr());
            if (fd.dateNaissance()  != null) f.setDateNaissance(fd.dateNaissance());
            if (fd.numeroIdentite() != null) f.setNumeroIdentite(fd.numeroIdentite());
            if (fd.adresse()        != null) f.setAdresse(fd.adresse());
            if (fd.telephone()      != null) f.setTelephone(fd.telephone());
        }

        if (dto.donneesExtraitesOcr() != null && demande.getResultatAnalyseIa() != null) {
            Demande.DonneesExtraites e = demande.getResultatAnalyseIa().getDonneesExtraites();
            if (e != null) {
                CorrectionsChampDto.DonneesExtraitesOcrDto od = dto.donneesExtraitesOcr();
                if (od.nomLatin()       != null) e.setNomLatin(od.nomLatin());
                if (od.nomAr()          != null) e.setNomAr(od.nomAr());
                if (od.prenomLatin()    != null) e.setPrenomLatin(od.prenomLatin());
                if (od.prenomAr()       != null) e.setPrenomAr(od.prenomAr());
                if (od.dateNaissance()  != null) e.setDateNaissance(od.dateNaissance());
                if (od.dateExpiration() != null) e.setDateExpiration(od.dateExpiration());
                if (od.numeroIdentite() != null) e.setNumeroIdentite(od.numeroIdentite());
                if (od.nationalite()    != null) e.setNationalite(od.nationalite());
            }
        }

        demandeRepository.save(demande);
        log.info("Dossier {} — corrections champs sauvegardées", demande.getNumeroSuivi());
        return demande;
    }

    /**
     * Agent overrides an automatic decision (e.g., auto-rejected but should be validated).
     */
    public Demande corrigerDecisionAuto(String demandeId, String agentId,
                                        boolean approuver, String motif) {
        Demande demande = demandeRepository.findById(demandeId)
                .orElseThrow(() -> new ResourceNotFoundException("Demande", demandeId));

        if (demande.getStatut() != StatutDemande.VALIDEE_AUTOMATIQUEMENT
                && demande.getStatut() != StatutDemande.REJETEE_AUTOMATIQUEMENT) {
            throw new EchifaException("Seules les décisions automatiques peuvent être corrigées");
        }

        StatutDemande nouveauStatut = approuver
                ? StatutDemande.VALIDEE_MANUELLEMENT
                : StatutDemande.REJETEE_MANUELLEMENT;

        demande.setStatut(nouveauStatut);
        demande.setTraiteePar(agentId);
        demande.setDateTraitement(Instant.now());
        if (!approuver && motif != null) demande.setMotifRejet(motif);
        demandeRepository.save(demande);

        publishDecision(demande, approuver ? DecisionFlag.VALIDE : DecisionFlag.REJETE, motif);
        return demande;
    }

    // ── Private helpers ───────────────────────────────────────────

    @SuppressWarnings("unchecked")
    private double computeAverageDureeMs() {
        Aggregation agg = Aggregation.newAggregation(
            Aggregation.match(Criteria.where("resultat_analyse_ia.duree_traitement_ms").ne(null)),
            Aggregation.group().avg("resultat_analyse_ia.duree_traitement_ms").as("avg")
        );
        AggregationResults<Map> results = mongoTemplate.aggregate(agg, "demandes", Map.class);
        Map<?, ?> result = results.getUniqueMappedResult();
        if (result == null) return 0.0;
        Object avg = result.get("avg");
        return avg instanceof Number n ? n.doubleValue() : 0.0;
    }

    private Demande getDossierPourAction(String demandeId) {
        Demande demande = demandeRepository.findById(demandeId)
                .orElseThrow(() -> new ResourceNotFoundException("Demande", demandeId));

        if (demande.getStatut() != StatutDemande.EN_ATTENTE_TRAITEMENT_MANUEL
                && demande.getStatut() != StatutDemande.VALIDEE_AUTOMATIQUEMENT
                && demande.getStatut() != StatutDemande.REJETEE_AUTOMATIQUEMENT) {
            throw new EchifaException(
                    "Cette demande ne peut pas être traitée manuellement (statut: "
                    + demande.getStatut() + ")");
        }
        return demande;
    }

    private void publishDecision(Demande demande, DecisionFlag decision, String motif) {
        kafkaTemplate.send(TOPIC_DECISION, demande.getId(),
                DecisionPriseEvent.builder()
                        .demandeId(demande.getId())
                        .numeroSuivi(demande.getNumeroSuivi())
                        .assureId(demande.getAssureId())
                        .nouveauStatut(demande.getStatut())
                        .decision(decision)
                        .scoreGlobal(demande.getScoreGlobal())
                        .motifRejet(motif)
                        .dateDecision(Instant.now())
                        .build());
    }
}
