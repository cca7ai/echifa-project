import { Component, OnInit, OnDestroy, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';
import { DemandeService } from '../../../core/services/demande.service';
import { NotificationService } from '../../../core/services/notification.service';
import { DemandeResponse, StatutDemande } from '../../../core/models/demande.model';
import { Subscription } from 'rxjs';

// import { MOCK_DEMANDES, MOCK_NOTIFICATIONS } from '../../../core/mock/mock-data';

@Component({
  selector: 'app-suivi',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './suivi.component.html',
  styleUrl: './suivi.component.scss'
})
export class SuiviComponent implements OnInit, OnDestroy {

  demande: DemandeResponse | null = null;
  loading = true;
  error   = '';
  openMenu: string | null = 'demandes';
  unreadCount = 0;
  private pollSub?: Subscription;

  private authService         = inject(AuthService);
  private notificationService = inject(NotificationService);
  user = this.authService.currentUser();

  constructor(
    private route: ActivatedRoute,
    private demandeService: DemandeService
  ) {}

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id')!;
    this.loadDemande(id);
    this.loadUnreadCount();
  }

  ngOnDestroy(): void {
    this.pollSub?.unsubscribe();
  }

  loadDemande(id: string): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    const found = MOCK_DEMANDES.find(d => d.id === id) ?? MOCK_DEMANDES[0];
    this.demande = found;
    this.loading = false;
    */

    this.demandeService.getById(id).subscribe({
      next: res => {
        this.loading = false;
        if (res.success && res.data) {
          this.demande = res.data;
        } else {
          this.error = 'Demande introuvable';
        }
      },
      error: () => {
        this.loading = false;
        this.error = 'Demande introuvable';
      }
    });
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

  toggleMenu(menu: string): void {
    this.openMenu = this.openMenu === menu ? null : menu;
  }

  logout(): void { this.authService.logout(); }

  isFinalStatus(statut: StatutDemande): boolean {
    return ['VALIDEE_AUTOMATIQUEMENT', 'VALIDEE_MANUELLEMENT',
      'REJETEE_AUTOMATIQUEMENT', 'REJETEE_MANUELLEMENT'].includes(statut);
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
    if (statut.includes('VALIDEE'))            return 'etat-valid';
    if (statut.includes('REJETEE'))            return 'etat-rejet';
    if (statut === 'EN_COURS_ANALYSE')         return 'etat-cours';
    if (statut === 'EN_ATTENTE_COMPLEMENTS')   return 'etat-attente';
    return 'etat-attente';
  }

  getScoreColor(score: number): string {
    if (score >= 0.85) return '#28b463';
    if (score >= 0.50) return '#d68910';
    return '#c0392b';
  }

  getSeveriteClass(severite: string): string {
    if (severite === 'CRITIQUE')      return 'anom-critique';
    if (severite === 'AVERTISSEMENT') return 'anom-avertissement';
    return 'anom-info';
  }

  getSteps(statut: StatutDemande) {
    return [
      {
        label: 'Demande soumise',
        done: true,
        active: false
      },
      {
        label: 'Analyse IA',
        done: this.isFinalStatus(statut) || statut === 'EN_ATTENTE_TRAITEMENT_MANUEL',
        active: statut === 'EN_COURS_ANALYSE'
      },
      {
        label: 'Décision',
        done: this.isFinalStatus(statut),
        active: statut === 'EN_ATTENTE_TRAITEMENT_MANUEL'
      },
      {
        label: statut.includes('VALIDEE') ? 'Carte disponible' : 'Traitement terminé',
        done: this.isFinalStatus(statut),
        active: false
      }
    ];
  }
}