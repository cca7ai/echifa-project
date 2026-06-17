import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { NotificationService } from '../../../core/services/notification.service';
import { Notification } from '../../../core/models/notification.model';
import { NavbarComponent } from '../../../shared/components/navbar/navbar.component';

@Component({
  selector: 'app-notifications',
  standalone: true,
  imports: [CommonModule, RouterLink, NavbarComponent],
  templateUrl: './notifications.component.html',
  styleUrl: './notifications.component.scss'
})
export class NotificationsComponent implements OnInit {

  notifications: Notification[] = [];
  loading     = true;
  unreadCount = 0;

  constructor(private notificationService: NotificationService) {}

  ngOnInit(): void {
    this.loadNotifications();
  }

  loadNotifications(): void {
    this.notificationService.getNotifications(0, 50).subscribe({
      next: res => {
        this.loading = false;
        if (res.success && res.data) {
          this.notifications = res.data.content;
          this.unreadCount   = this.notifications.filter(n => !n.lue).length;
        }
      },
      error: () => { this.loading = false; }
    });
  }

  marquerCommeLue(notif: Notification): void {
    if (notif.lue) return;
    this.notificationService.marquerCommeLue(notif.id).subscribe(() => {
      notif.lue = true;
      this.unreadCount = Math.max(0, this.unreadCount - 1);
    });
  }

  marquerToutesLues(): void {
    this.notificationService.marquerToutesCommeLues().subscribe(() => {
      this.notifications.forEach(n => n.lue = true);
      this.unreadCount = 0;
    });
  }

  getIcon(type: string): string {
    const icons: Record<string, string> = {
      'VALIDATION_DEMANDE':  '✅',
      'REJET_DEMANDE':       '❌',
      'DEMANDE_COMPLEMENTS': '📎',
      'DOSSIER_EN_ATTENTE':  '🔍',
      'ALERTE_SYSTEME':      '⚠️'
    };
    return icons[type] || '🔔';
  }

  getTypeClass(type: string): string {
    if (type === 'VALIDATION_DEMANDE')  return 'type-success';
    if (type === 'REJET_DEMANDE')       return 'type-danger';
    if (type === 'DEMANDE_COMPLEMENTS') return 'type-warning';
    return 'type-info';
  }
}
