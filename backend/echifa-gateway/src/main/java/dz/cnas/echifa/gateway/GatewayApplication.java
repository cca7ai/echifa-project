package dz.cnas.echifa.gateway;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.security.reactive.ReactiveUserDetailsServiceAutoConfiguration;

/**
 * Gateway doesn't manage users — it only validates JWTs forwarded from clients.
 * Excluding ReactiveUserDetailsServiceAutoConfiguration prevents Spring Security
 * from auto-generating a random password on every startup (useless noise + security risk).
 */
@SpringBootApplication(exclude = {ReactiveUserDetailsServiceAutoConfiguration.class})
public class GatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(GatewayApplication.class, args);
    }
}
