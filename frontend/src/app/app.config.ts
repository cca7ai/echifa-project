import { ApplicationConfig } from '@angular/core';
import { provideRouter, withPreloading, PreloadAllModules } from '@angular/router';
import { provideHttpClient, withInterceptors, withFetch } from '@angular/common/http';
import { provideAnimations } from '@angular/platform-browser/animations';
import { routes } from './app.routes';
import { authInterceptor } from './core/interceptors/auth.interceptor';
import { timeoutInterceptor } from './core/interceptors/timeout.interceptor';

export const appConfig: ApplicationConfig = {
  providers: [
    // Précharge tous les chunks lazy en arrière-plan dès le démarrage
    provideRouter(routes, withPreloading(PreloadAllModules)),
    // withFetch = Fetch API natif (plus rapide que XHR) + timeout global
    provideHttpClient(withFetch(), withInterceptors([authInterceptor, timeoutInterceptor])),
    provideAnimations(),
  ]
};
