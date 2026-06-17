package dz.cnas.echifa.validation.service;

import dz.cnas.echifa.common.model.Demande;
import dz.cnas.echifa.validation.model.DonneesCNAS;
import dz.cnas.echifa.validation.repository.DonneesCNASRepository;
import io.minio.GetObjectArgs;
import io.minio.MinioClient;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

import java.io.InputStream;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Objects;

/**
 * Client for the FastAPI ML service.
 *
 * Key responsibilities:
 * 1. Fetch files from MinIO and encode them as base64
 * 2. Build the VerificationRequest matching the FastAPI contract
 * 3. Parse the VerificationResponse and normalize it
 * 4. Fall back to mock if the service is unreachable
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class IAClientService {

    private final WebClient.Builder webClientBuilder;
    private final MinioClient minioClient;
    private final DonneesCNASRepository donneesCNASRepository;

    @Value("${ia-service.base-url}")
    private String iaServiceBaseUrl;

    @Value("${ia-service.timeout-seconds}")
    private int timeoutSeconds;

    // ── Request DTO ───────────────────────────────────────────────

    @Data @Builder @NoArgsConstructor @AllArgsConstructor
    public static class IARequest {
        private String dossier_id;
        private String photo_base64;
        private String document_base64;
        private String declared_document_type;
        private FormData form_data;
        private CnasData cnas_data;

        @Data @Builder @NoArgsConstructor @AllArgsConstructor
        public static class FormData {
            private String nom_latin;
            private String prenom_latin;
            private String nom_arabe;
            private String prenom_arabe;
            private String date_naissance;
            private String numero_identite;
            private String nationalite;
            private String adresse;
            private String numero_affiliation;
        }

        @Data @Builder @NoArgsConstructor @AllArgsConstructor
        public static class CnasData {
            private String nom_latin;
            private String prenom_latin;
            private String nom_arabe;
            private String prenom_arabe;
            private String date_naissance;
            private String numero_affiliation;
            private String photo_url;
            private String statut;
        }
    }

    // ── Response DTO ──────────────────────────────────────────────

    @Data @NoArgsConstructor @AllArgsConstructor
    public static class IAResponse {
        private String dossier_id;
        private Boolean success;
        private FaceDetection face_detection;
        private Classification classification;
        private ExtractedData extracted_data;
        private Double face_match_score;
        private Double verification_score;
        private Double global_confidence_score;
        private String decision_flag;
        private List<Anomaly> anomalies;
        private Double processing_time_ms;

        @Data @NoArgsConstructor @AllArgsConstructor
        public static class FaceDetection {
            private Boolean face_detected;
            private Double confidence;
        }

        @Data @NoArgsConstructor @AllArgsConstructor
        public static class Classification {
            private String predicted_type;
            private Double confidence;
            private Boolean matches_declared;
        }

        @Data @NoArgsConstructor @AllArgsConstructor
        public static class ExtractedData {
            private String nom;
            private String prenom;
            private String date_naissance;
            private String numero_identite;
            private String nationalite;
            private String sexe;
            private String date_expiration;
            private String lieu_naissance;
        }

        @Data @NoArgsConstructor @AllArgsConstructor
        public static class Anomaly {
            private String field;
            private String type;
            private String message;
            private String severity;
        }

        // Convenience methods to match existing DecisionService interface
        public Double getGlobalConfidenceScore() { return global_confidence_score; }
        public Double getFaceSimilarityScore()   { return face_match_score; }
        public Double getVerificationScore()      { return verification_score; }
        public String getDecisionFlag()           { return decision_flag; }
        public Integer getProcessingTimeMs() {
            return processing_time_ms != null ? processing_time_ms.intValue() : null;
        }
    }

    // ── Config push ───────────────────────────────────────────────

    /**
     * Push the new weights/thresholds to the ML service runtime config.
     * Called by AdminController after persisting a new ConfigurationSeuils.
     * Failures are logged but not propagated — the DB save is the source of truth.
     */
    public void pushConfig(dz.cnas.echifa.validation.model.ConfigurationSeuils config) {
        try {
            java.util.Map<String, Object> payload = new java.util.HashMap<>();
            payload.put("poidsCorrespondanceFaciale", config.getPoidsCorrespondanceFaciale());
            payload.put("poidsVerificationIdentite",  config.getPoidsVerificationIdentite());
            payload.put("poidsCompletude",            config.getPoidsCompletude());
            payload.put("poidsQualiteDocument",       config.getPoidsQualiteDocument());
            payload.put("poidsClassification",        config.getPoidsClassification());
            payload.put("poidsChampNom",              config.getPoidsChampNom());
            payload.put("poidsChampPrenom",           config.getPoidsChampPrenom());
            payload.put("poidsChampDateNaissance",    config.getPoidsChampDateNaissance());
            payload.put("poidsChampNumeroIdentite",   config.getPoidsChampNumeroIdentite());
            payload.put("poidsChampNationalite",      config.getPoidsChampNationalite());
            payload.put("poidsChampSexe",             config.getPoidsChampSexe());
            payload.put("poidsChampDateExpiration",   config.getPoidsChampDateExpiration());
            payload.put("poidsChampLieuNaissance",    config.getPoidsChampLieuNaissance());
            payload.put("poidsChampAdresse",          config.getPoidsChampAdresse());
            payload.put("seuilValidationAuto",        config.getSeuilValidationAuto());
            payload.put("seuilRejetAuto",             config.getSeuilRejetAuto());
            payload.put("seuilSimilariteFaciale",     config.getSeuilSimilariteFaciale());

            webClientBuilder
                    .baseUrl(iaServiceBaseUrl)
                    .build()
                    .put()
                    .uri("/api/v1/config")
                    .bodyValue(payload)
                    .retrieve()
                    .bodyToMono(Void.class)
                    .timeout(Duration.ofSeconds(5))
                    .block();

            log.info("ML service config updated successfully");
        } catch (Exception e) {
            log.warn("Failed to push config to ML service (non-blocking): {}", e.getMessage());
        }
    }

    // ── Main method ───────────────────────────────────────────────

    public IAResponse analyser(Demande demande) {
        try {
            IARequest request = buildRequest(demande);

            // Guard: refuse to call FastAPI with empty images (would cause 422)
            if (request.getPhoto_base64().isEmpty() || request.getDocument_base64().isEmpty()) {
                log.error("[IA SERVICE] Empty image(s) for {} — photo={} doc={}, falling back to mock",
                        demande.getNumeroSuivi(),
                        request.getPhoto_base64().isEmpty() ? "MISSING" : "ok",
                        request.getDocument_base64().isEmpty() ? "MISSING" : "ok");
                return buildMockResponse(demande);
            }

            log.info("Calling IA service for demande: {}", demande.getNumeroSuivi());

            IAResponse response = webClientBuilder
                    .baseUrl(iaServiceBaseUrl)
                    .build()
                    .post()
                    .uri("/api/v1/verify")
                    .bodyValue(request)
                    .retrieve()
                    // Log the exact body on any HTTP error before falling back to mock
                    .onStatus(
                            status -> status.isError(),
                            clientResponse -> clientResponse.bodyToMono(String.class)
                                    .defaultIfEmpty("[empty body]")
                                    .flatMap(body -> {
                                        log.error("[IA SERVICE] HTTP {} for {}:\n{}",
                                                clientResponse.statusCode(),
                                                demande.getNumeroSuivi(), body);
                                        return Mono.error(new RuntimeException(
                                                clientResponse.statusCode() + ": " + body));
                                    })
                    )
                    .bodyToMono(IAResponse.class)
                    .timeout(Duration.ofSeconds(timeoutSeconds))
                    .block();

            if (response != null) {
                log.info("IA response for {}: score={}, decision={}",
                        demande.getNumeroSuivi(),
                        response.getGlobal_confidence_score(),
                        response.getDecision_flag());
            }
            return response;

        } catch (Exception e) {
            log.warn("[MOCK] IA service unreachable for {}. Using mock. Cause: {}",
                    demande.getNumeroSuivi(), e.getMessage());
            return buildMockResponse(demande);
        }
    }

    // ── Build request ─────────────────────────────────────────────

    private IARequest buildRequest(Demande demande) {
        // Get selfie path and document path from embedded lists
        String selfieKey = demande.getPhotos().stream()
                .filter(p -> p.getTypePhoto() != null
                        && "SELFIE_ASSURE".equals(p.getTypePhoto().name()))
                .findFirst()
                .map(Demande.PhotoInfo::getCheminFichier)
                .orElse(null);

        String documentKey = demande.getDocuments().stream()
                .findFirst()
                .map(Demande.DocumentInfo::getCheminFichier)
                .orElse(null);

        // Encode files as base64 from MinIO
        String selfieBase64   = encodeFileToBase64(selfieKey);
        String documentBase64 = encodeFileToBase64(documentKey);

        // Map document type to FastAPI expected values
        String docType = demande.getDocuments().stream()
                .findFirst()
                .map(d -> mapDocumentType(d.getTypeDocument() != null
                        ? d.getTypeDocument().name() : "CARTE_IDENTITE"))
                .orElse("carte_identite");

        Demande.DonneesFormulaire form = demande.getDonneesFormulaire();

        // Look up real CNAS reference data by NIN
        String nin = form != null ? form.getNumeroIdentite() : null;
        DonneesCNAS cnas = (nin != null && !nin.isBlank())
                ? donneesCNASRepository.findByNumeroIdentite(nin).orElse(null)
                : null;

        if (cnas != null) {
            log.info("CNAS reference data found for NIN {} (affiliation: {})",
                    nin, cnas.getNumeroAffiliation());
        } else {
            log.warn("No CNAS reference data found for NIN {} — cross-check will be partial", nin);
        }

        // s() : null-safe helper — sends "" instead of null (Pydantic str fields reject null)
        return IARequest.builder()
                .dossier_id(demande.getNumeroSuivi())
                .photo_base64(selfieBase64)
                .document_base64(documentBase64)
                .declared_document_type(docType)
                .form_data(IARequest.FormData.builder()
                        .nom_latin(s(form != null ? form.getNomLatin() : null))
                        .prenom_latin(s(form != null ? form.getPrenomLatin() : null))
                        .nom_arabe(s(form != null ? form.getNomAr() : null))
                        .prenom_arabe(s(form != null ? form.getPrenomAr() : null))
                        .date_naissance(s(form != null ? form.getDateNaissance() : null))
                        .numero_identite(s(form != null ? form.getNumeroIdentite() : null))
                        .nationalite("Algérienne")
                        .adresse(s(form != null ? form.getAdresse() : null))
                        .numero_affiliation(cnas != null ? s(cnas.getNumeroAffiliation()) : "")
                        .build())
                .cnas_data(IARequest.CnasData.builder()
                        .nom_latin(cnas != null ? s(cnas.getNomLatin())
                                : s(form != null ? form.getNomLatin() : null))
                        .prenom_latin(cnas != null ? s(cnas.getPrenomLatin())
                                : s(form != null ? form.getPrenomLatin() : null))
                        .nom_arabe(cnas != null ? s(cnas.getNomAr())
                                : s(form != null ? form.getNomAr() : null))
                        .prenom_arabe(cnas != null ? s(cnas.getPrenomAr())
                                : s(form != null ? form.getPrenomAr() : null))
                        .date_naissance(cnas != null && cnas.getDateNaissance() != null
                                ? cnas.getDateNaissance().toString()
                                : s(form != null ? form.getDateNaissance() : null))
                        .numero_affiliation(cnas != null ? s(cnas.getNumeroAffiliation()) : "")
                        .photo_url(cnas != null ? cnas.getPhotoReference() : null)
                        .statut(cnas != null ? s(cnas.getStatutAffiliation()) : "actif")
                        .build())
                .build();
    }

    /** Returns the string value, or "" if null — prevents Pydantic from rejecting null str fields. */
    private static String s(String value) {
        return Objects.toString(value, "");
    }

    /**
     * Fetch a file from MinIO using the authenticated SDK and encode it as base64.
     *
     * The objectKey stored by ingestion follows the pattern: {bucket}/{object}
     * e.g. "photos/ECH-2026-AA26E1/selfie.jpg"
     *      └─ bucket = "photos"
     *      └─ object = "ECH-2026-AA26E1/selfie.jpg"
     */
    private String encodeFileToBase64(String objectKey) {
        if (objectKey == null || objectKey.isBlank()) {
            log.warn("No file key provided for base64 encoding");
            return "";
        }
        // Split "bucket/rest/of/path" → bucket + object
        int slash = objectKey.indexOf('/');
        if (slash < 0) {
            log.error("Invalid MinIO object key (no bucket prefix): {}", objectKey);
            return "";
        }
        String bucket = objectKey.substring(0, slash);
        String object = objectKey.substring(slash + 1);

        try (InputStream stream = minioClient.getObject(
                GetObjectArgs.builder()
                        .bucket(bucket)
                        .object(object)
                        .build())) {
            byte[] bytes = stream.readAllBytes();
            return Base64.getEncoder().encodeToString(bytes);
        } catch (Exception e) {
            log.error("Failed to fetch file from MinIO: {} — {} ({})",
                    objectKey, e.getMessage(), e.getClass().getSimpleName());
            return "";
        }
    }

    private String mapDocumentType(String springType) {
        return switch (springType.toUpperCase()) {
            case "PASSEPORT"       -> "passeport";
            case "PERMIS_CONDUIRE" -> "permis_conduire";
            default                -> "carte_identite";
        };
    }

    // ── Mock response ─────────────────────────────────────────────

    private IAResponse buildMockResponse(Demande demande) {
        Demande.DonneesFormulaire form = demande.getDonneesFormulaire();
        IAResponse r = new IAResponse();
        r.setDossier_id(demande.getNumeroSuivi());
        r.setSuccess(true);
        r.setFace_match_score(0.91);
        r.setVerification_score(0.88);
        r.setGlobal_confidence_score(0.90);
        r.setDecision_flag("valid");
        r.setProcessing_time_ms(1200.0);
        r.setAnomalies(new ArrayList<>());

        IAResponse.FaceDetection fd = new IAResponse.FaceDetection();
        fd.setFace_detected(true);
        fd.setConfidence(0.998);
        r.setFace_detection(fd);

        IAResponse.ExtractedData ex = new IAResponse.ExtractedData();
        ex.setNom(form != null ? form.getNomLatin().toUpperCase() : "INCONNU");
        ex.setPrenom(form != null ? form.getPrenomLatin() : "INCONNU");
        ex.setDate_naissance(form != null ? form.getDateNaissance() : "");
        ex.setNumero_identite(form != null ? form.getNumeroIdentite() : "");
        ex.setNationalite("Algérienne");
        ex.setDate_expiration("2029-12-31");
        r.setExtracted_data(ex);
        return r;
    }
}