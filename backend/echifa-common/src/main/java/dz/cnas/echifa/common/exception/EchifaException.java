package dz.cnas.echifa.common.exception;

/**
 * Base exception for all E-Chifa business errors.
 */
public class EchifaException extends RuntimeException {
    public EchifaException(String message) {
        super(message);
    }

    public EchifaException(String message, Throwable cause) {
        super(message, cause);
    }
}
