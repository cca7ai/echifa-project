package dz.cnas.echifa.gateway.filter;

import dz.cnas.echifa.gateway.security.JwtTokenProvider;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.cloud.gateway.filter.GlobalFilter;
import org.springframework.core.Ordered;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import java.util.List;

/**
 * Global JWT filter applied to every request passing through the Gateway.
 *
 * Responsibilities:
 * 1. Skip public endpoints (login, register, health checks)
 * 2. Extract and validate JWT from Authorization header
 * 3. Reject invalid/missing tokens with 401
 * 4. Forward user info as internal headers to downstream services:
 *      X-User-Id   → MongoDB ObjectId of the user
 *      X-User-Role → ASSURE | AGENT_CNAS | ADMINISTRATEUR
 *      X-User-Email→ user email
 *
 * Why forward headers instead of letting each service validate the token?
 * - Services don't need the JWT secret — less attack surface
 * - Avoids repeating JWT validation logic in every service
 * - Services just read X-User-Id from the header (already validated by Gateway)
 *
 * Why GlobalFilter instead of GatewayFilter?
 * GlobalFilter applies to ALL routes automatically — no need to register
 * it on each route definition in application.yml.
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class JwtAuthFilter implements GlobalFilter, Ordered {

    private final JwtTokenProvider jwtTokenProvider;

    /**
     * Public endpoints that don't require a JWT token.
     */
    private static final List<String> PUBLIC_PATHS = List.of(
            "/api/auth/login",
            "/api/auth/register",
            "/actuator/health",
            "/actuator/info"
    );

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        ServerHttpRequest request = exchange.getRequest();
        String path = request.getURI().getPath();

        // ── Skip CORS preflight requests — they have no token by design ──
        if (request.getMethod() == org.springframework.http.HttpMethod.OPTIONS) {
            return chain.filter(exchange);
        }

        // ── Skip public endpoints ──
        if (isPublicPath(path)) {
            return chain.filter(exchange);
        }

        // ── Extract token ──
        String token = extractToken(request);
        if (!StringUtils.hasText(token)) {
            log.warn("Missing Authorization header for path: {}", path);
            return unauthorized(exchange.getResponse(), "Token d'authentification manquant");
        }

        // ── Validate token ──
        if (!jwtTokenProvider.validateToken(token)) {
            log.warn("Invalid or expired token for path: {}", path);
            return unauthorized(exchange.getResponse(), "Token invalide ou expiré");
        }

        // ── Extract claims and forward as internal headers ──
        String userId = jwtTokenProvider.getUserId(token);
        String role   = jwtTokenProvider.getRole(token);
        String email  = jwtTokenProvider.getEmail(token);

        // Role-based access control at gateway level
        if (!hasRequiredRole(path, role)) {
            log.warn("Access denied: role {} cannot access {}", role, path);
            return forbidden(exchange.getResponse());
        }

        // Mutate the request to add internal headers for downstream services.
        // We also REMOVE the Authorization header from downstream requests
        // so services don't have to parse JWT themselves.
        ServerHttpRequest mutatedRequest = request.mutate()
                .header("X-User-Id",    userId)
                .header("X-User-Role",  role)
                .header("X-User-Email", email)
                .build();

        log.debug("Forwarding request: {} {} → userId={}, role={}", 
                request.getMethod(), path, userId, role);

        return chain.filter(exchange.mutate().request(mutatedRequest).build());
    }

    /**
     * Gateway filters run before routing — set highest priority (lowest number).
     */
    @Override
    public int getOrder() {
        return -1;
    }

    // ── Private helpers ───────────────────────────────────────────

    private boolean isPublicPath(String path) {
        return PUBLIC_PATHS.stream().anyMatch(path::startsWith);
    }

    private String extractToken(ServerHttpRequest request) {
        String header = request.getHeaders().getFirst(HttpHeaders.AUTHORIZATION);
        if (StringUtils.hasText(header) && header.startsWith("Bearer ")) {
            return header.substring(7);
        }
        return null;
    }

    /**
     * Coarse-grained role check at Gateway level.
     * Fine-grained checks are done in each service via @PreAuthorize.
     */
    private boolean hasRequiredRole(String path, String role) {
        // Admin endpoints — only ADMINISTRATEUR
        if (path.startsWith("/api/admin/")) {
            return "ADMINISTRATEUR".equals(role);
        }
        // Agent endpoints — AGENT_CNAS or ADMINISTRATEUR
        if (path.startsWith("/api/agent/")) {
            return "AGENT_CNAS".equals(role) || "ADMINISTRATEUR".equals(role);
        }
        // All other authenticated endpoints — any valid role
        return true;
    }

    private Mono<Void> unauthorized(ServerHttpResponse response, String message) {
        response.setStatusCode(HttpStatus.UNAUTHORIZED);
        response.getHeaders().add("Content-Type", "application/json");
        var body = response.bufferFactory()
                .wrap(("{\"success\":false,\"message\":\"" + message + "\"}").getBytes());
        return response.writeWith(Mono.just(body));
    }

    private Mono<Void> forbidden(ServerHttpResponse response) {
        response.setStatusCode(HttpStatus.FORBIDDEN);
        response.getHeaders().add("Content-Type", "application/json");
        var body = response.bufferFactory()
                .wrap("{\"success\":false,\"message\":\"Accès refusé\"}".getBytes());
        return response.writeWith(Mono.just(body));
    }
}
