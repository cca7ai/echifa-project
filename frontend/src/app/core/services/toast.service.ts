import { Injectable, signal } from '@angular/core';

export interface Toast {
  id:      number;
  message: string;
  type:    'success' | 'error' | 'info' | 'warning';
  duration: number;
}

@Injectable({ providedIn: 'root' })
export class ToastService {

  toasts = signal<Toast[]>([]);
  private nextId = 0;

  success(message: string, duration = 3500): void {
    this.add(message, 'success', duration);
  }

  error(message: string, duration = 4000): void {
    this.add(message, 'error', duration);
  }

  info(message: string, duration = 3000): void {
    this.add(message, 'info', duration);
  }

  private add(message: string, type: Toast['type'], duration: number): void {
    const toast: Toast = { id: this.nextId++, message, type, duration };
    this.toasts.update(list => [...list, toast]);
    setTimeout(() => this.remove(toast.id), duration);
  }

  remove(id: number): void {
    this.toasts.update(list => list.filter(t => t.id !== id));
  }
}
