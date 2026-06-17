import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { NavbarComponent } from '../../../shared/components/navbar/navbar.component';

@Component({
  selector: 'app-dossier',
  standalone: true,
  imports: [CommonModule, NavbarComponent],
  template: `
    <app-navbar></app-navbar>
    <div class="container mx-auto px-4 py-8">
      <h1 class="text-2xl font-bold text-gray-800 mb-4">Dossier #{{ dossierId }}</h1>
      <p class="text-gray-500">Chargement du dossier en cours…</p>
    </div>
  `
})
export class DossierComponent implements OnInit {
  dossierId: string | null = null;

  constructor(private route: ActivatedRoute) {}

  ngOnInit(): void {
    this.dossierId = this.route.snapshot.paramMap.get('id');
  }
}