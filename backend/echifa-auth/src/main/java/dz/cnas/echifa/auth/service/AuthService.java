package dz.cnas.echifa.auth.service;

import dz.cnas.echifa.auth.model.Utilisateur;
import dz.cnas.echifa.auth.repository.UtilisateurRepository;
import dz.cnas.echifa.auth.security.JwtTokenProvider;
import dz.cnas.echifa.common.dto.request.CreateUtilisateurRequest;
import dz.cnas.echifa.common.dto.request.InscriptionRequest;
import dz.cnas.echifa.common.dto.request.LoginRequest;
import dz.cnas.echifa.common.dto.response.AuthResponse;
import dz.cnas.echifa.common.dto.response.UtilisateurResponse;
import dz.cnas.echifa.common.enums.RoleUtilisateur;
import dz.cnas.echifa.common.exception.EchifaException;
import dz.cnas.echifa.common.exception.ResourceNotFoundException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.List;

/**
 * Core authentication and user management business logic.
 *
 * Responsibilities:
 * - Login (email + password → JWT token)
 * - Assuré self-registration
 * - Admin creates agents / admins
 * - User listing and profile management
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AuthService {

    private final UtilisateurRepository utilisateurRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtTokenProvider jwtTokenProvider;
    private final AuthenticationManager authenticationManager;

    // ── LOGIN ───────────────────────────────────────────────────

    /**
     * Authenticate a user by email + password and return a JWT token.
     *
     * Flow:
     * 1. AuthenticationManager delegates to UserDetailsServiceImpl
     * 2. Spring Security verifies the password with BCrypt
     * 3. If valid, we generate a JWT token with user info
     */
    public AuthResponse login(LoginRequest request) {
        try {
            authenticationManager.authenticate(
                    new UsernamePasswordAuthenticationToken(
                            request.getEmail(),
                            request.getMotDePasse()
                    )
            );
        } catch (BadCredentialsException e) {
            throw new EchifaException("Email ou mot de passe incorrect");
        }

        Utilisateur utilisateur = utilisateurRepository.findByEmail(request.getEmail())
                .orElseThrow(() -> new EchifaException("Utilisateur introuvable"));

        utilisateur.setDernierLogin(Instant.now());
        utilisateurRepository.save(utilisateur);

        String token = jwtTokenProvider.generateToken(
                utilisateur.getId(),
                utilisateur.getEmail(),
                utilisateur.getRole().name()
        );

        log.info("Login successful for user: {}", utilisateur.getEmail());

        return AuthResponse.builder()
                .token(token)
                .userId(utilisateur.getId())
                .email(utilisateur.getEmail())
                .nomComplet(utilisateur.getPrenomLatin() + " " + utilisateur.getNomLatin())
                .role(utilisateur.getRole())
                .build();
    }

    // ── REGISTRATION (Assuré self-registration) ─────────────────

    /**
     * Register a new Assuré account.
     *
     * Validations:
     * - Email not already taken
     * - Affiliation number not already registered
     * - Date format is valid
     */
    public AuthResponse register(InscriptionRequest request) {
        // Check for duplicates
        if (utilisateurRepository.existsByEmail(request.getEmail())) {
            throw new EchifaException("Cet email est déjà utilisé");
        }
        if (utilisateurRepository.existsByNumeroAffiliation(request.getNumeroAffiliation())) {
            throw new EchifaException("Ce numéro d'affiliation est déjà enregistré");
        }

        // Parse date
        LocalDate dateNaissance;
        try {
            dateNaissance = LocalDate.parse(request.getDateNaissance());
        } catch (DateTimeParseException e) {
            throw new EchifaException("Format de date invalide. Utilisez yyyy-MM-dd");
        }

        // Build and save the user
        Utilisateur utilisateur = Utilisateur.builder()
                .nomLatin(request.getNomLatin())
                .nomAr(request.getNomAr())
                .prenomLatin(request.getPrenomLatin())
                .prenomAr(request.getPrenomAr())
                .email(request.getEmail())
                .motDePasse(passwordEncoder.encode(request.getMotDePasse()))
                .role(RoleUtilisateur.ASSURE)
                .dateCreation(Instant.now())
                .actif(true)
                .numeroAffiliation(request.getNumeroAffiliation())
                .dateNaissance(dateNaissance)
                .adresse(request.getAdresse())
                .telephone(request.getTelephone())
                .numeroIdentite(request.getNumeroIdentite())
                .build();

        utilisateur = utilisateurRepository.save(utilisateur);

        // Generate token immediately (user is logged in after registration)
        String token = jwtTokenProvider.generateToken(
                utilisateur.getId(),
                utilisateur.getEmail(),
                utilisateur.getRole().name()
        );

        log.info("New Assuré registered: {} ({})",
                utilisateur.getEmail(), utilisateur.getNumeroAffiliation());

        return AuthResponse.builder()
                .token(token)
                .userId(utilisateur.getId())
                .email(utilisateur.getEmail())
                .nomComplet(utilisateur.getPrenomLatin() + " " + utilisateur.getNomLatin())
                .role(utilisateur.getRole())
                .build();
    }

    // ── BOOTSTRAP ────────────────────────────────────────────────

    /**
     * Creates the very first admin when none exists.
     * Throws EchifaException (409) if an admin already exists.
     */
    public AuthResponse bootstrapAdmin(CreateUtilisateurRequest request) {
        if (utilisateurRepository.existsByRole(RoleUtilisateur.ADMINISTRATEUR)) {
            throw new EchifaException("Un administrateur existe déjà");
        }
        request.setRole(RoleUtilisateur.ADMINISTRATEUR);
        UtilisateurResponse created = createUtilisateur(request);

        Utilisateur utilisateur = utilisateurRepository.findById(created.getId())
                .orElseThrow(() -> new EchifaException("Erreur interne lors de la création"));

        String token = jwtTokenProvider.generateToken(
                utilisateur.getId(),
                utilisateur.getEmail(),
                utilisateur.getRole().name()
        );

        log.info("Bootstrap admin created: {}", utilisateur.getEmail());

        return AuthResponse.builder()
                .token(token)
                .userId(utilisateur.getId())
                .email(utilisateur.getEmail())
                .nomComplet(utilisateur.getPrenomLatin() + " " + utilisateur.getNomLatin())
                .role(utilisateur.getRole())
                .build();
    }

    // ── ADMIN: CREATE AGENT / ADMIN ─────────────────────────────

    /**
     * Admin-only: create an Agent CNAS or another Administrator.
     */
    public UtilisateurResponse createUtilisateur(CreateUtilisateurRequest request) {
        if (request.getRole() == RoleUtilisateur.ASSURE) {
            throw new EchifaException("Utilisez l'endpoint d'inscription pour créer un assuré");
        }

        if (utilisateurRepository.existsByEmail(request.getEmail())) {
            throw new EchifaException("Cet email est déjà utilisé");
        }

        // Validate agent-specific required fields
        if (request.getRole() == RoleUtilisateur.AGENT_CNAS) {
            if (request.getMatricule() == null || request.getMatricule().isBlank()) {
                throw new EchifaException("Le matricule est obligatoire pour un agent");
            }
            if (utilisateurRepository.existsByMatricule(request.getMatricule())) {
                throw new EchifaException("Ce matricule est déjà utilisé");
            }
        }

        Utilisateur utilisateur = Utilisateur.builder()
                .nomLatin(request.getNomLatin())
                .nomAr(request.getNomAr())
                .prenomLatin(request.getPrenomLatin())
                .prenomAr(request.getPrenomAr())
                .email(request.getEmail())
                .motDePasse(passwordEncoder.encode(request.getMotDePasse()))
                .role(request.getRole())
                .dateCreation(Instant.now())
                .actif(true)
                .matricule(request.getMatricule())
                .agence(request.getAgence())
                .niveauAcces(request.getNiveauAcces())
                .build();

        utilisateur = utilisateurRepository.save(utilisateur);

        log.info("Admin created new {} user: {}",
                utilisateur.getRole(), utilisateur.getEmail());

        return toResponse(utilisateur);
    }

    // ── USER QUERIES ────────────────────────────────────────────

    /**
     * Get the current user's profile (from their JWT token).
     */
    public UtilisateurResponse getProfile(String userId) {
        Utilisateur utilisateur = utilisateurRepository.findById(userId)
                .orElseThrow(() -> new ResourceNotFoundException("Utilisateur", userId));
        return toResponse(utilisateur);
    }

    /**
     * Admin-only: list all users of a given role.
     */
    public List<UtilisateurResponse> listByRole(RoleUtilisateur role) {
        return utilisateurRepository.findByRole(role).stream()
                .map(this::toResponse)
                .toList();
    }

    /**
     * Admin-only: activate or deactivate a user account.
     */
    public UtilisateurResponse toggleActive(String userId) {
        Utilisateur utilisateur = utilisateurRepository.findById(userId)
                .orElseThrow(() -> new ResourceNotFoundException("Utilisateur", userId));

        utilisateur.setActif(!utilisateur.isActif());
        utilisateur = utilisateurRepository.save(utilisateur);

        log.info("User {} is now {}", utilisateur.getEmail(),
                utilisateur.isActif() ? "active" : "inactive");

        return toResponse(utilisateur);
    }

    // ── MAPPER ──────────────────────────────────────────────────

    /**
     * Converts Utilisateur entity to UtilisateurResponse DTO.
     * Never exposes the password hash.
     */
    private UtilisateurResponse toResponse(Utilisateur u) {
        return UtilisateurResponse.builder()
                .id(u.getId())
                .nomLatin(u.getNomLatin())
                .nomAr(u.getNomAr())
                .prenomLatin(u.getPrenomLatin())
                .prenomAr(u.getPrenomAr())
                .email(u.getEmail())
                .role(u.getRole())
                .dateCreation(u.getDateCreation())
                .actif(u.isActif())
                .numeroAffiliation(u.getNumeroAffiliation())
                .telephone(u.getTelephone())
                .matricule(u.getMatricule())
                .agence(u.getAgence())
                .niveauAcces(u.getNiveauAcces())
                .dernierLogin(u.getDernierLogin())
                .build();
    }
}
