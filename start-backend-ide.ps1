###############################################################################
# E-Chifa — Démarrage avec onglets Windows Terminal (un onglet par service)
###############################################################################

$ErrorActionPreference = "Continue"

$INFRA_DIR   = "D:\echifa-project\echifa\infrastructure"
$BACKEND_DIR = "D:\echifa-project\echifa\backend"

$KAFKA_TOPICS = @(
    "demande.soumise",
    "demande.analyse.lancee",
    "demande.analyse.terminee",
    "demande.decision.prise",
    "notification.envoyee",
    "audit.log"
)

# Ordre de démarrage : gateway en dernier
$SERVICES = @(
    @{ Name = "echifa-auth";         Port = 8082; Required = $true  },
    @{ Name = "echifa-ingestion";    Port = 8083; Required = $true  },
    @{ Name = "echifa-validation";   Port = 8084; Required = $true  },
    @{ Name = "echifa-notification"; Port = 8085; Required = $true  },
    @{ Name = "echifa-audit";        Port = 8086; Required = $false },
    @{ Name = "echifa-gateway";      Port = 8080; Required = $true  }
)

function Write-Header($msg) {
    Write-Host ""
    Write-Host "═══════════════════════════════════════════════════" -ForegroundColor Cyan
    Write-Host "  $msg" -ForegroundColor Cyan
    Write-Host "═══════════════════════════════════════════════════" -ForegroundColor Cyan
}
function Write-Step($msg) { Write-Host "  ► $msg" -ForegroundColor Yellow }
function Write-OK($msg)   { Write-Host "  ✔ $msg" -ForegroundColor Green  }
function Write-Warn($msg) { Write-Host "  ⚠ $msg" -ForegroundColor DarkYellow }
function Write-Fail($msg) { Write-Host "  ✘ $msg" -ForegroundColor Red    }
function Write-Info($msg) { Write-Host "  · $msg" -ForegroundColor Gray   }

# ─── 1. Docker ───────────────────────────────────────────────────────────────

Write-Header "1/4 — Vérification Docker"

$dockerOk = $false
try { docker info 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $dockerOk = $true } } catch {}

if (-not $dockerOk) {
    Write-Step "Docker non démarré — lancement de Docker Desktop..."
    $exe = @(
        "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe",
        "$env:LOCALAPPDATA\Docker\Docker Desktop.exe"
    ) | Where-Object { Test-Path $_ } | Select-Object -First 1

    if ($exe) {
        Start-Process $exe
        $waited = 0
        while ($waited -lt 60) {
            Start-Sleep 5; $waited += 5
            try { docker info 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $dockerOk = $true; break } } catch {}
            Write-Host "." -NoNewline -ForegroundColor DarkGray
        }
        Write-Host ""
    }
    if (-not $dockerOk) { Write-Fail "Docker n'a pas démarré. Lance-le manuellement."; exit 1 }
}
Write-OK "Docker opérationnel"

# ─── 2. Infrastructure ───────────────────────────────────────────────────────

Write-Header "2/4 — Infrastructure Docker Compose"

Push-Location $INFRA_DIR
docker compose up -d
Pop-Location

if ($LASTEXITCODE -ne 0) { Write-Fail "docker compose up a échoué"; exit 1 }

Write-Step "Attente conteneurs healthy (90s max)..."
$containers = @("echifa-mongodb", "echifa-redis", "echifa-kafka")
$elapsed = 0
while ($elapsed -lt 90) {
    $allOk = ($containers | ForEach-Object {
        docker inspect --format "{{.State.Health.Status}}" $_ 2>$null
    } | Where-Object { $_ -ne "healthy" }).Count -eq 0
    if ($allOk) { break }
    Start-Sleep 5; $elapsed += 5
    Write-Host "." -NoNewline -ForegroundColor DarkGray
}
Write-Host ""

foreach ($c in $containers) {
    $s = docker inspect --format "{{.State.Health.Status}}" $c 2>$null
    if ($s -eq "healthy") { Write-OK "$c" } else { Write-Warn "$c → $s" }
}

# ─── 3. Kafka topics ─────────────────────────────────────────────────────────

Write-Header "3/4 — Kafka Topics"

Start-Sleep 5
$existing = docker exec echifa-kafka kafka-topics --list --bootstrap-server localhost:9092 2>$null
$missing  = $KAFKA_TOPICS | Where-Object { $existing -notcontains $_ }

if ($missing.Count -eq 0) {
    Write-OK "Tous les topics présents"
} else {
    Write-Warn "$($missing.Count) topics manquants — recréation..."
    foreach ($t in $missing) {
        $p = if ($t -eq "audit.log") { 1 } else { 3 }
        docker exec echifa-kafka kafka-topics --create --if-not-exists `
            --bootstrap-server localhost:9092 --topic $t --partitions $p --replication-factor 1 2>$null
        Write-OK "Créé : $t"
    }
}

# ─── 4. Spring Boot — Windows Terminal ───────────────────────────────────────

Write-Header "4/4 — Lancement des services Spring Boot"

# Vérifier Windows Terminal
$wtAvailable = $null -ne (Get-Command wt -ErrorAction SilentlyContinue)
if (-not $wtAvailable) {
    Write-Warn "Windows Terminal (wt) non trouvé — ouverture en fenêtres séparées"
}

if ($wtAvailable) {
    Write-Step "Ouverture d'un onglet Windows Terminal par service..."

    # Services core (sans gateway) — premier onglet + onglets suivants
    $coreServices = $SERVICES | Where-Object { $_.Name -ne "echifa-gateway" }
    $first = $true
    $wtCmd = ""

    foreach ($svc in $coreServices) {
        $dir   = "$BACKEND_DIR\$($svc.Name)"
        $title = "$($svc.Name)  :$($svc.Port)"
        $inner = "Set-Location '$dir'; `$host.UI.RawUI.WindowTitle = '$title'; mvn spring-boot:run"

        if ($first) {
            $wtCmd = "new-tab --title `"$title`" -- powershell -NoExit -Command `"$inner`""
            $first = $false
        } else {
            $wtCmd += " ; new-tab --title `"$title`" -- powershell -NoExit -Command `"$inner`""
        }
        Write-OK "  $($svc.Name) → onglet préparé"
    }

    # Lancer tous les onglets core en une seule commande wt
    Start-Process wt -ArgumentList $wtCmd

    Write-Info "Attente 45s avant la gateway..."
    Start-Sleep 45

    # Gateway dans un nouvel onglet
    $gw    = $SERVICES | Where-Object { $_.Name -eq "echifa-gateway" }
    $dir   = "$BACKEND_DIR\echifa-gateway"
    $title = "echifa-gateway  :8080"
    $inner = "Set-Location '$dir'; `$host.UI.RawUI.WindowTitle = '$title'; mvn spring-boot:run"
    Start-Process wt -ArgumentList "new-tab --title `"$title`" -- powershell -NoExit -Command `"$inner`""
    Write-OK "  echifa-gateway → onglet ouvert"

} else {
    # Fallback : fenêtres séparées
    $coreServices = $SERVICES | Where-Object { $_.Name -ne "echifa-gateway" }
    foreach ($svc in $coreServices) {
        $dir = "$BACKEND_DIR\$($svc.Name)"
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$dir'; mvn spring-boot:run"
        Write-OK "  $($svc.Name) lancé"
    }
    Write-Info "Attente 45s avant la gateway..."
    Start-Sleep 45
    $dir = "$BACKEND_DIR\echifa-gateway"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$dir'; mvn spring-boot:run"
    Write-OK "  echifa-gateway lancé"
}

Write-Info "Attente démarrage gateway (30s)..."
Start-Sleep 30

# ─── Rapport de santé ─────────────────────────────────────────────────────────

Write-Header "Rapport de santé"

$globalOk = $true
foreach ($svc in $SERVICES) {
    $up = $false
    try {
        $c  = New-Object System.Net.Sockets.TcpClient
        $ar = $c.BeginConnect("localhost", $svc.Port, $null, $null)
        if ($ar.AsyncWaitHandle.WaitOne(2000, $false) -and $c.Connected) { $up = $true }
        $c.Close()
    } catch {}

    if ($up) {
        Write-OK "$($svc.Name)  (port $($svc.Port))"
    } elseif ($svc.Required) {
        Write-Fail "$($svc.Name)  (port $($svc.Port)) — vérifier l'onglet du service"
        $globalOk = $false
    } else {
        Write-Warn "$($svc.Name)  (port $($svc.Port)) — optionnel, pas encore prêt"
    }
}

Write-Host ""
Write-Host "─────────────────────────────────────────────────────" -ForegroundColor Cyan

if ($globalOk) {
    Write-Host "  ✔  E-Chifa est opérationnel !" -ForegroundColor Green
} else {
    Write-Host "  ⚠  Certains services ne répondent pas encore — attends quelques secondes." -ForegroundColor DarkYellow
}

Write-Host ""
Write-Host "  URLs utiles :" -ForegroundColor Cyan
Write-Host "   · Gateway      → http://localhost:8080" -ForegroundColor White
Write-Host "   · Auth         → http://localhost:8082" -ForegroundColor White
Write-Host "   · Kafka UI     → http://localhost:8090" -ForegroundColor White
Write-Host "   · Mongo Expr.  → http://localhost:8081" -ForegroundColor White
Write-Host "   · MinIO        → http://localhost:9001" -ForegroundColor White
Write-Host ""