package dz.cnas.echifa.common.util;

import java.time.Year;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Generates unique tracking numbers for demandes.
 * Format: ECH-{YEAR}-{SEQUENCE}
 * Example: ECH-2024-000042
 *
 * In production, the sequence should come from a MongoDB counter collection
 * or Redis INCR to guarantee uniqueness across multiple service instances.
 * This in-memory version works for single-instance development.
 */
public final class NumeroSuiviGenerator {

    private static final AtomicLong counter = new AtomicLong(0);

    private NumeroSuiviGenerator() {
        // Utility class
    }

    public static String generate() {
        // Last 6 chars of a UUID — sufficiently unique for dev
        String suffix = UUID.randomUUID()
                .toString()
                .replace("-", "")
                .substring(0, 6)
                .toUpperCase();

        return String.format("ECH-%d-%s", Year.now().getValue(), suffix);
    }

}
