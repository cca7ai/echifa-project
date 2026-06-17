import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, Validators, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';

// import { MOCK_USER, MOCK_AGENT } from '../../../core/mock/mock-data';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  templateUrl: './login.component.html',
  styleUrl: './login.component.scss'
})
export class LoginComponent {

  form: FormGroup;
  loading = false;
  error = '';
  showPassword = false;

  constructor(
    private fb: FormBuilder,
    private authService: AuthService,
    private router: Router
  ) {
    if (this.authService.isLoggedIn()) {
      this.redirectByRole();
    }

    this.form = this.fb.group({
      email:      ['', [Validators.required, Validators.email]],
      motDePasse: ['', [Validators.required, Validators.minLength(6)]]
    });
  }

  onSubmit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.loading = true;
    this.error   = '';

    // ── MOCK ────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.loading = false;
      const { email, motDePasse } = this.form.value;

      if (email === 'ahmed@test.com' && motDePasse === 'password123') {
        this.authService['saveSession'](MOCK_USER);
        this.redirectByRole();
      } else if (email === 'agent@cnas.dz' && motDePasse === 'password123') {
        this.authService['saveSession'](MOCK_AGENT);
        this.redirectByRole();
      } else if (email === 'admin@cnas.dz' && motDePasse === 'password123') {
        this.authService['saveSession']({
          token: 'mock-admin-token',
          userId: 'admin-001',
          email: 'admin@cnas.dz',
          nomComplet: 'Admin DMSI',
          role: 'ADMINISTRATEUR'
        });
        this.redirectByRole();
      } else {
        this.error = 'Email ou mot de passe incorrect';
      }
    }, 800);
    */

    this.authService.login(this.form.value).subscribe({
      next: response => {
        this.loading = false;
        if (response.success) {
          this.redirectByRole();
        } else {
          this.error = response.message || 'Erreur de connexion';
        }
      },
      error: err => {
        this.loading = false;
        this.error = err.error?.message || 'Email ou mot de passe incorrect';
      }
    });
  }

  private redirectByRole(): void {
    const role = this.authService.getRole();
    if (role === 'ADMINISTRATEUR') {
      this.router.navigate(['/admin/dashboard']);
    } else if (this.authService.isAgent()) {
      this.router.navigate(['/agent/dashboard']);
    } else {
      this.router.navigate(['/dashboard']);
    }
  }

  get email()      { return this.form.get('email')!; }
  get motDePasse() { return this.form.get('motDePasse')!; }
}