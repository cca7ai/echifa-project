package dz.cnas.echifa.validation.dto;

public record CorrectionsChampDto(
        DonneesFormulaireDto    donneesFormulaire,
        DonneesExtraitesOcrDto  donneesExtraitesOcr
) {
    public record DonneesFormulaireDto(
            String nomLatin,
            String nomAr,
            String prenomLatin,
            String prenomAr,
            String dateNaissance,
            String numeroIdentite,
            String adresse,
            String telephone
    ) {}

    public record DonneesExtraitesOcrDto(
            String nomLatin,
            String nomAr,
            String prenomLatin,
            String prenomAr,
            String dateNaissance,
            String dateExpiration,
            String numeroIdentite,
            String nationalite
    ) {}
}