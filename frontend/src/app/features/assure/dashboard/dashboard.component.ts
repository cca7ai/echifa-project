import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router, RouterLink, ActivatedRoute } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';
import { DemandeService } from '../../../core/services/demande.service';
import { NotificationService } from '../../../core/services/notification.service';
import { DemandeResponse, StatutDemande } from '../../../core/models/demande.model';
import { Notification } from '../../../core/models/notification.model';

// import { MOCK_DEMANDES, MOCK_NOTIFICATIONS } from '../../../core/mock/mock-data';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss'
})
export class DashboardComponent implements OnInit {

  private authService         = inject(AuthService);
  private demandeService      = inject(DemandeService);
  private notificationService = inject(NotificationService);
  private router = inject(Router);
  private route  = inject(ActivatedRoute);

  user        = this.authService.currentUser();
  demandes:   DemandeResponse[] = [];
  unreadCount = 0;
  loading     = true;
  openMenu:   string | null = null;

  expandedId: string | null = null;

  stats = { total: 0, validees: 0, enAttente: 0, rejetees: 0 };

  notifications: Notification[] = [];
  activeSection: 'demandes' | 'notifications' = 'demandes';
  loadingNotifs = false;

  constructor() {}

  ngOnInit(): void {
    this.loadDemandes();
    this.loadUnreadCount();

    const section = this.route.snapshot.queryParamMap.get('section');
    if (section === 'notifications') {
      this.showSection('notifications');
    } else if (this.isDemandeActive()) {
      this.openMenu = 'demandes';
    }
  }

  isDemandeActive(): boolean {
    return this.router.url.includes('/demande') ||
      this.router.url.includes('/nouvelle-demande');
  }

  loadDemandes(): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    this.demandes    = MOCK_DEMANDES.slice(0, 10);
    this.stats.total = MOCK_DEMANDES.length;
    this.stats.validees  = MOCK_DEMANDES.filter(d => d.statut.includes('VALIDEE')).length;
    this.stats.rejetees  = MOCK_DEMANDES.filter(d => d.statut.includes('REJETEE')).length;
    this.stats.enAttente = MOCK_DEMANDES.filter(d => d.statut.includes('ATTENTE')).length;
    this.loading = false;
    */

    this.demandeService.getMesDemandes(0, 10).subscribe({
      next: res => {
        this.loading = false;
        if (res.success && res.data) {
          this.demandes    = res.data.content;
          this.stats.total = res.data.totalElements;
          this.stats.validees = this.demandes.filter(d =>
            d.statut.includes('VALIDEE')).length;
          this.stats.rejetees = this.demandes.filter(d =>
            d.statut.includes('REJETEE')).length;
          this.stats.enAttente = this.demandes.filter(d =>
            d.statut.includes('ATTENTE')).length;
        }
      },
      error: () => { this.loading = false; }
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

  showSection(section: 'demandes' | 'notifications'): void {
    this.activeSection = section;
    if (section === 'notifications') {
      this.openMenu = null;
      if (this.notifications.length === 0) {
        this.loadNotifications();
      }
    }
  }

  loadNotifications(): void {
    // ── MOCK ──────────────────────────────────────────────────
    /*
    this.loadingNotifs = true;
    setTimeout(() => {
      this.notifications = MOCK_NOTIFICATIONS;
      this.loadingNotifs = false;
    }, 400);
    */

    this.loadingNotifs = true;
    this.notificationService.getNotifications(0, 50).subscribe({
      next: res => {
        this.loadingNotifs = false;
        if (res.success && res.data) {
          this.notifications = res.data.content;
        }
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

  toggleMenu(menu: string): void {
    this.openMenu = this.openMenu === menu ? null : menu;
  }

  toggleDemande(id: string): void {
    this.expandedId = this.expandedId === id ? null : id;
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

  logout(): void { this.authService.logout(); }

  marquerToutesLues(): void {
    // ── MOCK ──────────────────────────────────────────────────
    // this.notifications.forEach(n => n.lue = true);
    // this.unreadCount = 0;

    this.notificationService.marquerToutesCommeLues().subscribe(() => {
      this.notifications.forEach(n => n.lue = true);
      this.unreadCount = 0;
    });
  }
}