import { HttpInterceptorFn } from '@angular/common/http';
import { timeout, catchError, throwError } from 'rxjs';

const TIMEOUT_MS = 8000; // 8 secondes max par requête

export const timeoutInterceptor: HttpInterceptorFn = (req, next) => {
  return next(req).pipe(
    timeout(TIMEOUT_MS),
    catchError(err => {
      if (err.name === 'TimeoutError') {
        console.warn(`[Timeout] ${req.method} ${req.url} — dépasse ${TIMEOUT_MS}ms`);
        return throwError(() => ({
          status: 408,
          message: 'La requête a expiré. Vérifiez que le backend est démarré sur le port 8080.'
        }));
      }
      return throwError(() => err);
    })
  );
};