import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';

@Component({
  selector: 'app-navbar',
  standalone: true,
  imports: [CommonModule, RouterLink, RouterLinkActive],
  templateUrl: './navbar.component.html',
  styleUrl: './navbar.component.scss'
})
export class NavbarComponent {
  @Input() unreadCount = 0;

  user    : ReturnType<AuthService['currentUser']> = null;
  isAgent = false;
  isAdmin = false;

  constructor(private authService: AuthService) {
    this.user    = this.authService.currentUser();
    this.isAgent = this.authService.isAgent();
    this.isAdmin = this.authService.isAdmin();
  }

  logout(): void {
    this.authService.logout();
  }
}
