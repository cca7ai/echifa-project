import { Component, OnInit, OnDestroy, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink, RouterLinkActive } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { AuthService }  from '../../../core/services/auth.service';
import { ToastService } from '../../../core/services/toast.service';
import { DemandeResponse, StatutDemande } from '../../../core/models/demande.model';
import { ApiResponse } from '../../../core/models/auth.model';

// import { MOCK_FILE_ATTENTE, MOCK_DEMANDES, MOCK_DONNEES_CNAS } from '../../../core/mock/mock-data';

@Component({
  selector: 'app-agent-dossier-detail',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, FormsModule, RouterLink, RouterLinkActive],
  templateUrl: './agent-dossier-detail.component.html',
  styleUrl:    './agent-dossier-detail.component.scss'
})
export class AgentDossierDetailComponent implements OnInit, OnDestroy {

  private route        = inject(ActivatedRoute);
  private router       = inject(Router);
  private fb           = inject(FormBuilder);
  private authService  = inject(AuthService);
  private toastService = inject(ToastService);
  private http         = inject(HttpClient);

  private readonly API = 'http://localhost:8080/api/agent';

  user    = this.authService.currentUser();
  isAdmin = this.authService.isAdmin();

  dossier:     DemandeResponse | null = null;
  donneesCnas: any = null;
  loading     = signal(true);
  openMenu:    string | null = 'dossiers';

  fileUrls:    Record<string, string> = {};
  fileLoading: Record<string, boolean> = {};
  private objectUrls: string[] = [];

  lightboxUrl: string | null = null;
  lightboxAlt = '';
  lightboxScale = 1;
  lightboxTranslateX = 0;
  lightboxTranslateY = 0;
  lbDragging = false;
  private lbDragOrigin = { x: 0, y: 0, tx: 0, ty: 0 };

  modeEdition  = false;
  formFormulaire!: FormGroup;
  formOcr!:        FormGroup;

  actionLoading    = false;
  showDecisionZone = false;
  decisionType:    'rejeter' | 'complements' | null = null;
  motifSelectionne = '';
  motifLibre       = '';

  readonly MOTIFS_REJET = [
    { code: '01', label: 'Absence de photo' },
    { code: '02', label: 'Manque d\'information ou code-barres absent' },
    { code: '03', label: 'Mauvaise qualité de la photo ou du document' },
    { code: '04', label: 'Duplicata — demande non terminée' },
    { code: '05', label: 'Carte produite dans une autre agence' },
    { code: '06', label: 'Conflit sur le prénom' },
    { code: '07', label: 'Conflit sur la date de naissance' },
    { code: '08', label: 'Numéro d\'affiliation absent dans la base CNAS' },
    { code: '09', label: 'Document imprimé en double' },
    { code: '10', label: 'Conflit sur le nom' },
    { code: '11', label: 'Demande existante en cours de traitement' },
    { code: '12', label: 'Score de similarité faciale insuffisant' },
    { code: '13', label: 'Document d\'identité expiré' },
    { code: '14', label: 'Incohérence données / base CNAS' },
    { code: '00', label: 'Autre motif (préciser ci-dessous)' },
  ];

  get champComparaison() {
    const d = this.dossier;
    if (!d) return [];
    const form = d.donneesFormulaire;
    const ocr  = d.resultatAnalyseIa?.donneesExtraites;
    const cnas = this.donneesCnas;

    return [
      {
        champ: 'Nom latin',
        assure: form?.nomLatin        || '—',
        ocr:    ocr?.nomLatin         || '—',
        cnas:   cnas?.nomLatin        || '—',
        field:  'nomLatin',
        ocrField: 'nomLatin',
        inputType: 'text'
      },
      {
        champ: 'Prénom latin',
        assure: form?.prenomLatin     || '—',
        ocr:    ocr?.prenomLatin      || '—',
        cnas:   cnas?.prenomLatin     || '—',
        field:  'prenomLatin',
        ocrField: 'prenomLatin',
        inputType: 'text'
      },
      {
        champ: 'Nom arabe',
        assure: form?.nomAr           || '—',
        ocr:    ocr?.nomAr            || '—',
        cnas:   cnas?.nomAr           || '—',
        field:  'nomAr',
        ocrField: 'nomAr',
        inputType: 'text'
      },
      {
        champ: 'Prénom arabe',
        assure: form?.prenomAr        || '—',
        ocr:    (ocr as any)?.prenomAr || '—',
        cnas:   cnas?.prenomAr        || '—',
        field:  'prenomAr',
        ocrField: 'prenomAr',
        inputType: 'text'
      },
      {
        champ: 'Date de naissance',
        assure: form?.dateNaissance   || '—',
        ocr:    ocr?.dateNaissance    || '—',
        cnas:   cnas?.dateNaissance   || '—',
        field:  'dateNaissance',
        ocrField: 'dateNaissance',
        inputType: 'date'
      },
      {
        champ: 'NIN',
        assure: form?.numeroIdentite  || '—',
        ocr:    ocr?.numeroIdentite   || '—',
        cnas:   cnas?.numeroIdentite  || '—',
        field:  'numeroIdentite',
        ocrField: 'numeroIdentite',
        inputType: 'text'
      },
      {
        champ: 'Nationalité',
        assure: '—',
        ocr:    ocr?.nationalite      || '—',
        cnas:   'Algérienne',
        field:  null,
        ocrField: 'nationalite',
        inputType: 'text'
      },
      {
        champ: 'Date expiration',
        assure: '—',
        ocr:    ocr?.dateExpiration   || '—',
        cnas:   '—',
        field:  null,
        ocrField: 'dateExpiration',
        inputType: 'date'
      },
    ];
  }

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id')!;
    this.loadDossier(id);
  }

  ngOnDestroy(): void {
    this.objectUrls.forEach(u => URL.revokeObjectURL(u));
  }

  loadDossier(id: string): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      const all    = [...MOCK_FILE_ATTENTE, ...MOCK_DEMANDES];
      this.dossier = all.find(d => d.id === id) ?? null;
      if (this.dossier) {
        const nin    = this.dossier.donneesFormulaire?.numeroIdentite || '';
        this.donneesCnas = MOCK_DONNEES_CNAS[nin] ?? null;
        this.initForms();
      }
      this.loading.set(false);
    }, 400);
    */

    this.http.get<ApiResponse<DemandeResponse>>(`${this.API}/dossiers/${id}`).subscribe({
      next: res => {
        this.loading.set(false);
        if (res.success && res.data) {
          this.dossier = res.data;
          this.initForms();
          this.preloadFiles();
          this.loadDonneesCnas(this.dossier.id);
        }
      },
      error: () => { this.loading.set(false); }
    });
  }

  private loadDonneesCnas(demandeId: string): void {
    this.http.get<ApiResponse<any>>(`${this.API}/dossiers/${demandeId}/cnas`).subscribe({
      next: res => {
        if (res.success && res.data) this.donneesCnas = res.data;
      },
      error: () => {}  // 404 = pas de données CNAS, on garde null
    });
  }

  private preloadFiles(): void {
    const paths: string[] = [
      ...(this.dossier?.photos    || []).map((p: any) => p.cheminFichier).filter(Boolean),
      ...(this.dossier?.documents || []).map((d: any) => d.cheminFichier).filter(Boolean),
    ];
    paths.forEach(path => {
      this.fileLoading[path] = true;
      const url = `${this.API}/files?path=${encodeURIComponent(path)}`;
      this.http.get(url, { responseType: 'blob' }).subscribe({
        next: (blob: Blob) => {
          const objUrl = URL.createObjectURL(blob);
          this.objectUrls.push(objUrl);
          this.fileUrls    = { ...this.fileUrls,    [path]: objUrl };
          this.fileLoading = { ...this.fileLoading, [path]: false };
        },
        error: () => {
          this.fileLoading = { ...this.fileLoading, [path]: false };
        }
      });
    });
  }

  private initForms(): void {
    const form = this.dossier?.donneesFormulaire;
    const ocr  = this.dossier?.resultatAnalyseIa?.donneesExtraites;

    this.formFormulaire = this.fb.group({
      nomLatin:       [form?.nomLatin       || ''],
      nomAr:          [form?.nomAr          || ''],
      prenomLatin:    [form?.prenomLatin    || ''],
      prenomAr:       [form?.prenomAr       || ''],
      dateNaissance:  [form?.dateNaissance  || ''],
      numeroIdentite: [form?.numeroIdentite || ''],
      telephone:      [(form as any)?.telephone || ''],
      adresse:        [(form as any)?.adresse   || ''],
    });

    this.formOcr = this.fb.group({
      nomLatin:       [ocr?.nomLatin       || ''],
      nomAr:          [ocr?.nomAr          || ''],
      prenomLatin:    [ocr?.prenomLatin    || ''],
      prenomAr:       [(ocr as any)?.prenomAr  || ''],
      dateNaissance:  [ocr?.dateNaissance  || ''],
      numeroIdentite: [ocr?.numeroIdentite || ''],
      nationalite:    [ocr?.nationalite    || ''],
      dateExpiration: [ocr?.dateExpiration || ''],
    });
  }

  // ── Comparaison helpers ───────────────────────────────────

  match(v1: string, v2: string): boolean {
    return v1.toLowerCase().trim() === v2.toLowerCase().trim();
  }

  getCellClass(assure: string, ocr: string, cnas: string): string {
    if (assure === '—' || ocr === '—') return '';
    const assureOcr  = this.match(assure, ocr);
    const assureCnas = cnas !== '—' ? this.match(assure, cnas) : true;
    if (assureOcr && assureCnas) return 'cell-match';
    if (!assureOcr || !assureCnas) return 'cell-mismatch';
    return 'cell-warning';
  }

  // ── Mode édition ─────────────────────────────────────────

  activerEdition(): void {
    this.modeEdition = true;
    this.toastService.info('Mode édition activé — Modifiez les champs puis sauvegardez');
  }

  annulerEdition(): void {
    this.modeEdition = false;
    this.initForms();
  }

  sauvegarderCorrections(): void {
    if (!this.dossier) return;
    this.actionLoading = true;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      Object.assign(this.dossier!.donneesFormulaire, this.formFormulaire.value);
      Object.assign(this.dossier!.resultatAnalyseIa!.donneesExtraites!, this.formOcr.value);
      this.modeEdition   = false;
      this.actionLoading = false;
      this.toastService.success('Corrections enregistrées avec succès');
    }, 600);
    */

    const payload = {
      donneesFormulaire:   this.formFormulaire.value,
      donneesExtraitesOcr: this.formOcr.value
    };
    this.http.patch(`${this.API}/dossiers/${this.dossier.id}/corrections-champs`, payload).subscribe({
      next: () => {
        this.modeEdition   = false;
        this.actionLoading = false;
        this.toastService.success('Corrections enregistrées avec succès');
      },
      error: () => {
        this.actionLoading = false;
        this.toastService.error('Erreur lors de la sauvegarde');
      }
    });
  }

  // ── Décisions ─────────────────────────────────────────────

  valider(): void {
    if (!this.dossier) return;
    this.actionLoading = true;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.dossier!.statut = 'VALIDEE_MANUELLEMENT';
      ...
    }, 800);
    */

    this.http.post(`${this.API}/dossiers/${this.dossier.id}/valider`, {}).subscribe({
      next: () => {
        this.actionLoading    = false;
        this.showDecisionZone = false;
        this.toastService.success(`Dossier ${this.dossier!.numeroSuivi} validé`);
        setTimeout(() => this.router.navigate(['/agent/dashboard']), 1500);
      },
      error: () => {
        this.actionLoading = false;
        this.toastService.error('Erreur lors de la validation');
      }
    });
  }

  ouvrirDecision(type: 'rejeter' | 'complements'): void {
    this.decisionType    = type;
    this.showDecisionZone = true;
    this.motifSelectionne = '';
    this.motifLibre       = '';
  }

  getMotifFinal(): string {
    if (this.motifSelectionne === '00') return this.motifLibre.trim();
    const found = this.MOTIFS_REJET.find(m => m.code === this.motifSelectionne);
    return found
      ? `[${found.code}] ${found.label}${this.motifLibre ? ' — ' + this.motifLibre : ''}`
      : '';
  }

  confirmerDecision(): void {
    const motif = this.getMotifFinal();
    if (!motif) {
      this.toastService.error('Veuillez sélectionner un motif');
      return;
    }
    if (!this.dossier) return;
    this.actionLoading = true;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.dossier!.statut = this.decisionType === 'rejeter' ? 'REJETEE_MANUELLEMENT' : 'EN_ATTENTE_COMPLEMENTS';
      ...
    }, 800);
    */

    const endpoint = this.decisionType === 'rejeter'
      ? `${this.API}/dossiers/${this.dossier.id}/rejeter?motif=${encodeURIComponent(motif)}`
      : `${this.API}/dossiers/${this.dossier.id}/complements?motif=${encodeURIComponent(motif)}`;

    this.http.post(endpoint, {}).subscribe({
      next: () => {
        this.actionLoading    = false;
        this.showDecisionZone = false;
        const msg = this.decisionType === 'rejeter'
          ? `Dossier ${this.dossier!.numeroSuivi} rejeté`
          : `Compléments demandés pour ${this.dossier!.numeroSuivi}`;
        this.toastService.info(msg);
        setTimeout(() => this.router.navigate(['/agent/dashboard']), 1500);
      },
      error: () => {
        this.actionLoading = false;
        this.toastService.error('Erreur lors de la décision');
      }
    });
  }

  // ── Helpers ───────────────────────────────────────────────

  peutAgirSurDossier(statut: StatutDemande): boolean {
    return statut === 'EN_ATTENTE_TRAITEMENT_MANUEL'
        || statut === 'VALIDEE_AUTOMATIQUEMENT'
        || statut === 'REJETEE_AUTOMATIQUEMENT';
  }

  estRevisionDecisionAuto(statut: StatutDemande): boolean {
    return statut === 'VALIDEE_AUTOMATIQUEMENT' || statut === 'REJETEE_AUTOMATIQUEMENT';
  }

  getStatutLabel(statut: StatutDemande): string {
    const labels: Record<StatutDemande, string> = {
      'EN_ATTENTE':                   'En attente',
      'EN_COURS_ANALYSE':             'En cours d\'analyse',
      'VALIDEE_AUTOMATIQUEMENT':      'Validée automatiquement',
      'REJETEE_AUTOMATIQUEMENT':      'Rejetée automatiquement',
      'EN_ATTENTE_TRAITEMENT_MANUEL': 'En révision manuelle',
      'VALIDEE_MANUELLEMENT':         'Validée manuellement',
      'REJETEE_MANUELLEMENT':         'Rejetée manuellement',
      'EN_ATTENTE_COMPLEMENTS':       'Compléments requis'
    };
    return labels[statut] || statut;
  }

  getStatutClass(statut: StatutDemande): string {
    if (statut.includes('VALIDEE'))    return 'statut-valid';
    if (statut.includes('REJETEE'))    return 'statut-rejet';
    if (statut === 'EN_COURS_ANALYSE') return 'statut-cours';
    return 'statut-attente';
  }

  openLightbox(url: string, alt: string): void {
    this.lightboxUrl = url;
    this.lightboxAlt = alt;
    this.lightboxScale = 1;
    this.lightboxTranslateX = 0;
    this.lightboxTranslateY = 0;
  }

  closeLightbox(): void {
    this.lightboxUrl = null;
    this.lightboxScale = 1;
    this.lightboxTranslateX = 0;
    this.lightboxTranslateY = 0;
  }

  lbZoom(delta: number): void {
    this.lightboxScale = Math.min(8, Math.max(0.5, this.lightboxScale + delta));
  }

  lbResetZoom(): void {
    this.lightboxScale = 1;
    this.lightboxTranslateX = 0;
    this.lightboxTranslateY = 0;
  }

  lbOnWheel(event: WheelEvent): void {
    event.preventDefault();
    this.lbZoom(event.deltaY < 0 ? 0.2 : -0.2);
  }

  lbOnMouseDown(event: MouseEvent): void {
    if (this.lightboxScale <= 1) return;
    this.lbDragging = true;
    this.lbDragOrigin = {
      x: event.clientX, y: event.clientY,
      tx: this.lightboxTranslateX, ty: this.lightboxTranslateY
    };
    event.preventDefault();
  }

  lbOnMouseMove(event: MouseEvent): void {
    if (!this.lbDragging) return;
    this.lightboxTranslateX = this.lbDragOrigin.tx + (event.clientX - this.lbDragOrigin.x);
    this.lightboxTranslateY = this.lbDragOrigin.ty + (event.clientY - this.lbDragOrigin.y);
  }

  lbOnMouseUp(): void {
    this.lbDragging = false;
  }

  getFileUrl(cheminFichier?: string): string {
    if (!cheminFichier) return '';
    return `${this.API}/files?path=${encodeURIComponent(cheminFichier)}`;
  }

  getScoreColor(score: number): string {
    if (score >= 0.75) return '#27ae60';
    if (score >= 0.40) return '#d68910';
    return '#c0392b';
  }

  getSeveriteClass(sev: string): string {
    if (sev === 'CRITIQUE')      return 'anom-critique';
    if (sev === 'AVERTISSEMENT') return 'anom-avertissement';
    return 'anom-info';
  }

  toggleMenu(menu: string): void {
    this.openMenu = this.openMenu === menu ? null : menu;
  }

  retour(): void {
    this.router.navigate(['/agent/dashboard']);
  }

  logout(): void { this.authService.logout(); }
}