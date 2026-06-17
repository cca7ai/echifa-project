package dz.cnas.echifa.ingestion.repository;

import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.model.Demande;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface DemandeRepository extends MongoRepository<Demande, String> {

    Optional<Demande> findByNumeroSuivi(String numeroSuivi);

    /**
     * "Mes demandes" — paginated list for an assuré, sorted by most recent.
     */
    Page<Demande> findByAssureIdOrderByDateSoumissionDesc(String assureId, Pageable pageable);

    /**
     * Agent queue — demandes awaiting manual review.
     */
    Page<Demande> findByStatutOrderByDateSoumissionAsc(StatutDemande statut, Pageable pageable);

    long countByAssureId(String assureId);

    long countByStatut(StatutDemande statut);
}
