package dz.cnas.echifa.validation.repository;

import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.model.Demande;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

/**
 * Same 'demandes' collection as ingestion, accessed from validation.
 * Both services point to the same MongoDB collection — validation
 * reads and updates documents created by ingestion.
 */
@Repository
public interface DemandeRepository extends MongoRepository<Demande, String> {
    Optional<Demande> findByNumeroSuivi(String numeroSuivi);
    Page<Demande> findByStatutOrderByDateSoumissionAsc(StatutDemande statut, Pageable pageable);
    long countByStatut(StatutDemande statut);
    long countByStatutIn(List<StatutDemande> statuts);
    long countByStatutInAndDateTraitementBetween(List<StatutDemande> statuts, Instant from, Instant to);
    Page<Demande> findByStatutInOrderByDateTraitementDesc(List<StatutDemande> statuts, Pageable pageable);
}
