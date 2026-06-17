import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ToastService } from '../../../core/services/toast.service';

@Component({
  selector: 'app-toast',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="toast-container">
      @for (toast of toastService.toasts(); track toast.id) {
        <div class="toast" [class]="'toast-' + toast.type">
          <span class="toast-icon">
            @if (toast.type === 'success') { ✅ }
            @else if (toast.type === 'error') { ❌ }
            @else if (toast.type === 'warning') { ⚠️ }
            @else { ℹ️ }
          </span>
          <span class="toast-message">{{ toast.message }}</span>
          <button class="toast-close" (click)="toastService.remove(toast.id)">×</button>
        </div>
      }
    </div>
  `,
  styles: [`
    .toast-container {
      position: fixed;
      top: 1.25rem;
      right: 1.25rem;
      z-index: 9999;
      display: flex;
      flex-direction: column;
      gap: 0.625rem;
      max-width: 380px;
    }

    .toast {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      padding: 0.875rem 1rem;
      border-radius: 5px;
      box-shadow: 0 4px 16px rgba(0,0,0,0.15);
      font-size: 0.875rem;
      font-weight: 500;
      animation: slideIn 0.25s ease;
      border-left: 4px solid transparent;
    }

    @keyframes slideIn {
      from { opacity: 0; transform: translateX(40px); }
      to   { opacity: 1; transform: translateX(0); }
    }

    .toast-success {
      background: #f0fdf4;
      color: #166534;
      border-left-color: #22c55e;
    }

    .toast-error {
      background: #fef2f2;
      color: #991b1b;
      border-left-color: #ef4444;
    }

    .toast-warning {
      background: #fffbeb;
      color: #92400e;
      border-left-color: #f59e0b;
    }

    .toast-info {
      background: #eff6ff;
      color: #1e40af;
      border-left-color: #3b82f6;
    }

    .toast-icon { font-size: 1rem; flex-shrink: 0; }

    .toast-message { flex: 1; line-height: 1.4; }

    .toast-close {
      background: none;
      border: none;
      font-size: 1.1rem;
      cursor: pointer;
      opacity: 0.5;
      padding: 0;
      line-height: 1;
      flex-shrink: 0;
      &:hover { opacity: 1; }
    }
  `]
})
export class ToastComponent {
  toastService = inject(ToastService);
}
