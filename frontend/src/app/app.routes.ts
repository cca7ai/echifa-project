import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth.guard';
import { agentGuard } from './core/guards/agent.guard';

export const routes: Routes = [
  { path: '', redirectTo: 'login', pathMatch: 'full' },

  {
    path: 'login',
    loadComponent: () => import('./features/auth/login/login.component')
      .then(m => m.LoginComponent)
  },
  {
    path: 'register',
    loadComponent: () => import('./features/auth/register/register.component')
      .then(m => m.RegisterComponent)
  },

  // Assuré routes
  {
    path: 'dashboard',
    canActivate: [authGuard],
    loadComponent: () => import('./features/assure/dashboard/dashboard.component')
      .then(m => m.DashboardComponent)
  },
  {
    path: 'nouvelle-demande',
    canActivate: [authGuard],
    loadComponent: () => import('./features/assure/nouvelle-demande/nouvelle-demande.component')
      .then(m => m.NouvelleDemmandeComponent)
  },
  {
    path: 'demande/:id',
    canActivate: [authGuard],
    loadComponent: () => import('./features/assure/suivi/suivi.component')
      .then(m => m.SuiviComponent)
  },
  // /notifications redirigé vers dashboard (les notifs s'affichent dans la sidebar)
  { path: 'notifications', redirectTo: 'dashboard', pathMatch: 'full' },

  // Agent routes

  {
    path: 'agent/dashboard',
    canActivate: [authGuard, agentGuard],
    loadComponent: () => import('./features/agent/dashboard/agent-dashboard.component')
      .then(m => m.AgentDashboardComponent)
  },

  {
    path: 'agent/file-attente',
    canActivate: [authGuard, agentGuard],
    loadComponent: () => import('./features/agent/file-attente/file-attente.component')
      .then(m => m.FileAttenteComponent)
  },
  {
    path: 'admin/seuils',
    canActivate: [authGuard, agentGuard],
    loadComponent: () => import('./features/admin/seuils/seuils.component')
      .then(m => m.SeuilsComponent)
  },

  {
    path: 'agent/dossier/:id',
    canActivate: [authGuard, agentGuard],
    loadComponent: () => import('./features/agent/dossier/agent-dossier-detail.component')
      .then(m => m.AgentDossierDetailComponent)
  },

  {
    path: 'admin/dashboard',
    canActivate: [authGuard, agentGuard],
    loadComponent: () => import('./features/admin/dashboard/admin-dashboard.component')
      .then(m => m.AdminDashboardComponent)
  },

  { path: '**', redirectTo: 'login' },


];
