# Solar Term 저장소 자동 받기 — 작업 스케줄러가 매일 실행한다 (등록은 register-autopull.ps1)
# 하는 일: repos.txt에 적힌 저장소마다 origin/main의 새 커밋을 앞으로 감기(fast-forward)로만 받는다.
# 로컬에서 고친 파일·로컬 커밋이 있으면 절대 덮어쓰지 않고 건너뛰며, 결과는 autopull.log에 남긴다.
param([string]$ConfigDir = "$env:LOCALAPPDATA\SolarTerm")

$reposFile = Join-Path $ConfigDir 'repos.txt'
$logFile   = Join-Path $ConfigDir 'autopull.log'

function Write-Log([string]$msg) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Add-Content -Path $logFile -Value $line -Encoding UTF8
}

if (-not (Test-Path $reposFile)) {
    Write-Log 'repos.txt 없음 — register-autopull.ps1을 다시 실행'
    exit 1
}

# 로그는 최근 500줄만 유지
if ((Test-Path $logFile) -and ((Get-Content $logFile -Encoding UTF8).Count -gt 1000)) {
    $tail = Get-Content $logFile -Encoding UTF8 -Tail 500
    Set-Content -Path $logFile -Value $tail -Encoding UTF8
}

foreach ($raw in Get-Content $reposFile -Encoding UTF8) {
    $repo = $raw.Trim()
    if (-not $repo -or $repo.StartsWith('#')) { continue }
    $name = Split-Path $repo -Leaf

    if (-not (Test-Path (Join-Path $repo '.git'))) {
        Write-Log "[$name] git 저장소가 아님 — 건너뜀"
        continue
    }

    $branch = git -C $repo rev-parse --abbrev-ref HEAD 2>$null
    if ($branch -ne 'main') {
        Write-Log "[$name] 지금 브랜치가 '$branch' — main이 아니라 건너뜀"
        continue
    }

    # 추적 중인 파일을 고쳤으면 건드리지 않는다 (새로 만든 파일은 상관없음)
    $dirty = git -C $repo status --porcelain --untracked-files=no 2>$null
    if ($dirty) {
        Write-Log "[$name] 로컬에서 고친 파일이 있음 — 덮어쓰지 않고 건너뜀 (git status로 확인)"
        continue
    }

    $before = git -C $repo rev-parse --short HEAD 2>$null
    git -C $repo fetch origin --quiet 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Log "[$name] 받아오기(fetch) 실패 — 인터넷 연결 · GitHub 로그인 · 저장소 초대 수락 확인"
        continue
    }

    git -C $repo merge --ff-only --quiet origin/main 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Log "[$name] 앞으로 감기 불가(로컬 커밋 또는 같은 이름의 새 파일) — 건너뜀"
        continue
    }

    $after = git -C $repo rev-parse --short HEAD 2>$null
    if ($before -eq $after) {
        Write-Log "[$name] 새 변경 없음 ($after)"
    } else {
        $count = git -C $repo rev-list --count "$before..$after" 2>$null
        Write-Log "[$name] 받음: $before -> $after (커밋 $($count)개)"
    }
}
