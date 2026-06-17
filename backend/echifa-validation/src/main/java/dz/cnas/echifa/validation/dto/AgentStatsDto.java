package dz.cnas.echifa.validation.dto;

public record AgentStatsDto(
        long enAttente,
        long traiteesAujourdhui,
        long valideesTotal,
        long rejeteesTotal,
        double tempsMoyenMs
) {}