package dz.cnas.echifa.validation.model;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.Indexed;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import java.time.LocalDate;

/**
 * Reference data from the CNAS central database.
 * Used to cross-check information submitted by the assuré.
 */
@Data @Builder @NoArgsConstructor @AllArgsConstructor
@Document(collection = "donnees_cnas")
public class DonneesCNAS {
    @Id
    private String id;

    @Indexed(unique = true)
    @Field("numero_affiliation")
    private String numeroAffiliation;

    @Field("nom_latin")    private String nomLatin;
    @Field("nom_ar")       private String nomAr;
    @Field("prenom_latin") private String prenomLatin;
    @Field("prenom_ar")    private String prenomAr;

    @Field("date_naissance")
    private LocalDate dateNaissance;

    @Indexed
    @Field("numero_identite")
    private String numeroIdentite;

    @Field("photo_reference")
    private String photoReference;

    @Field("statut_affiliation")
    private String statutAffiliation;
}
