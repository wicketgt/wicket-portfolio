<#
.SYNOPSIS
  SSH to the classroom game server (<game-server-hostname>, Arch Linux) from this
  Windows PC and run one command. Built for use by the owner and by AI
  assistants operating on this PC.

.DESCRIPTION
  Uses the Posh-SSH PowerShell module (pure .NET SSH, so password login works
  non-interactively, unlike Windows OpenSSH which reads from the console).
  Installs Posh-SSH for the current user automatically if it is missing.

  SECURITY: The password is intentionally NOT stored in this file.
    1. Human use: run with no -Password and it prompts securely.
    2. AI/non-interactive use: the owner supplies -Password for that session
       (visible in that one process invocation - never commit/share it), or
       set $env:SERVER_SSH_PASSWORD in the same PowerShell session first.
  Never paste/save the password into this script, the admin log, or notes.

  BEFORE CHANGING ANYTHING ON THE SERVER:
    * Live-verify state first (this script with a read-only -Command).
    * Read ~/SERVER-ADMIN-LOG.txt on the server.
    * If you DISABLE or STOP anything, append a log entry to that file at the
      same time: date, what, why, files changed, backup, verification, undo.
      No passwords in the log, ever.

.EXAMPLE
  .\ssh-server.ps1
  Prompts for the password, then runs the default check command.

.EXAMPLE
  .\ssh-server.ps1 -Command "uptime; docker ps -a; loginctl list-sessions"
  Human interactive run with a custom read-only command.

.EXAMPLE
  .\ssh-server.ps1 -Password "<owner-supplied-for-this-session>" -Command "uptime"
  Non-interactive AI run. The owner must supply the password for that session.

.NOTES
  Server snapshot 2026-12-15 (verify live, do not trust blindly):
    - <game-server-hostname>, Arch Linux, LAN <classroom-lan-server-ip>, user <server-user> (wheel+docker)
    - KDE Plasma desktop with console autologin; sleep/suspend disabled
    - Luanti/VoxeLibre clone server in ~/luanti is STOPPED and autostart is
      DISABLED on purpose (make room; friend is working on a GMod server in
      ~/gmod-server). Do not start it unless the owner says to redo it.
    - Admin log: ~/SERVER-ADMIN-LOG.txt
    - Real Minecraft was never installed/launched. If asked to set up
      Minecraft, authentication must stay ON (paid copies only); do not
      configure cracked/offline-auth-bypass setups.
#>
[CmdletBinding()]
param(
    [string]$ComputerName = "<classroom-lan-server-ip>",
    [int]$Port = 22,
    [string]$UserName = "<server-user>",
    [string]$Command = "cat /etc/hostname; whoami; uptime",
    [string]$Password = "",
    [int]$TimeoutSeconds = 120
)

$ErrorActionPreference = "Stop"

# Session-only bypass so this script can run without changing machine policy.
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process -Force

# --- Ensure Posh-SSH is available -------------------------------------------
if (-not (Get-Module -ListAvailable -Name Posh-SSH)) {
    Write-Host "Posh-SSH not found - installing for current user..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    if (-not (Get-PackageProvider -Name NuGet -ErrorAction SilentlyContinue)) {
        Install-PackageProvider -Name NuGet -MinimumVersion 2.8.5.201 -Scope CurrentUser -Force | Out-Null
    }
    Set-PSRepository -Name PSGallery -InstallationPolicy Trusted
    Install-Module Posh-SSH -Scope CurrentUser -Force -AllowClobber
}
Import-Module Posh-SSH

# --- Resolve credential (never hardcoded) -----------------------------------
if ($Password) {
    Write-Warning "Password supplied as a parameter is visible to that process invocation. Prefer the secure prompt or SERVER_SSH_PASSWORD env var, and never save it in files."
    $secure = ConvertTo-SecureString $Password -AsPlainText -Force
} elseif ($env:SERVER_SSH_PASSWORD) {
    $secure = ConvertTo-SecureString $env:SERVER_SSH_PASSWORD -AsPlainText -Force
} else {
    $secure = Read-Host "Password for $UserName@$ComputerName" -AsSecureString
}
$cred = New-Object System.Management.Automation.PSCredential($UserName, $secure)

# --- Connect, run one command, disconnect -----------------------------------
$session = $null
try {
    $session = New-SSHSession -ComputerName $ComputerName -Port $Port -Credential $cred -AcceptKey -ConnectionTimeout 15
    if (-not $session.Connected) { throw "SSH session did not connect to $ComputerName" }

    $result = Invoke-SSHCommand -SessionId $session.SessionId -Command $Command -TimeOut $TimeoutSeconds

    if ($result.Output) { $result.Output }
    if ($result.Error) {
        Write-Host "---STDERR---" -ForegroundColor Yellow
        $result.Error
    }
    # Propagate the remote exit status when Posh-SSH reports a numeric one.
    if ($result.PSObject.Properties.Name -contains "ExitStatus" -and $result.ExitStatus -is [int]) {
        $exitCode = $result.ExitStatus
    } else {
        $exitCode = 0
    }
}
finally {
    if ($session) { Remove-SSHSession -SessionId $session.SessionId -ErrorAction SilentlyContinue | Out-Null }
}

if ($exitCode) { exit $exitCode }
