# Solar Term 자동 받기 등록 — 팀원 PC에서 한 번만 실행 (관리자 권한 필요 없음)
# 사용 예:
#   powershell -ExecutionPolicy Bypass -File .\register-autopull.ps1 -VaultRepo "<관리 저장소 폴더>" -CodeRepo "<코드 저장소 폴더>"
# 해제:
#   Unregister-ScheduledTask -TaskName SolarTerm-AutoPull -Confirm:$false
param(
    [Parameter(Mandatory = $true)][string]$VaultRepo,
    [Parameter(Mandatory = $true)][string]$CodeRepo,
    [string]$Time = '04:00'
)

$ErrorActionPreference = 'Stop'
$taskName  = 'SolarTerm-AutoPull'
$configDir = "$env:LOCALAPPDATA\SolarTerm"

foreach ($p in @($VaultRepo, $CodeRepo)) {
    if (-not (Test-Path (Join-Path $p '.git'))) { throw "git 저장소가 아닙니다: $p (clone을 먼저 하세요)" }
}

# 스크립트와 저장소 목록은 저장소 밖(사용자 로컬 폴더)에 둔다 — 저장소에 개인 경로가 올라가지 않게
New-Item -ItemType Directory -Force -Path $configDir | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot 'solarterm-autopull.ps1') -Destination $configDir -Force
@($VaultRepo, $CodeRepo) | ForEach-Object { (Resolve-Path $_).Path } |
    Set-Content -Path (Join-Path $configDir 'repos.txt') -Encoding UTF8

$script    = Join-Path $configDir 'solarterm-autopull.ps1'
$user      = "$env:USERDOMAIN\$env:USERNAME"
$action    = New-ScheduledTaskAction -Execute 'powershell.exe' `
                -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
# 꺼져 있다가 켜지면 놓친 실행을 바로 한다(StartWhenAvailable)
$settings  = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
                -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$daily     = New-ScheduledTaskTrigger -Daily -At $Time
$logon     = New-ScheduledTaskTrigger -AtLogOn -User $user

try {
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger @($daily, $logon) `
        -Settings $settings -Principal $principal -Force `
        -Description 'Solar Term 관리·코드 저장소를 매일 자동으로 받는다(앞으로 감기만, 로컬 수정은 건드리지 않음)' | Out-Null
    Write-Host "등록 완료: 매일 $Time + 로그인할 때 실행"
} catch {
    # 일부 PC는 관리자 권한 없이 로그인 트리거를 못 만든다 — 매일 실행만 등록
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $daily `
        -Settings $settings -Principal $principal -Force `
        -Description 'Solar Term 관리·코드 저장소를 매일 자동으로 받는다(앞으로 감기만, 로컬 수정은 건드리지 않음)' | Out-Null
    Write-Host "등록 완료: 매일 $Time 실행 (로그인 시 실행은 권한 문제로 생략)"
}

Start-ScheduledTask -TaskName $taskName
Start-Sleep -Seconds 5
Write-Host "첫 실행 결과 ($configDir\autopull.log):"
Get-Content (Join-Path $configDir 'autopull.log') -Encoding UTF8 -Tail 5 -ErrorAction SilentlyContinue
