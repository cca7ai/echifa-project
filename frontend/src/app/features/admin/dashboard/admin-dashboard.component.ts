import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, Validators, ReactiveFormsModule, FormsModule } from '@angular/forms';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { AuthService }  from '../../../core/services/auth.service';
import { ToastService } from '../../../core/services/toast.service';
import { ApiResponse } from '../../../core/models/auth.model';

// import { MOCK_STATS, MOCK_DEMANDES, MOCK_UTILISATEURS, MOCK_SEUILS, MOCK_AUDIT_LOGS } from '../../../core/mock/mock-data';

@Component({
  selector: 'app-admin-dashboard',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, FormsModule, RouterLink, RouterLinkActive],
  templateUrl: './admin-dashboard.component.html',
  styleUrl:    './admin-dashboard.component.scss'
})
export class AdminDashboardComponent implements OnInit {

  private fb           = inject(FormBuilder);
  private authService  = inject(AuthService);
  private toastService = inject(ToastService);
  private http         = inject(HttpClient);

  private readonly API      = 'http://localhost:8080/api';
  private readonly API_AUTH = 'http://localhost:8080/api/auth';

  user = this.authService.currentUser();

  activeSection: 'overview' | 'utilisateurs' | 'config' | 'audit' = 'overview';

  stats = {
    totalDemandes:        0,
    valideesAuto:         0,
    validesManuellement:  0,
    rejetees:             0,
    enAttente:            0,
    tauxValidationAuto:   0,
    tempsMoyenTraitement: 0,
    demandesAujourdHui:   0
  };
  loading = false;

  get statutBars() {
    const total = this.stats.totalDemandes || 1;
    return [
      { label: 'Validées auto',         count: this.stats.valideesAuto,       color: '#27ae60', pct: Math.round(this.stats.valideesAuto       / total * 100) },
      { label: 'Validées manuellement', count: this.stats.validesManuellement, color: '#2e86c1', pct: Math.round(this.stats.validesManuellement / total * 100) },
      { label: 'En attente',            count: this.stats.enAttente,           color: '#d68910', pct: Math.round(this.stats.enAttente           / total * 100) },
      { label: 'Rejetées',              count: this.stats.rejetees,            color: '#c0392b', pct: Math.round(this.stats.rejetees            / total * 100) },
    ];
  }

  // ── Utilisateurs ─────────────────────────────────────────
  utilisateurs: any[]      = [];
  utilisateursFiltres: any[] = [];
  searchUtilisateurs       = '';
  filtreRole               = 'tous';
  showCreateModal          = false;
  createLoading            = false;
  formCreateUser!:          FormGroup;

  // ── Configuration seuils & poids ─────────────────────────
  seuils = {
    seuilValidationAuto:    0.85,
    seuilRejetAuto:         0.40,
    seuilSimilariteFaciale: 0.75,
    // Poids scoring global
    poidsCorrespondanceFaciale: 0.30,
    poidsVerificationIdentite:  0.30,
    poidsCompletude:            0.15,
    poidsQualiteDocument:       0.15,
    poidsClassification:        0.10,
    // Poids champs identité
    poidsChampNom:              0.20,
    poidsChampPrenom:           0.15,
    poidsChampDateNaissance:    0.20,
    poidsChampNumeroIdentite:   0.15,
    poidsChampNationalite:      0.05,
    poidsChampSexe:             0.10,
    poidsChampDateExpiration:   0.05,
    poidsChampLieuNaissance:    0.05,
    poidsChampAdresse:          0.05,
  };
  formSeuils!:   FormGroup;
  seuilsLoading  = false;
  seuilsModifies = false;

  // ── Audit utilisateur (modale) ───────────────────────────
  auditModalUser:    any      = null;
  auditModalLogs:    any[]    = [];
  auditModalLoading          = false;

  ouvrirAuditUtilisateur(u: any): void {
    this.auditModalUser    = u;
    this.auditModalLogs    = [];
    this.auditModalLoading = true;
    this.http.get<ApiResponse<any>>(
      `${this.API}/audit/utilisateur/${u.id}?page=0&size=100`
    ).subscribe({
      next: res => {
        this.auditModalLogs    = res.data?.content ?? res.data ?? [];
        this.auditModalLoading = false;
      },
      error: (err) => {
        this.auditModalLoading = false;
        this.toastService.error(this.apiErr('Audit utilisateur', err));
      }
    });
  }

  fermerAuditModal(): void {
    this.auditModalUser = null;
    this.auditModalLogs = [];
  }

  // ── Audit ─────────────────────────────────────────────────
  auditLogs: any[]        = [];
  auditFiltres: any[]     = [];
  searchAudit             = '';
  filtreAction            = 'tous';
  readonly ACTIONS_AUDIT  = [
    'DEMANDE_SOUMISE', 'DECISION_PRISE', 'SEUILS_MODIFIES',
    'COMPTE_CREE', 'VALIDATION_MANUELLE', 'REJET_MANUEL'
  ];

  readonly Math = Math;

  readonly POIDS_SCORING = [
    { key: 'poidsCorrespondanceFaciale', label: 'Correspondance faciale',  desc: 'Similarité entre le selfie et la photo du document (ArcFace).' },
    { key: 'poidsVerificationIdentite',  label: 'Vérification d\'identité', desc: 'Cohérence des champs entre document, formulaire et base CNAS.' },
    { key: 'poidsCompletude',            label: 'Complétude des champs',    desc: 'Proportion de champs extraits avec succès par l\'OCR.' },
    { key: 'poidsQualiteDocument',       label: 'Qualité du document',      desc: 'Fiabilité de la classification moins les anomalies détectées.' },
    { key: 'poidsClassification',        label: 'Confiance classification', desc: 'Score de confiance du classifieur de type de document.' },
  ];

  readonly POIDS_CHAMPS = [
    { key: 'poidsChampNom',             label: 'Nom de famille',       desc: 'Importance du nom dans le score d\'identité.' },
    { key: 'poidsChampPrenom',          label: 'Prénom',               desc: 'Importance du prénom dans le score d\'identité.' },
    { key: 'poidsChampDateNaissance',   label: 'Date de naissance',    desc: 'Importance de la date de naissance.' },
    { key: 'poidsChampNumeroIdentite',  label: 'N° identité (NIN)',    desc: 'Importance du numéro d\'identité national.' },
    { key: 'poidsChampSexe',            label: 'Sexe',                 desc: 'Importance du champ sexe.' },
    { key: 'poidsChampNationalite',     label: 'Nationalité',          desc: 'Importance du champ nationalité.' },
    { key: 'poidsChampDateExpiration',  label: 'Date d\'expiration',   desc: 'Importance de la date de validité du document.' },
    { key: 'poidsChampLieuNaissance',   label: 'Lieu de naissance',    desc: 'Importance du lieu de naissance.' },
    { key: 'poidsChampAdresse',         label: 'Adresse',              desc: 'Importance du champ adresse.' },
  ];

  ngOnInit(): void {
    this.loadStats();
    this.loadSeuils();
    this.initCreateForm();
  }

  loadStats(): void {
    // ── MOCK ──────────────────────────────────────────────────
    // stats = { ...MOCK_STATS };

    this.http.get<ApiResponse<any>>(`${this.API}/admin/stats`).subscribe({
      next: res => {
        if (res.success && res.data) {
          Object.assign(this.stats, res.data);
        }
      },
      error: (err) => {
        this.toastService.error(this.apiErr('Statistiques', err));
      }
    });
  }

  loadSeuils(): void {
    // ── MOCK ──────────────────────────────────────────────────
    // Valeurs par défaut déjà définies dans this.seuils

    this.http.get<ApiResponse<any>>(`${this.API}/admin/seuils`).subscribe({
      next: res => {
        if (res.success && res.data) {
          Object.assign(this.seuils, res.data);
        }
        this.initSeuilsForm();
      },
      error: () => {
        this.initSeuilsForm();
      }
    });
  }

  private initCreateForm(): void {
    this.formCreateUser = this.fb.group({
      nomLatin:    ['', Validators.required],
      prenomLatin: ['', Validators.required],
      email:       ['', [Validators.required, Validators.email]],
      motDePasse:  ['', [Validators.required, Validators.minLength(8)]],
      role:        ['AGENT_CNAS', Validators.required],
      matricule:   ['', Validators.required]
    });
  }

  private initSeuilsForm(): void {
    const v01 = [Validators.required, Validators.min(0), Validators.max(1)];
    this.formSeuils = this.fb.group({
      // Seuils de décision
      seuilValidationAuto:    [this.seuils.seuilValidationAuto,    v01],
      seuilRejetAuto:         [this.seuils.seuilRejetAuto,         v01],
      seuilSimilariteFaciale: [this.seuils.seuilSimilariteFaciale, v01],
      // Poids scoring global
      poidsCorrespondanceFaciale: [this.seuils.poidsCorrespondanceFaciale, v01],
      poidsVerificationIdentite:  [this.seuils.poidsVerificationIdentite,  v01],
      poidsCompletude:            [this.seuils.poidsCompletude,            v01],
      poidsQualiteDocument:       [this.seuils.poidsQualiteDocument,       v01],
      poidsClassification:        [this.seuils.poidsClassification,        v01],
      // Poids champs identité
      poidsChampNom:              [this.seuils.poidsChampNom,              v01],
      poidsChampPrenom:           [this.seuils.poidsChampPrenom,           v01],
      poidsChampDateNaissance:    [this.seuils.poidsChampDateNaissance,    v01],
      poidsChampNumeroIdentite:   [this.seuils.poidsChampNumeroIdentite,   v01],
      poidsChampNationalite:      [this.seuils.poidsChampNationalite,      v01],
      poidsChampSexe:             [this.seuils.poidsChampSexe,             v01],
      poidsChampDateExpiration:   [this.seuils.poidsChampDateExpiration,   v01],
      poidsChampLieuNaissance:    [this.seuils.poidsChampLieuNaissance,    v01],
      poidsChampAdresse:          [this.seuils.poidsChampAdresse,          v01],
    });

    this.formSeuils.valueChanges.subscribe(() => {
      this.seuilsModifies = true;
    });
  }

  get sommePoidsScoringGlobal(): number {
    if (!this.formSeuils) return 0;
    const v = this.formSeuils.value;
    return +(
      (v.poidsCorrespondanceFaciale || 0) +
      (v.poidsVerificationIdentite  || 0) +
      (v.poidsCompletude            || 0) +
      (v.poidsQualiteDocument       || 0) +
      (v.poidsClassification        || 0)
    ).toFixed(2);
  }

  get sommePoidsChampsIdentite(): number {
    if (!this.formSeuils) return 0;
    const v = this.formSeuils.value;
    return +(
      (v.poidsChampNom             || 0) +
      (v.poidsChampPrenom          || 0) +
      (v.poidsChampDateNaissance   || 0) +
      (v.poidsChampNumeroIdentite  || 0) +
      (v.poidsChampNationalite     || 0) +
      (v.poidsChampSexe            || 0) +
      (v.poidsChampDateExpiration  || 0) +
      (v.poidsChampLieuNaissance   || 0) +
      (v.poidsChampAdresse         || 0)
    ).toFixed(2);
  }

  // ── Navigation ────────────────────────────────────────────

  showSection(section: typeof this.activeSection): void {
    this.activeSection = section;
    if (section === 'utilisateurs' && this.utilisateurs.length === 0) {
      this.loadUtilisateurs();
    }
    if (section === 'audit' && this.auditLogs.length === 0) {
      this.loadAudit();
    }
  }

  // ── Utilisateurs ─────────────────────────────────────────

  loadUtilisateurs(): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.utilisateurs       = [...MOCK_UTILISATEURS];
      this.utilisateursFiltres = [...this.utilisateurs];
    }, 400);
    */

    this.http.get<ApiResponse<any[]>>(`${this.API_AUTH}/admin/users`).subscribe({
      next: res => {
        if (res.success && res.data) {
          this.utilisateurs       = res.data;
          this.utilisateursFiltres = [...this.utilisateurs];
        }
      },
      error: (err) => {
        this.toastService.error(this.apiErr('Utilisateurs', err));
      }
    });
  }

  filtrerUtilisateurs(): void {
    const q = this.searchUtilisateurs.trim().toLowerCase();
    this.utilisateursFiltres = this.utilisateurs.filter(u => {
      const matchRole = this.filtreRole === 'tous' || u.role === this.filtreRole;
      const matchSearch = !q ||
        u.nomComplet?.toLowerCase().includes(q) ||
        u.email?.toLowerCase().includes(q);
      return matchRole && matchSearch;
    });
  }

  toggleActif(utilisateur: any): void {
    // ── MOCK ──────────────────────────────────────────────────
    // utilisateur.actif = !utilisateur.actif;

    this.http.patch(`${this.API_AUTH}/admin/users/${utilisateur.id}/toggle`, {}).subscribe({
      next: () => {
        utilisateur.actif = !utilisateur.actif;
        const msg = utilisateur.actif
          ? `Compte ${utilisateur.email} activé`
          : `Compte ${utilisateur.email} désactivé`;
        this.toastService.success(msg);
      },
      error: (err) => {
        this.toastService.error(this.apiErr('Activation compte', err));
      }
    });
  }

  ouvrirCreation(): void {
    this.formCreateUser.reset({ role: 'AGENT_CNAS' });
    this.showCreateModal = true;
  }

  creerCompte(): void {
    if (this.formCreateUser.invalid) {
      this.formCreateUser.markAllAsTouched();
      return;
    }
    this.createLoading = true;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      const newUser = { ... };
      this.utilisateurs.unshift(newUser);
      ...
    }, 800);
    */

    this.http.post<ApiResponse<any>>(`${this.API_AUTH}/admin/users`, this.formCreateUser.value).subscribe({
      next: res => {
        this.createLoading  = false;
        this.showCreateModal = false;
        if (res.success && res.data) {
          this.utilisateurs.unshift(res.data);
          this.filtrerUtilisateurs();
          this.toastService.success(`Compte créé pour ${res.data.email}`);
        }
      },
      error: (err) => {
        this.createLoading = false;
        this.toastService.error(this.apiErr('Création compte', err));
      }
    });
  }

  // ── Seuils ────────────────────────────────────────────────

  sauvegarderSeuils(): void {
    if (!this.formSeuils || this.formSeuils.invalid) return;

    const vals = this.formSeuils.value;
    if (vals.seuilRejetAuto >= vals.seuilValidationAuto) {
      this.toastService.error('Le seuil de rejet doit être inférieur au seuil de validation');
      return;
    }
    if (Math.abs(this.sommePoidsScoringGlobal - 1) > 0.01) {
      this.toastService.error(`Les poids du scoring global doivent sommer à 100 % (actuellement ${(this.sommePoidsScoringGlobal * 100).toFixed(0)} %)`);
      return;
    }
    if (Math.abs(this.sommePoidsChampsIdentite - 1) > 0.01) {
      this.toastService.error(`Les poids des champs d'identité doivent sommer à 100 % (actuellement ${(this.sommePoidsChampsIdentite * 100).toFixed(0)} %)`);
      return;
    }

    this.seuilsLoading = true;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      Object.assign(MOCK_SEUILS, vals);
      ...
    }, 600);
    */

    this.http.put(`${this.API}/admin/seuils`, vals).subscribe({
      next: () => {
        Object.assign(this.seuils, vals);
        this.seuilsLoading  = false;
        this.seuilsModifies = false;
        this.toastService.success('Seuils mis à jour avec succès');
      },
      error: (err) => {
        this.seuilsLoading = false;
        this.toastService.error(this.apiErr('Mise à jour configuration', err));
      }
    });
  }

  resetSeuils(): void {
    if (!this.formSeuils) return;
    this.formSeuils.patchValue({
      seuilValidationAuto:    0.85,
      seuilRejetAuto:         0.40,
      seuilSimilariteFaciale: 0.75,
      poidsCorrespondanceFaciale: 0.30,
      poidsVerificationIdentite:  0.30,
      poidsCompletude:            0.15,
      poidsQualiteDocument:       0.15,
      poidsClassification:        0.10,
      poidsChampNom:              0.20,
      poidsChampPrenom:           0.15,
      poidsChampDateNaissance:    0.20,
      poidsChampNumeroIdentite:   0.15,
      poidsChampNationalite:      0.05,
      poidsChampSexe:             0.10,
      poidsChampDateExpiration:   0.05,
      poidsChampLieuNaissance:    0.05,
      poidsChampAdresse:          0.05,
    });
    this.toastService.info('Valeurs par défaut restaurées');
  }

  // ── Audit ─────────────────────────────────────────────────

  loadAudit(): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.auditLogs    = [...MOCK_AUDIT_LOGS];
      this.auditFiltres = [...this.auditLogs];
    }, 300);
    */

    this.http.get<ApiResponse<any>>(`${this.API}/audit?page=0&size=50`).subscribe({
      next: res => {
        if (res.success && res.data) {
          this.auditLogs    = res.data.content ?? res.data;
          this.auditFiltres = [...this.auditLogs];
        }
      },
      error: (err) => {
        this.toastService.error(this.apiErr('Audit', err));
      }
    });
  }

  filtrerAudit(): void {
    const q = this.searchAudit.trim().toLowerCase();
    this.auditFiltres = this.auditLogs.filter(log => {
      const matchAction = this.filtreAction === 'tous' || log.action === this.filtreAction;
      const matchSearch = !q ||
        log.action?.toLowerCase().includes(q) ||
        log.details?.toLowerCase().includes(q) ||
        log.demandeId?.toLowerCase().includes(q);
      return matchAction && matchSearch;
    });
  }

  // ── Helpers ───────────────────────────────────────────────

  getActionClass(action: string): string {
    if (action.includes('VALIDE') || action === 'COMPTE_CREE') return 'action-ok';
    if (action.includes('REJET'))  return 'action-err';
    if (action === 'SEUILS_MODIFIES') return 'action-warn';
    return 'action-info';
  }

  getActionIcon(action: string): string {
    const icons: Record<string, string> = {
      'DEMANDE_SOUMISE':    '📥',
      'DECISION_PRISE':     '⚖️',
      'SEUILS_MODIFIES':    '⚙️',
      'COMPTE_CREE':        '👤',
      'VALIDATION_MANUELLE':'✅',
      'REJET_MANUEL':       '❌'
    };
    return icons[action] || '📋';
  }

  get tauxValidationAuto(): number {
    return this.stats.totalDemandes > 0
      ? Math.round((this.stats.valideesAuto / this.stats.totalDemandes) * 100)
      : 0;
  }

  logout(): void { this.authService.logout(); }

  private apiErr(label: string, err: HttpErrorResponse | any): string {
    if (err?.status === 0)   return `${label} — Serveur injoignable (CORS ou backend arrêté)`;
    if (err?.status === 401) return `${label} — Non authentifié (token expiré ?)`;
    if (err?.status === 403) return `${label} — Accès refusé (rôle insuffisant)`;
    if (err?.status === 408) return `${label} — Timeout (backend trop lent)`;
    if (err?.status === 502) return `${label} — Gateway : service backend inaccessible (502)`;
    if (err?.status)         return `${label} — Erreur ${err.status}`;
    return `${label} — Erreur réseau`;
  }
}