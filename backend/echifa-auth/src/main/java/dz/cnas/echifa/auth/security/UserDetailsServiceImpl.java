package dz.cnas.echifa.auth.security;

import dz.cnas.echifa.auth.model.Utilisateur;
import dz.cnas.echifa.auth.repository.UtilisateurRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.stereotype.Service;

import java.util.List;

/**
 * Bridges Spring Security's authentication mechanism with our MongoDB user store.
 *
 * Spring Security calls loadUserByUsername() during authentication.
 * We look up the user by email in MongoDB and return a UserDetails object
 * that Spring Security uses for password verification and role-based access.
 */
@Service
@RequiredArgsConstructor
public class UserDetailsServiceImpl implements UserDetailsService {

    private final UtilisateurRepository utilisateurRepository;

    @Override
    public UserDetails loadUserByUsername(String email) throws UsernameNotFoundException {
        Utilisateur utilisateur = utilisateurRepository.findByEmail(email)
                .orElseThrow(() -> new UsernameNotFoundException(
                        "Utilisateur introuvable avec l'email : " + email));

        if (!utilisateur.isActif()) {
            throw new UsernameNotFoundException("Compte désactivé : " + email);
        }

        // ROLE_ prefix is a Spring Security convention
        return new User(
                utilisateur.getEmail(),
                utilisateur.getMotDePasse(),
                List.of(new SimpleGrantedAuthority("ROLE_" + utilisateur.getRole().name()))
        );
    }
}
