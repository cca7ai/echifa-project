package dz.cnas.echifa.validation.repository;

import dz.cnas.echifa.validation.model.DonneesCNAS;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface DonneesCNASRepository extends MongoRepository<DonneesCNAS, String> {
    Optional<DonneesCNAS> findByNumeroAffiliation(String numeroAffiliation);
    Optional<DonneesCNAS> findByNumeroIdentite(String numeroIdentite);
}
