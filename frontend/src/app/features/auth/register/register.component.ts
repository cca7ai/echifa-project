import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, Validators, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  templateUrl: './register.component.html',
  styleUrl: './register.component.scss'
})
export class RegisterComponent {

  form: FormGroup;
  loading = false;
  error   = '';
  step    = 1; // 1 = infos personnelles, 2 = identifiants
  maxDate = new Date().toISOString().split('T')[0];

  constructor(
    private fb: FormBuilder,
    private authService: AuthService,
    private router: Router
  ) {
    this.form = this.fb.group({
      // Step 1
      numeroAffiliation: ['', [Validators.required, Validators.minLength(9)]],
      nomLatin:          ['', Validators.required],
      prenomLatin:       ['', Validators.required],
      nomAr:             [''],
      prenomAr:          [''],
      dateNaissance:     ['', Validators.required],
      numeroIdentite:    ['', Validators.required],
      telephone:         [''],
      adresse:           [''],
      // Step 2
      email:             ['', [Validators.required, Validators.email]],
      motDePasse:        ['', [Validators.required, Validators.minLength(8)]],
      confirmPassword:   ['', Validators.required],
    });
  }

  nextStep(): void {
    const step1Fields = ['numeroAffiliation', 'nomLatin', 'prenomLatin', 'dateNaissance', 'numeroIdentite'];
    step1Fields.forEach(f => this.form.get(f)!.markAsTouched());

    const step1Valid = step1Fields.every(f => this.form.get(f)!.valid);
    if (step1Valid) this.step = 2;
  }

  prevStep(): void {
    this.step = 1;
  }

  onSubmit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    if (this.form.value.motDePasse !== this.form.value.confirmPassword) {
      this.error = 'Les mots de passe ne correspondent pas';
      return;
    }

    this.loading = true;
    this.error   = '';

    const { confirmPassword, ...request } = this.form.value;

    this.authService.register(request).subscribe({
      next: response => {
        this.loading = false;
        if (response.success) {
          this.router.navigate(['/dashboard']);
        } else {
          this.error = response.message || "Erreur lors de l'inscription";
        }
      },
      error: err => {
        this.loading = false;
        this.error = err.error?.message || "Erreur lors de l'inscription";
      }
    });
  }

  get numeroAffiliation() { return this.form.get('numeroAffiliation')!; }
  get nomLatin()          { return this.form.get('nomLatin')!; }
  get prenomLatin()       { return this.form.get('prenomLatin')!; }
  get dateNaissance()     { return this.form.get('dateNaissance')!; }
  get numeroIdentite()    { return this.form.get('numeroIdentite')!; }
  get email()             { return this.form.get('email')!; }
  get motDePasse()        { return this.form.get('motDePasse')!; }
  get confirmPassword()   { return this.form.get('confirmPassword')!; }
}
