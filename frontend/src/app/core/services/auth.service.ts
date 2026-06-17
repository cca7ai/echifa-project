import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router } from '@angular/router';
import { Observable, tap } from 'rxjs';
import {
  LoginRequest,
  InscriptionRequest,
  AuthResponse,
  ApiResponse
} from '../models/auth.model';

@Injectable({ providedIn: 'root' })
export class AuthService {

  private readonly API = 'http://localhost:8080/api/auth';

  // Reactive state — components subscribe to these signals
  currentUser = signal<AuthResponse | null>(this.loadUserFromStorage());
  isLoggedIn  = signal<boolean>(!!this.loadUserFromStorage());

  constructor(private http: HttpClient, private router: Router) {}

  login(request: LoginRequest): Observable<ApiResponse<AuthResponse>> {
    return this.http.post<ApiResponse<AuthResponse>>(`${this.API}/login`, request).pipe(
      tap(response => {
        if (response.success && response.data) {
          this.saveSession(response.data);
        }
      })
    );
  }

  register(request: InscriptionRequest): Observable<ApiResponse<AuthResponse>> {
    return this.http.post<ApiResponse<AuthResponse>>(`${this.API}/register`, request).pipe(
      tap(response => {
        if (response.success && response.data) {
          this.saveSession(response.data);
        }
      })
    );
  }

  logout(): void {
    localStorage.removeItem('echifa_user');
    localStorage.removeItem('echifa_token');
    this.currentUser.set(null);
    this.isLoggedIn.set(false);
    this.router.navigate(['/login']);
  }

  getToken(): string | null {
    return localStorage.getItem('echifa_token');
  }

  getRole(): string | null {
    return this.currentUser()?.role ?? null;
  }

  isAgent(): boolean {
    const role = this.getRole();
    return role === 'AGENT_CNAS' || role === 'ADMINISTRATEUR';
  }

  isAdmin(): boolean {
    return this.getRole() === 'ADMINISTRATEUR';
  }

  private saveSession(user: AuthResponse): void {
    localStorage.setItem('echifa_token', user.token);
    localStorage.setItem('echifa_user', JSON.stringify(user));
    this.currentUser.set(user);
    this.isLoggedIn.set(true);
  }

  private loadUserFromStorage(): AuthResponse | null {
    const stored = localStorage.getItem('echifa_user');
    return stored ? JSON.parse(stored) : null;
  }
}
