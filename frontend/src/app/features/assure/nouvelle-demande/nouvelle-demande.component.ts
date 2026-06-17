import { Component, OnInit, inject, ViewChild, ElementRef } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, Validators, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterLink, RouterLinkActive, ActivatedRoute } from '@angular/router';
import { DemandeService } from '../../../core/services/demande.service';
import { AuthService } from '../../../core/services/auth.service';
import { NotificationService } from '../../../core/services/notification.service';
import { DemandeResponse, StatutDemande } from '../../../core/models/demande.model';
import { Notification } from '../../../core/models/notification.model';
import { ToastService } from '../../../core/services/toast.service';

// import { MOCK_DEMANDES, MOCK_NOTIFICATIONS } from '../../../core/mock/mock-data';

@Component({
  selector: 'app-nouvelle-demande',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink, RouterLinkActive],
  templateUrl: './nouvelle-demande.component.html',
  styleUrl: './nouvelle-demande.component.scss'
})
export class NouvelleDemmandeComponent implements OnInit {

  private fb                  = inject(FormBuilder);
  private demandeService      = inject(DemandeService);
  private authService         = inject(AuthService);
  private notificationService = inject(NotificationService);
  private router              = inject(Router);
  private route               = inject(ActivatedRoute);
  private toastService        = inject(ToastService);

  user             = this.authService.currentUser();
  form!:           FormGroup;
  loading          = false;
  checkingExisting = true;
  error            = '';
  openMenu:        string | null = 'demandes';

  activeSection:  'demandes' | 'notifications' = 'demandes';
  notifications:  Notification[] = [];
  unreadCount     = 0;
  loadingNotifs   = false;

  currentStep = 1;
  totalSteps  = 4;

  demandesExistantes: DemandeResponse[] = [];
  aDemandeEnCours     = false;
  expandedId:         string | null = null;

  selfieFile:      File | null = null;
  selfiePreview:   string | null = null;
  showCropModal    = false;
  cropZoom         = 1;
  croppedBlob:     Blob | null = null;
  croppedPreview:  string | null = null;

  @ViewChild('cropCanvas') cropCanvasRef!: ElementRef<HTMLCanvasElement>;
  @ViewChild('cropImage')  cropImageRef!:  ElementRef<HTMLImageElement>;

  documentRecto:        File | null = null;
  documentVerso:        File | null = null;
  documentRectoPreview: string | null = null;
  documentVersoPreview: string | null = null;
  documentPasseport:    File | null = null;
  documentPasseportPreview: string | null = null;

  ngOnInit(): void {
    this.form = this.fb.group({
      typeDocument:   ['CARTE_IDENTITE', Validators.required],
      nomLatin:       ['', Validators.required],
      prenomLatin:    ['', Validators.required],
      nomAr:          [''],
      prenomAr:       [''],
      dateNaissance:  ['', Validators.required],
      numeroIdentite: ['', Validators.required],
      telephone:      [''],
      adresse:        ['']
    });

    this.checkExistingDemandes();
    this.loadUnreadCount();

    const section = this.route.snapshot.queryParamMap.get('section');
    if (section === 'notifications') this.showSection('notifications');
  }

  // ── Notifications ─────────────────────────────────────────

  showSection(section: 'demandes' | 'notifications'): void {
    this.activeSection = section;
    if (section === 'notifications' && this.notifications.length === 0) {
      this.loadNotifications();
    }
  }

  loadUnreadCount(): void {
    // ── MOCK ──────────────────────────────────────────────────
    // this.unreadCount = MOCK_NOTIFICATIONS.filter(n => !n.lue).length;

    this.notificationService.getUnreadCount().subscribe({
      next: res => {
        if (res.success && res.data) this.unreadCount = res.data.nonLues;
      }
    });
  }

  loadNotifications(): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.notifications = MOCK_NOTIFICATIONS;
      this.loadingNotifs = false;
    }, 400);
    */

    this.loadingNotifs = true;
    this.notificationService.getNotifications(0, 50).subscribe({
      next: res => {
        this.loadingNotifs = false;
        if (res.success && res.data) this.notifications = res.data.content;
      },
      error: () => { this.loadingNotifs = false; }
    });
  }

  marquerCommeLue(notif: Notification): void {
    if (notif.lue) return;
    // ── MOCK ──────────────────────────────────────────────────
    // notif.lue = true;
    // this.unreadCount = Math.max(0, this.unreadCount - 1);

    this.notificationService.marquerCommeLue(notif.id).subscribe(() => {
      notif.lue = true;
      this.unreadCount = Math.max(0, this.unreadCount - 1);
    });
  }

  marquerToutesLues(): void {
    // ── MOCK ──────────────────────────────────────────────────
    // this.notifications.forEach(n => n.lue = true);
    // this.unreadCount = 0;

    this.notificationService.marquerToutesCommeLues().subscribe(() => {
      this.notifications.forEach(n => n.lue = true);
      this.unreadCount = 0;
    });
  }

  getNotifIcon(type: string): string {
    const icons: Record<string, string> = {
      'VALIDATION_DEMANDE':  '✅',
      'REJET_DEMANDE':       '❌',
      'DEMANDE_COMPLEMENTS': '📎',
      'DOSSIER_EN_ATTENTE':  '🔍',
      'ALERTE_SYSTEME':      '⚠️'
    };
    return icons[type] || '🔔';
  }

  checkExistingDemandes(): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    this.demandesExistantes = MOCK_DEMANDES;
    this.aDemandeEnCours    = MOCK_DEMANDES.some(d => !d.statut.includes('REJETEE'));
    this.checkingExisting   = false;
    */

    this.demandeService.getMesDemandes(0, 10).subscribe({
      next: res => {
        this.checkingExisting = false;
        if (res.success && res.data) {
          this.demandesExistantes = res.data.content;
          this.aDemandeEnCours = this.demandesExistantes.some(d =>
            !d.statut.includes('REJETEE')
          );
        }
      },
      error: () => { this.checkingExisting = false; }
    });
  }

  // ── Navigation steps ─────────────────────────────────────

  nextStep(): void {
    if (this.currentStep === 1) {
      const required = ['nomLatin', 'prenomLatin', 'dateNaissance', 'numeroIdentite'];
      required.forEach(f => this.form.get(f)!.markAsTouched());
      if (required.some(f => this.form.get(f)!.invalid)) return;
    }
    if (this.currentStep === 2 && !this.croppedBlob) {
      this.error = 'Veuillez sélectionner et valider votre photo';
      return;
    }
    if (this.currentStep === 3) {
      if (this.needsRectoVerso() && (!this.documentRecto || !this.documentVerso)) {
        this.error = 'Veuillez téléverser le recto et le verso du document';
        return;
      }
      if (!this.needsRectoVerso() && !this.documentPasseport) {
        this.error = 'Veuillez téléverser votre passeport';
        return;
      }
    }
    this.error = '';
    this.currentStep = Math.min(this.currentStep + 1, this.totalSteps);
  }

  prevStep(): void {
    this.error = '';
    this.currentStep = Math.max(this.currentStep - 1, 1);
  }

  goToStep(step: number): void {
    if (step < this.currentStep) this.currentStep = step;
  }

  // ── Photo / Crop ─────────────────────────────────────────

  onSelfieSelected(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
      this.error = 'La photo ne doit pas dépasser 2 Mo';
      return;
    }
    this.selfieFile    = file;
    this.error         = '';
    const reader       = new FileReader();
    reader.onload      = e => {
      this.selfiePreview = e.target?.result as string;
      this.showCropModal = true;
      this.cropZoom      = 1;
    };
    reader.readAsDataURL(file);
  }

  onZoomChange(event: Event): void {
    this.cropZoom = parseFloat((event.target as HTMLInputElement).value);
    this.drawCrop();
  }

  drawCrop(): void {
    const canvas = this.cropCanvasRef?.nativeElement;
    const img    = this.cropImageRef?.nativeElement;
    if (!canvas || !img || !img.complete) return;

    const ctx    = canvas.getContext('2d')!;
    const W      = canvas.width;
    const H      = canvas.height;

    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = 'white';
    ctx.fillRect(0, 0, W, H);

    const scale  = this.cropZoom;
    const sw     = img.naturalWidth  * scale;
    const sh     = img.naturalHeight * scale;
    const dx     = (W - sw) / 2;
    const dy     = (H - sh) / 2;

    ctx.drawImage(img, dx, dy, sw, sh);
  }

  validateCrop(): void {
    const canvas = this.cropCanvasRef?.nativeElement;
    if (!canvas) return;
    canvas.toBlob(blob => {
      if (!blob) return;
      this.croppedBlob    = blob;
      this.croppedPreview = canvas.toDataURL('image/jpeg');
      this.showCropModal  = false;
    }, 'image/jpeg', 0.9);
  }

  reopenCrop(): void {
    this.showCropModal = true;
    setTimeout(() => this.drawCrop(), 100);
  }

  // ── Document uploads ─────────────────────────────────────

  needsRectoVerso(): boolean {
    const t = this.form.get('typeDocument')?.value;
    return t === 'CARTE_IDENTITE' || t === 'PERMIS_CONDUIRE';
  }

  onDocumentRectoChange(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.documentRecto = file;
    this.previewFile(file, p => this.documentRectoPreview = p);
  }

  onDocumentVersoChange(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.documentVerso = file;
    this.previewFile(file, p => this.documentVersoPreview = p);
  }

  onDocumentPasseportChange(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.documentPasseport = file;
    this.previewFile(file, p => this.documentPasseportPreview = p);
  }

  private previewFile(file: File, cb: (preview: string) => void): void {
    if (file.type.startsWith('image/')) {
      const reader = new FileReader();
      reader.onload = e => cb(e.target?.result as string);
      reader.readAsDataURL(file);
    } else {
      cb('pdf');
    }
  }

  // ── Submit ────────────────────────────────────────────────

  onSubmit(): void {
    this.loading = true;
    this.error   = '';

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.loading = false;
      const nouvelleDemande = {
        ...MOCK_DEMANDES[3],
        id: 'dem-new-' + Date.now(),
        ...
      };
      MOCK_DEMANDES.unshift(nouvelleDemande);
      this.toastService.success(...);
      this.router.navigate(['/dashboard']);
    }, 1200);
    */

    const selfieFile = this.croppedBlob
      ? new File([this.croppedBlob], 'selfie.jpg', { type: 'image/jpeg' })
      : this.selfieFile!;

    const docFile = this.needsRectoVerso()
      ? this.documentRecto!
      : this.documentPasseport!;

    const formData = new FormData();
    formData.append('donnees', new Blob(
      [JSON.stringify(this.form.value)], { type: 'application/json' }
    ));
    formData.append('selfie', selfieFile);
    formData.append('document', docFile);
    if (this.needsRectoVerso() && this.documentVerso) {
      formData.append('documentVerso', this.documentVerso);
    }

    this.demandeService.soumettre(formData).subscribe({
      next: res => {
        this.loading = false;
        if (res.success && res.data) {
          this.toastService.success(
            `Demande ${res.data.numeroSuivi} soumise avec succès ! Analyse en cours...`,
            4000
          );
          this.router.navigate(['/demande', res.data.id]);
        } else {
          this.error = res.message || 'Erreur lors de la soumission';
        }
      },
      error: err => {
        this.loading = false;
        this.error = err.error?.message || 'Erreur lors de la soumission';
      }
    });
  }

  // ── Helpers ───────────────────────────────────────────────

  getDocTypeLabel(): string {
    const t = this.form.get('typeDocument')?.value;
    if (t === 'PASSEPORT')       return 'Passeport';
    if (t === 'PERMIS_CONDUIRE') return 'Permis de conduire';
    return "Carte d'identité";
  }

  getStatutLabel(statut: StatutDemande): string {
    const labels: Record<StatutDemande, string> = {
      'EN_ATTENTE':                   'En attente',
      'EN_COURS_ANALYSE':             'En cours',
      'VALIDEE_AUTOMATIQUEMENT':      'Validée',
      'REJETEE_AUTOMATIQUEMENT':      'Rejetée',
      'EN_ATTENTE_TRAITEMENT_MANUEL': 'Révision',
      'VALIDEE_MANUELLEMENT':         'Validée',
      'REJETEE_MANUELLEMENT':         'Rejetée',
      'EN_ATTENTE_COMPLEMENTS':       'Compléments'
    };
    return labels[statut] || statut;
  }

  getStatutClass(statut: StatutDemande): string {
    if (statut.includes('VALIDEE'))    return 'etat-valid';
    if (statut.includes('REJETEE'))    return 'etat-rejet';
    if (statut === 'EN_COURS_ANALYSE') return 'etat-cours';
    return 'etat-attente';
  }

  toggleDemande(id: string): void {
    this.expandedId = this.expandedId === id ? null : id;
  }

  toggleMenu(menu: string): void {
    this.openMenu = this.openMenu === menu ? null : menu;
  }

  isDemandeActive(): boolean { return true; }

  logout(): void { this.authService.logout(); }

  get maxDate()        { return new Date().toISOString().split('T')[0]; }
  get nomLatin()       { return this.form.get('nomLatin')!; }
  get prenomLatin()    { return this.form.get('prenomLatin')!; }
  get dateNaissance()  { return this.form.get('dateNaissance')!; }
  get numeroIdentite() { return this.form.get('numeroIdentite')!; }
}