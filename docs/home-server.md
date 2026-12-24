# Home server: `pulse-home`

The "home production" server is an Ubuntu VM on a Windows 11 Pro laptop. It is up only when the laptop is on, not 24/7.

## Host (laptop)

| Item | Value |
|---|---|
| CPU | Intel i5-1335U, 10 cores / 12 threads |
| RAM | 32 GB |
| GPU | Intel Iris Xe (no CUDA, so Ollama runs on CPU) |
| Disk | 476 GB |

## VM

| Item | Value |
|---|---|
| Hypervisor | Hyper-V, Generation 2, Secure Boot template `MicrosoftUEFICertificateAuthority` |
| OS | Ubuntu Server 24.04.5 LTS |
| vCPU / RAM | 4 / 12 GB (dynamic memory off) |
| Disk | 60 GB virtual disk, LVM |
| Start action | Starts with the host |
| User | `deploy` (sudo) |

## Network

| Item | Value |
|---|---|
| Hyper-V switch | `pulse-nat` (Internal) with WinNAT |
| Host address / VM gateway | `<REDACTED-IP>` |
| VM address | `<REDACTED-IP>/24`, set in `/etc/netplan/60-static.yaml` |
| DNS | `1.1.1.1` |

The Default Switch was rejected because its address range can change after a restart.

## Access from WSL

`ssh pulse-home` (key login, entry in the WSL `~/.ssh/config`).

WSL and the VM are on different virtual networks, so the laptop must forward between them. The WSL adapter is recreated after a restart with forwarding disabled, so a logon task (`pulse-wsl-forwarding`) enables it. Register it once, as Administrator:

```powershell
.\scripts\register-wsl-forwarding.ps1
```

After `wsl --shutdown`, run the task again: `Start-ScheduledTask pulse-wsl-forwarding`.
