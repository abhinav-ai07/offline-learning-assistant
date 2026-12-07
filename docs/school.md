# School deployment

Start with [installation](installation.md). On a new host use [school.local.example.ini](../school.local.example.ini) as the template. Preserve any existing `school.local.ini`. The launcher rejects loopback school addresses. Use a reserved LAN address and restrict access to the school subnet.

At the configured HTTPS origin check `/api/health`. A school normally reports `device_workspace=false`. For distributed use, verify `school_exchange=true` after [issuing enrollments](distributed-devices.md). If it remains false, compare the active data directory with the database used for enrollment. Check for a previous registry backup before issuing replacements. An empty file cannot restore credentials.

FastAPI serves the built React dashboard and role-checked APIs from one origin. Storage opens the school SQLite database in WAL mode. The administrator portal manages accounts and class assignments. Teacher publishing stores lesson content centrally. Whisper and the configured local language model run on the host. The existing adaptive quiz runs one question at a time on the server. The downloaded library uses fixed questions from the same question bank so it can collect answers without inference at home.

## Windows school host

Prepare the existing Python environment, local model files and dashboard build using the repository setup instructions before disconnecting the internet. Reserve a stable LAN address for the computer in the router. Configure local DNS for a school hostname pointing to that address. Use an HTTPS certificate with that hostname in its subject alternative names and install its issuing CA as trusted on every tablet. Keep the private key on the host. Use the same hostname and port for installation, downloads and synchronization.

From the repository root, create an ignored file named `school.local.ini`. Replace these example values with the existing school data location, assigned DNS name and certificate paths. Use plain paths without quotation marks. The launcher checks for an existing database at `home/data/ila.sqlite3`. For a new installation only, provision the first administrator before enabling school mode.

```ini
[school]
home = C:\ILA\school-data
host = 0.0.0.0
port = 8765
hostname = ila.school.example
certificate = C:\ILA\tls\school-chain.pem
private_key = C:\ILA\tls\school-key.pem
```

```powershell
# First-time provisioning only. Use the same absolute home as the INI.
$env:ILA_HOME = 'C:\ILA\school-data'
$env:ILA_DATA_DIR = Join-Path $env:ILA_HOME 'data'
.\.venv\Scripts\ila.exe create-admin
```

```powershell
Push-Location dashboard
npm.cmd run build
Pop-Location
.\start.bat
```

Double-clicking the repository batch file uses these same settings. The host and devices must trust the issuing CA. The launcher checks readiness at the configured HTTPS hostname and opens that address. Stop it with Ctrl+C in its console. Without the school configuration file, the launcher retains the local development defaults. Keep this file in place on the school host.

Change the bind address and port as needed. Allow inbound TCP on that port only from the school subnet on the Windows private network. Leave Internet port forwarding disabled. Visit the HTTPS address at /admin/login to create classes, assign teachers and provision individual students. Teachers use /teacher/login and students use /student/login.

## Backup and recovery

Stop the server after synchronization. Copy the entire configured data directory (normally the data folder inside ILA_HOME), including the database, WAL files if present, recordings and supporting assets, to a dated access-controlled backup. Back up model files, configuration and TLS credentials separately. To recover, stop the service, preserve the damaged directory, restore the complete backup to the configured path, and restart at the original HTTPS origin. Verify a teacher login, lesson recording and student result on a spare host before relying on the backup. Work still pending on tablets exists only on those devices.

## Learning at home

Use a separate device or OS/browser profile per student and protect it with a device lock. While signed in, open a published lesson and choose **Download for home**. Wait for confirmation, then install the app from the browser menu. Downloaded lessons contains the saved notes, files, recording, quiz and doubts form. Re-download a lesson at school to replace its content. With the app open, it checks the school server every 15 seconds and when connectivity returns. Sign back in to the same student account if the school session expired. Clearing browser data removes downloaded lessons and unsynchronized submissions.

If both the project and profile contain a database, development startup also requires an explicit ILA_HOME. Check which installation the school uses before selecting it.
## Certificate and network commissioning

Replace the example DNS name, subnet, origin and paths below with the school values. On a prepared host check the existing deployment dependencies from the repository root.

```powershell
.\.venv\Scripts\python.exe -c "import ila, uvicorn, faster_whisper"
Get-Command node,npm.cmd
Get-NetConnectionProfile
Resolve-DnsName ila.school.example
```

Have school IT reserve the host address and map the name to it in LAN DNS. Request a PEM server certificate and intermediate chain from the school CA with a DNS SAN for that name. If devices will use an IP URL, include an IP SAN for the reserved address. Keep one canonical URL for installation and synchronization. Supply the matching PEM key readable by the launcher account. Restrict that file to the host's service account and authorized administrators. Obtain the issuing CA's public certificate through school IT and verify its fingerprint before enrollment.

On the Windows host, check the certificate and enroll the approved root for the account launching ILA. The commands assume the example file paths. Enroll the same CA on managed phones using the school's device management or certificate-trust settings.

```powershell
certutil -dump C:\ILA\tls\school-chain.pem
certutil -user -addstore Root C:\ILA\tls\school-root.cer
```

After confirming the LAN uses Windows' Private profile, run the following once in elevated PowerShell. Substitute the actual school subnet. This guide assumes TCP port 8765.

```powershell
New-NetFirewallRule -DisplayName 'ILA school HTTPS' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 -RemoteAddress 192.168.10.0/24 -Profile Private
```

Launch the repository's `start.bat`. Keep its console open. From another Windows client on the school Wi-Fi, verify DNS, TCP reachability and trusted HTTPS. The final command should return the health response without a certificate bypass. On phones, visit the identical URL and check installation, actual Wi-Fi loss, offline relaunch and synchronization. If TCP fails, check AP/client isolation, VLAN routing and the firewall profile.

```powershell
Resolve-DnsName ila.school.example
Test-NetConnection ila.school.example -Port 8765
Invoke-RestMethod https://ila.school.example:8765/api/health
```

## Copying and restoring a stopped installation

Wait for student devices to sync, stop the server with Ctrl+C and confirm its console reports shutdown. Use the configured home and an access-controlled backup volume. Copy to a new destination each time. The following example includes recordings, published exports and any SQLite sidecars.

```powershell
$schoolHome = 'C:\ILA\school-data'
$backup = Join-Path 'E:\ILA-backups' (Get-Date -Format 'yyyyMMdd-HHmmss')
New-Item -ItemType Directory -Path $backup -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath (Join-Path $schoolHome 'data') -Destination $backup -Recurse -ErrorAction Stop
```

For a restore drill, use an unused recovery home on a spare host. Point its local school INI at that home and provision access to the approved models, private key and certificate separately. Keep the original school data intact. Use an isolated network for the drill to avoid diverting live clients.

```powershell
$recoveryHome = 'C:\ILA\restore-drill'
New-Item -ItemType Directory -Path $recoveryHome -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath (Join-Path $backup 'data') -Destination $recoveryHome -Recurse -ErrorAction Stop
```

Start the recovered host and verify login, class assignments, a published recording and a saved quiz result before sign-off.
