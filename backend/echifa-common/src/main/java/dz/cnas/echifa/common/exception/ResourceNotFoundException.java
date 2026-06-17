package dz.cnas.echifa.common.exception;

public class ResourceNotFoundException extends EchifaException {
    public ResourceNotFoundException(String resource, String identifier) {
        super(resource + " introuvable avec l'identifiant : " + identifier);
    }
}
