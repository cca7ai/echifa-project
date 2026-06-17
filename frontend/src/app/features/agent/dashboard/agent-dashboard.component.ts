import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink, RouterLinkActive, Router, ActivatedRoute } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { AuthService } from '../../../core/services/auth.service';
import { ToastService } from '../../../core/services/toast.service';
import { DemandeResponse, PageResponse, StatutDemande } from '../../../core/models/demande.model';
import { ApiResponse } from '../../../core/models/auth.model';
import { FormsModule } from '@angular/forms';

// import { MOCK_FILE_ATTENTE, MOCK_STATS, MOCK_AGENT, MOCK_DEMANDES } from '../../../core/mock/mock-data';

@Component({
  selector: 'app-agent-dashboard',
  standalone: true,
  imports: [CommonModule, RouterLink, RouterLinkActive, FormsModule],
  templateUrl: './agent-dashboard.component.html',
  styleUrl:    './agent-dashboard.component.scss'
})
export class AgentDashboardComponent implements OnInit {

  private authService  = inject(AuthService);
  private toastService = inject(ToastService);
  private router       = inject(Router);
  private route        = inject(ActivatedRoute);
  private http         = inject(HttpClient);

  private readonly API = 'http://localhost:8080/api/agent';

  user      = this.authService.currentUser();
  isAdmin   = this.authService.isAdmin();
  openMenu: string | null = 'dossiers';

  activeSection: 'dossiers' | 'stats' | 'historique' = 'dossiers';

  dossiers:    DemandeResponse[] = [];
  loading      = true;
  expandedId:  string | null = null;

  stats = {
    enAttente:          0,
    traiteesAujourdhui: 0,
    valideesTotal:      0,
    rejeteesTotal:      0,
    tempsMoyen:         0
  };

  actionLoading: string | null = null;
  motifRejet    = '';
  showMotifFor: string | null = null;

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
    { code: '14', label: 'Incohérence entre les données saisies et la base CNAS' },
    { code: '00', label: 'Autre motif (préciser ci-dessous)' },
  ];

  filtreActif: string | null = null;
  dossiersFiltresStats: DemandeResponse[] = [];

  historique:        DemandeResponse[] = [];
  loadingHistorique  = false;
  searchHistorique   = '';
  historiqueFiltred: DemandeResponse[] = [];

  searchQuery   = '';
  searchField   = 'tous';
  dossiersFiltered: DemandeResponse[] = [];

  ngOnInit(): void {
    this.loadDossiers();
    this.loadStats();
    const section = this.route.snapshot.queryParamMap.get('section');
    if (section === 'stats' || section === 'historique') {
      this.showSection(section);
    }
  }

  loadStats(): void {
    this.http.get<ApiResponse<{
      enAttente: number;
      traiteesAujourdhui: number;
      valideesTotal: number;
      rejeteesTotal: number;
      tempsMoyenMs: number;
    }>>(`${this.API}/stats`).subscribe({
      next: res => {
        if (res.success && res.data) {
          this.stats.enAttente          = res.data.enAttente;
          this.stats.traiteesAujourdhui = res.data.traiteesAujourdhui;
          this.stats.valideesTotal      = res.data.valideesTotal;
          this.stats.rejeteesTotal      = res.data.rejeteesTotal;
          this.stats.tempsMoyen         = Math.round(res.data.tempsMoyenMs / 1000);
        }
      },
      error: (err) => { console.error('[AgentStats] GET /stats failed:', err); }
    });
  }

  loadDossiers(): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.dossiers         = [...MOCK_FILE_ATTENTE];
      this.dossiersFiltered = [...this.dossiers];
      this.stats.enAttente  = this.dossiers.length;
      this.loading          = false;
    }, 500);
    */

    this.http.get<ApiResponse<PageResponse<DemandeResponse>>>(
      `${this.API}/file-attente?page=0&size=20`
    ).subscribe({
      next: res => {
        this.loading = false;
        if (res.success && res.data) {
          this.dossiers         = res.data.content;
          this.dossiersFiltered = [...this.dossiers];
          this.stats.enAttente  = res.data.totalElements;
        }
      },
      error: () => { this.loading = false; }
    });
  }

  toggleDossier(id: string): void {
    this.expandedId  = this.expandedId === id ? null : id;
    this.showMotifFor = null;
    this.motifRejet   = '';
  }

  // ── Actions agent ─────────────────────────────────────────

  valider(dossier: DemandeResponse): void {
    this.actionLoading = dossier.id;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      dossier.statut = 'VALIDEE_MANUELLEMENT';
      ...
    }, 800);
    */

    this.http.post(`${this.API}/dossiers/${dossier.id}/valider`, {}).subscribe({
      next: () => {
        this.actionLoading = null;
        this.expandedId    = null;
        this.toastService.success(`Dossier ${dossier.numeroSuivi} validé avec succès`);
        setTimeout(() => {
          this.dossiers         = this.dossiers.filter(d => d.id !== dossier.id);
          this.dossiersFiltered = this.dossiersFiltered.filter(d => d.id !== dossier.id);
          this.stats.enAttente  = this.dossiers.length;
        }, 1500);
      },
      error: () => {
        this.actionLoading = null;
        this.toastService.error('Erreur lors de la validation');
      }
    });
  }

  demanderMotif(dossier: DemandeResponse): void {
    this.showMotifFor    = dossier.id;
    this.motifSelectionne = '';
    this.motifLibre       = '';
  }

  getMotifFinal(): string {
    if (this.motifSelectionne === '00') {
      return this.motifLibre.trim();
    }
    const found = this.MOTIFS_REJET.find(m => m.code === this.motifSelectionne);
    return found
      ? `[${found.code}] ${found.label}${this.motifLibre ? ' — ' + this.motifLibre : ''}`
      : '';
  }

  rejeter(dossier: DemandeResponse): void {
    const motif = this.getMotifFinal();
    if (!motif) {
      this.toastService.error('Veuillez sélectionner un motif de rejet');
      return;
    }
    this.motifRejet    = motif;
    this.actionLoading = dossier.id;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      dossier.statut = 'REJETEE_MANUELLEMENT';
      ...
    }, 800);
    */

    this.http.post(
      `${this.API}/dossiers/${dossier.id}/rejeter?motif=${encodeURIComponent(motif)}`, {}
    ).subscribe({
      next: () => {
        this.actionLoading = null;
        this.showMotifFor  = null;
        this.expandedId    = null;
        this.toastService.info(`Dossier ${dossier.numeroSuivi} rejeté`);
        setTimeout(() => {
          this.dossiers         = this.dossiers.filter(d => d.id !== dossier.id);
          this.dossiersFiltered = this.dossiersFiltered.filter(d => d.id !== dossier.id);
          this.stats.enAttente  = this.dossiers.length;
        }, 1500);
      },
      error: () => {
        this.actionLoading = null;
        this.toastService.error('Erreur lors du rejet');
      }
    });
  }

  demanderComplements(dossier: DemandeResponse): void {
    const motif = this.getMotifFinal();
    if (!motif) {
      this.toastService.error('Veuillez préciser les compléments requis');
      return;
    }
    this.actionLoading = dossier.id;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      dossier.statut = 'EN_ATTENTE_COMPLEMENTS';
      ...
    }, 800);
    */

    this.http.post(
      `${this.API}/dossiers/${dossier.id}/complements?motif=${encodeURIComponent(motif)}`, {}
    ).subscribe({
      next: () => {
        this.actionLoading = null;
        this.showMotifFor  = null;
        this.expandedId    = null;
        this.toastService.info(`Compléments demandés pour ${dossier.numeroSuivi}`);
        setTimeout(() => {
          this.dossiers         = this.dossiers.filter(d => d.id !== dossier.id);
          this.dossiersFiltered = this.dossiersFiltered.filter(d => d.id !== dossier.id);
          this.stats.enAttente  = this.dossiers.length;
        }, 1500);
      },
      error: () => {
        this.actionLoading = null;
        this.toastService.error('Erreur lors de la demande de compléments');
      }
    });
  }

  // Filter
  filtrer(): void {
    const q = this.searchQuery.trim().toLowerCase();
    if (!q) {
      this.dossiersFiltered = [...this.dossiers];
      return;
    }
    this.dossiersFiltered = this.dossiers.filter(d => {
      switch (this.searchField) {
        case 'numeroSuivi':
          return d.numeroSuivi?.toLowerCase().includes(q);
        case 'nom':
          return d.donneesFormulaire?.nomLatin?.toLowerCase().includes(q);
        case 'prenom':
          return d.donneesFormulaire?.prenomLatin?.toLowerCase().includes(q);
        case 'nin':
          return d.donneesFormulaire?.numeroIdentite?.toLowerCase().includes(q);
        default:
          return (
            d.numeroSuivi?.toLowerCase().includes(q) ||
            d.donneesFormulaire?.nomLatin?.toLowerCase().includes(q) ||
            d.donneesFormulaire?.prenomLatin?.toLowerCase().includes(q) ||
            d.donneesFormulaire?.numeroIdentite?.toLowerCase().includes(q)
          );
      }
    });
  }

  resetFiltres(): void {
    this.searchQuery      = '';
    this.dossiersFiltered = [...this.dossiers];
  }

  // ── Helpers ───────────────────────────────────────────────

  private isToday(dateStr?: string): boolean {
    if (!dateStr) return false;
    const d = new Date(dateStr);
    const now = new Date();
    return d.getFullYear() === now.getFullYear() &&
           d.getMonth()    === now.getMonth()    &&
           d.getDate()     === now.getDate();
  }

  getTempsAttente(date: string): string {
    const diff = Date.now() - new Date(date).getTime();
    const hrs  = Math.floor(diff / 3600000);
    const days = Math.floor(hrs / 24);
    if (days > 0) return `${days}j`;
    if (hrs > 0)  return `${hrs}h`;
    return `${Math.floor(diff / 60000)}min`;
  }

  getPrioriteClass(date: string): string {
    const hrs = (Date.now() - new Date(date).getTime()) / 3600000;
    if (hrs > 24) return 'prio-haute';
    if (hrs > 8)  return 'prio-moyenne';
    return 'prio-faible';
  }

  getScoreClass(score?: number): string {
    if (!score) return '';
    if (score >= 0.75) return 'score-ok';
    if (score >= 0.50) return 'score-mid';
    return 'score-low';
  }

  getSeveriteClass(sev: string): string {
    if (sev === 'CRITIQUE')      return 'anom-critique';
    if (sev === 'AVERTISSEMENT') return 'anom-avertissement';
    return 'anom-info';
  }

  toggleMenu(menu: string): void {
    this.openMenu = this.openMenu === menu ? null : menu;
  }

  loadHistorique(): void {
    this.loadingHistorique = true;

    // ── MOCK ──────────────────────────────────────────────────
    /*
    setTimeout(() => {
      this.historique = MOCK_DEMANDES.filter(...);
      ...
    }, 500);
    */

    this.http.get<ApiResponse<PageResponse<DemandeResponse>>>(
      `${this.API}/historique?page=0&size=50`
    ).subscribe({
      next: res => {
        this.loadingHistorique = false;
        if (res.success && res.data) {
          this.historique       = res.data.content;
          this.historiqueFiltred = [...this.historique];
        }
      },
      error: () => { this.loadingHistorique = false; }
    });
  }

  filtrerHistorique(): void {
    const q = this.searchHistorique.trim().toLowerCase();
    if (!q) {
      this.historiqueFiltred = [...this.historique];
      return;
    }
    this.historiqueFiltred = this.historique.filter(d =>
      d.numeroSuivi?.toLowerCase().includes(q)           ||
      d.donneesFormulaire?.nomLatin?.toLowerCase().includes(q) ||
      d.donneesFormulaire?.prenomLatin?.toLowerCase().includes(q)
    );
  }

  filtrerParStat(filtre: string): void {
    if (this.filtreActif === filtre) {
      this.filtreActif          = null;
      this.dossiersFiltresStats = [];
      return;
    }
    this.filtreActif = filtre;

    const applyFiltre = () => {
      switch (filtre) {
        case 'enAttente':
          this.dossiersFiltresStats = this.dossiers.filter(d =>
            d.statut === 'EN_ATTENTE_TRAITEMENT_MANUEL');
          break;
        case 'valideesAujourdHui':
          this.dossiersFiltresStats = this.historique.filter(d =>
            this.isToday(d.dateTraitement) &&
            ['VALIDEE_MANUELLEMENT','REJETEE_MANUELLEMENT',
             'VALIDEE_AUTOMATIQUEMENT','REJETEE_AUTOMATIQUEMENT'].includes(d.statut));
          break;
        case 'rejeteesTotal':
          this.dossiersFiltresStats = this.historique.filter(d =>
            d.statut.includes('REJETEE'));
          break;
        case 'valideesTotal':
          this.dossiersFiltresStats = this.historique.filter(d =>
            d.statut.includes('VALIDEE'));
          break;
        default:
          this.dossiersFiltresStats = [];
      }
    };

    if (filtre !== 'enAttente' && this.historique.length === 0) {
      this.loadingHistorique = true;
      const sub = this.http.get<ApiResponse<PageResponse<DemandeResponse>>>(
        `${this.API}/historique?page=0&size=50`
      ).subscribe({
        next: res => {
          this.loadingHistorique = false;
          sub.unsubscribe();
          if (res.success && res.data) {
            this.historique        = res.data.content;
            this.historiqueFiltred = [...this.historique];
          }
          applyFiltre();
        },
        error: () => { this.loadingHistorique = false; sub.unsubscribe(); applyFiltre(); }
      });
    } else {
      applyFiltre();
    }
  }

  resetFiltreStat(): void {
    this.filtreActif          = null;
    this.dossiersFiltresStats = [];
    this.dossiersFiltered     = [...this.dossiers];
  }

  filtreQSActif: string | null = null;

  filtrerQS(filtre: string): void {
    if (this.filtreQSActif === filtre) {
      this.filtreQSActif    = null;
      this.dossiersFiltered = [...this.dossiers];
      return;
    }
    this.filtreQSActif = filtre;

    const apply = () => {
      switch (filtre) {
        case 'enAttente':
          this.dossiersFiltered = this.dossiers.filter(d =>
            d.statut === 'EN_ATTENTE_TRAITEMENT_MANUEL');
          break;
        case 'valideesTotal':
          this.dossiersFiltered = this.historique.filter(d =>
            d.statut.includes('VALIDEE'));
          break;
        case 'rejeteesTotal':
          this.dossiersFiltered = this.historique.filter(d =>
            d.statut.includes('REJETEE'));
          break;
        case 'traiteesAujourdhui':
          this.dossiersFiltered = this.historique.filter(d =>
            this.isToday(d.dateTraitement) &&
            ['VALIDEE_MANUELLEMENT','REJETEE_MANUELLEMENT',
             'VALIDEE_AUTOMATIQUEMENT','REJETEE_AUTOMATIQUEMENT'].includes(d.statut));
          break;
        default:
          this.dossiersFiltered = [...this.dossiers];
      }
    };

    if (filtre !== 'enAttente' && this.historique.length === 0) {
      this.loadingHistorique = true;
      const sub = this.http.get<ApiResponse<PageResponse<DemandeResponse>>>(
        `${this.API}/historique?page=0&size=50`
      ).subscribe({
        next: res => {
          this.loadingHistorique = false;
          sub.unsubscribe();
          if (res.success && res.data) {
            this.historique        = res.data.content;
            this.historiqueFiltred = [...this.historique];
          }
          apply();
        },
        error: () => { this.loadingHistorique = false; sub.unsubscribe(); apply(); }
      });
    } else {
      apply();
    }
  }

  resetFiltreQS(): void {
    this.filtreQSActif    = null;
    this.dossiersFiltered = [...this.dossiers];
  }

  showSection(section: 'dossiers' | 'stats' | 'historique'): void {
    this.activeSection = section;
    this.expandedId    = null;
    this.filtreActif   = null;

    if (section === 'stats') {
      this.loadStats();
    }
    if (section === 'historique' && this.historique.length === 0) {
      this.loadHistorique();
    }
  }

  getStatutLabel(statut: StatutDemande): string {
    const labels: Record<StatutDemande, string> = {
      'EN_ATTENTE':                   'En attente',
      'EN_COURS_ANALYSE':             'En cours',
      'VALIDEE_AUTOMATIQUEMENT':      'Validée (auto)',
      'REJETEE_AUTOMATIQUEMENT':      'Rejetée (auto)',
      'EN_ATTENTE_TRAITEMENT_MANUEL': 'Révision manuelle',
      'VALIDEE_MANUELLEMENT':         'Validée (agent)',
      'REJETEE_MANUELLEMENT':         'Rejetée (agent)',
      'EN_ATTENTE_COMPLEMENTS':       'Compléments requis'
    };
    return labels[statut] || statut;
  }

  getHistEtatClass(statut: StatutDemande): string {
    if (statut.includes('VALIDEE'))    return 'hist-valid';
    if (statut.includes('REJETEE'))    return 'hist-rejet';
    if (statut === 'EN_ATTENTE_COMPLEMENTS') return 'hist-compl';
    return 'hist-attente';
  }

  logout(): void { this.authService.logout(); }
}