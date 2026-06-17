import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiResponse } from '../models/auth.model';
import { Notification } from '../models/notification.model';
import { PageResponse } from '../models/demande.model';

@Injectable({ providedIn: 'root' })
export class NotificationService {

  private readonly API = 'http://localhost:8080/api/notifications';

  constructor(private http: HttpClient) {}

  getNotifications(page = 0, size = 20): Observable<ApiResponse<PageResponse<Notification>>> {
    return this.http.get<ApiResponse<PageResponse<Notification>>>(
      `${this.API}?page=${page}&size=${size}`
    );
  }

  getUnreadCount(): Observable<ApiResponse<{ nonLues: number }>> {
    return this.http.get<ApiResponse<{ nonLues: number }>>(`${this.API}/count`);
  }

  marquerCommeLue(id: string): Observable<ApiResponse<void>> {
    return this.http.patch<ApiResponse<void>>(`${this.API}/${id}/lue`, {});
  }

  marquerToutesCommeLues(): Observable<ApiResponse<void>> {
    return this.http.patch<ApiResponse<void>>(`${this.API}/lues`, {});
  }
}
