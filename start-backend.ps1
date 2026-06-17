# ═══════════════════════════════════════════
# E-Chifa — Lancer tout le backend
# ═══════════════════════════════════════════

# Pour lancer
#cd D:\echifa-project\echifa
#.\start-backend.ps1"

$backendPath = "D:\echifa-project\echifa\backend"

# Adapter le chemin si différent chez toi
# $backendPath = "C:\Projects\echifa\backend"

$services = @(
    "echifa-auth",
    "echifa-ingestion",
    "echifa-validation",
    "echifa-notification",
    "echifa-audit",
    "echifa-gateway"
)

foreach ($service in $services) {
    $path = "$backendPath\$service"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$path'; mvn spring-boot:run" -WindowStyle Normal
    Write-Host "Started $service..." -ForegroundColor Green
    Start-Sleep -Seconds 3
}

Write-Host ""
Write-Host "Tous les services sont en cours de démarrage." -ForegroundColor Cyan
Write-Host "Attends ~30 secondes avant de tester." -ForegroundColor Cyan