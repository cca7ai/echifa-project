import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { NavbarComponent } from '../../../shared/components/navbar/navbar.component';
import { DemandeResponse, StatutDemande } from '../../../core/models/demande.model';
import { ApiResponse } from '../../../core/models/auth.model';

interface PageResponse<T> {
  content: T[];
  totalElements: number;
  totalPages: number;
  number: number;
}

@Component({
  selector: 'app-file-attente',
  standalone: true,
  imports: [CommonModule, RouterLink, NavbarComponent],
  templateUrl: './file-attente.component.html',
  styleUrl: './file-attente.component.scss'
})
export class FileAttenteComponent implements OnInit {

  demandes: DemandeResponse[] = [];
  loading      = true;
  currentPage  = 0;
  totalPages   = 0;
  totalElements = 0;

  stats = { enAttente: 0, validees: 0, rejetees: 0 };

  constructor(private http: HttpClient) {}

  ngOnInit(): void {
    this.loadFileAttente();
    this.loadStats();
  }

  loadFileAttente(): void {
    this.loading = true;
    this.http.get<ApiResponse<PageResponse<DemandeResponse>>>(
      `http://localhost:8080/api/agent/file-attente?page=${this.currentPage}&size=10`
    ).subscribe({
      next: res => {
        this.loading = false;
        if (res.success && res.data) {
          this.demandes      = res.data.content;
          this.totalPages    = res.data.totalPages;
          this.totalElements = res.data.totalElements;
        }
      },
      error: () => { this.loading = false; }
    });
  }

  loadStats(): void {
    // Count from all demandes for dashboard stats
    this.http.get<ApiResponse<PageResponse<DemandeResponse>>>(
      'http://localhost:8080/api/agent/file-attente?page=0&size=100'
    ).subscribe({
      next: res => {
        if (res.success && res.data) {
          this.stats.enAttente = res.data.totalElements;
        }
      }
    });
  }

  prevPage(): void {
    if (this.currentPage > 0) {
      this.currentPage--;
      this.loadFileAttente();
    }
  }

  nextPage(): void {
    if (this.currentPage < this.totalPages - 1) {
      this.currentPage++;
      this.loadFileAttente();
    }
  }

  getTempsAttente(dateSoumission: string): string {
    const diff = Date.now() - new Date(dateSoumission).getTime();
    const mins = Math.floor(diff / 60000);
    const hrs  = Math.floor(mins / 60);
    const days = Math.floor(hrs / 24);

    if (days > 0)  return `${days}j`;
    if (hrs > 0)   return `${hrs}h`;
    return `${mins}min`;
  }

  getPrioriteClass(dateSoumission: string): string {
    const hrs = (Date.now() - new Date(dateSoumission).getTime()) / 3600000;
    if (hrs > 24) return 'priorite-high';
    if (hrs > 8)  return 'priorite-med';
    return 'priorite-low';
  }

  getScoreClass(score?: number): string {
    if (!score) return '';
    if (score >= 0.7) return 'score-ok';
    if (score >= 0.4) return 'score-mid';
    return 'score-low';
  }
}
