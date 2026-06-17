package dz.cnas.echifa.gateway.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

/**
 * Security config for the reactive Gateway (WebFlux).
 *
 * IMPORTANT: This is NOT the same as Spring MVC security.
 * - Uses ServerHttpSecurity instead of HttpSecurity
 * - Uses @EnableWebFluxSecurity instead of @EnableWebSecurity
 * - Uses SecurityWebFilterChain instead of SecurityFilterChain
 *
 * The Gateway delegates all real auth logic to JwtAuthFilter.
 * Spring Security here just disables defaults that would conflict
 * (CSRF, form login, HTTP Basic) — we don't need them in a stateless API.
 */
@Configuration
@EnableWebFluxSecurity
public class SecurityConfig {

    @Bean
    public SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                // Disable CSRF — not applicable for stateless JWT APIs
                .csrf(ServerHttpSecurity.CsrfSpec::disable)

                // Disable default HTTP Basic auth popup
                .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)

                // Disable form login redirect
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)

                // All access control is handled by JwtAuthFilter (GlobalFilter)
                // Spring Security itself permits everything — our filter does the work
                .authorizeExchange(exchanges -> exchanges
                        .anyExchange().permitAll()
                )
                .build();
    }
}
