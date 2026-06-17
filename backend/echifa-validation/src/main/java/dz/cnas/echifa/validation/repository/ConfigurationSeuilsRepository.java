package dz.cnas.echifa.validation.repository;

import dz.cnas.echifa.validation.model.ConfigurationSeuils;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface ConfigurationSeuilsRepository extends MongoRepository<ConfigurationSeuils, String> {
    Optional<ConfigurationSeuils> findByActifTrue();
}
