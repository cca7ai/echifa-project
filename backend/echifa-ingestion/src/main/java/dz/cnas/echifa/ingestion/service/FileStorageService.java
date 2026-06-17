package dz.cnas.echifa.ingestion.service;

import dz.cnas.echifa.common.exception.EchifaException;
import io.minio.MinioClient;
import io.minio.PutObjectArgs;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.InputStream;

/**
 * Handles file uploads to MinIO object storage.
 *
 * Files are organized by demande tracking number:
 *   photos/{numero_suivi}/selfie.jpg
 *   documents/{numero_suivi}/carte_identite.jpg
 *
 * This service only knows about MinIO. It doesn't know about MongoDB,
 * Kafka, or business logic — that's the DemandeService's job.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class FileStorageService {

    private final MinioClient minioClient;

    @Value("${minio.buckets.photos}")
    private String photosBucket;

    @Value("${minio.buckets.documents}")
    private String documentsBucket;

    /**
     * Upload a photo (selfie or document photo) to the photos bucket.
     *
     * @param file         the uploaded file
     * @param numeroSuivi  tracking number (used as folder name)
     * @param filename     target filename (e.g., "selfie.jpg")
     * @return the MinIO object key (e.g., "photos/ECH-2024-000042/selfie.jpg")
     */
    public String uploadPhoto(MultipartFile file, String numeroSuivi, String filename) {
        String objectKey = numeroSuivi + "/" + filename;
        upload(photosBucket, objectKey, file);
        return photosBucket + "/" + objectKey;
    }

    /**
     * Upload an identity document to the documents bucket.
     *
     * @return the MinIO object key
     */
    public String uploadDocument(MultipartFile file, String numeroSuivi, String filename) {
        String objectKey = numeroSuivi + "/" + filename;
        upload(documentsBucket, objectKey, file);
        return documentsBucket + "/" + objectKey;
    }

    private void upload(String bucket, String objectKey, MultipartFile file) {
        try (InputStream inputStream = file.getInputStream()) {
            minioClient.putObject(
                    PutObjectArgs.builder()
                            .bucket(bucket)
                            .object(objectKey)
                            .stream(inputStream, file.getSize(), -1)
                            .contentType(file.getContentType())
                            .build()
            );
            log.info("File uploaded: {}/{} ({} bytes)", bucket, objectKey, file.getSize());
        } catch (Exception e) {
            log.error("Failed to upload file to MinIO: {}/{}", bucket, objectKey, e);
            throw new EchifaException("Erreur lors du téléversement du fichier : " + e.getMessage());
        }
    }
}
