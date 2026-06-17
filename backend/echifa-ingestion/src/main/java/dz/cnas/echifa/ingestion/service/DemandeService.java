package dz.cnas.echifa.ingestion.service;

import dz.cnas.echifa.common.dto.request.DemandeRequest;
import dz.cnas.echifa.common.dto.response.DemandeResponse;
import dz.cnas.echifa.common.enums.StatutDemande;
import dz.cnas.echifa.common.enums.TypePhoto;
import dz.cnas.echifa.common.event.DemandeSoumiseEvent;
import dz.cnas.echifa.common.exception.EchifaException;
import dz.cnas.echifa.common.exception.ResourceNotFoundException;
import dz.cnas.echifa.common.model.Demande;
import dz.cnas.echifa.common.util.NumeroSuiviGenerator;
import dz.cnas.echifa.ingestion.repository.DemandeRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * Orchestrates the demande submission flow:
 *
 * 1. Validate the request
 * 2. Upload files to MinIO
 * 3. Build and save the Demande document in MongoDB
 * 4. Publish a Kafka event to trigger IA analysis
 *
 * This is the single point of entry for creating a demande.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class DemandeService {

    private final DemandeRepository demandeRepository;
    private final FileStorageService fileStorageService;
    private final KafkaPublisher kafkaPublisher;

    /**
     * Submit a new e-Chifa card request.
     *
     * @param assureId   the authenticated user's ID (from JWT)
     * @param request    form data
     * @param selfie     photo of the applicant
     * @param document   scanned identity document
     * @return the created demande with its tracking number
     */
    public DemandeResponse soumettreDemande(
            String assureId,
            DemandeRequest request,
            MultipartFile selfie,
            MultipartFile document) {

        // ── 1. Validate files ──
        validateFile(selfie, "selfie");
        validateFile(document, "document");

        // ── 2. Generate tracking number ──
        String numeroSuivi = NumeroSuiviGenerator.generate();

        // ── 3. Upload files to MinIO ──
        String selfieKey = fileStorageService.uploadPhoto(
                selfie, numeroSuivi, "selfie" + getExtension(selfie));

        String documentKey = fileStorageService.uploadDocument(
                document, numeroSuivi,
                request.getTypeDocument().name().toLowerCase() + getExtension(document));

        // ── 4. Build the demande document ──
        Demande demande = Demande.builder()
                .numeroSuivi(numeroSuivi)
                .assureId(assureId)
                .dateSoumission(Instant.now())
                .statut(StatutDemande.EN_ATTENTE)
                .donneesFormulaire(Demande.DonneesFormulaire.builder()
                        .nomLatin(request.getNomLatin())
                        .nomAr(request.getNomAr())
                        .prenomLatin(request.getPrenomLatin())
                        .prenomAr(request.getPrenomAr())
                        .dateNaissance(request.getDateNaissance())
                        .numeroIdentite(request.getNumeroIdentite())
                        .adresse(request.getAdresse())
                        .telephone(request.getTelephone())
                        .build())
                .photos(List.of(
                        Demande.PhotoInfo.builder()
                                .cheminFichier(selfieKey)
                                .typePhoto(TypePhoto.SELFIE_ASSURE)
                                .dateTelechargement(Instant.now())
                                .taille(selfie.getSize())
                                .format(selfie.getContentType())
                                .build()
                ))
                .documents(List.of(
                        Demande.DocumentInfo.builder()
                                .typeDocument(request.getTypeDocument())
                                .typeDeclare(request.getTypeDocument().name())
                                .cheminFichier(documentKey)
                                .dateTelechargement(Instant.now())
                                .taille(document.getSize())
                                .format(document.getContentType())
                                .build()
                ))
                .build();

        // ── 5. Save to MongoDB ──
        demande = demandeRepository.save(demande);

        log.info("Demande created: {} by assure {}", numeroSuivi, assureId);

        // ── 6. Publish Kafka event ──
        kafkaPublisher.publishDemandeSoumise(
                DemandeSoumiseEvent.builder()
                        .demandeId(demande.getId())
                        .numeroSuivi(demande.getNumeroSuivi())
                        .assureId(assureId)
                        .dateSoumission(demande.getDateSoumission())
                        .build()
        );

        return toResponse(demande);
    }

    /**
     * Get a specific demande by tracking number.
     */
    public DemandeResponse getByNumeroSuivi(String numeroSuivi) {
        Demande demande = demandeRepository.findByNumeroSuivi(numeroSuivi)
                .orElseThrow(() -> new ResourceNotFoundException("Demande", numeroSuivi));
        return toResponse(demande);
    }

    /**
     * Get a specific demande by ID.
     */
    public DemandeResponse getById(String id) {
        Demande demande = demandeRepository.findById(id)
                .orElseThrow(() -> new ResourceNotFoundException("Demande", id));
        return toResponse(demande);
    }

    /**
     * List demandes for an assuré ("Mes demandes" page).
     */
    public Page<DemandeResponse> getDemandesForAssure(String assureId, int page, int size) {
        return demandeRepository
                .findByAssureIdOrderByDateSoumissionDesc(assureId, PageRequest.of(page, size))
                .map(this::toResponse);
    }

    /**
     * Check the status of a demande (quick lookup for tracking page).
     */
    public StatutDemande getStatut(String numeroSuivi) {
        Demande demande = demandeRepository.findByNumeroSuivi(numeroSuivi)
                .orElseThrow(() -> new ResourceNotFoundException("Demande", numeroSuivi));
        return demande.getStatut();
    }

    // ── Private helpers ─────────────────────────────────────────

    private void validateFile(MultipartFile file, String fieldName) {
        if (file == null || file.isEmpty()) {
            throw new EchifaException("Le fichier " + fieldName + " est obligatoire");
        }

        String contentType = file.getContentType();
        if (contentType == null ||
                (!contentType.startsWith("image/") && !contentType.equals("application/pdf"))) {
            throw new EchifaException(
                    "Format non supporté pour " + fieldName + ". Formats acceptés : JPEG, PNG, PDF");
        }

        // Max 10 MB (also enforced in application.yml, but defense in depth)
        if (file.getSize() > 10 * 1024 * 1024) {
            throw new EchifaException("Le fichier " + fieldName + " dépasse la taille maximale (10 MB)");
        }
    }

    private String getExtension(MultipartFile file) {
        String original = file.getOriginalFilename();
        if (original != null && original.contains(".")) {
            return original.substring(original.lastIndexOf("."));
        }
        // Fallback based on content type
        String ct = file.getContentType();
        if (ct != null) {
            if (ct.contains("jpeg")) return ".jpg";
            if (ct.contains("png")) return ".png";
            if (ct.contains("pdf")) return ".pdf";
        }
        return ".bin";
    }

    /**
     * Map Demande entity to DemandeResponse DTO.
     */
    private DemandeResponse toResponse(Demande d) {
        var builder = DemandeResponse.builder()
                .id(d.getId())
                .numeroSuivi(d.getNumeroSuivi())
                .assureId(d.getAssureId())
                .dateSoumission(d.getDateSoumission())
                .dateTraitement(d.getDateTraitement())
                .statut(d.getStatut())
                .motifRejet(d.getMotifRejet())
                .scoreGlobal(d.getScoreGlobal());

        // Map form data
        if (d.getDonneesFormulaire() != null) {
            var f = d.getDonneesFormulaire();
            builder.donneesFormulaire(DemandeResponse.DonneesFormulaireDto.builder()
                    .nomLatin(f.getNomLatin())
                    .nomAr(f.getNomAr())
                    .prenomLatin(f.getPrenomLatin())
                    .prenomAr(f.getPrenomAr())
                    .dateNaissance(f.getDateNaissance())
                    .numeroIdentite(f.getNumeroIdentite())
                    .build());
        }

        // Map documents (without MinIO paths — frontend doesn't need them)
        if (d.getDocuments() != null) {
            builder.documents(d.getDocuments().stream()
                    .map(doc -> DemandeResponse.DocumentDto.builder()
                            .typeDocument(doc.getTypeDocument())
                            .typeDeclare(doc.getTypeDeclare())
                            .dateTelechargement(doc.getDateTelechargement())
                            .taille(doc.getTaille())
                            .format(doc.getFormat())
                            .valide(doc.getValide())
                            .build())
                    .toList());
        }

        // Map photos (without MinIO paths)
        if (d.getPhotos() != null) {
            builder.photos(d.getPhotos().stream()
                    .map(p -> DemandeResponse.PhotoDto.builder()
                            .typePhoto(p.getTypePhoto())
                            .dateTelechargement(p.getDateTelechargement())
                            .taille(p.getTaille())
                            .format(p.getFormat())
                            .visageDetecte(p.getVisageDetecte())
                            .build())
                    .toList());
        }

        // Map IA result (if analysis has been done)
        if (d.getResultatAnalyseIa() != null) {
            var ia = d.getResultatAnalyseIa();
            var iaBuilder = DemandeResponse.ResultatAnalyseDto.builder()
                    .dateAnalyse(ia.getDateAnalyse())
                    .scoreSimilariteFaciale(ia.getScoreSimilariteFaciale())
                    .scoreVerification(ia.getScoreVerification())
                    .scoreConfianceGlobal(ia.getScoreConfianceGlobal())
                    .decision(ia.getDecision())
                    .dureeTraitementMs(ia.getDureeTraitementMs());

            if (ia.getDonneesExtraites() != null) {
                var ex = ia.getDonneesExtraites();
                iaBuilder.donneesExtraites(DemandeResponse.DonneesExtraitesDto.builder()
                        .nomLatin(ex.getNomLatin())
                        .prenomLatin(ex.getPrenomLatin())
                        .dateNaissance(ex.getDateNaissance())
                        .numeroIdentite(ex.getNumeroIdentite())
                        .nationalite(ex.getNationalite())
                        .dateExpiration(ex.getDateExpiration())
                        .confianceOcr(ex.getConfianceOcr())
                        .build());
            }

            if (ia.getAnomalies() != null) {
                iaBuilder.anomalies(ia.getAnomalies().stream()
                        .map(a -> DemandeResponse.AnomalieDto.builder()
                                .code(a.getCode())
                                .champConcerne(a.getChampConcerne())
                                .severite(a.getSeverite())
                                .description(a.getDescription())
                                .valeurAttendue(a.getValeurAttendue())
                                .valeurTrouvee(a.getValeurTrouvee())
                                .build())
                        .toList());
            }

            builder.resultatAnalyseIa(iaBuilder.build());
        }

        return builder.build();
    }
}
