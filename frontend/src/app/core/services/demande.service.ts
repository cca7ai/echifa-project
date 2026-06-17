import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { DemandeRequest, DemandeResponse, PageResponse, StatutDemande } from '../models/demande.model';
import { ApiResponse } from '../models/auth.model';

@Injectable({ providedIn: 'root' })
export class DemandeService {

  private readonly API = 'http://localhost:8080/api/demandes';

  constructor(private http: HttpClient) {}

  soumettre(formData: FormData): Observable<ApiResponse<DemandeResponse>> {
    return this.http.post<ApiResponse<DemandeResponse>>(this.API, formData);
  }

  getMesDemandes(page = 0, size = 10): Observable<ApiResponse<PageResponse<DemandeResponse>>> {
    return this.http.get<ApiResponse<PageResponse<DemandeResponse>>>(
      `${this.API}/mes-demandes?page=${page}&size=${size}`
    );
  }

  getById(id: string): Observable<ApiResponse<DemandeResponse>> {
    return this.http.get<ApiResponse<DemandeResponse>>(`${this.API}/${id}`);
  }

  getByNumeroSuivi(numeroSuivi: string): Observable<ApiResponse<DemandeResponse>> {
    return this.http.get<ApiResponse<DemandeResponse>>(`${this.API}/suivi/${numeroSuivi}`);
  }

  getStatut(numeroSuivi: string): Observable<ApiResponse<StatutDemande>> {
    return this.http.get<ApiResponse<StatutDemande>>(`${this.API}/statut/${numeroSuivi}`);
  }
}
