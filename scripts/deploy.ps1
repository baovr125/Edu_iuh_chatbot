<#
.SYNOPSIS
  Bật/tắt stack deploy và đường công khai Tailscale Funnel, kiểm tra điều kiện trước mỗi bước.

.DESCRIPTION
  Thứ tự khi bật:
    1. Docker Desktop đã chạy chưa (chưa thì tự mở và đợi).
    2. docker compose up với đúng bộ file của chế độ đã chọn.
    3. Đợi stack sẵn sàng: chạy deploy_smoke.py tới khi đạt (chatbot cần ~2 phút nạp model).
    4. (-Public) Tailscale đã kết nối chưa (BackendState = Running); đợi nếu đang khởi động,
       khởi động lại service nếu bị kẹt NoState, dừng và chỉ cách nếu cần đăng nhập.
    5. (-Public) Bật Funnel, xác nhận bằng `funnel status`, rồi kiểm tra địa chỉ công khai.
  Chạy lại nhiều lần không sao: lệnh nào đã ở đúng trạng thái thì không làm gì thêm.

.EXAMPLE
  .\scripts\deploy.ps1 -Public              # deploy đầy đủ + đưa ra internet
.EXAMPLE
  .\scripts\deploy.ps1 -Mode low -Public    # bản tiết kiệm VRAM + đưa ra internet
.EXAMPLE
  .\scripts\deploy.ps1 -Build               # build lại image (bắt buộc lần đầu sau khi dùng dev)
.EXAMPLE
  .\scripts\deploy.ps1 -Down                # tắt Funnel rồi dừng stack
#>
[CmdletBinding()]
param(
    [ValidateSet('prod', 'low')] [string]$Mode = 'prod',
    [switch]$Build,
    [switch]$Recreate,
    [switch]$Public,
    [switch]$Down
)

$ErrorActionPreference = 'Continue'
$Tailscale     = 'C:\Program Files\Tailscale\tailscale.exe'
$DockerDesktop = 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
$PublicUrl     = 'https://iuh-edubot.tail40993a.ts.net'
$LocalPort     = 5173
$LocalUrl      = "http://127.0.0.1:$LocalPort"

# Luôn chạy ở thư mục gốc của repo, dù gọi script từ đâu.
Set-Location (Split-Path $PSScriptRoot -Parent)

$ComposeArgs = @('compose', '--env-file', '.env.prod', '-f', 'docker-compose.yml', '-f', 'docker-compose.prod.yml')
if ($Mode -eq 'low') { $ComposeArgs += @('-f', 'docker-compose.lowvram.yml') }

function Write-Step([string]$Message) { Write-Host "`n==> $Message" -ForegroundColor Cyan }
function Write-Ok([string]$Message)   { Write-Host "    OK: $Message" -ForegroundColor Green }
function Write-Wait([string]$Message) { Write-Host "    ... $Message" -ForegroundColor DarkGray }

function Wait-Until([scriptblock]$Condition, [int]$TimeoutSec, [int]$IntervalSec, [string]$What) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (& $Condition) { return $true }
        Write-Wait "đang đợi $What"
        Start-Sleep -Seconds $IntervalSec
    }
    return [bool](& $Condition)
}

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

# ---------------------------------------------------------------- Docker
function Test-Docker {
    & docker info 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

function Confirm-Docker {
    Write-Step 'Kiểm tra Docker'
    if (Test-Docker) { Write-Ok 'Docker đang chạy'; return }
    if (-not (Test-Path $DockerDesktop)) { throw "Docker chưa chạy và không thấy $DockerDesktop." }
    Write-Wait 'Docker chưa chạy, đang mở Docker Desktop'
    Start-Process $DockerDesktop
    if (-not (Wait-Until { Test-Docker } -TimeoutSec 240 -IntervalSec 5 -What 'Docker Desktop khởi động')) {
        throw 'Docker Desktop không lên sau 4 phút. Mở Docker Desktop xem có báo lỗi (WSL, cập nhật...) không.'
    }
    Write-Ok 'Docker đã sẵn sàng'
}

# ---------------------------------------------------------------- Tailscale
function Get-TailscaleState {
    $raw = (& $Tailscale status --json 2>$null) | Out-String
    if ($raw -match '"BackendState"\s*:\s*"(\w+)"') { return $Matches[1] }
    return 'Unknown'
}

function Get-TailscaleAuthUrl {
    $raw = (& $Tailscale status --json 2>$null) | Out-String
    if ($raw -match '"AuthURL"\s*:\s*"([^"]+)"') { return $Matches[1] }
    return ''
}

function Confirm-Tailscale {
    Write-Step 'Kiểm tra Tailscale'
    if (-not (Test-Path $Tailscale)) { throw "Không thấy $Tailscale. Cài Tailscale trước." }

    $svc = Get-Service Tailscale -ErrorAction SilentlyContinue
    if (-not $svc) { throw 'Chưa có service Tailscale. Cài lại Tailscale.' }
    if ($svc.Status -ne 'Running') {
        Write-Wait 'service Tailscale đang tắt, thử bật'
        try { Start-Service Tailscale -ErrorAction Stop }
        catch { throw 'Không bật được service Tailscale. Mở PowerShell bằng quyền Administrator, chạy: Start-Service Tailscale, rồi chạy lại lệnh này.' }
    }

    # Ngay sau khi bật máy, backend nằm ở NoState/Starting một lúc trước khi sang Running.
    if (Wait-Until { (Get-TailscaleState) -eq 'Running' } -TimeoutSec 60 -IntervalSec 5 -What 'Tailscale kết nối') {
        Write-Ok 'Tailscale đã kết nối (Running)'; return
    }

    $state = Get-TailscaleState
    switch ($state) {
        'NeedsLogin' {
            $url = Get-TailscaleAuthUrl
            $hint = if ($url) { " hoặc mở: $url" } else { '' }
            throw "Tailscale cần đăng nhập lại. Bấm biểu tượng Tailscale ở khay hệ thống > Log in$hint. Xong thì chạy lại lệnh này."
        }
        'NeedsMachineAuth' {
            throw 'Máy này đang chờ duyệt trong tailnet. Vào https://login.tailscale.com/admin/machines để duyệt, rồi chạy lại lệnh này.'
        }
        'Stopped' {
            Write-Wait 'Tailscale đang ngắt kết nối, chạy tailscale up'
            & $Tailscale up
        }
        default {
            # NoState / Starting / Unknown kéo dài: service bị kẹt, khởi động lại là hết.
            if (-not (Test-Admin)) {
                throw "Tailscale bị kẹt ở trạng thái '$state'. Mở PowerShell bằng quyền Administrator, chạy: Restart-Service Tailscale, đợi 15 giây rồi chạy lại lệnh này."
            }
            Write-Wait "Tailscale kẹt ở '$state', khởi động lại service"
            Restart-Service Tailscale -Force
        }
    }

    if (-not (Wait-Until { (Get-TailscaleState) -eq 'Running' } -TimeoutSec 60 -IntervalSec 5 -What 'Tailscale kết nối')) {
        throw "Tailscale vẫn chưa kết nối (trạng thái: $(Get-TailscaleState)). Bấm biểu tượng Tailscale ở khay hệ thống xem nó báo gì."
    }
    Write-Ok 'Tailscale đã kết nối (Running)'
}

function Confirm-PublicOrigin {
    $envText = Get-Content .env.prod -Raw -ErrorAction SilentlyContinue
    foreach ($key in 'PUBLIC_ORIGIN', 'CORS_ALLOW_ORIGINS') {
        if ($envText -notmatch "(?m)^\s*$key\s*=\s*`"?$([regex]::Escape($PublicUrl))`"?\s*$") {
            throw "Trong .env.prod, $key phải là `"$PublicUrl`" (có https://, không có / cuối). Sửa file rồi chạy lại với -Recreate."
        }
    }
    Write-Ok '.env.prod có PUBLIC_ORIGIN và CORS_ALLOW_ORIGINS đúng'
}

function Enable-Funnel {
    Write-Step "Bật Funnel cổng $LocalPort"
    & $Tailscale funnel --bg $LocalPort
    if ($LASTEXITCODE -ne 0) { throw 'Lệnh tailscale funnel thất bại (xem thông báo ở trên).' }
    $status = (& $Tailscale funnel status 2>&1) | Out-String
    if ($status -notmatch 'Funnel on' -or $status -notmatch [regex]::Escape("127.0.0.1:$LocalPort")) {
        throw "Funnel chưa bật đúng. Kết quả funnel status:`n$status"
    }
    Write-Ok "Funnel đang bật: $PublicUrl -> $LocalUrl"
}

function Disable-Funnel {
    Write-Step 'Tắt Funnel'
    if (-not (Test-Path $Tailscale)) { Write-Wait 'không có Tailscale, bỏ qua'; return }
    & $Tailscale funnel reset 2>$null | Out-Null
    Write-Ok 'đã tắt đường công khai (hoặc vốn chưa bật)'
}

# ---------------------------------------------------------------- Kiểm tra stack
function Wait-Smoke([string]$Base, [int]$TimeoutSec, [string]$What) {
    Write-Step "Kiểm tra $What ($Base)"
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ($true) {
        $out = (& python scripts/deploy_smoke.py --base $Base 2>&1) | Out-String
        if ($LASTEXITCODE -eq 0) { Write-Host $out; return }
        if ((Get-Date) -ge $deadline) {
            Write-Host $out
            throw "$What chưa đạt sau $TimeoutSec giây. Xem log: docker compose logs --tail 100"
        }
        Write-Wait "chưa đạt, thử lại sau 15 giây"
        Start-Sleep -Seconds 15
    }
}

# ---------------------------------------------------------------- Chạy
function Invoke-Main {
    if (-not (Test-Path .env.prod)) { throw 'Thiếu file .env.prod ở thư mục gốc repo (xem DEPLOY_QUICKSTART.md).' }

    if ($Down) {
        Disable-Funnel
        Confirm-Docker
        Write-Step 'Dừng stack'
        & docker @ComposeArgs down
        if ($LASTEXITCODE -ne 0) { throw 'docker compose down thất bại.' }
        Write-Ok 'đã dừng (dữ liệu Redis/MinIO/RabbitMQ vẫn giữ)'
        return
    }

    if ($Public) { Confirm-PublicOrigin }
    Confirm-Docker

    Write-Step "Chạy stack chế độ '$Mode'"
    $upArgs = @('up', '-d')
    if ($Build)    { $upArgs += '--build' }
    if ($Recreate) { $upArgs += '--force-recreate' }
    & docker @ComposeArgs @upArgs
    if ($LASTEXITCODE -ne 0) { throw 'docker compose up thất bại (xem thông báo ở trên).' }

    Wait-Smoke -Base $LocalUrl -TimeoutSec 300 -What 'stack trên máy'

    if ($Public) {
        Confirm-Tailscale
        Enable-Funnel
        # Lần đầu Tailscale cần cấp chứng chỉ HTTPS nên có thể mất 1-2 phút.
        Wait-Smoke -Base $PublicUrl -TimeoutSec 180 -What 'địa chỉ công khai'
        Write-Host "`nXONG. Trang công khai: $PublicUrl" -ForegroundColor Green
    } else {
        Write-Host "`nXONG. Trang trên máy: http://localhost:$LocalPort (thêm -Public để đưa ra internet)" -ForegroundColor Green
    }
}

# Khi thay ${BIEN} trong file compose, Docker Compose ưu tiên biến môi trường của shell hơn --env-file. Terminal
# VS Code (python.terminal.useEnvFile) tự nạp .env của bản dev, nên Kong từng nhận JWT_SECRET_KEY của dev trong khi
# auth-service ký token bằng khóa của .env.prod -> mọi request có token bị 401 "Invalid signature".
# Vì vậy gỡ tạm các biến trùng tên với khóa trong .env.prod, rồi trả lại terminal như cũ khi script kết thúc.
function Clear-ShadowingEnv {
    $saved = @{}
    if (-not (Test-Path .env.prod)) { return $saved }
    foreach ($line in Get-Content .env.prod) {
        if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=') {
            $name = $Matches[1]
            $value = [Environment]::GetEnvironmentVariable($name, 'Process')
            if ($null -ne $value -and -not $saved.ContainsKey($name)) {
                $saved[$name] = $value
                Remove-Item "Env:$name"
            }
        }
    }
    if ($saved.Count -gt 0) {
        Write-Host "    (bỏ qua biến shell trùng .env.prod: $($saved.Keys -join ', '))" -ForegroundColor DarkYellow
    }
    return $saved
}

$oldEncoding = [Console]::OutputEncoding
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$shadowed = Clear-ShadowingEnv
$exitCode = 0
try { Invoke-Main }
catch {
    Write-Host "`nLỖI: $($_.Exception.Message)" -ForegroundColor Red
    $exitCode = 1
}
finally {
    [Console]::OutputEncoding = $oldEncoding
    foreach ($name in $shadowed.Keys) { [Environment]::SetEnvironmentVariable($name, $shadowed[$name], 'Process') }
}
exit $exitCode
