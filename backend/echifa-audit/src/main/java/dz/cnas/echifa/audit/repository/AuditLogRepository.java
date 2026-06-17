package dz.cnas.echifa.audit.repository;

import dz.cnas.echifa.audit.model.AuditLog;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface AuditLogRepository extends MongoRepository<AuditLog, String> {

    Page<AuditLog> findByUtilisateurIdOrderByDateActionDesc(
            String utilisateurId, Pageable pageable);

    Page<AuditLog> findByDemandeIdOrderByDateActionDesc(
            String demandeId, Pageable pageable);

    Page<AuditLog> findByActionOrderByDateActionDesc(
            String action, Pageable pageable);
}
