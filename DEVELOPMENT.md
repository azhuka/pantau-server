# Panduan Arsitektur, Spesifikasi Sistem & Referensi A–Z: Pantau Server

Dokumen ini adalah **rujukan arsitektur utama, spesifikasi fungsional, dan peta alur kerja menyeluruh** untuk **Pantau Server** (`/home/bos/pantau-server`) pada baseline **`v0.5.80`**. Dokumen ini disusun sebagai sumber kebenaran tunggal (*single source of truth*) bagi pengembang maupun penyusun **Buku Panduan Pengguna (*User Manual*)** resmi.

> [!NOTE]
> Berkas ini berbeda fungsi dengan `README.md` (panduan instalasi & penggunaan cepat), `WORKFLOW_RULES.md` (ringkasan cepat aturan, parameter, dan batasan operasional), dan `GEMINI.md` / `AGENTS.md` (tata kelola aturan asisten AI). Dokumen ini berfokus pada **definisi sistem, arsitektur, relasi antar-modul, alur kerja makro dan mikro, standar UI/tombol, matriks parameter, serta fungsi setiap halaman, tab, modal, dan tombol** sesuai implementasi aktual di kode.

---

## Daftar Isi

1. [Identitas, Filosofi & Prinsip Arsitektur](#1-identitas-filosofi--prinsip-arsitektur)
2. [Arsitektur Perangkat Lunak & Agen Klien](#2-arsitektur-perangkat-lunak--agen-klien)
3. [Glosarium & Definisi Baku Sistem](#3-glosarium--definisi-baku-sistem)
4. [Model Kontrol Akses (RBAC) & Keamanan](#4-model-kontrol-akses-rbac--keamanan)
5. [Alur Kerja Makro & Peta Relasi Antar-Fitur](#5-alur-kerja-makro--peta-relasi-antar-fitur)
6. [Katalog Halaman, Modal, Fitur & Alur Kerja Mikro (A–Z)](#6-katalog-halaman-modal-fitur--alur-kerja-mikro-az)
   - [6.1 Gerbang Autentikasi, Shell Global & Navigasi](#61-gerbang-autentikasi-shell-global--navigasi)
   - [6.2 Dasbor Pemantauan Makro (`DashboardView`)](#62-dasbor-pemantauan-makro-dashboardview)
   - [6.3 Inventaris Aset (`AssetTableView`)](#63-inventaris-aset-assettableview)
   - [6.4 Pusat Insiden, Triase, Smart Auto-Fix & AI Advisor (`IncidentView`)](#64-pusat-insiden-triase-smart-auto-fix--ai-advisor-incidentview)
   - [6.5 Server Details Workspace (`ServerWorkspaceModal` — 12 Sub-Tab)](#65-server-details-workspace-serverworkspacemodal--12-sub-tab)
   - [6.6 Web Terminal & Remote File Manager](#66-web-terminal--remote-file-manager)
   - [6.7 Trusted SSH Sources & Aturan Severity SSH](#67-trusted-ssh-sources--aturan-severity-ssh)
   - [6.8 Operator Message Box & Notification Popups](#68-operator-message-box--notification-popups)
   - [6.9 Audit Trail (`AuditView`)](#69-audit-trail-auditview)
   - [6.10 Settings, RBAC & Master Control (`SettingsView`)](#610-settings-rbac--master-control-settingsview)
7. [Referensi Standar Kontrol Jendela, Modal, Paginasi, Tombol & Parameter Sistem](#7-referensi-standar-kontrol-jendela-modal-paginasi-tombol--parameter-sistem)
   - [7.1 Perilaku Kontrol Jendela & Modal (`useModalEsc`)](#71-perilaku-kontrol-jendela--modal-usemodalesc)
   - [7.2 Paginasi (`NocTablePagination.vue`) & Filtering (`NocFilterPanel.vue`)](#72-paginasi-noctablepaginationvue--filtering-nocfilterpanelvue)
   - [7.3 Standar 4-Tier Tombol, Aksi Tabel, Status Nonaktif & Tooltip](#73-standar-4-tier-tombol-aksi-tabel-status-nonaktif--tooltip)
   - [7.4 Matriks Parameter, Ambang Batas, Guardrail, Auto-Fix, OTA & Retensi](#74-matriks-parameter-ambang-batas-guardrail-auto-fix-ota--retensi)
   - [7.5 Spesifikasi Taksonomi Insiden, Severity & Notice (Living Document)](#75-spesifikasi-taksonomi-insiden-severity--notice-living-document)
8. [Standar Versi SemVer & Peta Jalan Fase Pengembangan](#8-standar-versi-semver--peta-jalan-fase-pengembangan)
9. [Catatan Perubahan (Changelog)](#catatan-perubahan-changelog)

---

## 1. Identitas, Filosofi & Prinsip Arsitektur

### 1.1 Definisi Sistem
**Pantau Server** adalah platform kendali operasional NOC (*Network Operations Center Control Plane*) berbasis *self-hosted* yang memantau ketersediaan, performa, integritas, dan keamanan infrastruktur Linux multi-node serta perangkat jaringan/endpoint secara *real-time* langsung dari data fisik kernel (`/proc`, `/sys`, `systemd`, soket jaringan).

### 1.2 Empat Pilar Rekayasa
1. **Pengendalian di Atas Sekadar Pengamatan (*Control Over Mere Monitoring*):** Operator tidak hanya melihat grafik metrik, tetapi dapat langsung melakukan investigasi dan tindakan mitigasi (kontrol service, terminasi proses, aturan firewall, pemutusan sesi SSH, Web Terminal PTY, dan Remote File Manager) dari satu pusat kendali.
2. **Kemandirian *Self-Hosted*:** Seluruh telemetri, basis data relasional (`pantau_db`), dan eksekusi kontrol berjalan di infrastruktur milik sendiri tanpa ketergantungan SaaS pihak ketiga.
3. **Kejujuran Data Fisik:** Setiap angka, status, log, dan insiden berasal langsung dari pengukuran fisik kernel Linux, hasil probe jaringan nyata, atau polling SNMP perangkat—tanpa data simulasi.
4. **Navigasi Tanpa Disrupsi (*Zero-Disruption Workspace*):** Inspeksi mendalam per host dibuka melalui jendela mengambang (*Floating Workspace Modal*) yang dapat diminimalkan ke rak bawah (*Shelf Tray*), sehingga operator dapat berpindah konteks tanpa memutus sesi terminal atau kehilangan posisi scroll.

---

## 2. Arsitektur Perangkat Lunak & Agen Klien

### 2.1 Lapisan Aplikasi (`server/` & `frontend/`)
```
┌─────────────────────────────────────────────────────────────────────────────┐
│                   PRESENTATION LAYER (Vue 3 SPA + Pinia + Vite)             │
│  App.vue • Navbar • Dashboard • Incidents • Assets • Audit • Settings       │
│  ServerWorkspaceModal (12 Sub-Tabs) • Web Terminal • Remote File Manager    │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ REST API (JSON) / WebSocket (PTY)
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                    TRANSPORT LAYER (FastAPI Routers - Thin)                 │
│  auth • servers • problems • probes • network_devices • files • terminal    │
│  trusted_ssh • messages • maintenance • reports • audit • settings          │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ DTOs / Business Calls
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                    BUSINESS DOMAIN & SERVICE LAYER (`services/`)            │
│  problem_service • auto_fix_service • ai_advisor_service • probe_service    │
│  trusted_ssh_service • operator_message_service • telemetry_service • RBAC  │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ SQLAlchemy 2.0 (Atomic Transactions)
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                  DATA PERSISTENCE LAYER (MySQL / MariaDB InnoDB)            │
│  pantau_db (servers, server_problems, system_snapshots, metrics, users...)  │
└─────────────────────────────────────────────────────────────────────────────┘
```
- **Frontend (`frontend/src/`):** Vue 3 SPA dengan `vue-router`, `pinia` (`stores/controlPlane.ts`), Tailwind CSS v4 (token tema semantik di `style.css`), `xterm.js` + `xterm-addon-fit`, dan kamus `i18n`. Seluruh kontrol dropdown di aplikasi distandarkan menggunakan komponen kustom **`NocSelect.vue`** (*Teleported* ke `body`, dukungan tema gelap penuh, `Escape`/`Tab`/panah keyboard yang melewati opsi nonaktif) — tanpa elemen `<select>` bawaan browser (dijaga oleh `tools/quality_gate.py`). Aset produksi dikompilasi ke `frontend/dist/` dan disajikan langsung oleh FastAPI sebagai satu kesatuan daemon.
- **Backend (`server/`):** FastAPI dengan pemisahan ketat antara `routers/` (validasi Pydantic, sesi DB, HTTP status) dan `services/` (logika bisnis, triase, kueri SQL). Setiap koneksi pool SQLAlchemy mengeksekusi `SET time_zone = '+00:00'` agar `NOW()`/`func.now()`/`onupdate` selalu selaras UTC dengan `utcnow()` Python.
- **Retensi Otomatis (`run_retention_prune`):** Berjalan berkala setiap jam di `main.py` untuk melakukan agregasi `sys_snapshots_hourly` (hingga 168 jam per siklus beserta pengisian `disk_max_pct` dari snapshot terbaru per jam), menandai command `executing > 10 menit` menjadi `failed` (dan sesi `SHELL` idle >2 jam & umur >6 jam menjadi timeout), serta memangkas `audit_logs` (365 hari), `commands` (180 hari), `log_requests` (30 hari), `resolved_problems` (30 hari; 7 hari untuk resolusi otomatis cepat sambil melindungi ignore `permanent`/aktif), `metrics` (7 hari), serta `sys_snapshots`, `probe_logs`, `network_metrics` (berbasis `recorded_at`), dan `fim_events`.

### 2.2 Spesifikasi Agen Klien (`agent-go/` / `pantau-agent`)
- **Single Static Binary (Zero Runtime Dependencies):** Dikompilasi dari sumber Go (`agent-go/cmd/pantau-agent` dan `agent-go/internal/*`) menggunakan `CGO_ENABLED=0` menjadi satu biner statis mandiri di `/opt/pantau/agent/pantau-agent` tanpa ketergantungan runtime eksternal di host target. Dipasang via skrip instalasi satu baris (`GET /install`, termasuk deteksi API key invalid `401` dan fallback interaktif `/dev/tty`). Konfigurasi dibaca dari `/etc/pantau/config.json` (atau `config.json` lokal) dan variabel lingkungan (`MONITOR_SERVER_URL`, `MONITOR_API_KEY`, `MONITOR_INTERVAL`).
- **Siklus Telemetri Utama:** Berjalan tiap **`5 detik`** (minimal 5 detik) untuk mengirim payload ke `POST /api/report` (dengan header `X-Agent-Runtime: go`) berisi metrik CPU/RAM/Swap/Disk/Network, status unit `systemd` (batas ingest 500 layanan; penandaan `down` otomatis dilewati bila terpotong), daftar proses, soket/port terbuka, aturan firewall, akun & sesi SSH aktif, event keamanan (jendela geser 15 menit), cron/timers, sertifikat SSL, FIM (cache 60 detik; batas ingest 1.000 jalur dengan guard *truncation*), dan event kernel. Daftar paket (`dpkg`/`apt`) diperbarui saat startup, saat mtime database paket berubah, atau tiap siklus ke-6.
- **Worker Goroutine Paralel:**
  1. **Command Worker:** Polling `/api/commands` setiap `1 detik` untuk mengeksekusi aksi RPC (service, firewall, process, user/session, cron, SSL, FIM, disk cleanup, storage analysis, power control, OTA) lalu memicu laporan ulang 300ms kemudian.
  2. **Log Worker:** Polling `/api/logs/pending` setiap `1 detik` (hingga 5 permintaan per siklus) untuk streaming log sistem maupun progres `APT_UPDATE`/`APT_UPGRADE`/`APT_FIX`.
  3. **Control WebSocket Worker (`internal/controlws` -> `/api/agent/control/ws`):** Satu koneksi WebSocket persisten terautentikasi (`X-Api-Key`, batas baca 16 MiB, *heartbeat* 20 detik, *reconnect* *exponential backoff* 1s–30s) yang me-multiplex operasi **File Manager** (`file_req`/`file_res`, memblokir akses ke `/usr/local/sbin/pantau-*` dan `/etc/pantau/*`) dan sesi **Terminal PTY** interaktif (`term_open`/`term_stdin`/`term_stdout`/`term_close`, `/usr/local/sbin/pantau-shell` atau `/bin/bash -i`, lengkap dengan deteksi proses aktif `TIOCGPGRP`). Endpoint *long-polling* lama (`/api/agent/file-requests` dan `/api/agent/terminal-requests`) dipertahankan sebagai *fallback* sementara bagi agen pra-OTA.
- **Keamanan Eksekusi Non-Root:** Agen berjalan sebagai user `pantau` menggunakan `sudo -n` dengan aturan `/etc/sudoers.d/pantau-agent` (`Defaults:pantau !requiretty, !syslog, !pam_session` untuk meredam spam log sudo rutin) dan memanggil wrapper root khusus di `/usr/local/sbin/pantau-{restart,firewall,file,user,cron,ssl,host,apt,history,shell}`.
- **Mekanisme Auto-Update OTA Biner Go:** Jika versi agen di server lebih baru dan agen melapor dengan header `X-Agent-Runtime: go`, backend mengantrekan perintah `update_agent` (timeout otomatis jika `executing > 2 menit` dihitung sejak waktu mulai eksekusi `COALESCE(executed_at, created_at)`). Agen mengunduh biner baru dari `GET /api/agent/binary`, memverifikasi hash SHA-256 dari `GET /api/agent/binary/sha256`, memvalidasi ELF magic/`e_machine`, melakukan `fsync` + *atomic rename* di `/opt/pantau/agent/pantau-agent`, me-rebaseline `/etc/systemd/system` di FIM, lalu menjadwalkan restart `agent_pantau.service` setelah jeda minimal 4 detik.

---

## 3. Glosarium & Definisi Baku Sistem

| Istilah | Definisi Operasional di Pantau Server |
| :--- | :--- |
| **Assets** | Seluruh entitas infrastruktur terdaftar dalam konteks inventaris, pengelompokan, dan otorisasi cakupan akses—mencakup **Servers (Host Linux)**, **Endpoints & Network (HTTP/ICMP/TCP)**, dan **Network Devices (SNMP)**. |
| **Host** | Mesin atau server Linux fisik/virtual yang menjalankan `pantau-agent` dalam konteks telemetri kernel, layanan `systemd`, proses, firewall, sesi SSH, aksi daya, dan insiden host. |
| **Endpoint** | Target layanan atau jaringan eksternal/internal yang dipantau secara sintetik melalui protokol **HTTP/HTTPS**, **ICMP Ping**, atau **TCP Port** (dapat berdiri sendiri atau tertaut ke suatu Host induk). |
| **Network Device** | Perangkat jaringan (router, switch, gateway) yang dipantau secara pasif melalui protokol **SNMP** (`v2c` / `v3`), termasuk metrik CPU, memori, antarmuka WAN, dan ping gateway ISP. |
| **Alat (`Tools`)** | Fitur spesifik yang digunakan operator untuk tugas pemantauan mendalam dan investigasi: (1) **Investigasi & Diagnostik Host** di *Host Workspace* (`Performance`, `Host Incidents`, `Services`, `Listening Ports`, `Process Manager`, `Firewall Rules`, `Users & SSH Sessions`, `Cron Jobs`, `FIM`, `OS Packages/APT`, `SSL/TLS Monitor`, `System Logs`, `Storage Analysis`, `Server Full Report`), (2) **Akses Langsung & Intervensi** (`Web Terminal`, `Remote File Manager`, `Maintenance Mode`, `Host Power Control`), (3) **Pemantauan Jaringan & Sintetik** (`Endpoint & Network Probing`, `Network Device SNMP Monitor`), dan (4) **Analisis & Mitigasi Cerdas** (`AI Advisor`, `Smart Auto-Fix`, `Early Warnings`). Tidak mencakup tampilan makro pasif (*Dashboard*), daftar inventaris (*Assets Inventory*), catatan kepatuhan (*Audit Trail*), maupun administrasi akun (*Settings & RBAC*). Istilah `Alat` digunakan dalam diskusi Bahasa Indonesia, sedangkan padanan UI/API Bahasa Inggris adalah `Tools` / `Tool`. |
| **3-Card KPI Summary** | Tiga kartu ringkasan situasi utama di bagian atas Dasbor (`DashboardKpiBanner.vue`): (1) **Total Assets** (jumlah host terdaftar + hitungan `UP` / `DOWN`), (2) **Active Incidents** (total insiden aktif + 5 kotak rincian status `Danger`, `Critical`, `Warning`, `Info`, `Ignored`), dan (3) **System Clock** (hari, tanggal, dan jam presisi WITA beserta tooltip UTC). |
| **Environment** | Klasifikasi kekritisan aset yang menentukan batas eskalasi keparahan insiden. Sistem memiliki **3 Environment** resmi: **`Production (Crucial / Core)`** (`tier=1`, eskalasi penuh hingga `Danger`), **`Production (Standard / Supporting)`** (`tier=3`, offline maksimal `Critical`, tidak pernah ke `Danger`), dan **`Non-Production (Staging / Test)`** (`tier=2`, seluruh gangguan dibatasi maksimal `Warning`). |
| **Severity (4 Tingkat)** | Tingkat keparahan insiden terstandar: **`Info`** (biru, informasi non-ancaman), **`Warning`** (kuning amber, potensi gangguan), **`Critical`** (oranye, layanan inti terganggu atau host Production Standard offline), dan **`Danger`** (merah crimson, host Production Crucial offline >180s, disk read-only, kernel panic, atau pelanggaran keamanan SSH berat). |
| **Incident / Active Incidents** | Tiket gangguan atau anomali fisik terukur (`server_problems`) yang sedang berlangsung (`is_active = 1`). |
| **Resolved Incidents** | Arsip riwayat insiden yang telah selesai/pulih baik secara otomatis (*auto-resolved* oleh pemulihan fisik) maupun melalui tindakan operator. |
| **Early Warnings (Potential Risks)** | Peringatan dini atas gejala risiko (sebelum memicu insiden penuh) yang tampil di panel *Early Warnings* pada halaman Incidents serta disinkronkan ke *Operator Message Box* (dapat di-*dismiss* selama 24 jam). |
| **Acknowledge** | Penandaan oleh operator bahwa sebuah insiden aktif sedang dalam proses investigasi/penanganan (`acknowledged_by`, `acknowledged_at`). |
| **Ignore Incident / Cancel Ignore** | Pembisuan sementara notifikasi insiden aktif berdasarkan durasi (`2 Jam`, `24 Jam`, `7 Hari`, `30 Hari`, `Permanen` / `Hingga Pulih`) disertai alasan yang tercatat di Audit Trail. Sistem otomatis mengaktifkan kembali insiden saat masa abaian berakhir. |
| **Trusted SSH Sources & Approve SSH** | Daftar aturan sumber SSH yang diizinkan (berbasis IP tunggal, CIDR, atau hostname; per-host atau global; cakupan **`This Session`**, **`Temporary`**, atau **`Permanent`**) untuk mencegah sesi SSH resmi operator memicu alarm insiden. |
| **Step-up Lease** | Mekanisme otorisasi ulang (sandi akun + TOTP 2FA bila aktif) berbatas waktu (`15` / `30` / `60` menit) sebelum operator diizinkan mengakses **Web Terminal** atau **Remote File Manager**. |
| **Smart Auto-Fix** | Mesin mitigasi otomatis deterministik berbasis aturan dan *circuit breaker* (4 playbook: `service_down`, `failed_logins`, `disk_usage`, `agent_outdated`) yang berjalan tanpa campur tangan AI/LLM eksternal. |
| **AI Advisor** | Asisten analisis **100% baca-saja (*Read-Only*)** berbasis LLM (Gemini, OpenAI-Compatible, atau Ollama) yang membantu menganalisis akar masalah, dampak, dan saran langkah perbaikan tanpa jalur eksekusi perintah ke host. |
| **Operator Message Box** | Kotak pesan terpusat di navbar dan pop-up notifikasi kanan atas yang menyinkronkan *Early Warnings* dan insiden `Critical`/`Danger` secara otomatis. |
| **Maintenance Mode** | Jendela pemeliharaan terjadwal atau manual pada suatu Host yang meredam pembukaan alarm insiden baru pada Host tersebut maupun Endpoint yang tertaut padanya. |
| **Proxmox HA** | Penanda (`is_proxmox_ha = 1`) untuk host yang dikelola klaster *High Availability* Proxmox; melindungi host dari perintah `Power OFF` melalui antarmuka maupun API agar tidak memicu migrasi/konflik klaster mendadak. |
| **MTTR** | *Mean Time to Resolve* — rata-rata durasi waktu pemulihan insiden dari saat terpicu hingga tertutup. |
| **FIM** | *File Integrity Monitoring* — pemantauan perubahan checksum SHA-256 pada berkas/direktori kritis Linux (`/etc/sudoers`, `/etc/passwd`, `/etc/shadow`, `/etc/ssh/sshd_config`, `/root/.ssh/authorized_keys`, `/etc/systemd/system`, `/etc/crontab`, serta path kustom dengan dukungan pola pengecualian). |
| **Self-Action Suppression** | Mekanisme peredaman otomatis agar aktivitas internal Pantau Server (OTA `update_agent`, `restart_agent`, jendela restart service terotorisasi, dan pemeliharaan wrapper/FIM) tidak memicu insiden palsu (*false-positive*). |

---

## 4. Model Kontrol Akses (RBAC) & Keamanan

### 4.1 Tiga Peran Pengguna (`server/security_auth.py`)
```mermaid
flowchart TD
    MA["Master Admin (master_admin)"] -->|"Kelola User & Delegasikan 16 Izin"| OP["Operator (operator)"]
    MA -->|"Kelola Akun"| VW["Viewer (viewer)"]
    OP -.->|"Kelola Viewer (jika can_manage_viewers)"| VW
    OP -.->|"Zero-Knowledge: Tidak Melihat Master Admin"| MA
    VW -.->|"Pure Read-Only: Terisolasi Penuh"| OP
```
1. **Master Administrator (`master_admin` / `master-admin`):** Otoritas penuh setara *root* sistem (seluruh 16 izin aktif, akses global semua aset, akses eksklusif ke *Master Control*, pengaturan AI Advisor, `OPTIMIZE TABLE`, dan edit matriks izin Operator). Akun ini tidak dapat dihapus, dinonaktifkan, atau diubah perannya.
   - **Prinsip *Zero-Knowledge Master Admin*:** Disembunyikan dari kartu statistik dan tabel `GET /api/users` saat diakses non-master; manipulasi ID Master Admin oleh non-master dibalas netral `404 Not Found`; dan pada Audit Trail, aktivitas Master Admin disamarkan sebagai `"System"` bagi Operator.
2. **Operator (`operator`):** Staf operasional NOC/SRE dengan wewenang yang didelegasikan melalui **16 izin granular** serta cakupan aset (`allowed_server_ids = None` untuk akses global, daftar ID server spesifik untuk akses terbatas yang divalidasi oleh `check_server_access()`, serta `[]` atau JSON rusak bersifat *fail-closed* / nol akses).
   - Varian `operator_utama` mewarisi seluruh 16 izin secara global.
   - Operator dengan `can_manage_users` dapat mengelola sesama Operator dan Viewer (otomatis mencakup `can_manage_viewers`), tetapi hanya `master_admin` yang dapat mengubah matriks `permissions` Operator. Operator tidak dapat menghapus, menonaktifkan, atau mengubah peran dirinya sendiri.
3. **Viewer (`viewer` / `guest`):** Pengawas atau auditor eksternal dengan akses observasi murni (*read-only*). Seluruh kontrol mutasi, terminal, file manager, Auto-Fix, AI Advisor, dan persetujuan SSH disembunyikan di UI dan ditolak backend. Viewer tidak dapat mengubah username, sandi, maupun 2FA miliknya sendiri (*no self-edit*).

### 4.2 Matriks 16 Izin Granular Operator
| Kunci Izin | Label Sistem | Cakupan Wewenang |
| :--- | :--- | :--- |
| `can_terminal` | Web Shell Terminal | Membuka sesi PTY interaktif `/bin/bash` melalui WebSocket terminal |
| `can_file_manager` | Web File Manager | Menjelajah, mengunggah, mengunduh, menyunting, dan mengelola berkas host |
| `can_services` | Systemd Service Control | Menjalankan `start`, `stop`, `restart`, `reload`, `enable`, `disable` unit systemd |
| `can_processes` | Process Manager | Mengirim sinyal `SIGTERM`, `SIGKILL`, `SIGSTOP`, `SIGCONT` ke PID |
| `can_firewall` | Firewall Control (UFW) | Mengaktifkan/menonaktifkan UFW, menambah/menghapus aturan port, blokir/buka IP |
| `can_users_sys` | Host System User Management | Menambah, mengunci, membuka, menghapus akun OS Linux & memutus sesi SSH aktif |
| `can_cron` | Cron Jobs (Scheduled Tasks) | Menambah, menjeda/mengaktifkan, menjalankan instan, dan menghapus cron job |
| `can_ssl` | SSL/TLS Certificate Monitoring | Menambah dan menghapus path pemantauan sertifikat SSL/TLS lokal |
| `can_server_control` | Host Power Control | Menjalankan aksi `Reboot` dan `Power OFF` (tunduk pada proteksi Proxmox HA) |
| `can_apt` | OS Package Management (APT) | Menjalankan `Update OS`, `Upgrade OS`, upgrade paket satuan, dan clear cache |
| `can_ota` | Agent OTA Update | Memicu pembaruan agen *Over-The-Air* secara manual |
| `can_manage_servers` | Asset Management | Menambah/mengedit/menghapus host, Maintenance Mode, Ignore insiden, dan Trusted SSH |
| `can_audit` | Audit Trail Access | Membuka halaman Audit Trail dan mengekspor log aktivitas |
| `can_manage_users` | User & RBAC Administration | Mengelola akun Operator dan Viewer (kecuali mengubah matriks izin Operator) |
| `can_manage_viewers` | Viewer Account Management | Membuat dan mengelola khusus akun bertipe Viewer |
| `can_probing` | Endpoint & Network Probing | Menambah, menyunting, menguji, menjeda, dan menghapus target probe/SNMP |

### 4.3 Kebijakan Kata Sandi & Autentikasi 2FA
- **Kata Sandi (NIST SP 800-63B):** Panjang 12–128 karakter, wajib kombinasi huruf besar, huruf kecil, angka, dan karakter spesial, serta diperiksa terhadap daftar blokir kata sandi umum.
- **2FA (RFC 6238 TOTP):** Kode 6 digit berbasis waktu (30 detik) dilengkapi 8 kode pemulihan (*recovery codes*) sekali pakai yang disimpan dalam bentuk hash SHA-256, serta token pra-autentikasi HMAC-SHA256 berbatas waktu 300 detik saat login.

---

## 5. Alur Kerja Makro & Peta Relasi Antar-Fitur

### 5.1 Alur Kerja Makro End-to-End (Dari Kernel hingga Resolusi)
```mermaid
flowchart LR
    A["1. Agent Telemetry<br/>(tiap 5 detik)"] --> B["2. Evaluasi & Triase<br/>(problem_service.py)"]
    B --> C["3. Tiket Insiden &<br/>Early Warnings"]
    C --> D["4a. Operator Message Box<br/>& Pop-up Notifikasi"]
    C --> E["4b. Smart Auto-Fix<br/>(Deterministik + Circuit Breaker)"]
    C --> F["4c. AI Advisor<br/>(Read-Only Analysis)"]
    D --> G["5. Investigasi & Mitigasi<br/>(IncidentView / WorkspaceModal)"]
    F --> G
    G --> H["6. Pemulihan Fisik &<br/>Auto-Close + MTTR + AuditLog"]
    E --> H
```
1. **Pengumpulan Telemetri:** `pantau-agent` (`agent-go/`) mengirim snapshot kernel ke `POST /api/report` tiap 5 detik. Untuk endpoint eksternal dan perangkat jaringan, backend menjalankan penjadwal `probe_service.py` dan `snmp_service.py`.
2. **Evaluasi & Triase Cerdas:** `problem_service.py` menerapkan *anti-flapping hysteresis* (3 snapshot beruntun untuk CPU/RAM/Swap dan Disk I/O latency), aturan 3 *Environment*, pengecualian *Trusted SSH Sources*, peredaman *Maintenance Mode*, dan *Self-Action Suppression*. Jika host diam $\ge 60$ detik, sistem melakukan probe cepat TCP/22 + ICMP (maksimal tiap 30 detik) untuk membedakan **`Agent Down`** (TCP/22 merespon), **`SSH Unreachable`** (hanya ICMP merespon), dan **`Server Offline`** (keduanya gagal).
3. **Sinkronisasi Notifikasi & Respon Otomatis:** Insiden berstatus `Critical`/`Danger` dan *Early Warnings* otomatis disinkronkan oleh `operator_message_service.py` ke kotak pesan dan pop-up operator. Secara paralel, jika `auto_fix_enabled` aktif pada host dan mode kebijakan disetel `auto`, `auto_fix_service.py` mengeksekusi playbook yang aman.
4. **Investigasi, Mitigasi & Penutupan Atomik:** Operator meninjau insiden melalui `DashboardView` atau `IncidentView`, menggunakan `AI Advisor` (jika perlu), lalu membuka `ServerWorkspaceModal` (atau Terminal / File Manager) untuk mitigasi. Begitu agen melaporkan kondisi fisik kembali normal, tiket tertutup otomatis dengan `resolved_note` terukur, memperbarui statistik MTTR, dan mencatat riwayat ke `AuditLog`.

### 5.2 Peta Relasi Antar-Halaman & Modal
- **Dari `DashboardView`:**
  - Klik Kartu 1 (`Total Assets`) → berpindah ke halaman `Assets`.
  - Klik salah satu dari 5 kotak di Kartu 2 (`Active Incidents`) → membuka **`SevDetailModal`**.
  - Klik baris/kartu server → membuka **`ServerWorkspaceModal`** pada tab `Performance` (`overview`).
  - Klik baris insiden atau `Full History` → membuka **`ProblemDetailModal`** atau berpindah ke halaman `Incidents`.
- **Dari `AssetTableView`:**
  - Tab `Servers` → membuka **`ServerWorkspaceModal`**, **`AddHostModal`**, **`EditHostModal`**, **`EditNoteModal`**, **`InjectKeyModal`**, **`DeleteHostModal`**, atau **`ReportPreviewModal`**.
  - Tab `Endpoints & Network` → membuka **`EndpointFormModal`** atau **`EndpointHistoryModal`**.
  - Tab `Network Devices` → membuka **`NetworkDeviceFormModal`** atau **`NetworkDeviceDetailModal`**.
- **Dari `IncidentView` & `ProblemDetailModal`:**
  - Klik baris insiden → membuka **`ProblemDetailModal`** (menampilkan hasil analisis AI otomatis yang tersimpan di basis data sebagai isi default `Root Cause`, `Impact`, dan `Solution`, dengan fallback otomatis ke aturan bawaan + **`ProblemAiAnalysisPanel`** untuk `Re-analyze` & `Ask AI`), yang dapat melompat langsung ke **`ServerWorkspaceModal`** (pada tab sesuai jenis insiden), **`EndpointHistoryModal`**, **`IgnoreProblemModal`**, atau **`ApproveSshModal`**.
  - Klik baris *Early Warnings* → membuka **`ServerWorkspaceModal`** pada `workspace_tab` terkait.
  - Panel **`AiSummaryBanner`** otomatis tampil di bagian atas `IncidentView` (ringkasan lintas aset terkini), dan tombol **`AI Analysis`** di header membuka **`AiAdvisoryModal`**.
- **Dari `MessageBoxModal`:**
  - Klik `Open` pada pesan yang diperluas → mengarahkan langsung ke **`ServerWorkspaceModal`** (pada tab terkait), halaman `Assets` (tab Endpoints/Network Devices), atau halaman `Incidents`.

---

## 6. Katalog Halaman, Modal, Fitur & Alur Kerja Mikro (A–Z)

### 6.1 Gerbang Autentikasi, Shell Global & Navigasi
- **Login (`LoginModal.vue`):**
  - *Langkah 1 (Credentials):* Masukkan `Username` dan `Password`, klik `Sign In` (`POST /api/auth/login`).
  - *Langkah 2 (2FA — bila aktif):* Masukkan kode 6 digit Authenticator atau *Recovery Code*, klik `Verify & Sign In` (`POST /api/auth/login-2fa`), atau klik `Back to sign in` untuk kembali.
- **Navbar (`Navbar.vue`) & Pintasan Keyboard (`App.vue`):**
  - **Menu Utama:** `Dashboard` (hotkey `1`), `Incidents` (`2`), `Asset Inventory` (`3`), `Audit Trail` (`4`, butuh izin `can_audit` / Master Admin), dan `Settings` (`5`, butuh `can_manage_users` / `can_manage_viewers` / Master Admin). Pintasan angka nonaktif saat fokus berada di kolom input atau saat Workspace terbuka penuh.
  - **Kontrol Kanan Navbar:** Indikator `LIVE`, tombol **Message Box** (`Mail` + lencana jumlah belum dibaca), tombol **Fullscreen** NOC Wallboard (tampil khusus saat berada di halaman `Dashboard`), dan **User Menu** (`NavbarUserMenu.vue`: `UI Settings` dan `Sign Out`).
  - **Global Danger Banner:** Muncul di bawah navbar saat ada insiden `Danger` aktif; klik banner langsung membuka halaman `Incidents`.
- **Theme Customizer (`ThemeCustomizerModal.vue`):**
  - Mengubah dan menyimpan ke `localStorage`: **Color Theme** (`Dark`, `Obsidian OLED`, `Deep Space`, `Light Mode`), **Accent Color** (`Cyan`, `Indigo`, `Emerald`, `Violet`, `Amber`), dan **Table Density** (`Compact`, `Comfortable`), disertai tombol `Reset Defaults` dan `Done`.

### 6.2 Dasbor Pemantauan Makro (`DashboardView.vue`)
Halaman pasif tanpa paginasi dan tanpa tombol mutasi:
1. **Banner KPI 3-Kartu (`DashboardKpiBanner.vue`):**
   - **Kartu 1 (`TOTAL ASSETS`):** Total host, badge `UP`, badge `DOWN`. Klik mengarah ke `Assets`.
   - **Kartu 2 (`ACTIVE INCIDENTS`):** Total insiden aktif (tidak termasuk yang di-ignore) + 5 kotak klik (`Danger`, `Critical`, `Warning`, `Info`, `Ignored`) yang membuka **`SevDetailModal.vue`** (menampilkan daftar insiden sesuai tingkat keparahan dengan aksi `Diagnose`, `Acknowledge`, `Ignore`/`Cancel Ignore`).
   - **Kartu 3 (`SYSTEM CLOCK · WITA`):** Jam digital `Asia/Makassar` + tooltip UTC.
2. **Panel Insiden Aktif (`DashboardIncidentsPanel.vue`):** Menampilkan daftar ringkas insiden aktif (`Time`, `Host`, `Severity`, `Incident Description`, `Duration`) dan tombol `Full History` ke `Incidents`. Klik baris membuka `ProblemDetailModal`.
3. **Status & Performance (`DashboardAssetsToolbar.vue`, `DashboardAssetsTable.vue`, `DashboardAssetGrid.vue`):**
   - Toolbar: Toggle tampilan **`Table` / `Grid`**, toggle kepadatan **`Compact` / `Standard`** (mode Table), filter **Group** (`All Groups`, grup terdaftar, `Ungrouped`), kotak **Search**, dan tombol `Reset`.
   - Mode **Table**: Kolom sortable (`Host`, `Uptime`, `CPU (%)`, `RAM (%)`, `Storage (%)`, `Incidents`) + `Status`, `Environment`, `Platform / IP` (dengan tombol salin IP inline), dan `Services` (`up/total`).
   - Mode **Grid**: Kartu 4 kolom menampilkan CPU bar, RAM bar, daftar **`Linked Endpoints`**, uptime, dan ringkasan severity.

### 6.3 Inventaris Aset (`AssetTableView.vue`)
Memiliki 3 sub-tab (status tab tersimpan di `sessionStorage`) dan tombol **`Download`** di header yang membuka **`ReportPreviewModal.vue`** (rentang `Today`, `24h`, `7d`, `30d`, `90d`; ekspor **CSV** dan **PDF SLA Report** sesuai tab aktif):
1. **Sub-Tab `Servers` (`AssetServersTable.vue` & `AssetFilterBar.vue`):**
   - Filter: `Group`, `Status`, `Environment` (`Production`, `Non-Production`), `Search`, `Columns` (`ColumnCustomizerDropdown.vue`), `Reset`.
   - Tombol header `+ Add Server` → **`AddHostModal.vue`**: Mengisi hostname, IP, grup, tags, catatan, **3 pilihan Environment**, platform (`auto`/`baremetal`/`vm`/`lxc`), serta opsi `Protected by Proxmox HA`, `Isolated Network`, `Allow Web Terminal`, `Enable Auto-Fix`. Setelah tersimpan, modal menampilkan **Agent API Key** sekali-tampil dan perintah instalasi agen.
   - Menu baris `Actions ▾` (`AssetActionDropdown.vue`): `Open Host Workspace`, `Refresh Host Metrics`, `Edit Host` (`EditHostModal.vue` — termasuk `Regenerate API Key` khusus Master Admin), `Edit Host Note` (`EditNoteModal.vue`), `Test Connection`, `Inject Key` (`InjectKeyModal.vue` — menyuntikkan kunci SSH lewat sandi host), dan `Delete Host` (`DeleteHostModal.vue`).
2. **Sub-Tab `Endpoints & Network` (`EndpointInventoryTab.vue`):**
   - 6 kartu KPI ringkasan (`Total Endpoints`, `Up`, `Down`, `Degraded`, `Avg Latency`, `24h Uptime`).
   - Filter: `Search`, `Protocol` (`HTTP/HTTPS`, `ICMP`, `TCP`), `Status`, `Server` (termasuk `Standalone`), `Reset`, `Refresh`.
   - Tombol `+ Add Endpoint` → **`EndpointFormModal.vue`**: Memilih tipe probe (`web`, `icmp`, `tcp`), nama, Environment (1/3/2), target, host tertaut, dan *Advanced Settings* (method, expected status, keyword, TLS verify, interval, timeout, latency warn, fail threshold), serta tombol `Test Connection`.
   - Klik baris atau `History` → **`EndpointHistoryModal.vue`**: 4 kartu KPI, grafik latensi SVG, dan log pengecekan. Menu aksi lain: `Test Now`, `Pause/Resume Monitoring`, `Edit`, `Delete`.
3. **Sub-Tab `Network Devices` (`NetworkDevicesTab.vue`):**
   - 4 kartu KPI (`Total Devices`, `Healthy (UP)`, `Degraded`, `Unreachable`), auto-polling 15 detik.
   - Tombol `+ Add Device` → **`NetworkDeviceFormModal.vue`**: Konfigurasi SNMP `v2c`/`v3`, port, interval, *upstream ISP gateway IP*, dan tombol `Test SNMP`.
   - Klik baris → **`NetworkDeviceDetailModal.vue`**: Menampilkan CPU, Memory, Uptime, Ping ISP Gateway, tabel antarmuka + pengaturan `ISP Cap (Mbps)` & centang `WAN`, tombol `Poll Now`, dan `Delete`.

### 6.4 Pusat Insiden, Triase, Smart Auto-Fix & AI Advisor (`IncidentView.vue`)
- **Kontrol Header:** `AI Analysis` (membuka `AiAdvisoryModal.vue`), `Export CSV`, `Auto-Fix Policy` (`AutoFixPolicyModal.vue`), `Global Thresholds` (`IncidentThresholdModal.vue`), dan `Refresh` (polling otomatis tiap 5 detik untuk insiden aktif; tiap 15 detik untuk arsip & risiko dini).
- **4 Panel Utama:**
  1. **AI Analysis • Assets Briefing (`AiSummaryBanner.vue`):** Ringkasan eksekutif lintas aset terkini yang otomatis diperbarui AI (jeda *debounce* 60 detik saat kondisi aset/insiden berubah) dan tersimpan permanen di basis data (dapat dibaca semua peran termasuk Viewer).
  2. **Early Warnings (`PotentialRisksPanel.vue`):** Daftar risiko dini; klik baris membuka `ServerWorkspaceModal` pada tab terkait; tombol `Dismiss` menyembunyikan peringatan selama 24 jam.
  3. **Active Incidents (`ActiveIncidentsTable.vue`):** Klik baris membuka `ProblemDetailModal`. Menu `⋮` operator berisi: `Incident Details`, `Network Device Details` / `Endpoint History` / `Server Details`, `Acknowledge`, `Run Auto-Fix` (bila tersedia), `Ignore Incident` (`IgnoreIncidentModal.vue` — alasan wajib diisi) atau `Cancel Ignore`.
  4. **Resolved Incidents (`ResolvedIncidentsTable.vue`):** 4 kartu KPI (`Average MTTR`, `Total Resolved`, `Auto-Fixed`, `Fixed by Operator`) + tabel riwayat dengan 2 tombol inline (`Incident Details` & buka detail aset terkait).
- **Global Incident Details (`ProblemDetailModal.vue`):** Menampilkan target, banner `CLOSED` (bila sudah selesai), ringkasan AI + `Root Cause` (+ `Pre-Disconnect Telemetry`), `Impact`, dan `Solution` (+ tombol `Copy` perintah dengan fallback HTTP) yang otomatis berasal dari hasil analisis AI tersimpan (dengan fallback aturan bawaan bila AI belum aktif/gagal), kontrol **`ProblemAiAnalysisPanel.vue`** (`AI Analysis` / `Re-analyze` + tanya-jawab `Ask AI`), serta grid telemetri teknis. Footer terbagi dua sisi: kiri (`Server Details`/`Endpoint History`, `Acknowledge`, `Ignore Incident`) dan kanan (khusus insiden SSH aktif: `Approve SSH`, `Terminate Session`; lalu `Close`).
- **Smart Auto-Fix (`auto_fix_service.py` & `AutoFixPolicyModal.vue`):**
  - 4 Playbook: (1) `service_down` (mengklasifikasikan `transient_crash`, `config_error`, `port_conflict`, `oom_killed`, `operator_stopped`; memblokir database stateful & unit inti OS; batas maks 2x restart dalam 15 menit, jeda 120 detik), (2) `failed_logins` (memblokir IP penyerang di atas ambang sambil melindungi IP server, loopback, dan *IP Whitelist* maks 100 entri), (3) `disk_usage` (`cleanup_disk_safe` bila disk $\ge 85\%$, cooldown 6 jam), (4) `agent_outdated` (`update_agent`, maks 2 kegagalan per 24 jam).
- **AI Advisor — 100% Read-Only & Otomatis (`ai_advisor_service.py`):**
  - Mendukung penyedia **Gemini**, **OpenAI-Compatible**, dan **Ollama** dengan enkripsi Fernet untuk API key, penyaringan rahasia (`redact_secrets`), pagar `<TELEMETRY_DATA>`, penyimpanan permanen di basis data (`server_problems`, `server_extras`, `system_settings`), pengecekan sidik jari kondisi (*fingerprint*), dan *rate limit* 10 permintaan/menit per pengguna.
  - Berjalan otomatis untuk: (1) **Analisis Insiden Baru** (hook *post-commit* untuk semua severity & sumber), (2) **AI Analysis • Host Health** (di atas *Resource & Load* pada `WorkspaceOverviewTab.vue`, jeda *debounce* 60 detik saat kondisi host berubah), dan (3) **AI Analysis • Assets Briefing** (di atas `IncidentView.vue`, jeda *debounce* 60 detik saat kondisi aset/insiden berubah), ditambah pemicu manual **`AI Analysis`** (di `WorkspaceLogsTab`, `IncidentView`, dan `ProblemDetailModal`) serta tanya-jawab **`Ask AI`** (Viewer dapat membaca hasil AI tersimpan via endpoint `GET`, namun tetap ditolak untuk memicu permintaan AI baru).

### 6.5 Server Details Workspace (`ServerWorkspaceModal.vue` — 12 Sub-Tab)
- **Titlebar (`WorkspaceTitlebar.vue`):** Hostname, status (`MAINTENANCE` / `LIVE` / `DOWN`), IP, badge `PROXMOX HA`, OS/Kernel/Agent, Refresh, **Host Switcher** (`[` / dropdown cari / `]`), **Download Server Report** (`ServerFullReportModal.vue` — mode `Host & System Report` vs `Incident History Report`, CSV & PDF), `Edit`, `Delete`, serta kontrol **`Minimize`** (ke `WorkspaceShelfTray`), **`Maximize / Restore`** (atau double-click titlebar), dan **`Close`**.
- **Command Deck (`WorkspaceCommandDeck.vue`):** Bilah kanan berisi **`Terminal`**, **`File Manager`**, **`Maintenance Mode`** (`WorkspaceMaintenanceModal.vue` — durasi 30m, 1h, 4h, 24h, Manual, + `End Maintenance`), **`Update OS`**, **`Upgrade OS`**, **`Reboot`**, dan **`Power OFF`** (otomatis nonaktif jika `is_proxmox_ha = 1`; aksi daya meminta verifikasi sandi + TOTP di `WorkspaceGuardrailModal.vue`).
- **AptTaskRunner (`AptTaskRunnerModal.vue`):** Menjalankan `APT_UPDATE`, `APT_UPGRADE`, `PKG_UPGRADE`, dan `APT_FIX` dengan output live `xterm.js`. Dapat diminimalkan ke banner inline di dalam Workspace; tombol `Close` & `Esc` dikunci saat task masih berjalan. Jika gagal karena dependensi rusak, muncul tombol `Repair Packages (APT Fix)`. Jika `APT_UPDATE` menemukan paket upgradable, muncul tombol `Upgrade OS`.
- **12 Sub-Tab Inspeksi (`WorkspaceSubTabsBar.vue`):**
  1. **`Performance` (`overview`):** Kartu **`AI Analysis • Host Health`** (`AiSummaryBanner.vue`) di bagian paling atas, diikuti 6 chip metrik + sparkline 10m (`Resource & Load`), kartu `HOST DESCRIPTION & NOTES` (edit catatan), spesifikasi hardware, tabel `Disk Partitions` (tombol `Analyze Storage` per mount), jaringan, dan grafik performa `WorkspacePerfCharts` (CPU/Load 1/5/15, RAM/Swap, Disk, Network).
  2. **`Incidents` (`problems`):** Daftar insiden khusus host + tabel `WorkspaceActionHistoryTable`.
  3. **`Services` (`services`):** *Monitored Services* (`+ Add` & riwayat status `WorkspaceServiceHistoryPanel`) + tabel *Systemd Services* (filter `all`/`running`/`failed`, status boot, aksi `start`/`stop`/`restart`/`reload`/`enable`/`disable`, dan `WorkspaceServiceLogModal` `journalctl`).
  4. **`Ports` (`ports`):** Soket TCP/UDP terbuka (`all`/`public`), aksi `Monitor as Service`, `Terminate PID`, `Block/Allow Port` (dengan proteksi port manajemen `22`/`8400`).
  5. **`Tasks` (`processes`):** Daftar proses berjalan dengan pencarian & aksi sinyal `SIGTERM`, `SIGKILL`, `SIGSTOP`, `SIGCONT` (melindungi proses inti sistem).
  6. **`Firewall` (`firewall`):** Status UFW, `Reload Rules`, `Enable/Disable Firewall`, 3 KPI, form tambah aturan port cepat, tabel aturan, dan daftar hitam IP (`iptables DROP` + `Block IP`/`Unblock`).
  7. **`Users & SSH` (`accounts`):** Panel `Active Remote SSH Sessions` (`Approve SSH` / `Approved` + `Terminate SSH Session`), panel `TrustedSshPanel`, toggle `User Accounts` / `System Groups`, form `+ Add User`, aksi `View Activity` (`UserActivityModal.vue` dengan filter per-event & `Terminate TTY`), `Lock/Unlock`, `Delete Account`.
  8. **`Cron Jobs` (`cron`):** Form `+ Add Cron Job` dengan preset jadwal, aksi `Run Now`, `Pause/Enable`, `Delete`, serta tabel `Systemd Timers`.
  9. **`Integrity (FIM)` (`fim`):** Daftar path terpantau (`+ Add Path`, `Scan Now`, `Copy Checksum`, `Update Baseline`, `Configure Exclusions` untuk pola pengecualian) dan kartu event anomali (`Acknowledge`/`Unacknowledge`).
  10. **`Packages` (`packages`):** Filter `installed`/`upgradable`, tombol `Refresh` (`PKG_LIST`), `Upgrade All`, aksi per paket (`Upgrade Package`, `View Logs` via `PackageLogsModal.vue`, `Clear Cache`).
  11. **`SSL/TLS` (`ssl`):** Pendaftaran dan pemantauan masa berlaku sertifikat lokal.
  12. **`Logs` (`logs`):** Pemilihan sumber log agen, filter level/baris/kata kunci, `Refresh`, `Download (.log)`, dan tombol **`Analyze Logs`** (`AiAdvisoryModal`).

### 6.6 Web Terminal & Remote File Manager
- **Web Terminal (`ServerWorkspaceTerminal.vue`):**
  - Memeriksa `/terminal/status`; jika belum terotorisasi atau lease habis, membuka `TerminalUnlockModal` (sandi + TOTP + durasi `15`/`30`/`60` menit).
  - Titlebar menampilkan badge `Active Session`, timer mundur `MM:SS`, tombol merah **`Lock`** (`TerminalLockConfirmModal` → mencabut lease & memutus PTY), **`Clear Console Screen`**, **`Full Screen`** (Teleport di atas segalanya, keluar via `Esc`), **`Close`** (`TerminalCloseConfirmModal` → menutup UI tanpa membunuh PTY agar sesi shell tetap hidup saat dibuka ulang), serta *drag handle* pengubah tinggi jendela di bagian bawah.
- **Remote File Manager (`RemoteFileManagerModal.vue`):**
  - Menggunakan mekanisme lease terpisah (`/files/status` & `/files/unlock`), seluruh operasi diteruskan melalui antrean RPC agen.
  - Header: Salin IP, timer lease, **`Lock`**, **`Minimize`** (ke chip rak kanan-bawah), **`Full Screen`**, dan **`Close`**.
  - Operasi: `New File`, `New Folder`, `Upload File`, `Analyze Storage` (`StorageTriageModal.vue` dengan 3 tab: *Directories & Large Files* termasuk `Truncate` log `/var/log/`, *Deleted Open Files*, *Reclaim Space*), `Terminal` (minimize FM lalu buka terminal di direktori aktif), `Paste`, seleksi massal (`Batch Chmod`, `Delete Selected`), serta editor teks bawaan dengan pencadangan otomatis `.bak`.

### 6.7 Trusted SSH Sources & Aturan Severity SSH
- **Persetujuan SSH (`ApproveSshModal.vue`, `trusted_ssh_service.py`):**
  - Dipicu dari `ProblemDetailModal` (insiden SSH aktif) atau tab `Users & SSH`.
  - Mendukung cakupan **`This Session`** (diikat ke `session_key` berdasarkan user, TTY, dan IP, otomatis terhapus begitu sesi SSH berakhir), **`Temporary`** (`4h`, `24h`, `7d`, `30d`), dan **`Permanent`**, untuk target per-host atau global, dengan format IP tunggal, CIDR, atau hostname.
  - Persetujuan berulang pada `(server_id, ssh_user, source_ip)` diperbarui secara atomik (*upsert*), langsung menutup tiket `ssh_active_session:*` yang cocok dengan `resolved_note="trusted_ssh"`, dan menandai sesi aktif di UI dengan lencana `Trusted` (tombol `Approved` nonaktif).
- **Aturan Evaluasi SSH (`problem_service.py`):**
  - Mengabaikan akun internal `pantau`, koneksi lokal/tmux/`web terminal`, dan sesi yang cocok dengan `TrustedSshSource`.
  - Gagal login (jendela geser 15 menit): `Warning` (`>= 5`), `Critical` (`> 12`), tidak pernah `Danger`.
  - Login berhasil / sesi aktif berisiko tinggi: `Danger` untuk brute-force tembus, login `root` saat `PermitRootLogin=no` (`Critical` jika belum dinonaktifkan), atau login akun terbatas/ilegal (`operator`, `UID < 1000`, atau shell `nologin`/`false`).

### 6.8 Operator Message Box & Notification Popups
- `operator_message_service.py` menyinkronkan *Early Warnings* (`priority="normal"`) dan insiden aktif `Critical`/`Danger` non-ignored (`priority="important"`) ke tabel `operator_messages` dengan deduplikasi dan retensi maksimal 30 hari / 150 pesan aktif.
- `MessageNotificationPopup.vue` muncul di pojok kanan atas dan otomatis tertutup setelah 60 detik (atau klik `Close` / klik pesan untuk membuka `MessageBoxModal`).
- `MessageBoxModal.vue` menampilkan daftar pesan dengan *preview* yang dapat diklik untuk diperluas, tombol `Open` (melompat ke host/insiden terkait), `Delete`, `Mark All Read`, `Clear All`, serta badge status langsung (`Active` / `Dismissed` / `Resolved`).

### 6.9 Audit Trail (`AuditView.vue`)
- Auto-polling setiap **5 detik** (`live · HH:MM:SS`) dengan sinkronisasi parameter filter ke query URL, `Export CSV`, dan `Reload Logs`.
- Filter SQL *push-down* mencakup `Operator` (dengan masking Master Admin sebagai `"System"` bagi non-master), `Asset`, `Action` (dikelompokkan per kategori), `Status` (`Success`, `Resolved`, `Failed`, `Executing`, `Pending`), `Date Range`, `Search` (debounce 250ms), dan preset periode (`All Time`, `Today`, `Last 24 Hours`, `Last 7 Days`, `Last 30 Days`, `Custom`).

### 6.10 Settings, RBAC & Master Control (`SettingsView.vue`)
- **Sub-Tab `Users & Permissions`:**
  - `SettingsProfile2FaGrid.vue`: Info profil akun sendiri, `Edit` (`EditSelfModal`), `Logout All Devices`, daftar izin aktif, serta manajemen **2FA** (`Setup2faModal`, `RecoveryCodesModal`, `Disable 2FA`).
  - `SettingsUsersDirectory.vue`: Kartu statistik peran, `+ Add New User` (`AddUserModal`), filter & tabel pengguna dengan aksi `Configure Permissions` (`EditPermsModal`), `Reset Password` (`ResetPasswordModal`), `Manage 2FA` (`Admin2faModal`), `Lock/Unlock Account`, dan `Delete User`.
  - `TrustedSshPanel.vue`: Pengelolaan aturan *Global Trusted SSH Sources* (khusus Master Admin atau Operator dengan `can_manage_servers` global).
- **Sub-Tab `Thresholds & System` (`MasterControlSection.vue` — khusus Master Admin):**
  - 4 KPI kesehatan sistem (`Database Size`, `Host RAM Used`, `Host CPU Load`, `Host Uptime`).
  - `MasterControlThresholdsCard.vue`: Pengaturan default global CPU, Memory, Disk, Swap (`Warning %`, `Critical %`, `Danger %`) dan SSH (`SSH Warn`, `SSH Critical`), beserta `Reset to Defaults` dan `Save Thresholds`.
  - `MasterControlAiAdvisorCard.vue`: Pengaturan provider AI (`gemini`, `openai_compatible`, `ollama`), `Fetch Models`, Base URL, API Key, Timeout (maks 300s), `Test Connection`, dan `Save AI Settings`.
  - `MySQL Database Storage (pantau_db)`: Inspeksi ukuran tabel InnoDB dan tombol **`Optimize Database`** (`OPTIMIZE TABLE`).

---

## 7. Referensi Standar Kontrol Jendela, Modal, Paginasi, Tombol & Parameter Sistem

### 7.1 Perilaku Kontrol Jendela & Modal (`useModalEsc`)
| Jendela / Modal | Minimize | Maximize / Fullscreen | Close (`×` / Tombol) | Tombol `Esc` | Klik Area Luar (*Backdrop*) | Perilaku Khusus |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`LoginModal`** | Tidak ada | Tidak ada | Tidak ada | Tidak berlaku | Tidak berlaku | Gerbang wajib sebelum masuk aplikasi |
| **`ServerWorkspaceModal`** | Ya (ke `WorkspaceShelfTray`) | Ya (`Maximize / Restore` & double-click titlebar) | Ya | Ya (menutup dropdown/anak modal terlebih dahulu) | Tidak menutup | State tab & host tetap tersimpan saat diminimalkan; polling senyap 10s saat aktif |
| **`AptTaskRunnerModal`** | Ya (docking inline 210px di Workspace) | Ya (`Expand to modal`) | **Nonaktif saat task berjalan** (`opacity: 0.38`) | Terkunci saat task berjalan | Tidak menutup | Stream log `xterm.js` tetap berjalan saat diminimalkan |
| **`ServerWorkspaceTerminal`** | Sembunyi via `Close` (PTY tetap hidup) | Ya (`Full Screen` di atas seluruh UI) | Ya (membuka `TerminalCloseConfirmModal`) | Keluar Fullscreen / tutup konfirmasi | Tidak menutup | Menutup UI mempertahankan PTY (*keep-alive*); tombol merah **Lock** mengakhiri PTY |
| **`RemoteFileManagerModal`** | Ya (ke chip kanan bawah) | Ya (`Full Screen / Exit Full Screen`) | Ya | Cascade (editor → menu → modal anak → tutup) | Tidak menutup | Dilengkapi timer *Step-up Lease* & tombol merah **Lock** |
| **`ProblemDetailModal` & Modal Lain** | Tidak ada | Tidak ada | Ya (`×` / `Close`) | Ya | Tidak menutup | Melindungi formulir dan investigasi operator agar tidak tertutup tidak sengaja |
| **`MessageNotificationPopup`** | Tidak ada | Tidak ada | Ya (`Close`) | Tidak berlaku | Tidak berlaku | Hilang otomatis (*auto-dismiss*) setelah 60 detik |

### 7.2 Paginasi (`NocTablePagination.vue`) & Filtering (`NocFilterPanel.vue`)
- **Paginasi Tabel Sekunder:** Tampil dengan format 3 zona (`Showing X–Y of Z {unit}`, `« Previous` / `Page X of Y` / `Next »`, dan `Show: 10 / 25 / 50 / 100 / All`) pada `ActiveIncidentsTable`, `ResolvedIncidentsTable`, `AssetTableView`, `AuditView`, `SevDetailModal`, `WorkspaceProcessesTab`, dan `UserActivityModal`. Bilah paginasi otomatis **disembunyikan** apabila jumlah baris data $\le 10$. Halaman `DashboardView` tidak menggunakan paginasi agar seluruh aset terlihat utuh.
- **Filter Terpadu (`NocFilterPanel.vue`):** Menyeragamkan tinggi kontrol (`32px`), label atas huruf kapital 10px, tombol `Reset` kondisional saat filter aktif, serta baris preset periode (`All`, `Today`, `Last 24 Hours`, `Last 7 Days`, `Last 30 Days`, `Custom`).
- **Dropdown Terpadu (`NocSelect.vue`):** Seluruh kontrol dropdown di aplikasi wajib menggunakan komponen kustom `NocSelect.vue` (*Teleported* ke `body`, tema gelap penuh, dukungan `Escape`/`Tab`/panah keyboard yang melewati opsi nonaktif). Elemen `<select>` bawaan browser dilarang dan ditolak otomatis oleh `tools/quality_gate.py`.

### 7.3 Standar 4-Tier Tombol, Aksi Tabel, Status Nonaktif & Tooltip
| Tier | Format Wajib | Kapan Dipakai & Contoh |
| :--- | :--- | :--- |
| **Tier 1** | **Ikon SVG Saja** | Aksi universal: *minimize*, *maximize/restore*, *close*, *clear screen*, *refresh*, *chevrons*, *download*. |
| **Tier 2** | **Ikon + Label** | Tab navigasi & kontrol domain: `Maintenance Mode`, `Performance`, `Services & Ports`, `Terminal`, `File Manager`. |
| **Tier 3** | **Ikon Saja + Tooltip** | Aksi baris tabel padat berukuran baku **`26×26px`** (`border-radius: 4px`, ikon SVG `13–14px`), **atau** dropdown `Actions ▾` (`height: 24px`, `min-width: 58px`, `z-index: 9999`). |
| **Tier 4** | **Ikon + Label + Tooltip Konsekuensi** | Aksi kritis sistemik: `Update OS`, `Upgrade OS`, `Reboot`, `Power OFF`. |

- **Keseragaman Aksi Baris Tabel:**
  - Tabel dengan **`> 2` jenis aksi** wajib seragam memakai dropdown **`Actions ▾`** (`z-index: 9999`).
  - Tabel dengan **`1–2` jenis aksi** wajib memakai tombol inline **`26×26px`**.
  - Peran **Viewer** hanya menampilkan ikon lihat **`26×26px`**.
  - Dilarang mencampur tombol inline dan dropdown dalam satu tabel; header kolom wajib **Title Case** (`Actions`, `Triggered At`, `Incident Description`, `Severity`, `Duration`, `Solution`).
- **Status Nonaktif (*Disabled*) & Aturan Tooltip:**
  - Tombol nonaktif wajib `opacity: 0.38`, `cursor: not-allowed`, klik diblokir, dan `title="..."` menjelaskan **alasan spesifik** mengapa dinonaktifkan (misalnya: `"Power OFF blocked: this host is protected by Proxmox HA."`).
  - Tooltip tombol aktif **dilarang sekadar mengulang label tombol** (misalnya `"Reboot host"` untuk tombol Reboot); tooltip wajib menjelaskan **aksi serta dampak/konsekuensi** (misalnya jeda restart, pemutusan sesi aktif, atau efek peredaman alarm).
  - Seluruh ikon UI wajib vektor SVG tipis (dilarang emoji).

### 7.4 Matriks Parameter, Ambang Batas, Guardrail, Auto-Fix, OTA & Retensi
*(Ringkasan ringkas juga tersedia di [`WORKFLOW_RULES.md`](file:///home/bos/pantau-server/WORKFLOW_RULES.md).)*

1. **Ambang Batas Default (`DEFAULT_THRESHOLDS`) & Konektivitas (`problem_helpers.py`, `time_utils.py`):**
   - Agen dianggap online bila `last_seen ≤ 90 detik` (`AGENT_ONLINE_SECONDS = 90`).
   - Probe konektivitas (`TCP/22` + `ICMP Ping`, maks tiap `30s`) berjalan saat agen diam `≥ 60s`.
   - Default CPU: `85%` / `90%` / `95%`; RAM: `85%` / `90%` / `95%`; Disk: `90%` / `92.5%` / `95%`; Swap: `80%` / `86%` / `92%`; Gagal Login SSH: `5` (Warning) / `12` (Danger).
   - Eskalasi Environment: `tier=1` (*Production Crucial*) → hingga `Danger`; `tier=3` (*Production Standard*) → offline maks `Critical`; `tier=2` (*Non-Production*) → seluruh gangguan maks `Warning`.

2. **Smart Auto-Fix (`auto_fix_service.py`):**
   - `service_down` (`auto`): maks `2` restart (`1–5`) per `15` menit (`5–60`), jeda `120s` (`30–600`).
   - `failed_logins` (`suggest`): blokir jika gagal `≥ 10` (`3–100`), maks `5` IP per siklus (`1–10`).
   - `disk_usage` (`suggest`): jeda per *mount* `6` jam (`1–48`).
   - `agent_outdated` (`auto`): maks `2` percobaan OTA per 24 jam (`1–5`).
   - **Dikecualikan permanen:** database inti (`mysql`, `mysqld`, `mariadb`, `postgresql`, `postgres`, `mongod`, `mongodb`), layanan sistem inti (`sshd`, `ssh`, `dbus`, `networking`, `networkmanager`, `pantau-server`, `agent_pantau`, `pantau-agent`, `systemd-journald`, `systemd-udevd`, `systemd-logind`, `systemd-networkd`), host dalam *Maintenance Mode*, penghentian manual operator, kejadian OOM, atau galat konfigurasi/bentrok port.

3. **Batas Proteksi Sistemik (`server_actions_service.py`, `file_manager_service.py`):**
   - **Port Firewall dilindungi:** `22` dan `SERVER_PORT` (`8400`), termasuk rentang `lo–hi`.
   - **Proses OS dilindungi:** PID `≤ 1` dan `sshd`, `ssh`, `agent_pantau`, `agent-pantau`, `pantau-server`, `systemd`, `init`.
   - **Layanan dilindungi (`stop`/`disable`/`purge`):** `agent_pantau`, `agent-pantau`, `pantau-agent`, `pantau-server`, `sshd`, `ssh`, `systemd`, `dbus`, `networkmanager`, `networking`, `udev`, `journald`, `polkit`, `getty`, `logind`. (`purge_service` mewajibkan `can_services` + `can_apt`, host online, dan konfirmasi nama persis.)
   - **Path File Manager dilindungi:** `/`, `/root`, `/home`, `/etc`, `/var`, `/usr`, `/bin`, `/sbin`, `/boot`, `/dev`, `/sys`, `/proc`, `/lib`, `/lib64`, `/run`, serta `/opt/pantau`, `agent_pantau.service`, dan `/etc/sudoers.d/pantau-agent`.
   - **Proxmox HA (`is_proxmox_ha = 1`):** `Power OFF` diblokir di UI dan ditolak backend; deteksi otomatis hanya dipicu bila `poweroff_host` berstatus `success`/`executed` dan host hidup kembali `< 5 menit` dengan uptime `< 180s`.

4. **Telemetri, OTA & Retensi Database (`telemetry_service.py`, `agent_dispatch_service.py`, `problem_service.py`):**
   - **Ingest & Query:** maks `500` layanan dan `1.000` jalur FIM per laporan (penandaan hilang dilewati jika terpotong); `100` FIM event (dedup `65s`); fallback SLA ke `sys_snapshots` mentah dibatasi `2 jam` terakhir; agregasi `sys_snapshots_hourly` maks `168 jam` per siklus termasuk `disk_max_pct`.
   - **OTA & Timeout:** cooldown OTA hash sama `60s` (`success`) / `300s` (`failed`); timeout OTA `executing > 2 menit` dihitung dari `COALESCE(executed_at, created_at)`; timeout command umum `10 menit`; timeout sesi `SHELL` idle `> 2 jam` & umur `> 6 jam`.
   - **Retensi Otomatis:** `login_attempts` (`1h`), `metrics` (`7d`), `resolved_problems` auto/cepat (`7d`, melindungi ignore `permanent`/aktif), `sys_snapshots` (`14d`), `resolved_problems` lain / `log_requests` / `probe_logs` / `network_metrics` (`30d`), `fim_events` (`90d`), `commands` (`180d`), `audit_logs` (`365d`); kotak pesan operator (`30d`, maks `150` pesan aktif).

### 7.5 Spesifikasi Taksonomi Insiden, Severity & Notice (Living Document)

> [!IMPORTANT]
> Bagian ini adalah **panduan utama dan sumber kebenaran tunggal (*living document*)** untuk pembahasan ulang serta penyempurnaan sistem **Insiden, Severity, dan Notice** pada Pantau Server. Setiap perubahan definisi yang disepakati **wajib langsung diperbarui di bagian ini** sebelum kode diubah.

#### A. Status Keputusan
- **Sudah Disepakati:**
  - `info` **tidak lagi termasuk kategori insiden**. `info` dipisahkan murni sebagai **Notice / Announcement** (tidak dihitung ke `active_total`, tidak masuk MTTR, dan tidak muncul di panel/badge insiden aktif).
  - **Insiden Aktif** disederhanakan menjadi **3 tingkat severity** (mengikuti konvensi Zabbix): **`warning`**, **`average`**, **`high`**.
  - Istilah klasifikasi kekritisan aset adalah **Environment** (bukan *tier*): **`Production Core`** (`tier=1` internal), **`Production Standard`** (`tier=3` internal), dan **`Non-Production`** (`tier=2` internal).
  - **Prinsip Penentuan Severity:** Severity ditentukan oleh kombinasi **Dampak Teknis × Environment** — tidak semua insiden aktif pada aset *Production Core* maupun *Production Standard* otomatis naik ke `high`.
- **Dalam Pembahasan (Draf Usulan — Belum Diimplementasikan ke Kode):**
  - Rincian tabel pemetaan per jenis aset di bawah ini, pemisahan bobot layanan inti vs sekunder, hysteresis `disk_usage`, klasifikasi path sensitif FIM, dan perapian penamaan `ssh_fail_danger` di kode.

#### B. Definisi 3 Tingkat Severity Insiden vs Notice

| Klasifikasi | Status | Arti Operasional | Masuk `active_total` & MTTR? |
| :--- | :--- | :--- | :---: |
| **`info` (Notice / Announcement)** | Bukan Insiden | Pemberitahuan pasif, informasi postur, atau perubahan rutin non-ancaman | **Tidak** |
| **`warning`** | Insiden | Peringatan awal / anomali ringan; layanan masih normal (degradasi ringan, ambang awal, aksi sengaja operator, atau gangguan *Non-Production*) | Ya |
| **`average`** | Insiden | Gangguan menengah / rata-rata yang butuh penanganan operasional harian (layanan terganggu, resource tinggi, percobaan brute-force, atau aset *Production Standard* bermasalah) | Ya |
| **`high`** | Insiden | Gangguan berat / prioritas tinggi dengan dampak besar (aset *Production Core* offline, layanan inti lumpuh, kerusakan disk/kernel aktif, atau *security breach* terkonfirmasi) | Ya |

#### C. Item yang Keluar dari Insiden → Notice / Announcement (`info`)
1. `pkg_updates` — pembaruan paket OS tersedia.
2. `ssh_active_session` normal — sesi SSH user biasa (bukan `root`, bukan akun sistem/restricted, dan bukan dari IP brute-force) yang belum di-whitelist.
3. `agent_outdated` — versi agen tertinggal ringan selama masih melapor normal & kompatibel *(dalam pembahasan: apakah tetap `warning` bila tertinggal major)*.
4. `nd_iface_errors` ringan pada interface virtual/tunnel (`< 500` paket error).
5. `fim_anomaly` non-sistem — perubahan berkas aplikasi/konten rutin di luar file sensitif OS.

#### D. Aturan Seragam Environment Aset (Draf Usulan)
Berlaku untuk seluruh jenis aset (`Server / Host`, `Endpoint Probe`, dan `Network Device`). Environment menjadi batas atas / pengali dampak, bukan pemicu otomatis ke `high`:
- **`Production Core`** *(internal DB `tier=1`)*: batas atas `high`.
- **`Production Standard`** *(internal DB `tier=3`)*: batas atas `average` *(kecuali bahaya sistem/keamanan absolut)*.
- **`Non-Production`** *(internal DB `tier=2`)*: batas atas `warning` *(kecuali bahaya keamanan aktif)*.

#### E. Draf Pemetaan Insiden Berdasarkan Jenis Aset

##### 1. Aset: Host / Server

| Sub-Kelompok | Insiden | Production Core | Production Standard | Non-Production |
| :--- | :--- | :--- | :--- | :--- |
| **Konektivitas** | Reboot / Power OFF oleh operator | `warning` | `warning` | `warning` |
| | Agent Down / SSH Unreachable | `average` | `average` | `warning` |
| | Server Offline total (`60s–179s`) | `average` | `average` | `warning` |
| | Server Offline total (`>= 180s`) | `high` | `average` | `warning` |
| **Layanan** | Service dimatikan operator | `warning` | `warning` | `warning` |
| | Service sekunder mati | `average` | `warning` | `warning` |
| | Service inti mati (`nginx`, `mariadb`, `sshd`, `docker`, dll.) | `average` → `high` (`>= 60s`) | `average` | `warning` |
| | Service mati akibat OOM Kill | `high` | `average` | `warning` |
| | Service *flapping* (`>= 3` restart / 10m) | `average` | `average` | `warning` |
| **Resource** | CPU / RAM / Swap / Disk ≥ ambang *Warn* | `warning` | `warning` | `warning` |
| | CPU / RAM / Swap / Disk ≥ ambang *Average* | `average` | `average` | `warning` |
| | CPU / RAM / Swap / Disk ≥ ambang *High* | `high` | `average` | `warning` |
| | Disk I/O Latency tinggi (`>= 50 ms` / `>= 100 ms`) | `warning` / `average` | `warning` / `average` | `warning` |
| **Kernel & Hardware** | Kernel Panic / MCE | `high` | `high` | `warning` |
| | Filesystem Read-Only (`disk_ro`) pada `/` | `high` | `high` | `high` |
| | Filesystem Read-Only (`disk_ro`) selain `/` | `high` | `average` | `warning` |
| | OOM Kill / Disk I/O Error | `high` | `average` | `warning` |
| | Process Segfault (`SIGSEGV`) | `average` | `warning` | `warning` |
| | S.M.A.R.T. Failing | `high` | `average` | `warning` |
| | Suhu disk tinggi / SSD endurance rendah | `warning` → `high` | `warning` → `average` | `warning` |
| | Reallocated sectors (`> 50`) | `warning` | `warning` | `warning` |
| **Keamanan** *(tidak turun karena Environment)* | SSH failed logins (≥ *Warn*) | `warning` | `warning` | `warning` |
| | SSH brute-force suspected (> *Average*) | `average` | `average` | `average` |
| | SSH `root` aktif saat `PermitRootLogin` aktif | `average` | `average` | `average` |
| | SSH `root` aktif saat `PermitRootLogin=no` | `high` | `high` | `high` |
| | SSH akun sistem/restricted atau dari IP brute-force | `high` | `high` | `high` |
| | `ssh_breach` (login sukses pasca gagal / root bypass) | `high` | `high` | `high` |
| | FIM anomaly path sensitif (`sudoers`, `passwd`, `sshd_config`, `authorized_keys`) | `average` | `average` | `average` |
| | FIM anomaly path `system` lainnya | `warning` | `warning` | `warning` |

##### 2. Aset: Endpoint Probe

| Insiden | Production Core | Production Standard | Non-Production |
| :--- | :--- | :--- | :--- |
| **Endpoint DOWN** (`probe_failed`) | `high` | `average` | `warning` |
| **Endpoint Degraded** (latensi tinggi) | `warning` | `warning` | `warning` |

*(Jika endpoint tidak memiliki Environment tersendiri, mengikuti Environment server terkait.)*

##### 3. Aset: Network Device (SNMP)

| Insiden | Production Core (Router Inti) | Production Standard (Distribusi/Cabang) | Non-Production (Lab/Test) |
| :--- | :--- | :--- | :--- |
| **Device Offline** (`nd_offline`) | `high` | `average` | `warning` |
| **WAN Link Down** (`nd_wan_down`) | `high` | `average` | `warning` |
| **Gateway Unreachable** (`nd_gateway_down`) | `average` | `average` | `warning` |
| **WAN Saturated / Router CPU High** (`>= 85%` / `>= 95%`) | `warning` / `average` | `warning` / `average` | `warning` |
| **Interface Errors** (port fisik / tunnel `>= 500` error) | `warning` | `warning` | `warning` |

*(Catatan teknis: `NetworkDevice` saat ini belum memiliki kolom `tier` di database; bila belum ditambahkan, default operasional sementara adalah `Production Core`.)*

#### F. Daftar Masalah Aktual di Kode yang Menjadi Target Perbaikan
1. `evaluate_server_problems()` (`server/services/problem_service.py`) memakai boolean `is_prod = (tier == 1)` sehingga `Production Standard` (`tier=3`) jatuh ke `warning` sama seperti `Non-Production` (`tier=2`) pada resource, service, OOM, disk, dan S.M.A.R.T.
2. `pkg_updates` dan `ssh_active_session` normal masih dicatat sebagai `server_problems` dan ikut dihitung ke `active_total` serta MTTR.
3. `disk_usage` belum memakai hysteresis 3 snapshot atau *deadband* turun.
4. Penamaan severity & threshold di kode masih bercampur (`danger`/`critical`/`average`, `ssh_fail_danger`, dan komentar model `server/models/problem.py`).
5. `service_down` di `Production Core` menaikkan semua service terpantau ke `danger`/`high` setelah 60 detik tanpa membedakan daemon inti vs sekunder.
6. `fim_anomaly` belum memisahkan path keamanan sensitif dari path sistem biasa.
7. `_service_restart_tracker` disimpan in-memory (reset saat backend restart).
8. `operator_message_service.py` hanya mendorong `critical` dan `danger` ke Message Box.

#### G. Poin Terbuka untuk Diskusi Lanjutan
- Apakah **aksi sengaja operator** (`reboot_host`, `poweroff_host`, `stop_service` manual) tetap menjadi insiden `warning`, atau ikut keluar ke Notice / status pemeliharaan?
- Apakah `disk_ro` pada partisi `/` di host `tier=2` (Non-Prod) tetap `danger`?
- Apakah `NetworkDevice` perlu ditambah kolom `tier` di database?
- Batas definisi `agent_outdated` (selalu Notice `info`, atau `warning` bila tertinggal versi major/incompatible)?
- Rancangan UI/API untuk tempat menampilkan **Notice / Announcement (`info`)** setelah dipisahkan dari daftar Insiden Aktif.

---

## 8. Standar Versi SemVer & Peta Jalan Fase Pengembangan

Penomoran versi mengikuti **Semantic Versioning (SemVer)** `vMAJOR.MINOR.PATCH` yang disinkronkan oleh `tools/sop_release.py`:
- **Baseline Terkini:** **`v0.5.80`**
  - **Jalur `v0.1.x` (`v0.1.0`–`v0.1.314`):** Fondasi arsitektur, RBAC 3-peran + 16 izin, Dasbor pasif, Inventaris Aset (Servers, Endpoints, SNMP), Pusat Insiden & Smart Auto-Fix, Workspace 12 sub-tab, Web Terminal PTY, Remote File Manager, FIM, dan quality gate.
  - **Jalur `v0.2.x` (`v0.2.0`–`v0.2.16`):** AI Advisor (*Read-Only*: Gemini, OpenAI-Compatible, Ollama), Global `ProblemDetailModal`, HTTP/HTTPS clipboard fallback, dan peredaman log sudo agen.
  - **Jalur `v0.3.x` (`v0.3.0`–`v0.3.5`):** Operator Message Box & Notification Popups, Post-Upgrade Reboot Indicator (`AptTaskRunnerModal` + `Reboot Host`), jendela geser SSH 15 menit, dan `copyToClipboard()` universal.
  - **Jalur `v0.4.x` (`v0.4.0`–`v0.4.10`):** Trusted SSH Sources & Approve SSH Access (`This Session` / `Temporary` / `Permanent`, IP/CIDR), aturan severity insiden SSH (`Failed`, `Breach`, `PermitRootLogin`, `Restricted User`), analisis AI otomatis tersimpan sebagai detail insiden default, pembaruan otomatis AI Health Summary & Assets Briefing dengan jeda 60 detik, serta penyeragaman label `AI Analysis`.
  - **Jalur `v0.5.x` (`v0.5.0`–`v0.5.80` — Aktif):** Migrasi penuh agen klien ke static binary Go (`agent-go/`, OTA SHA-256 + ELF verification), standardisasi dropdown `NocSelect.vue` (nol `<select>` bawaan browser), penyelarasan UTC InnoDB, agregasi `sys_snapshots_hourly` + `disk_max_pct`, dokumentasi rujukan `WORKFLOW_RULES.md` & `docs/FRONTEND_MODEL.md`, lapisan gaya UI modular (`data-ui-style`: Default NOC, Linear Minimal, PatternFly Enterprise, Carbon Dense, Grafana Calm), remediasi audit menyeluruh **`v0.5.79`**, serta penguatan keandalan **`v0.5.80`** (smoke-check biner OTA, build `arm64`, template CI `tools/ci.yml.template`, `require_unlock=True` pada `storage-reclaim`, dedup insiden aktif konkuren, `GET /api/problems` non-blocking, dan unit test `interactive` + `storage_triage`).
- **Target `v1.0.0`:** Kesiapan operasional produksi penuh dengan dokumentasi panduan pengguna A–Z yang sinkron.

### 8.1 Catatan Teknis, Batasan Aktif & Item Ditunda (`v0.5.80`)
- **Sinkronisasi Skema Database:** `server/alembic/versions/4ae2ebf21701_baseline_schema.py` masih kosong; sinkronisasi skema berjalan melalui DDL runtime idempoten di `server/core/schema_sync.py` (`ensure_schema_columns()` saat startup).
- **Batasan 1 Worker (State In-Memory):** Lease terminal/file manager, cache API key agen, tracker restart service, streak degradasi probe/SNMP, cache & rate-limit AI Advisor, serta ring buffer SSE masih disimpan di memori proses Python, sehingga backend saat ini berjalan dengan **1 worker uvicorn**.
- **Pengecualian RFC1918 pada Probe:** `_validate_probe_host` (`server/services/probe_service.py`) sengaja tetap mengizinkan IP privat RFC1918 (`10/8`, `172.16/12`, `192.168/16`) karena `snmp_service.py` memakainya untuk probe gateway LAN internal (loopback, link-local, multicast, dan metadata tetap diblokir).
- **Catatan Lapangan Versi Agen (Terselesaikan di `v0.5.80`):** Sebelumnya 10 aset aktif melapor versi **`0.6.4`** sehingga auto-OTA (perbandingan `<`) tidak menurunkan versi secara otomatis. Pada `2026-12-28`, seluruh **10/10 aset online** berhasil di-rollback lewat OTA kanari + rollout ke **`0.5.80`** (SHA-256 `bf6f857f6f37...`). Satu aset offline (`e-kinerja-clone`, `0.1.260`, terakhir terlihat `2026-12-07`) akan otomatis ter-update saat kembali online karena `0.1.260 < 0.5.80`.
- **Template GitHub CI (`tools/ci.yml.template`):** Disimpan di `tools/` karena token OAuth GitHub saat ini belum memiliki scope `workflow`. Pindahkan ke `.github/workflows/ci.yml` saat mendorong menggunakan SSH atau token dengan scope `workflow`.
- **Item yang Masih Ditunda:**
  - Optimasi query N+1 (`Metric`, `SystemSnapshot`, `ProbeLog`).
  - Unique constraint DB untuk mencegah duplikat insiden aktif (saat ini sudah ditangani dengan auto-dedup di aplikasi pada `problem_service.py`).
  - Jadwal cron/systemd timer otomatis untuk `tools/backup_db.sh` dan unit test tambahan untuk `agent-go/cmd/pantau-agent/` & `smart.go`.
  - Pengeditan `is_proxmox_ha` pasca-pembuatan host (`EditHostModal`/`WorkspaceSettingsTab`) dan terminal multi-tab / auto-reconnect.

---

## Catatan Perubahan (Changelog)

### Versi v0.5.86

### Versi v0.5.86
- **Taksonomi Insiden 3-Tingkat & Notice (File: dir,	Node: Top	This is the top of the INFO tree

  This (the Directory node) gives a menu of major topics.
  Typing "q" exits, "H" lists all Info commands, "d" returns here,
  "h" gives a primer for first-timers,
  "mEmacs<Return>" visits the Emacs manual, etc.

  In Emacs, you can click mouse button 2 on a menu item or cross reference
  to select it.

* Menu:

Basics
* Common options: (coreutils)Common options.
* Coreutils: (coreutils).       Core GNU (file, text, shell) utilities.
* Date input formats: (coreutils)Date input formats.
* File permissions: (coreutils)File permissions.
                                Access modes.
* Ed: (ed).                     The GNU line editor
* Finding files: (find).        Operating on files matching certain criteria.
* Time: (time).                 time

Compression
* Gzip: (gzip).                 General (de)compression of files (lzw).

Editors
* nano: (nano).                 Small and friendly text editor.

General Commands
* Screen: (screen).             Full-screen window manager.

GNU organization
* Maintaining Findutils: (find-maint).
                                Maintaining GNU findutils

GNU Utilities
* dirmngr-client: (gnupg).      X.509 CRL and OCSP client.
* dirmngr: (gnupg).             X.509 CRL and OCSP server.
* gpg-agent: (gnupg).           The secret key daemon.
* gpg2: (gnupg).                OpenPGP encryption and signing tool.
* gpgsm: (gnupg).               S/MIME encryption and signing tool.

Individual utilities
* arch: (coreutils)arch invocation.             Print machine hardware name.
* b2sum: (coreutils)b2sum invocation.           Print or check BLAKE2 digests.
* base32: (coreutils)base32 invocation.         Base32 encode/decode data.
* base64: (coreutils)base64 invocation.         Base64 encode/decode data.
* basename: (coreutils)basename invocation.     Strip directory and suffix.
* basenc: (coreutils)basenc invocation.         Encoding/decoding of data.
* cat: (coreutils)cat invocation.               Concatenate and write files.
* chcon: (coreutils)chcon invocation.           Change SELinux CTX of files.
* chgrp: (coreutils)chgrp invocation.           Change file groups.
* chmod: (coreutils)chmod invocation.           Change access permissions.
* chown: (coreutils)chown invocation.           Change file owners and groups.
* chroot: (coreutils)chroot invocation.         Specify the root directory.
* cksum: (coreutils)cksum invocation.           Print POSIX CRC checksum.
* cmp: (diffutils)Invoking cmp.                 Compare 2 files byte by byte.
* comm: (coreutils)comm invocation.             Compare sorted files by line.
* cp: (coreutils)cp invocation.                 Copy files.
* csplit: (coreutils)csplit invocation.         Split by context.
* cut: (coreutils)cut invocation.               Print selected parts of lines.
* date: (coreutils)date invocation.             Print/set system date and time.
* dd: (coreutils)dd invocation.                 Copy and convert a file.
* df: (coreutils)df invocation.                 Report file system usage.
* diff: (diffutils)Invoking diff.               Compare 2 files line by line.
* diff3: (diffutils)Invoking diff3.             Compare 3 files line by line.
* dir: (coreutils)dir invocation.               List directories briefly.
* dircolors: (coreutils)dircolors invocation.   Color setup for ls.
* dirname: (coreutils)dirname invocation.       Strip last file name component.
* du: (coreutils)du invocation.                 Report file usage.
* echo: (coreutils)echo invocation.             Print a line of text.
* env: (coreutils)env invocation.               Modify the environment.
* expand: (coreutils)expand invocation.         Convert tabs to spaces.
* expr: (coreutils)expr invocation.             Evaluate expressions.
* factor: (coreutils)factor invocation.         Print prime factors
* false: (coreutils)false invocation.           Do nothing, unsuccessfully.
* find: (find)Invoking find.                    Finding and acting on files.
* fmt: (coreutils)fmt invocation.               Reformat paragraph text.
* fold: (coreutils)fold invocation.             Wrap long input lines.
* groups: (coreutils)groups invocation.         Print group names a user is in.
* gunzip: (gzip)Overview.                       Decompression.
* gzexe: (gzip)Overview.                        Compress executables.
* head: (coreutils)head invocation.             Output the first part of files.
* hostid: (coreutils)hostid invocation.         Print numeric host identifier.
* hostname: (coreutils)hostname invocation.     Print or set system name.
* id: (coreutils)id invocation.                 Print user identity.
* install: (coreutils)install invocation.       Copy files and set attributes.
* join: (coreutils)join invocation.             Join lines on a common field.
* kill: (coreutils)kill invocation.             Send a signal to processes.
* link: (coreutils)link invocation.             Make hard links between files.
* ln: (coreutils)ln invocation.                 Make links between files.
* locate: (find)Invoking locate.                Finding files in a database.
* logname: (coreutils)logname invocation.       Print current login name.
* ls: (coreutils)ls invocation.                 List directory contents.
* md5sum: (coreutils)md5sum invocation.         Print or check MD5 digests.
* mkdir: (coreutils)mkdir invocation.           Create directories.
* mkfifo: (coreutils)mkfifo invocation.         Create FIFOs (named pipes).
* mknod: (coreutils)mknod invocation.           Create special files.
* mktemp: (coreutils)mktemp invocation.         Create temporary files.
* mv: (coreutils)mv invocation.                 Rename files.
* nice: (coreutils)nice invocation.             Modify niceness.
* nl: (coreutils)nl invocation.                 Number lines and write files.
* nohup: (coreutils)nohup invocation.           Immunize to hangups.
* nproc: (coreutils)nproc invocation.           Print the number of processors.
* numfmt: (coreutils)numfmt invocation.         Reformat numbers.
* od: (coreutils)od invocation.                 Dump files in octal, etc.
* paste: (coreutils)paste invocation.           Merge lines of files.
* patch: (diffutils)Invoking patch.             Apply a patch to a file.
* pathchk: (coreutils)pathchk invocation.       Check file name portability.
* pr: (coreutils)pr invocation.                 Paginate or columnate files.
* printenv: (coreutils)printenv invocation.     Print environment variables.
* printf: (coreutils)printf invocation.         Format and print data.
* ptx: (coreutils)ptx invocation.               Produce permuted indexes.
* pwd: (coreutils)pwd invocation.               Print working directory.
* readlink: (coreutils)readlink invocation.     Print referent of a symlink.
* realpath: (coreutils)realpath invocation.     Print resolved file names.
* rm: (coreutils)rm invocation.                 Remove files.
* rmdir: (coreutils)rmdir invocation.           Remove empty directories.
* runcon: (coreutils)runcon invocation.         Run in specified SELinux CTX.
* sdiff: (diffutils)Invoking sdiff.             Merge 2 files side-by-side.
* seq: (coreutils)seq invocation.               Print numeric sequences
* sha1sum: (coreutils)sha1sum invocation.       Print or check SHA-1 digests.
* sha2: (coreutils)sha2 utilities.              Print or check SHA-2 digests.
* shred: (coreutils)shred invocation.           Remove files more securely.
* shuf: (coreutils)shuf invocation.             Shuffling text files.
* sleep: (coreutils)sleep invocation.           Delay for a specified time.
* sort: (coreutils)sort invocation.             Sort text files.
* split: (coreutils)split invocation.           Split into pieces.
* stat: (coreutils)stat invocation.             Report file(system) status.
* stdbuf: (coreutils)stdbuf invocation.         Modify stdio buffering.
* stty: (coreutils)stty invocation.             Print/change terminal settings.
* sum: (coreutils)sum invocation.               Print traditional checksum.
* sync: (coreutils)sync invocation.             Sync files to stable storage.
* tac: (coreutils)tac invocation.               Reverse files.
* tail: (coreutils)tail invocation.             Output the last part of files.
* tee: (coreutils)tee invocation.               Redirect to multiple files.
* test: (coreutils)test invocation.             File/string tests.
* timeout: (coreutils)timeout invocation.       Run with time limit.
* touch: (coreutils)touch invocation.           Change file timestamps.
* tr: (coreutils)tr invocation.                 Translate characters.
* true: (coreutils)true invocation.             Do nothing, successfully.
* truncate: (coreutils)truncate invocation.     Shrink/extend size of a file.
* tsort: (coreutils)tsort invocation.           Topological sort.
* tty: (coreutils)tty invocation.               Print terminal name.
* uname: (coreutils)uname invocation.           Print system information.
* unexpand: (coreutils)unexpand invocation.     Convert spaces to tabs.
* uniq: (coreutils)uniq invocation.             Uniquify files.
* unlink: (coreutils)unlink invocation.         Removal via unlink(2).
* updatedb: (find)Invoking updatedb.            Building the locate database.
* uptime: (coreutils)uptime invocation.         Print uptime and load.
* users: (coreutils)users invocation.           Print current user names.
* vdir: (coreutils)vdir invocation.             List directories verbosely.
* wc: (coreutils)wc invocation.                 Line, word, and byte counts.
* who: (coreutils)who invocation.               Print who is logged in.
* whoami: (coreutils)whoami invocation.         Print effective user ID.
* xargs: (find)Invoking xargs.                  Operating on many files.
* yes: (coreutils)yes invocation.               Print a string indefinitely.
* zcat: (gzip)Overview.                         Decompression to stdout.
* zdiff: (gzip)Overview.                        Compare compressed files.
* zforce: (gzip)Overview.                       Force .gz extension on files.
* zgrep: (gzip)Overview.                        Search compressed files.
* zmore: (gzip)Overview.                        Decompression output by pages.

Kernel
* GRUB: (grub).                 The GRand Unified Bootloader
* grub-dev: (grub-dev).         The GRand Unified Bootloader Dev
* grub-install: (grub)Invoking grub-install.
                                Install GRUB on your drive
* grub-mkconfig: (grub)Invoking grub-mkconfig.
                                Generate GRUB configuration
* grub-mkpasswd-pbkdf2: (grub)Invoking grub-mkpasswd-pbkdf2.
* grub-mkrelpath: (grub)Invoking grub-mkrelpath.
* grub-mkrescue: (grub)Invoking grub-mkrescue.
                                Make a GRUB rescue image
* grub-mount: (grub)Invoking grub-mount.
                                Mount a file system using GRUB
* grub-probe: (grub)Invoking grub-probe.
                                Probe device information
* grub-script-check: (grub)Invoking grub-script-check.

Libraries
* RLuserman: (rluserman).       The GNU readline library User's Manual.

Math
* bc: (bc).                     An arbitrary precision calculator language.

Network applications
* Wget: (wget).                 Non-interactive network downloader.

Texinfo documentation system
* info stand-alone: (info-stnd).
                                Read Info documents without Emacs.

Text creation and manipulation
* Diffutils: (diffutils).       Comparing and merging files.
* grep: (grep).                 Print lines that match patterns.
* sed: (sed).                   Stream EDitor.  ):** Memisahkan File: dir,	Node: Top	This is the top of the INFO tree

  This (the Directory node) gives a menu of major topics.
  Typing "q" exits, "H" lists all Info commands, "d" returns here,
  "h" gives a primer for first-timers,
  "mEmacs<Return>" visits the Emacs manual, etc.

  In Emacs, you can click mouse button 2 on a menu item or cross reference
  to select it.

* Menu:

Basics
* Common options: (coreutils)Common options.
* Coreutils: (coreutils).       Core GNU (file, text, shell) utilities.
* Date input formats: (coreutils)Date input formats.
* File permissions: (coreutils)File permissions.
                                Access modes.
* Ed: (ed).                     The GNU line editor
* Finding files: (find).        Operating on files matching certain criteria.
* Time: (time).                 time

Compression
* Gzip: (gzip).                 General (de)compression of files (lzw).

Editors
* nano: (nano).                 Small and friendly text editor.

General Commands
* Screen: (screen).             Full-screen window manager.

GNU organization
* Maintaining Findutils: (find-maint).
                                Maintaining GNU findutils

GNU Utilities
* dirmngr-client: (gnupg).      X.509 CRL and OCSP client.
* dirmngr: (gnupg).             X.509 CRL and OCSP server.
* gpg-agent: (gnupg).           The secret key daemon.
* gpg2: (gnupg).                OpenPGP encryption and signing tool.
* gpgsm: (gnupg).               S/MIME encryption and signing tool.

Individual utilities
* arch: (coreutils)arch invocation.             Print machine hardware name.
* b2sum: (coreutils)b2sum invocation.           Print or check BLAKE2 digests.
* base32: (coreutils)base32 invocation.         Base32 encode/decode data.
* base64: (coreutils)base64 invocation.         Base64 encode/decode data.
* basename: (coreutils)basename invocation.     Strip directory and suffix.
* basenc: (coreutils)basenc invocation.         Encoding/decoding of data.
* cat: (coreutils)cat invocation.               Concatenate and write files.
* chcon: (coreutils)chcon invocation.           Change SELinux CTX of files.
* chgrp: (coreutils)chgrp invocation.           Change file groups.
* chmod: (coreutils)chmod invocation.           Change access permissions.
* chown: (coreutils)chown invocation.           Change file owners and groups.
* chroot: (coreutils)chroot invocation.         Specify the root directory.
* cksum: (coreutils)cksum invocation.           Print POSIX CRC checksum.
* cmp: (diffutils)Invoking cmp.                 Compare 2 files byte by byte.
* comm: (coreutils)comm invocation.             Compare sorted files by line.
* cp: (coreutils)cp invocation.                 Copy files.
* csplit: (coreutils)csplit invocation.         Split by context.
* cut: (coreutils)cut invocation.               Print selected parts of lines.
* date: (coreutils)date invocation.             Print/set system date and time.
* dd: (coreutils)dd invocation.                 Copy and convert a file.
* df: (coreutils)df invocation.                 Report file system usage.
* diff: (diffutils)Invoking diff.               Compare 2 files line by line.
* diff3: (diffutils)Invoking diff3.             Compare 3 files line by line.
* dir: (coreutils)dir invocation.               List directories briefly.
* dircolors: (coreutils)dircolors invocation.   Color setup for ls.
* dirname: (coreutils)dirname invocation.       Strip last file name component.
* du: (coreutils)du invocation.                 Report file usage.
* echo: (coreutils)echo invocation.             Print a line of text.
* env: (coreutils)env invocation.               Modify the environment.
* expand: (coreutils)expand invocation.         Convert tabs to spaces.
* expr: (coreutils)expr invocation.             Evaluate expressions.
* factor: (coreutils)factor invocation.         Print prime factors
* false: (coreutils)false invocation.           Do nothing, unsuccessfully.
* find: (find)Invoking find.                    Finding and acting on files.
* fmt: (coreutils)fmt invocation.               Reformat paragraph text.
* fold: (coreutils)fold invocation.             Wrap long input lines.
* groups: (coreutils)groups invocation.         Print group names a user is in.
* gunzip: (gzip)Overview.                       Decompression.
* gzexe: (gzip)Overview.                        Compress executables.
* head: (coreutils)head invocation.             Output the first part of files.
* hostid: (coreutils)hostid invocation.         Print numeric host identifier.
* hostname: (coreutils)hostname invocation.     Print or set system name.
* id: (coreutils)id invocation.                 Print user identity.
* install: (coreutils)install invocation.       Copy files and set attributes.
* join: (coreutils)join invocation.             Join lines on a common field.
* kill: (coreutils)kill invocation.             Send a signal to processes.
* link: (coreutils)link invocation.             Make hard links between files.
* ln: (coreutils)ln invocation.                 Make links between files.
* locate: (find)Invoking locate.                Finding files in a database.
* logname: (coreutils)logname invocation.       Print current login name.
* ls: (coreutils)ls invocation.                 List directory contents.
* md5sum: (coreutils)md5sum invocation.         Print or check MD5 digests.
* mkdir: (coreutils)mkdir invocation.           Create directories.
* mkfifo: (coreutils)mkfifo invocation.         Create FIFOs (named pipes).
* mknod: (coreutils)mknod invocation.           Create special files.
* mktemp: (coreutils)mktemp invocation.         Create temporary files.
* mv: (coreutils)mv invocation.                 Rename files.
* nice: (coreutils)nice invocation.             Modify niceness.
* nl: (coreutils)nl invocation.                 Number lines and write files.
* nohup: (coreutils)nohup invocation.           Immunize to hangups.
* nproc: (coreutils)nproc invocation.           Print the number of processors.
* numfmt: (coreutils)numfmt invocation.         Reformat numbers.
* od: (coreutils)od invocation.                 Dump files in octal, etc.
* paste: (coreutils)paste invocation.           Merge lines of files.
* patch: (diffutils)Invoking patch.             Apply a patch to a file.
* pathchk: (coreutils)pathchk invocation.       Check file name portability.
* pr: (coreutils)pr invocation.                 Paginate or columnate files.
* printenv: (coreutils)printenv invocation.     Print environment variables.
* printf: (coreutils)printf invocation.         Format and print data.
* ptx: (coreutils)ptx invocation.               Produce permuted indexes.
* pwd: (coreutils)pwd invocation.               Print working directory.
* readlink: (coreutils)readlink invocation.     Print referent of a symlink.
* realpath: (coreutils)realpath invocation.     Print resolved file names.
* rm: (coreutils)rm invocation.                 Remove files.
* rmdir: (coreutils)rmdir invocation.           Remove empty directories.
* runcon: (coreutils)runcon invocation.         Run in specified SELinux CTX.
* sdiff: (diffutils)Invoking sdiff.             Merge 2 files side-by-side.
* seq: (coreutils)seq invocation.               Print numeric sequences
* sha1sum: (coreutils)sha1sum invocation.       Print or check SHA-1 digests.
* sha2: (coreutils)sha2 utilities.              Print or check SHA-2 digests.
* shred: (coreutils)shred invocation.           Remove files more securely.
* shuf: (coreutils)shuf invocation.             Shuffling text files.
* sleep: (coreutils)sleep invocation.           Delay for a specified time.
* sort: (coreutils)sort invocation.             Sort text files.
* split: (coreutils)split invocation.           Split into pieces.
* stat: (coreutils)stat invocation.             Report file(system) status.
* stdbuf: (coreutils)stdbuf invocation.         Modify stdio buffering.
* stty: (coreutils)stty invocation.             Print/change terminal settings.
* sum: (coreutils)sum invocation.               Print traditional checksum.
* sync: (coreutils)sync invocation.             Sync files to stable storage.
* tac: (coreutils)tac invocation.               Reverse files.
* tail: (coreutils)tail invocation.             Output the last part of files.
* tee: (coreutils)tee invocation.               Redirect to multiple files.
* test: (coreutils)test invocation.             File/string tests.
* timeout: (coreutils)timeout invocation.       Run with time limit.
* touch: (coreutils)touch invocation.           Change file timestamps.
* tr: (coreutils)tr invocation.                 Translate characters.
* true: (coreutils)true invocation.             Do nothing, successfully.
* truncate: (coreutils)truncate invocation.     Shrink/extend size of a file.
* tsort: (coreutils)tsort invocation.           Topological sort.
* tty: (coreutils)tty invocation.               Print terminal name.
* uname: (coreutils)uname invocation.           Print system information.
* unexpand: (coreutils)unexpand invocation.     Convert spaces to tabs.
* uniq: (coreutils)uniq invocation.             Uniquify files.
* unlink: (coreutils)unlink invocation.         Removal via unlink(2).
* updatedb: (find)Invoking updatedb.            Building the locate database.
* uptime: (coreutils)uptime invocation.         Print uptime and load.
* users: (coreutils)users invocation.           Print current user names.
* vdir: (coreutils)vdir invocation.             List directories verbosely.
* wc: (coreutils)wc invocation.                 Line, word, and byte counts.
* who: (coreutils)who invocation.               Print who is logged in.
* whoami: (coreutils)whoami invocation.         Print effective user ID.
* xargs: (find)Invoking xargs.                  Operating on many files.
* yes: (coreutils)yes invocation.               Print a string indefinitely.
* zcat: (gzip)Overview.                         Decompression to stdout.
* zdiff: (gzip)Overview.                        Compare compressed files.
* zforce: (gzip)Overview.                       Force .gz extension on files.
* zgrep: (gzip)Overview.                        Search compressed files.
* zmore: (gzip)Overview.                        Decompression output by pages.

Kernel
* GRUB: (grub).                 The GRand Unified Bootloader
* grub-dev: (grub-dev).         The GRand Unified Bootloader Dev
* grub-install: (grub)Invoking grub-install.
                                Install GRUB on your drive
* grub-mkconfig: (grub)Invoking grub-mkconfig.
                                Generate GRUB configuration
* grub-mkpasswd-pbkdf2: (grub)Invoking grub-mkpasswd-pbkdf2.
* grub-mkrelpath: (grub)Invoking grub-mkrelpath.
* grub-mkrescue: (grub)Invoking grub-mkrescue.
                                Make a GRUB rescue image
* grub-mount: (grub)Invoking grub-mount.
                                Mount a file system using GRUB
* grub-probe: (grub)Invoking grub-probe.
                                Probe device information
* grub-script-check: (grub)Invoking grub-script-check.

Libraries
* RLuserman: (rluserman).       The GNU readline library User's Manual.

Math
* bc: (bc).                     An arbitrary precision calculator language.

Network applications
* Wget: (wget).                 Non-interactive network downloader.

Texinfo documentation system
* info stand-alone: (info-stnd).
                                Read Info documents without Emacs.

Text creation and manipulation
* Diffutils: (diffutils).       Comparing and merging files.
* grep: (grep).                 Print lines that match patterns.
* sed: (sed).                   Stream EDitor.   murni sebagai **Notice / Announcement** (tidak lagi dihitung di , , maupun ). Insiden aktif distandarkan ke , , dan  di seluruh backend, frontend, laporan, dan Message Box.
- **Migrasi DB Idempoten ():** Menambahkan konversi otomatis  dan  pada tabel .
- **Kebijakan Environment Seragam (, , , ):** Menambahkan  (, , ) sehingga  tidak lagi jatuh ke . Menambahkan pembedaan service inti vs sekunder, hysteresis 3 snapshot untuk , serta deteksi  untuk path FIM kritis.
- **UI & Leksikon ():** Memperbarui badge, filter, modal, dashboard KPI (), label  / , dan label ambang batas ().


### Versi v0.5.85

- Menambahkan dukungan `minimizable`, `minimized`, `escEnabled`, `@minimize`, dan slot `#subheader` pada `NocModal.vue`.
- Memigrasikan `StorageTriageModal`, `WorkspaceServiceLogModal`, `ServerFullReportModal`, `PackageLogsModal`, dan `UserActivityModal` ke fondasi `NocModal` + `NocButton` (+ `NocBadge`). Total 38 modal aktif kini terstandarisasi.


### Versi v0.5.84

- Menambahkan ikon kalender, asosiasi `for`/`id`, `aria-label`, `placeholder="YYYY-MM-DD"`, dan `min-width: 96px` pada filter rentang tanggal di `AuditFilterBar.vue` serta memindahkan warna `.noc-date-range` di `components.css` ke token semantik.


### Versi v0.5.83

- Menambahkan asosiasi `for`/`id` pada input Username, Password, dan 2FA di `LoginModal.vue` (terverifikasi via Moli semantic tree).
- Menyembunyikan `SettingsUsersDirectory` di `SettingsView.vue` bila pengguna tidak memiliki izin `can_manage_users`, `can_manage_viewers`, atau `is_master_admin`.
- Menyeragamkan label status host di `AssetServersTable.vue` (`LIVE`/`DOWN` -> `ONLINE`/`OFFLINE`) agar konsisten dengan `DashboardAssetsTable.vue`.


### Versi v0.5.82

- Menghapus seluruh 15 atribut inline `style="..."` statis tersisa pada 9 komponen aktif dan menggantinya dengan variabel token CSS semantik serta kelas utilitas Tailwind (`AuditView`, `Navbar`, `NavbarUserMenu`, `LoginModal`, `IncidentView`, `DashboardAssetsToolbar`, `DashboardKpiBanner`, `WorkspaceLogsTab`, `WorkspaceOverviewTab`).


### Versi v0.5.81

- Standardisasi komponen dasar antarmuka: menambahkan `NocButton.vue`, `NocBadge.vue`, `NocModal.vue`, dan `NocPrimitives.spec.ts`.
- Migrasi 33 modal aktif (common, terminal, settings, assets, dashboard, incidents, workspace) ke fondasi `NocModal` + `NocButton` + `NocBadge` (-493 baris bersih pada 36 file).
- Pembersihan total `!important` (55 -> 17; `ServerWorkspaceTerminal.vue`: 38 -> 0) dan warna hex hardcode pada `ServerWorkspaceTerminal.vue`, `TerminalTitlebar.vue`, dan `FileManagerHeaderBar.vue`.


### Versi v0.5.80

### Batch 2 Reliability, Testing & CI Hardening
- **Backend (`server/`):** Enforced `require_unlock=True` on `POST /api/servers/{sid}/files/storage-reclaim`; auto-resolved duplicate active incidents on concurrent `/api/report` (keeping oldest canonical row with `resolved_note='dedup'`); removed blocking `check_all_servers_stale(db)` from `GET /api/problems`.
- **Agent (`agent-go/`):** Added `smokeCheckBinary(tmpPath)` (`-h`, 3s timeout, exit 0/2) before root OTA `os.Rename`; extracted `tailString` helper in `apt_shell.go`; added unit tests in `internal/interactive/interactive_test.go` and `internal/filemgr/storage_triage_test.go`.
- **Tooling & CI:** Added `arm64` static binary build (`pantau-agent-arm64`) to `tools/sop_release.py`; added `.github/workflows/ci.yml` running `tools/run_ci.py` on push/PR to `main`.


### Versi v0.5.79

### Audit Remediation (Security, Reliability & Hygiene)
- **Backend (`server/`):** Closed case-sensitivity `unit="shell"` RBAC bypass and viewer access on `/api/logs/request*`; tightened CSRF `X-Api-Key` exemption via regex `^/api/logs/\\d+/(?:status|progress|result)$` and added CORS `PATCH`; added tab perm check on `/ports`; fixed manual Auto-Fix when policy is `off`, scoped AI briefing error fingerprint, `maintenance` int validation, and `404` on missing network device; added `pending > 5m` OTA timeout, hardened `/install` script (`curl -K -`, HTTP 200 check, JSON escaping, `visudo` error fail); removed stale `0.4.46` fallback and dead `schemas/telemetry.py`.
- **Agent (`agent-go/`):** Fixed `controlws` session-map pointer-identity race, shutdown PTY leak, concurrency caps (8), and critical-frame send timeout; fixed FIM `pantau-file` JSON stdin contract, `dir_shallow` enforcement, `fimMu` file lock, and `/proc`/`/sys` block; hardened `binary_url` traversal, firewall port/proto validation & cache invalidation, `validProcessRe`, `user_create` password redaction, `isBlockedPath` ancestors, webserver allowlist, OTA rollback error reporting, and `Process.Release`; switched `auth.log` reader to 2MB tail seek and `apt_shell` to byte-tail + process-group kill; added unit tests and rebuilt `pantau-agent` static binary.
- **Frontend (`frontend/`):** Added Vite `/ws` dev proxy; checked `res.ok` and separated `tabAbortController` in `useWorkspaceState`; stopped APT background poll on host switch with `targetSid` guards; prevented silent close on failed terminal lock; added sequence guards in `EndpointDetailPane` and `useIncidentView`; hardened `exportReports` (`win.opener = null`, `'` escape); standardized `isViewerUser()`; removed dead assets and `i18n/id.js`.
- **Tools & Docs:** Set `server/.env` mode `600`; added DB-name assertion before `drop_all()` in `run_ci.py`; added `flock` and `gzip -t` in `backup_db.sh`; enforced `shell=False` in `sop_release.py`; hardened `install-server.sh` (`MYSQL_PWD`, `cut -d= -f2-`, chmod `.env`, fail on health-check timeout, copy agent binaries); aligned `sop-pantau`, `DEVELOPMENT.md`, `WORKFLOW_RULES.md`, `PRD.md`, and `seed_fleet_telemetry.py`.


### Versi v0.5.78

Enhance Linear Minimal, PatternFly, and Grafana UI styles with cleaner spacing, non-uppercase calm headings, neutral panel borders, and comfortable table cell padding.


### Versi v0.5.77

Import uiStyles.css after style.css in main.js so UI Design Style overrides are not clobbered by base .noc-panel rules.


### Versi v0.5.76

Upgrade uiStyles.css so Linear Minimal, PatternFly Enterprise, Carbon Dense, and Grafana Calm distinctly transform panel framing, corner geometry, heading typography, and table structure.


### Versi v0.5.75

Add modular data-ui-style design layer (Default NOC, Linear Minimal, PatternFly Enterprise, Carbon Dense, Grafana Calm) independent of Color Theme, Accent, and Density in ThemeCustomizerModal.


### Versi v0.5.74

Expose NocSelect fetch-limit selector in AuditFilterBar, replace button-like role/2FA badges in SettingsProfile2FaGrid with plain text/dot indicators, and add ServerWorkspaceModal smoke mount test.


### Versi v0.5.73

Import watch from vue in ServerWorkspaceModal.vue so the workspace modal opens without ReferenceError.


### Versi v0.5.72

Load ServerWorkspaceModal sub-tab data on demand, remove duplicate Terminal button and button-like AUTO .bak badge from FileManagerActionBar, and catch WebSocketDisconnect/CancelledError cleanly in api_agent_control_ws.


### Versi v0.5.71

Remove redundant Analysis button and duplicate AiAdvisoryModal from IncidentView (AiSummaryBanner already handles /api/problems/ai-briefing), shorten ProblemDetailModal tooltips, and drop unused computed.


### Versi v0.5.70

Replace remaining button-like count badges in WorkspaceCronTab and WorkspaceProcessesTab with plain text and codify the Zero Button-Like Metadata rule in GEMINI.md.


### Versi v0.5.69

Replace bordered button-like read-only count and status badges in WorkspaceFimTab, WorkspaceCronTab, and WorkspaceSslTab with plain text and dot status indicators.


### Versi v0.5.68

Replace button-like cyan bordered badge on WorkspaceHardwareCard with plain read-only Platform label.


### Versi v0.5.67

Shorten WorkspaceCommandDeck tooltips to crisp one-line descriptions.


### Versi v0.5.66

Restore compact 28x28 icon + informative tooltip buttons on WorkspaceCommandDeck.vue while keeping clear disabled tooltips.


### Versi v0.5.65

Align WorkspaceCommandDeck labels/tooltips with the 4-Tier Button Standard and make AgentControlConn.enqueue cross-loop thread-safe.


### Versi v0.5.64

Add visible text labels to the 7 workspace command deck buttons, remove duplicate LIVE badge from Navbar, and align Login 2FA step with semantic theme tokens.


### Versi v0.5.63

Replace File Manager & Terminal PTY long-polling with persistent multiplexed WebSocket (/api/agent/control/ws), migrate control composables to strict TypeScript, and add automated integration tests.


### Versi v0.5.62

### v0.5.62
- **Backend ():** Memperbaiki  pada  (berdampak pada analisis log & keamanan host) dan mengamankan  dengan .
- **Backend ():** Mengamankan pembacaan  dengan  agar tidak gagal jika objek parsial tidak memiliki atribut x86_64.
- **Testing & CI (, , ):** Menggunakan  dan  dari  () agar perbandingan  konsisten UTC, serta menambahkan  dan  ke .


### Versi v0.5.61

- **Dashboard Layout & Accessibility:** Fixed nested interactive buttons inside anchor tag on KPI card, converted clickable severity tiles and resource peak/SLA elements to semantic buttons, and balanced KPI card vertical alignment.
- **Responsive & Theme Consistency:** Updated severity grid to `grid-cols-3 sm:grid-cols-5`, search input to `w-full sm:w-56`, and replaced hardcoded gray classes in `DashboardIncidentsPanel.vue` and `DashboardAssetsTable.vue` with semantic `noc-*` theme variables.
- **Table & Grid Parity:** Added active sort column/direction indicators in `DashboardAssetsTable.vue`, removed duplicate `OFFLINE` badge in the Incidents column, bounded `DashboardIncidentsPanel.vue` scroll height (`max-h-[340px]` with sticky header), and added Storage metric bar to `DashboardAssetGrid.vue`.


### Versi v0.5.60

### Perbaikan (v0.5.60)\n- **Sinkronisasi Status Modal Detail Insiden (`ai_advisor_service.py`, `ProblemAiAnalysisPanel.vue`, `ProblemDetailModal.vue`):** Menyertakan `problem_state` (`resolved_at`, `resolved_note`, `acknowledged_by`, `is_ignored`) pada `get_incident_ai_status` dan `analyze_incident`, serta mem-polling status setiap 15 detik saat modal terbuka agar `ProblemDetailModal` otomatis beralih dari `ACTIVE` ke `CLOSED` saat insiden sudah pulih.


### Versi v0.5.59

### Perbaikan (v0.5.59)\n- **Penyaringan Unit & Port Konteks AI (`ai_context_service.py`, `ai_advisor_service.py`):** Mem-parsing JSON penuh sebelum penyaringan pada `_filter_host_systemd_units` dan `_compact_listening_ports` sehingga unit `certbot` serta `n_restarts` agen OTA benar-benar tersaring, memprioritaskan unit gagal & layanan aplikasi sebelum unit OS generik, serta melarang AI menganggap `/var/backups` kosong sebagai risiko kehilangan data.


### Versi v0.5.58

### Perbaikan (v0.5.58)\n- **Insiden Endpoint Aktif di Host Workspace (`server_actions_service.py`):** Menghapus filter `ServerProblem.probe_id.is_(None)` pada `open_probs` di `get_server_problems_payload` agar insiden `probe_failed` aktif tampil konsisten di tab *Incidents* Host Workspace.\n- **Prioritas Port TCP di Konteks AI (`ai_context_service.py`):** Menambahkan `_compact_listening_ports` untuk menempatkan port TCP terlebih dahulu dengan format ringkas sehingga port layanan (mis. `1024`, `3000`, `4433` pada `meshcentral`) tidak terpotong oleh entri UDP.


### Versi v0.5.57

### Perbaikan (v0.5.57)\n- **Konteks & Aturan Perintah Insiden Endpoint AI (`ai_context_service.py`, `ai_advisor_service.py`):** Menambahkan `listening_ports` ke `_select_extras_for_incident` untuk insiden `probe_failed` serta menyaring `systemd_units` dari unit non-daemon, dan mewajibkan AI memeriksa port aktual dari `listening_ports` sebelum menyarankan perintah `curl`/`ss` atau restart layanan.


### Versi v0.5.56

### Perbaikan (v0.5.56)\n- **Konteks & Prompt Analisis Kesehatan Host AI (`ai_context_service.py`, `ai_advisor_service.py`):** Menambahkan `probe_targets` dan `details` insiden ke `build_host_health_context`, menyertakan status probe pada fingerprint cache analisis, menyaring `_NON_DAEMON_UNITS` serta `n_restarts` agen OTA dari `systemd_units`, dan memperketat aturan prompt agar AI tidak menyalahkan `certbot`/sertifikat TLS saat sertifikat masih valid atau error berupa *HTTP timeout*.


### Versi v0.5.55

### Penyempurnaan (v0.5.55)\n- **Guardrail Layanan Esensial (Backend, Go Agent & Frontend):** Menyinkronkan daftar layanan esensial (`pantau-agent`, `pantau-server`, `sshd`, `systemd`, `dbus`, `networkmanager`, `networking`, `udev`, `journald`, `polkit`, `getty`, `logind`, `cloudflared`, `ufw`, `firewalld`) pada UI (`useWorkspaceServices.js`, `WorkspaceServiceActionMenu.vue`), backend (`server_actions_service.py`, `server_workspace_inspect_service.py`), dan agen Go (`purge_service.go`). Aksi `Delete`, `Purge`, `Stop`, dan `Disable Autostart` pada layanan esensial kini diblokir baik di antarmuka maupun API.


### Versi v0.5.54

### Penyempurnaan (v0.5.54)\n- **Label & Aksi Layanan Terpantau (`WorkspaceMonitoredServicesCard.vue`, `WorkspaceServiceActionMenu.vue`, `WorkspaceServicesTab.vue`, `useWorkspaceServices.js`):** Mengubah label tombol `Monitor Service` menjadi `Add Service` dan menambahkan aksi `Delete` di menu `Actions` untuk menghapus entri layanan dari daftar pantauan Pantau Server tanpa memodifikasi server klien.\n- **Penutupan Insiden Otomatis (`server/services/server_workspace_inspect_service.py`):** Saat layanan dihapus dari daftar pantauan via `delete_monitored_service_entry`, insiden terbuka `service_down`/`service_flapping` terkait otomatis diselesaikan (`service_deleted`).


### Versi v0.5.53

### Perbaikan (v0.5.53)\n- **Kejelasan Aksi Layanan Terpantau (`WorkspaceServiceActionMenu.vue`, `WorkspaceMonitoredServicesCard.vue`, `useWorkspaceServices.js`):** Menonaktifkan tombol `Restart`, `Start`, `Stop`, dan `Ignore` dengan tooltip alasan yang spesifik pada rekaman berstatus `STALE` atau rekaman proses yang tidak memiliki unit `systemd` di host, serta menampilkan pesan langsung `Stale record — click Clean to remove` pada kolom Info agar operator tidak salah mengeksekusi `Restart Service`.


### Versi v0.5.52

### Perbaikan (v0.5.52)\n- **Evaluasi Insiden Layanan Terpantau ():** Menghapus filter `CRITICAL_SERVICES or is_core` pada daftar `Service` terpantau agar seluruh layanan non-ignored di *Monitored Services* (termasuk layanan *auto-discovery* seperti `ollama`) memicu insiden `service_down` ketika mati, sambil tetap menyaring unit non-daemon dan duplikat alias port.\n- **Uji Regresi ():** Menambahkan kasus uji `test_auto_discovered_monitored_service_alerts_when_down`.


### Versi v0.5.51

- **UI/Modal Minimize**: Memperjelas label judul dan subjudul pada `MinimizedModalsTray.vue` serta 6 modal terkait (`ProblemDetailModal`, `ServerFullReportModal`, `StorageTriageModal`, `UserActivityModal`, `PackageLogsModal`, `WorkspaceServiceLogModal`).


### Versi v0.5.50

- **UI/Modal Minimize**: Menambahkan composable `useModalMinimize.ts` dan komponen `MinimizedModalsTray.vue` terpusat di `App.vue` bersama `WorkspaceShelfTray.vue`, serta tombol minimize pada `StorageTriageModal`, `ServerFullReportModal`, `WorkspaceServiceLogModal`, `PackageLogsModal`, `UserActivityModal`, dan `ProblemDetailModal`.


### Versi v0.5.49

Added matching aria-label to all 50 icon-only buttons across 26 Vue components, enforced title + aria-label for every icon-only button in tools/quality_gate.py, upgraded all WorkspaceCommandDeck and action tooltips in frontend/src/i18n/en.js to describe concrete actions and consequences, clarified Monitored Servers KPI and Processes / Cron & Timers tab labels, and synced WORKFLOW_RULES.md.


### Versi v0.5.48

Added WORKFLOW_RULES.md documenting all verified rules, RBAC matrix, thresholds, Auto-Fix limits, system guardrails, OTA/retention parameters, and tooltip/UI standards. Fixed missing timedelta import in maintenance_service.py for weekly overnight maintenance windows and added regression check in quality_gate.py.


### Versi v0.5.47

Raised telemetry ingestion caps to 500 services and 1000 FIM paths and skipped missing-item sweeps when truncated, required Command.status in (success, executed) before enabling Proxmox HA auto-revive protection, and anchored executing OTA timeout to execution start time (coalesce executed_at, created_at) without extending on retries.


### Versi v0.5.46

Replaced all 51 remaining native <select> elements across 33 components with NocSelect.vue (dark-mode Teleported dropdown with Escape/Tab/keyboard support), enforced zero-native-select rule in quality_gate.py, clamped Catmull-Rom spline control points to plot bounds in usePerfCharts.js/NocChartCard.vue, guarded ReportPreviewModal.vue and AssetTableView.vue against network scope mismatch, and added disk_max_pct backfill + faster 168h catch-up to rollup_sys_snapshots_hourly.


### Versi v0.5.45

Includes all 16 backend, frontend, and quality-gate fixes (v0.5.44 only bumped version files without --extra-files): SLA period availability and bounded 2h raw snapshot fallback, latest-id disks/net in workspace history, PKG_LIST JSON validation and stale SHELL timeout, operator message updates and SQL RBAC push-down, audit meta/label search and SSH paren fix, frontend async race and wall-clock lease countdown fixes, scoped ResolvedIncidentsTable MTTR ribbon, and NocSelect Tab/disabled arrow navigation.


### Versi v0.5.44

Fixed SLA report period availability calculation and bounded 2h raw snapshot fallback (eliminated multi-minute scan), removed lexicographical MAX() on JSON TEXT columns in workspace performance history, validated PKG_LIST JSON and expired orphaned SHELL LogRequests, added operator message updates and SQL RBAC push-down before LIMIT, fixed audit meta/label search and SSH paren trimming, resolved frontend async races and wall-clock lease countdowns (useServiceLogModal, useWorkspaceActions, useUserActivity, useEndpointInventory, useWorkspaceConsole, useFileManagerNav/Ops), scoped ResolvedIncidentsTable MTTR ribbon to active filters, and improved NocSelect Tab/disabled keyboard handling.


### Versi v0.5.43

Perbaikan menyeluruh sisa temuan logika tingkat sedang: (1) Backend: wraparound counter 32-bit SNMP, prioritas error interface terberat, skip delta error poll pertama; perbaikan transisi degraded probe; dukungan weekly overnight & perpanjangan overlap jendela maintenance; isolasi cooldown disk_usage per mount, deteksi OTA aktif di luar Auto-Fix, penerusan flag operator_stopped/oom_killed manual, penghentian penurunan ambang SSH global, dan skip block_ip gagal; perlindungan rule permanent Trusted SSH, izin granular create/revoke, dan pencegahan penghapusan trust session saat accounts kosong; perlindungan ignore duration di retention prune; perbaikan routing tab operator_messages; serta pembatasan purge_service ke nama unit. (2) Agen Go: guard underflow CPU, exact match lo & socket port, deduplikasi Let's Encrypt fullchain & pembulatan floor hari kedaluwarsa SSL, deteksi event chmod/chown di FIM, dukungan idle '?' & nobody di accounts, perbaikan pemotongan nama paket dnf/yum, penghapusan duplikat iptables unblock, serta batas baca nativeCat/nativeTail. (3) Frontend: sanitasi formatBytes & NaN tanggal (+ unit test formatters.spec.ts), sticky toast saat hover, pembatalan promise confirmAction lama, sort aset transitif, filter resolved di tab masalah host, refresh tunggal pada blokir banyak IP, parseUtcDate di APT runner & guard pindah host, clamp bar storage 100%, toast error di IgnoreProblemModal, dan penghapusan duplikat useModalEsc.


### Versi v0.5.42

Perbaikan menyeluruh hasil audit logika & algoritma makro-mikro: (1) Backend: perbaikan kolom recorded_at pada pruning network_metrics, pencegahan deadlock gap >=48j pada rollup sys_snapshots_hourly, perbaikan re-probe 30 detik check_server_stale, pencegahan badai retry 0.5 detik AI briefing & penyelarasan context_hash AI, atribusi auto_fix_success per jenis aksi, deduplikasi insiden aktif, push-down RBAC sebelum LIMIT pada /api/problems, perbaikan urutan metrik perangkat jaringan (terbaru 500 baris), serta penguatan guardrail port manajemen firewall (mode/rule/range/reject). (2) Agen Go: parsing timestamp spasi OOM kernel, batas memori 256KB buffer PTY pending, pengecekan status kritis NVMe & atribut smartctl, perbaikan substring 'inactive' sebagai 'active' pada ufw, serta konsistensi urutan rule/mode firewall. (3) Frontend: perbaikan getAttackerIps array, Escape NocSelect di fase window capture, boolean false di useModalEsc, pembersihan state sesi pada 401/403, reset server.value saat pindah host, pemuatan awal AuditView dengan query param, reset aiState di ProblemDetailModal, penyembunyian Download pada tab Network Devices, perbaikan rata-rata null pada Resource Overview, hourCycle h23 jam WITA, serta penguatan tools/quality_gate.py dan tes regresi.


### Versi v0.5.41

Menghidupkan kembali agregasi otomatis sys_snapshots_hourly sebelum pruning data mentah, membatasi bagian sensitif pada /api/reports/server/{id} sesuai izin granular operator/viewer, serta menyeragamkan seluruh filter bar utama (Assets, Active/Resolved Incidents, Audit) menggunakan komponen NocSelect.


### Versi v0.5.40

Perbaikan menyeluruh hasil audit mendalam: (1) Keamanan: sanitasi header /install, fail-closed allowed_server_ids, proteksi path traversal truncate_log & batch_* File Manager, isolasi sesi Web Terminal per (user_id, server_id), pembatasan reset password & user scoping, izin trusted SSH, pencegahan kebocoran API key AI Advisor, dan pembatasan redirect X-Api-Key agen Go. (2) Kontrak & Agen Go: perbaikan firewall_port_rule, cron_add/toggle/delete, cron_jobs, storage_reclaim, storage_triage, PKG_LIST summary, smartctl exit bitmask, verifikasi ELF arch & fsync OTA, parsing sshd first-match-wins, timestamp OOM kernel, serta penghapusan teks Indonesia di accounts.go. (3) Integritas Backend: perbaikan regresi sid OTA manual, Auto-Fix update_agent params, timezone MySQL UTC (+00:00), retention pruning sys_snapshots/probe_logs/network_metrics/fim_events, perlindungan permanent ignore, penghentian badai re-analisis AI, timeout terminal SHELL, SSL expired, dan severity Tier 3. (4) Frontend: perbaikan confirmAction object, konfirmasi & error handling Network Device, paginasi TrustedSshPanel, z-index NocConfirmModal, kontras & Escape NocSelect, reset state lintas host, serta penguatan tools/quality_gate.py & tools/run_ci.py.


### Versi v0.5.39

Perbaikan terpadu pada frontend (NocSelect dark-mode + Teleport, notifikasi error jaringan), backend (normalisasi RBAC allowed_server_ids, deteksi arsitektur OTA, validasi password & auth key), dan agen Go (validasi wajib SHA-256 OTA, batas output purge_service, signature ukuran paket, serta timestamp login SSH).


### Versi v0.5.38

- **Fix (agent-go/internal/commands/purge_service.go):** Use runWrapper(config.PantauRestartCmd) for stop/disable and runWrapper(config.PantauAptCmd, "purge-pkg", pkg) when running non-root, with clear errors when wrapper lacks purge-pkg or for custom units requiring root.


### Versi v0.5.37

- **Fix (agent-go/internal/commands/purge_service.go):** Added unitPathVariants() so dpkg-query and rpm ownership lookups check both /usr/lib/ and /lib/ paths on usrmerge hosts.


### Versi v0.5.36

- **Fix (server/models/command.py, server/core/schema_sync.py):** Widened commands.action from VARCHAR(20) to VARCHAR(50) with idempotent startup migration so purge_service_preview (21 chars) succeeds.


### Versi v0.5.35

- **Fix ():** Fixed singular  URL typo to  for both  and  requests.


### Versi v0.5.34

- **Perbaikan Race Condition Riwayat Layanan & Sparkline:** Menambahkan `AbortController`, penjaga urutan request, dan reset state saat pergantian host/layanan pada `WorkspaceServiceHistoryPanel.vue`, `WorkspaceMetricsStrip.vue`, dan `useWorkspaceState.js` sehingga respons lambat dari host sebelumnya tidak lagi menimpa host aktif.\n- **Perbaikan Konversi Epoch UTC (-8 Jam):** Menambahkan helper `utc_timestamp` dan `mysql_utc_unix_ts` pada `server/core/time_utils.py` serta menerapkannya di `workspace_service.py`, `server_workspace_inspect_service.py`, dan `problem_service.py` agar `DATETIME` naive UTC dikonversi akurat menjadi epoch UTC tanpa tergeser zona waktu sesi MySQL/OS.\n- **Konsistensi Status Host Offline:** Mengganti badge statis `LIVE`/`Connected`/`UP` menjadi `LAST SNAPSHOT`/`Cached`/`OFFLINE` pada `WorkspaceMetricsStrip.vue`, `WorkspaceNetworkCard.vue`, `AiSummaryBanner.vue`, `WorkspaceMonitoredServicesCard.vue`, `WorkspaceServiceHistoryPanel.vue`, dan `ServerWorkspaceModal.vue` serta memetakan layanan host offline ke status `offline` di backend.


### Versi v0.5.33

- **Services Lifecycle (Backend, Go Agent & Frontend):**
  - Replaced misleading `Remove` action with three clear controls: `Ignore`/`Cancel Ignore` (opens duration + reason modal matching Dashboard), `Clean` (atomically removes stale service DB records with no metrics for >=15m while host is online), and `Purge` (stops, disables, and removes OS package via `apt-get purge`/`dnf remove` or custom `/etc/systemd/system/*.service` unit on client host).
  - Added `purge_service_preview` and `purge_service` commands in `agent-go/internal/commands/purge_service.go` with unit tests, critical-service blocklist, and dry-run preview.
  - Added `POST /api/servers/{sid}/services/clean-stale` and `GET /api/servers/{sid}/commands/{cmd_id}`, requiring `can_services` + `can_apt` (or `master-admin`) and exact `confirm_name` for `purge_service`, with automatic DB cleanup and AuditLog recording.
  - Simplified monitored service menu labels (`Restart`, `Start`, `Stop`, `History`, `Logs`, `Ignore`/`Cancel Ignore`, `Purge`) and added `STALE`/`IGNORED` badges in `WorkspaceMonitoredServicesCard.vue`.


### Versi v0.5.32

- Exclude pantau-server, agent_pantau, and pantau-agent from Auto-Fix restart execution.
- Suppress spurious service_down alerts for pantau-server/agent units during server startup grace window.


### Versi v0.5.31

- Enrich pantau-agent systemd unit telemetry with boot state, memory usage, description, and stopped/failed units.
- Scope service_down self-action suppression to target service restart/reboot near incident start so agent OTA never masks real outages.
- Enable service_down alerts for non-ignored core monitored services while deduplicating legacy port-covered aliases.
- Automatically invalidate and refresh stale AI Assets Briefings when incident counts, ignored status, or model configuration change.
- Polish Audit Trail LIVE badge styling and widen Asset Inventory Platform hardware model column.


### Versi v0.5.30

### v0.5.30 (2026-12-22)\n- **Fix (Backend Runtime):** Fixed `AuditLog(meta=...)` on `SHELL` requests (`agent_dispatch_service.py`), `get_go_agent_binary_meta` import (`server_actions_service.py`), `parse_allowed_server_ids()` in AI Advisor/Context (`ai_context_service.py`, `ai_advisor_service.py`), `ServerProblem.resolved_at.is_(None)` active incident counting & indexed metric lookups (`report_service.py`), reachable `port_conflict` guard (`auto_fix_service.py`), and `stop_service`/`start_service` matching + indexed snapshot ordering (`problem_service.py`, `server_inventory_service.py`).\n- **Fix (RBAC & Master-Admin Concealment):** Scoped `/api/users/metadata` and blocked global `POST /api/servers` for scoped operators, enforced `can_services` on service history, and masked master-admin actors as `System` across `workspace_service.py`, `server_fim_service.py`, `operator_message_service.py`, `network_device_service.py`, and `problem_query_service.py` via `core/utils.py`.\n- **Fix (Go Agent):** Replaced `ptmx.Fd()` with `SyscallConn().Control()` (`pty_terminal.go`), replaced broken `/proc/net/fib_trie` parser with `net.Interfaces()` (`sysinfo.go`), moved `ps` `comm` column last (`sysinfo.go`), switched `lsblk` to `-J` JSON (`smart.go`), added `--- IPTABLES` root separator and `[::1]` bracket trim (`cron_fw_ports_ssl.go`), and added `WaitDelay` + `ctx.Done()` handling in `apt_shell.go`.\n- **Test (Regression):** Added Go unit tests in `security_test.go` & `sysinfo_test.go` and Python suite `tools/test_v0530_audit_fixes.py`.


### Versi v0.5.29

### v0.5.29 (2026-12-22)\n- **Fix (Dashboard 0 HOST Deadlock):** Added `serversInFlight` / `problemsInFlight` guards to `fetchServers()` and `fetchProblems()` in `frontend/src/stores/controlPlane.ts` so the 3-second polling interval never aborts an in-flight request (which previously left `servers.value` empty forever whenever `/api/servers` took >3s over a slow link). Flags reset on `handleLogout`.


### Versi v0.5.28

### v0.5.28 (2026-12-22)\n- **Perf (Dashboard & Services API):** Replaced full-range `MAX(id) GROUP BY` queries on `metrics` in `server/services/server_inventory_service.py` and `server/services/workspace_service.py` with indexed `ORDER BY timestamp DESC, id DESC LIMIT 1` lookups using `idx_metrics_service_ts`, cutting `GET /api/servers` latency from ~11s to <0.5s (fixing the blank `0 HOST` flash during load).


### Versi v0.5.27

### v0.5.27 (2026-12-22)\n- **Fix (Socket-Activated Services):** Credited ports reported under `systemd` (e.g. `cockpit.socket` on port 9090) in `seen_svc_ports` and recorded `up` (`Socket listening (systemd)`) on existing `is_core` services sharing that port in `server/services/telemetry_service.py`, without ever inserting a `systemd` row.


### Versi v0.5.26

### v0.5.26 (2026-12-22)\n- **Fix (Dashboard Services Count):** Computed `services_up` and `services_total` in `server/services/server_inventory_service.py` directly from latest `Metric` rows with alias/port deduplication and stale-`up` detection, matching `workspace_service.py`.\n- **Fix (Core Service Incident):** Added `zabbix-agent2` to `CRITICAL_SERVICES` in `server/services/problem_helpers.py` so stopping it triggers a `service_down:zabbix-agent2` incident.\n- **Fix (Missing i18n Keys):** Added `nav_status_all_secure`, `btn_saving`, and all missing report `col_*` keys to `frontend/src/i18n/en.js`, and made `dash_incidents_empty` stop claiming offline hosts are healthy.


### Versi v0.5.25

### v0.5.25 (2026-12-22)\n- **Fix (Telemetry Service Filter):** Rejected `port-*` and `systemd` fallback names during service ingestion in `server/services/telemetry_service.py` so socket-activated fallback rows (e.g. `systemd:9090`) cannot be re-inserted into the `services` table.


### Versi v0.5.24

### v0.5.24 (2026-12-22)\n- **Fix (Full Server Report 500):** Replaced undefined `host.hostname` with `srv.hostname` in `server/services/report_service.py:build_server_full_report_payload`.\n- **Fix (DB Pool Saturation):** Raised SQLAlchemy engine pool in `server/core/database.py` from `pool_size=10, max_overflow=20` to `pool_size=20, max_overflow=40, pool_timeout=15` (MariaDB `max_connections=151`, peak previously hit 30).\n- **Fix (Test Safety):** Patched `queue_auto_fix_plan` inside `tools/test_system_integrity.py` so running tests never dispatches real service restarts on production hosts.


### Versi v0.5.23

### v0.5.23 (2026-12-22)\n- **Fix (Agent Listening Ports):** Extracted and deduplicated `parseListeningPorts` in `agent-go/internal/security/cron_fw_ports_ssl.go` on `(proto, ip, port, pname)` and raised cap from 60 to 120 so `SO_REUSEPORT` workers (e.g. nginx UDP 443) never push real TCP ports out of the report.\n- **Test (Go Agent & Incident Suite):** Added `TestParseListeningPortsDeduplicatesReusePortWorkers` and fixed required `SystemSnapshot` defaults + `db.rollback()` cleanup in `tools/test_incident_intelligence.py`.


### Versi v0.5.22

### v0.5.22 (2026-12-22)\n- **Fix (Legacy Service Fallback Filter):** Unconditionally excluded legacy `port-*` and `systemd` fallback rows from the `monitored_services` response in `server/services/workspace_service.py` without deleting historical database records.


### Versi v0.5.21

### v0.5.21 (2026-12-22)\n- **Fix (Service Alias Collision):** Skipped recording `down` metrics for legacy fallback/alias rows (`port-*`, `systemd`, or renamed units whose port is actively served by another running service) in `server/services/telemetry_service.py`.\n- **Fix (Monitored Services Deduplication):** Filtered duplicate stale/down alias rows whose port already has an active canonical `up` service in `server/services/workspace_service.py`.\n- **Test (Regression):** Extended `tools/test_service_status_lifecycle.py` to assert legacy aliases on active ports are not marked `down`.


### Versi v0.5.20

### v0.5.20 (2026-12-22)\n- **Fix (Services Status Lifecycle):** Recorded previously monitored services absent from a non-empty agent `services` report as `down` (`Not listening / stopped`) in `server/services/telemetry_service.py`.\n- **Fix (Stale Metric Guard):** Marked monitored service metrics older than 60s behind `server.last_seen` as `down` (`Not listening / stale report`) in `server/services/workspace_service.py`.\n- **Fix (Service Log Modal Badge):** Synced `WorkspaceServiceLogModal` status badge via computed `activeLogTarget` in `WorkspaceServicesTab.vue` and keyed the log watcher on unit/process name so status updates never wipe active log output.\n- **Test (Regression):** Added `tools/test_service_status_lifecycle.py` covering missing service ingestion, empty-payload guard, and stale metric handling.


### Versi v0.5.16

- Membuat bilah footer pada tema Graphite Glass solid-blur (94%) agar baris tabel di bawahnya tidak tembus.
- Memisahkan pemotongan hostname dan persentase pada label Peak di kartu sumber daya dasbor.
- Menyesuaikan max-height tabel Packages agar bilah paginasi tampil utuh di atas footer modal.


### Versi v0.5.15

- Mem-parse current_version ([upgradable from: ...]) langsung dari apt list --upgradable pada agen Go agar versi lama selalu akurat.
- Memperbaiki server_workspace_inspect_service agar memprioritaskan current_version dari apt_packages dan tidak melabeli pustaka sistem sebagai App.


### Versi v0.5.14

- Memperbaiki logika lastAptUpdateTime agar tidak terpengaruh /var/cache/apt (pkgcache.bin) dan file lock/partial saat mendeteksi umur indeks paket.
- Menambahkan dukungan fallback dnf makecache untuk host RHEL/RPM serta unit test TestLastAptUpdateTimeIgnoresLockAndPartial.


### Versi v0.5.13

- Memperbarui cache paket agen Go seketika setelah APT_UPDATE/APT_UPGRADE selesai agar laporan berikutnya tidak menutup-buka insiden pkg_updates.
- Menyamakan format pesan insiden pkg_updates di agent_dispatch_service dengan problem_service.


### Versi v0.5.12

- Menambahkan penyegaran otomatis indeks paket OS (pantau-apt update / apt-get update) setiap >6 jam di latar belakang agen Go tanpa melakukan upgrade otomatis.
- Menambahkan unit test TestNeedsIndexRefresh pada internal/packages.


### Versi v0.5.11

- Menambahkan prioritas aksi replace_binary atomik di agen Go dengan fallback aman untuk wrapper pantau-file lama.
- Menghapus kode jembatan pemulihan darurat lama setelah seluruh host aktif stabil.
- Menambahkan unit test backend (tools/test_ota_dispatch.py) dan Go (TestReplaceBinaryWithRunnerAtomic & LegacyFallback).


### Versi v0.5.10

- Memperbaiki import SessionLocal (core.database) pada mekanisme pemulihan OTA agen non-root.


### Versi v0.5.9

- Menambahkan mekanisme pemulihan otomatis berbasis filemgr untuk agen non-root yang tertahan error wrapper rename already exists agar langsung ter-upgrade ke v0.5.9.


### Versi v0.5.8

- Memperbaiki kegagalan OTA pada agen non-root (Target already exists) dengan memindahkan biner lama sementara sebelum rename biner baru via pantau-file.
- Menambahkan unit test TestReplaceBinaryWithRunner untuk memverifikasi alur tukar atomik biner agen.


### Versi v0.5.7

- Menambahkan 3 tema non-biru baru: Emerald Slate, Velvet Dusk, dan Amber Carbon.
- Mengubah Midnight Glass menjadi Graphite Glass bernuansa arang netral dengan header hampir solid (94% + blur) agar teks di bawahnya tidak pernah tembus saat di-scroll.
- Menyusun ulang pemilih tema menjadi grid 8 tema seimbang dengan pratinjau palet warna.


### Versi v0.5.6

### v0.5.6\n- **Perbaikan OTA Storm Per-Host (`server/services/agent_dispatch_service.py`):** Menambahkan `_in_per_host_ota_cooldown` berbasis `binary_sha256` target (60 detik setelah `success`/staged, 300 detik setelah `failed`) agar agent sempat restart tanpa memicu badai perintah beruntun, tanpa cooldown global yang memblokir host lain atau rilis baru.\n- **Penggantian Binary Atomik Aman (`agent-go/internal/commands/commands.go`):** Menghapus langkah `rm` sebelum `rename` agar binary lama tidak pernah hilang bila `rename` gagal, membersihkan suffix ` (deleted)` pada `os.Executable()`, serta menyertakan output error lengkap saat wrapper gagal.


### Versi v0.5.5

- Meningkatkan kecerahan gradasi radial biru-indigo pada latar tema Midnight Glass.
- Menambahkan efek frosted halus pada kotak internal dan batas hairline putih transparan agar selaras dengan estetika glassmorphism.


### Versi v0.5.4

- Mempertajam gradasi atmosferik biru-indigo dan transparansi panel kaca (.noc-panel) pada tema Midnight Glass.
- Menghilangkan lapisan ganda buram di dalam tabel, grid aset, dan header navigasi agar efek kaca menyatu mulus dengan latar.


### Versi v0.5.3

- **Fix (`agent-go/internal/fim/fim.go`):** Added `describeChanges()` to report exact file-level diffs (`Modified`/`Added`/`Deleted`), size, SHA256, permissions, and owner changes instead of generic checksum text; cleared `Events` when returning cached 60s results to stop 5s event replay spam.
- **Fix (`server/services/telemetry_service.py`):** Persisted `last_sha256_hash` on `FIMPath` and deduplicated identical `FIMEvent` records within a 65-second window.


### Versi v0.5.2

- **Fix (`server/services/ai_context_service.py`):** Separated `fim_anomaly:*` from `ssh`/`firewall`/`port` context buckets so FIM incidents no longer receive unrelated `firewall`, truncated `listening_ports`, or stale `system_logs`; added dedicated `fim_details` lookup from `FIMPath`/`FIMEvent` and skipped noisy `recent_telemetry`.
- **Fix (`server/services/ai_advisor_service.py`):** Tightened `_ANALYZE_SYSTEM_PROMPT` rule #8 to forbid off-topic service/port/firewall hardening and bumped `_INCIDENT_PROMPT_VERSION = "v2"` in `_problem_context_hash` to auto-invalidate stale persisted analyses.


### Versi v0.5.1

- Fix replaceBinaryViaWrapper in agent-go to remove target binary before pantau-file rename


### Versi v0.5.0

- Migrate pantau-agent from Python to single static Go binary (agent-go/)
- Add one-line installer GET /install and binary distribution /api/agent/binary
- Enable automatic Go binary OTA and FIM self-sync
- Fix FIMPath MySQL created_at/updated_at defaults and APT_UPGRADE incident suppression


### Versi v0.4.47

- Menambahkan tema Midnight Glass dengan latar gradasi biru navy dan panel kaca semi-transparan.
- Menambahkan pratinjau palet warna pada setiap kartu tema di UI Theme & Density.
- Menyelaraskan token batas serta tooltip pada Obsidian OLED dan Deep Space, serta sorotan seleksi teks mengikuti aksen aktif.


### Versi v0.4.46

### v0.4.46
- Sinkronisasi `agent/agent_pantau.py` dari modul `agent/src/*.py` via `tools/build_agent.py`.
- Perbaikan 4 error TypeScript `TS2322` pada prop modal di `frontend/src/App.vue`.
- Penyelarasan `tools/test_incident_intelligence.py`, `tools/test_ai_advisor.py`, `tools/test_system_integrity.py`, dan `tools/test_browser_e2e.py` (cookie auth + Moli CDP) sehingga seluruh CI, quality gate, dan E2E lulus 100%.


### Versi v0.4.45

### v0.4.45\n- **Titlebar Cleanup:** Menghapus grup tombol report/edit/delete dari `WorkspaceTitlebar.vue` dan memindahkan akses `Download Report` ke `WorkspaceSettingsTab.vue`.


### Versi v0.4.44

### v0.4.44\n- **Host Workspace Settings:** Penambahan sub-tab `Settings` (`WorkspaceSettingsTab.vue`) pada sidebar `WorkspaceSubTabsBar.vue` beserta dukungan baca/simpan `custom_thresholds` dan `platform_override` di `server_inventory_service.py`.


### Versi v0.4.43

### v0.4.43\n- **Dasbor Infrastruktur Terpadu:** Penambahan ringkasan status **Endpoints** dan **Network Devices** pada `DashboardKpiBanner.vue` serta panel agregasi real-time **CPU, Memori, Storage, dan SLA 24 Jam** pada `DashboardResourceOverview.vue` dan `DashboardView.vue`.


### Versi v0.4.42

### v0.4.42\n- **UI/UX Split-Pane & Cockpit Sidebar:** Peningkatan ergonomi pada tab **Network Devices** (`NetworkDevicesTab.vue`, `NetworkDeviceDetailPane.vue`), **Active Incidents** (`ActiveIncidentsTable.vue`, `IncidentDetailPane.vue`), dan **Host Workspace** (`ServerWorkspaceModal.vue`, `WorkspaceSubTabsBar.vue`).


### Versi v0.4.41

### v0.4.41 - Optimasi Kecepatan Muat & Loading State Endpoints\n- **Optimasi Kueri Backend:** Mengganti `ROW_NUMBER()` window scan di `probe_crud_service.py` dengan kueri terindeks `ORDER BY id DESC LIMIT 24` per probe sehingga waktu muat `/api/probes` turun ~19x.\n- **Indikator Loading UI:** Menambahkan tampilan `Loading endpoints...` di `EndpointInventoryTab.vue` dan `EndpointDetailPane.vue` selama fetch awal berlangsung.


### Versi v0.4.40

### v0.4.40 - Perbaikan Render Awal Detail Endpoint\n- Memperbaiki destrukturisasi `oldVal` saat `watch(..., { immediate: true })` pertama kali berjalan di `EndpointDetailPane.vue` sehingga tidak memicu `TypeError: undefined is not iterable`.


### Versi v0.4.39

### v0.4.39 - Antarmuka Split-Pane Endpoints & Heartbeat Timeline\n- **Penamaan Tab Jelas:** Mengubah label tab `Endpoints & Network` menjadi `Endpoints` di `AssetTableView.vue` agar tidak tumpang tindih dengan `Network Devices`.\n- **Split-Pane Master-Detail:** Mengganti tabel dan modal riwayat terpisah di `EndpointInventoryTab.vue` dengan tata letak dua panel bersama `EndpointDetailPane.vue`, lengkap dengan *heartbeat bar* (24/40 slot), tombol aksi langsung (*Check Now*, *Pause/Resume*, *Edit*, *Delete*), grafik latensi SVG, dan log pengecekan terbaru.\n- **Backend Recent Checks:** Menambahkan `recent_checks` (24 status terbaru per probe) pada `list_probes_payload` di `server/services/probe_crud_service.py`.\n- **Formulir Ringkas:** Menambahkan pengisian nama otomatis dari host/URL pada `EndpointFormModal.vue` dan `useEndpointForm.js`.


### Versi v0.4.38

### v0.4.38\n- **AI Analysis Cache Consistency:** Menambahkan `context_hash` pada `ai_advisor_service.py` dan reset state AI pada `problem_service.py` saat `severity`, `message`, atau `context` insiden aktif berubah sehingga ringkasan analisis tidak pernah tertinggal dari telemetri terbaru.\n- **UI/UX Incident Detail Footer:** Mengembalikan `Server Details` / `Endpoint History` ke grup kiri footer `ProblemDetailModal.vue` bersama `Acknowledge` dan `Ignore Incident`.


### Versi v0.4.37

### v0.4.37\n- **UI/UX Incident Detail Footer:** Menyempurnakan proporsi tombol footer `ProblemDetailModal.vue` menjadi `28px` seragam, merapikan jarak `gap-1.5`, serta menyesuaikan warna dan lebar minimum `Close` agar proporsional.


### Versi v0.4.36

### v0.4.36\n- **UI/UX Incident Detail Footer:** Menata ulang tata letak footer `ProblemDetailModal.vue` dengan pemisahan grup triase (kiri) dan kontrol navigasi/analisis/tutup (kanan) serta tinggi tombol seragam `30px`.


### Versi v0.4.35

### v0.4.35\n- **UI/UX Incident Detail Modal:** Memindahkan tombol `Analysis` / `Re-analyze` dari header ke footer `ProblemDetailModal.vue` agar sejajar dengan tombol aksi insiden lainnya.


### Versi v0.4.34

### v0.4.34\n- **UI/UX Incident Detail Modal:** Memindahkan tombol `Analysis` / `Re-analyze` ke header `ProblemDetailModal.vue` di sebelah badge Severity dan tombol Close, serta mengubah label panel chat interaktif menjadi `Asking AI` dan tombol kirim menjadi `Ask` pada `ProblemAiAnalysisPanel.vue`.


### Versi v0.4.33

### v0.4.33\n- **UI/UX Analysis Results:** Mengubah label judul `Analysis Result` menjadi `Analysis Results` pada `IncidentView.vue`, `ProblemAiAnalysisPanel.vue`, `AiSummaryBanner.vue`, dan `WorkspaceOverviewTab.vue`.


### Versi v0.4.32

### v0.4.32\n- **UI/UX Analysis Result:** Mengubah seluruh judul/heading `AI Analysis` menjadi `Analysis Result` pada `IncidentView.vue`, `ProblemAiAnalysisPanel.vue`, `AiSummaryBanner.vue`, dan `WorkspaceOverviewTab.vue`.


### Versi v0.4.31

### v0.4.31\n- **UI/UX Analysis Buttons:** Standardisasi seluruh label tombol analisis (`IncidentView.vue`, `ProblemAiAnalysisPanel.vue`, `WorkspaceLogsTab.vue`, `WorkspaceServiceLogModal.vue`, `AiAdvisoryModal.vue`, `AiSummaryBanner.vue`) menjadi `Analysis` / `Re-analyze` tanpa label `AI`, disertai pembaruan tooltip yang informatif dan profesional.


### Versi v0.4.30

### v0.4.30 - Complete Restricted Log Coverage & Accurate Empty State\n- **agent/agent_pantau.py:** Menambahkan action_tail (/var/log/*) pada pantau-file, fallback PermissionError pada _tail_file, serta penemuan log di direktori /var/log/* berizin terbatas via pantau-file ls.\n- **frontend/src/components/workspace/tabs/WorkspaceLogsTab.vue:** Menampilkan status akurat saat log kosong (0 lines) atau gagal dimuat.


### Versi v0.4.29

### v0.4.29 - Live Host State & Accurate NOC Log Analysis\n- **server/services/ai_advisor_service.py:** Menyertakan status online, uptime, dan jumlah insiden aktif pada analyze_host_logs serta mengkalibrasi aturan severity dan perintah verifikasi agar bebas perintah palsu.


### Versi v0.4.28

### v0.4.28 - Container & SSH Probe Noise Calibration\n- **server/services/ai_advisor_service.py:** Mengenali imklog /proc/kmsg pada kontainer LXC dan kex_exchange_identification reset sebagai noise non-kritis pada _LOG_ANALYZE_SYSTEM_PROMPT.


### Versi v0.4.27

### v0.4.27 - Agent Report Loop Hotfix\n- **agent/agent_pantau.py:** Memperbaiki NameError pada variabel new_ports di _run_once.


### Versi v0.4.26

### v0.4.26 - Syslog Hygiene & Zero False-Positive Log Analysis\n- **agent/agent_pantau.py:** Hanya mencetak tabel service saat startup atau perubahan port/service, menghentikan spam puluhan ribu baris per hari ke /var/log/syslog.\n- **server/services/ai_advisor_service.py:** Mempertegas _LOG_ANALYZE_SYSTEM_PROMPT agar log operasional normal mengembalikan root_causes/impacts/solutions kosong tanpa memicu alarm palsu.


### Versi v0.4.25

### v0.4.25 - AI Log Analysis Time & Agent-Activity Awareness\n- **server/services/ai_advisor_service.py:** Menyertakan current_time_utc pada prompt analisis log dan mengarahkan AI membedakan kejadian historis vs aktif serta mengenali aktivitas sah agen Pantau (pantau, pantau-shell, runuser operator).


### Versi v0.4.24

### v0.4.24 - Local Probe Hygiene & AI Advisor Hardening\n- **agent/agent_pantau.py:** Menghapus  berulang tiap 5 detik pada port lokal non-HTTP (SSH, MySQL, PostgreSQL) yang memicu ribuan baris  di  dan menaikkan counter ; menggantinya dengan verifikasi pasif status  dari State  Recv-Q Send-Q Local Address:Port  Peer Address:PortProcess                                       
LISTEN 0      4096      127.0.0.54:53         0.0.0.0:*                                                 
LISTEN 0      511        127.0.0.1:38675      0.0.0.0:*    users:(("MainThread",pid=2191609,fd=28))     
LISTEN 0      4096       127.0.0.1:38431      0.0.0.0:*    users:(("language_server",pid=2191570,fd=12))
LISTEN 0      4096   127.0.0.53%lo:53         0.0.0.0:*                                                 
LISTEN 0      4096       127.0.0.1:46527      0.0.0.0:*    users:(("language_server",pid=2191570,fd=10))
LISTEN 0      4096       127.0.0.1:35201      0.0.0.0:*    users:(("language_server",pid=2191570,fd=47))
LISTEN 0      2048         0.0.0.0:8400       0.0.0.0:*    users:(("uvicorn",pid=2214669,fd=13))        
LISTEN 0      4096         0.0.0.0:22         0.0.0.0:*                                                 
LISTEN 0      511          0.0.0.0:80         0.0.0.0:*                                                 
LISTEN 0      4096       127.0.0.1:20241      0.0.0.0:*                                                 
LISTEN 0      80         127.0.0.1:3306       0.0.0.0:*                                                 
LISTEN 0      4096       127.0.0.1:11434      0.0.0.0:*                                                 
LISTEN 0      4096            [::]:22            [::]:*                                                 
LISTEN 0      511             [::]:80            [::]:*                                                 , serta menambahkan cache 30 detik untuk  yang sehat.\n- **server/services/ai_advisor_service.py:** Memisahkan prompt sistem AI per mode (, , ), menyaring Gemini  parts dan menaikkan  JSON ke , menormalkan timestamp/PID/port pada , menyelaraskan  (, , ), memperkaya konteks host pada , dan mencegah  hook terpicu oleh pembaruan kolom .


### Versi v0.4.23

### v0.4.23 - Perbaikan Pengumpul & Penampil Log (WorkspaceLogsTab, Backend, Agent)\n- **Kapasitas & RBAC Backend:** Kolom `log_requests.result` ditingkatkan ke `MEDIUMTEXT` (sinkronisasi otomatis di `schema_sync.py`) agar selaras dengan batas 120 KB agen, serta perbaikan izin `viewer` untuk permintaan baca log on-demand.\n- **Keandalan Agen:** `poll_log_requests` mengeksekusi permintaan log secara asinkron di thread terpisah agar tidak memblokir worker; `_tail_file` mendukung pembacaan mundur adaptif hingga 4 MB tanpa memotong baris UTF-8; `collect_available_logs` menyertakan fallback `journalctl` untuk host tanpa `rsyslog`, memindai `/var/log/*.log`, dan mensanitasi ID log terhadap `VALID_UNIT_RE`; `SYSTEM_ERRORS` diseragamkan kronologis.\n- **State & Filter Frontend:** `WorkspaceLogsTab.vue` kini mereset state saat berganti host, mendukung pembatalan/penggantian polling in-flight via `fetchSeq`, menampilkan pesan timeout 25 detik, menghindari fallback data `SYSTEM_ERRORS` saat memilih sumber log lain, serta memperbaiki akurasi filter level dan HTTP 4xx/5xx.


### Versi v0.4.22

- **Smart Service Log AI Analysis:** Added `_condense_log_for_ai` in `ai_advisor_service.py` (consecutive-line deduplication and error/anomaly priority retention within 6000 chars), wired `AI Analysis` into `WorkspaceServiceLogModal.vue`, raised `AiAdvisoryModal.vue` z-index to `z-[100030]`, and added unit test coverage in `tools/test_ai_advisor.py`.


### Versi v0.4.21

- **AI Single-Incident Isolation:** Removed `related_active_incidents` from `build_incident_context` and instructed `_ANALYZE_SYSTEM_PROMPT` to analyze strictly the primary `incident` without mixing unrelated host issues.


### Versi v0.4.20

- **AI Asset-Only Focus:** Removed internal Pantau Server triage fields (`id`, `acknowledged_by`, `auto_fix_status`) from `build_incident_context` and updated `_ANALYZE_SYSTEM_PROMPT` to prohibit Pantau Server UI/API suggestions and enforce pure, copy-pasteable target-host CLI commands.


### Versi v0.4.19

- **AI Context & Output Optimization:** Reduced AI incident context budgets (`recent_telemetry` 6 -> 3 snapshots, `host_extras` slices 600-800 chars, `recorded_context` 800 chars, `related_active_incidents` 5 -> 3) and tightened `_ANALYZE_SYSTEM_PROMPT` / `_ASK_SYSTEM_PROMPT` + `ProblemDetailModal.vue` to at most 2 root causes, 2 impacts, and 2 solutions for faster inference and higher operator focus.


### Versi v0.4.18

- **Wider & Streamlined Modals:** Widened `ProblemDetailModal.vue`, `AiAdvisoryModal.vue`, and `MessageBoxModal.vue` to `max-w-4xl`, and `AutoFixPolicyModal.vue`, `AddHostModal.vue`, and `EndpointFormModal.vue` to `max-w-3xl`; standardized modal headers/borders/semantic tokens, placed Root Cause and Impact side-by-side on desktop, and collapsed raw JSON telemetry context by default.


### Versi v0.4.17

- **Incident Detail Modal Redesign:** Redesigned `ProblemDetailModal.vue` with a structured incident header (ID, component, timestamp, duration), 2x2 metadata grid, monospace raw telemetry context block, and two-tier triage/action footer, aligned with `ProblemAiAnalysisPanel.vue`.


### Versi v0.4.16

- **Pemantauan ICMP Multi-Paket ():** Uji ping kini mengirim 3 paket ICMP () dengan pembacaan rata-rata RTT akurat; status hanya dianggap down jika 100% paket gagal.
- **Hysteresis Latensi Endpoint ():** Status  kini mengikuti ambang batas beruntun () sehingga satu kali lonjakan latensi sesaat tidak langsung membuka insiden.
- **Hysteresis & Deduplikasi Gateway Perangkat Jaringan ():** Menambahkan ambang batas 3 siklus berturut-turut untuk insiden , , , dan , serta caching hasil uji ICMP per IP gateway selama 20 detik agar tidak menembak IP yang sama secara paralel.
- **Unit Test ():** Menambahkan pengujian otomatis untuk parsing RTT ping, deduplikasi gateway, dan hysteresis endpoint/perangkat jaringan.


### Versi v0.4.15

### v0.4.15 (2026-12-15)
- **AI Prompt Efficiency Optimization:** Extracted _serialize_telemetry_snapshots in server/services/ai_context_service.py to include disks/net only on the latest snapshot, switched AI prompt serialization to compact JSON, fixed recent_telemetry/mem_used_pct keys in _compute_host_health_fingerprint, and set num_ctx=16384 for Ollama requests in server/services/ai_advisor_service.py.


### Versi v0.4.14

### v0.4.14 (2026-12-15)
- **Fix AI Assets Briefing Persistence Error:** Explicitly set updated_at=utcnow() when inserting or updating system_settings rows in _save_persisted_briefing_record (server/services/ai_advisor_service.py) to prevent MySQL error 1364.


### Versi v0.4.13

- **Fix EditHostModal Watcher:** Mengubah `watch(() => [props.isOpen, props.server?.id], ...)` menjadi `watch([() => props.isOpen, () => props.server?.id], ...)` dengan guard `!wasOpen || newId !== oldId` agar polling objek `server` tidak pernah me-reset isi formulir saat modal sedang dibuka.


### Versi v0.4.12

- **Fix Store Sync on Edit:** Memperbaiki `onServerUpdated` di `controlPlane.ts` agar langsung memanggil `fetchServers()` ketika event `server-updated` dari `ServerWorkspaceModal` tidak membawa payload parsial.


### Versi v0.4.11

- **Fix EditHostModal Reset:** Menjaga nilai input pada EditHostModal agar hanya disinkronkan ulang saat modal dibuka atau ID host berubah, sehingga polling latar belakang 10 detik di Host Workspace tidak menimpa perubahan yang sedang diedit.


### Versi v0.4.10

### v0.4.10 (2026-12-14)
- **Light/Dark Theme Contrast Fix:** Updated `AiSummaryBanner.vue`, `ProblemDetailModal.vue`, and `ProblemAiAnalysisPanel.vue` to use semantic `noc-*` text, surface, and border tokens.
- **Host Workspace Overview Layout:** Removed the redundant `AI Analysis` button from `WorkspaceCommandDeck.vue` and placed `AI Analysis • Host Health` above `Resource & Load` in `WorkspaceOverviewTab.vue`.


### Versi v0.4.9

### v0.4.9 (2026-12-14)
- **Auto-Updating Persistent AI Health Summary & Assets Briefing:** Added state-fingerprint change detection and 60-second debounced background refresh in `server/services/ai_advisor_service.py`, persisted in `server_extras` and `system_settings` with read-only `GET` endpoints in `server/routers/servers.py` and `server/routers/problems.py`.
- **Default UI Visibility & Unified `AI Analysis` Labels:** Added `AiSummaryBanner.vue` to `WorkspaceOverviewTab.vue` and `IncidentView.vue`, and standardized manual AI trigger labels across the UI to `AI Analysis`.


### Versi v0.4.8

### v0.4.8 (2026-12-14)
- **Automatic Persistent Incident AI Analysis:** Added SQLAlchemy post-commit hooks in `server/services/ai_advisor_service.py` to automatically run background AI analysis for every newly created `ServerProblem` across all severities and asset types, persisting `ai_analysis`, `ai_status`, `ai_error`, and `ai_analyzed_at` in `server_problems`.
- **Default AI Incident Detail UI:** Unified `ProblemDetailModal.vue` and `ProblemAiAnalysisPanel.vue` so Root Cause, Operational Impact, and Recommendations & CLI display persisted AI analysis by default, falling back to deterministic rules when AI is unavailable or pending.


### Versi v0.4.7

### v0.4.7 — Aturan Severity Insiden SSH (Failed, Breach, Root, & Restricted User)
- **Agent (`agent/src/05_security_fim_logs.py`):** Menambahkan deteksi `PermitRootLogin` (`sshd -T` / `sshd_config`) dan `accepted_logins` dalam jendela 15 menit.
- **Backend (`server/services/problem_service.py`, `server/services/problem_helpers.py`):** Menetapkan `failed_logins` hanya `warning` (5–12) dan `critical` (> 12), serta `danger` untuk brute-force tembus, login `root` saat `PermitRootLogin=no` (`critical` jika tidak di-disable), dan login SSH oleh akun terbatas/ilegal (`operator`, `UID < 1000`, atau shell `nologin`/`false`).
- **Frontend (`IncidentThresholdModal.vue`, `MasterControlThresholdsCard.vue`, `useMasterControl.js`):** Memperbarui nilai default ambang `SSH Critical` menjadi `12` dan label UI menjadi `SSH Critical`.


### Versi v0.4.6

- Memindahkan tombol AI Health Summary ke sisi kiri bilah kontrol `WorkspaceCommandDeck.vue` serta memindahkan modal `AiAdvisoryModal` ke `WorkspaceChildModals.vue` agar dapat diakses dari seluruh tab dan membersihkan header kartu `HOST DESCRIPTION & NOTES`.


### Versi v0.4.5

### v0.4.5 — Dukungan Opsi This Session pada Tab Users & SSH
- **Backend (`server/services/trusted_ssh_service.py`):** Mendukung `scope="session"` pada `create_trusted_ssh_rule` (`POST /api/trusted-ssh`) dengan pembentukan `session_key` otomatis berdasarkan `ssh_user`, `tty`, dan `source_ip`.
- **Frontend (`ApproveSshModal.vue`, `WorkspaceAccountsTab.vue`):** Menampilkan tombol `This Session` ketika modal dibuka dari sesi SSH aktif di tab `Users & SSH`, serta pencocokan `session_key` pada indikator `Trusted`.


### Versi v0.4.4

### v0.4.4 — Pencegahan Duplikasi Persetujuan SSH & Indikator Trusted
- **Backend (`server/services/trusted_ssh_service.py`):** Menambahkan helper `_upsert_trusted_ssh_rule` agar persetujuan berulang untuk `(server_id, ssh_user, source_ip)` yang sama memperbarui aturan aktif daripada membuat baris duplikat.
- **Frontend (`WorkspaceAccountsTab.vue`, `TrustedSshPanel.vue`):** Menampilkan lencana `Trusted` pada sesi SSH aktif yang sudah tercakup aturan (termasuk CIDR) dan menonaktifkan tombol `Approved` (`opacity: 0.38`, `cursor: not-allowed`).


### Versi v0.4.3

### v0.4.3 — Perbaikan Pengiriman Payload JSON pada Persetujuan SSH
- **Frontend (`ApproveSshModal.vue`, `TrustedSshPanel.vue`, `WorkspaceAccountsTab.vue`):** Mengganti `apiFetch` dengan `apiJson` serta `JSON.stringify` pada body request `POST /api/trusted-ssh`, `POST /api/problems/{pid}/approve-ssh`, dan `DELETE /api/trusted-ssh/{id}` agar tidak gagal 422, serta menampilkan hostname asli host pada modal.


### Versi v0.4.2

### v0.4.2 — Penyempurnaan Penempatan & Hierarki Tombol Approve SSH
- **Active Incidents (`ActiveIncidentsTable.vue`, `IncidentView.vue`):** Menghapus opsi `Approve SSH Access` dari menu dropdown aksi agar tetap fokus pada navigasi dan `Ignore Incident`.
- **Incident Details (`ProblemDetailModal.vue`):** Menata ulang tombol footer dengan pengelompokan kiri (navigasi/triase) dan kanan (aksi SSH + pemisah + `Close`), lengkap dengan ikon SVG Tier 2/Tier 4 dan tooltip konsekuensi.
- **Users & SSH (`WorkspaceAccountsTab.vue`, `ApproveSshModal.vue`):** Menambahkan tombol `Approve SSH` di samping `Terminate SSH Session` pada panel `ACTIVE SSH SESSIONS`.


### Versi v0.4.1

### v0.4.1 — Perbaikan Sinkronisasi Tabel Trusted SSH Sources
- **Database (`server/core/schema_sync.py`, `server/models/problem.py`):** Menghapus constraint `fk_tss_server` pada `trusted_ssh_sources` agar pembuatan tabel otomatis berjalan mulus pada MariaDB/MySQL yang ada.


### Versi v0.4.0

### v0.4.0 — Fitur Persetujuan Sesi SSH Legal (Trusted SSH Sources)
- **Database & Backend (`server/models/problem.py`, `server/core/schema_sync.py`, `server/services/trusted_ssh_service.py`):** Menambahkan tabel `trusted_ssh_sources` (mendukung IP tunggal & CIDR, cakupan `session`/`temporary`/`permanent`, serta per-host atau global) dan integrasi pengecualian otomatis pada `problem_service.py`.
- **API (`server/routers/problems.py`, `server/routers/trusted_ssh.py`):** Menambahkan endpoint `POST /api/problems/{pid}/approve-ssh` serta `GET/POST/DELETE /api/trusted-ssh` lengkap dengan pencatatan Audit Trail.
- **Frontend (`ApproveSshModal.vue`, `TrustedSshPanel.vue`, `ActiveIncidentsTable.vue`, `ProblemDetailModal.vue`, `WorkspaceAccountsTab.vue`, `SettingsView.vue`):** Menambahkan aksi `Approve SSH Access` pada insiden SSH aktif serta panel manajemen `Trusted SSH Sources` di tab Accounts dan Settings.


### Versi v0.3.5

- **Perbaikan Universal Tombol Copy Clipboard:** Mengganti seluruh pemanggilan langsung `navigator.clipboard.writeText` di 12 komponen dan composable (Dashboard, Host Modal, 2FA/Recovery Codes, AI Advisory, FIM, Firewall, Service/Package Logs, File Manager, Terminal) ke `copyToClipboard()` dengan fallback `document.execCommand('copy')` agar berfungsi di akses HTTP maupun HTTPS tanpa menggeser scroll atau mencuri fokus.


### Versi v0.3.4

### v0.3.4 — Perbaikan Jendela Waktu & Ambang Batas Gagal Login SSH
- **Agent (`agent/src/05_security_fim_logs.py`):** Menerapkan *sliding window* 15 menit (900 detik) pada `collect_security()` untuk `auth.log`, `/var/log/secure`, dan `journalctl --since "15 minutes ago"` agar peristiwa lama tidak terus memicu insiden hingga rotasi log.
- **Backend (`server/services/problem_service.py`):** Menghapus pembukaan insiden `info` untuk 1–4 kali gagal login SSH; insiden baru dibuka saat mencapai ambang `ssh_fail_warn` atau `ssh_fail_danger`.
- **Frontend (`frontend/src/utils/formatters.js`):** Memperbaiki pembacaan jumlah IP dari objek `source_ips` agar tidak tampil sebagai `? IP(s)`.


### Versi v0.3.3
- **UX Modal Upgrade OS (`AptTaskRunnerModal.vue`):** Mengubah tombol `Reboot Host` agar hanya dirender dan aktif ketika `isUpgradeTask`, `status === 'success'`, `rebootRequired === true`, dan pengguna memiliki izin `can_server_control` (menghilangkan tombol non-aktif yang tidak perlu).


### Versi v0.3.2
- **Fix Modal Upgrade OS (`AptTaskRunnerModal.vue`, `useAptTaskRunner.js`):** Menghapus kondisi `rebootRequired` dari `v-if` tombol `Reboot Host` dan mewajibkan `isUpgradeTask` pada `canTriggerReboot` serta catatan footer agar tombol tidak muncul saat `APT_UPDATE`.


### Versi v0.3.1
- **Post-Upgrade Reboot Indicator (`agent_pantau.py`, `AptTaskRunnerModal.vue`, `useAptTaskRunner.js`):** Agen mengecek `/var/run/reboot-required` dan `/run/reboot-required` (serta `*.pkgs`) saat mengumpulkan status APT (`collect_apt()`), lalu mengirim `reboot_required` dan `reboot_pkgs`. Modal *Upgrade OS* menampilkan catatan paket pemicu serta tombol `Reboot Host` yang terhubung ke modal konfirmasi reboot.


### Versi v0.3.0

### v0.3.0 — Operator Message Box & Notification Popups
- **Backend:** Added `operator_messages` InnoDB table, `OperatorMessage` model, `operator_message_service.py` (automatic sync from early warnings and critical/danger incidents, deduplication, 30-day/150-message retention), and `/api/messages` RBAC-enforced endpoints.
- **Frontend:** Added top-right `MessageNotificationPopup.vue` (2-tier important/standard alerts, 60s auto-dismiss, `[×]` close only) and `MessageBoxModal.vue` in `Navbar.vue` (truncated preview expanding on click with `Open`, `Delete`, `Mark All Read`, `Clear All`, and live `Active`/`Dismissed`/`Resolved` status badges).


### Versi v0.2.16

### Peredaman Spam Log Sudo Agen & Optimasi Cache FIM (v0.2.16)
- **Agen (`agent/agent_pantau.py`, `05_security_fim_logs.py`, `06_kernel_and_diagnostics.py`):** Menambahkan `Defaults:pantau !requiretty, !syslog, !pam_session` pada pemeliharaan `/etc/sudoers.d/pantau-agent` (tetap mencatat penuh sesi `operator`/SSH) dan menaikkan TTL `_fim_cache` dari 15 detik ke 60 detik.


### Versi v0.2.15

### Perbaikan Tombol Copy pada Detail Insiden & AI Advisor (v0.2.15)
- **Frontend (`utils/clipboard.js`, `ProblemDetailModal.vue`, `ProblemAiAnalysisPanel.vue`):** Mengekstrak helper bersama `copyToClipboard()` dengan fallback `textarea.focus()` + `setSelectionRange()` + `document.execCommand("copy")` agar tombol Copy di detail insiden maupun AI Advisor berfungsi penuh pada akses HTTP maupun HTTPS.


### Versi v0.2.14

### Perbaikan Tombol Copy pada AI Advisor (v0.2.14)
- **Frontend (`ProblemAiAnalysisPanel.vue`):** Menambahkan fallback `<textarea>` + `document.execCommand("copy")` pada `copyCmd()` ketika `navigator.clipboard` tidak tersedia (misalnya akses IP lokal via HTTP) atau gagal.


### Versi v0.2.13

### Pembaruan Teks & Tooltip AI Advisor (v0.2.13)
- **Frontend (`MasterControlAiAdvisorCard.vue`, `ProblemAiAnalysisPanel.vue`):** Mengganti subjudul di Settings menjadi `• Advisory mode only — provides action suggestions and remediation steps.` dan memindahkan teks `For action recommendations and remediation guidance only` ke tooltip tombol `Analyze with AI`.


### Versi v0.2.12

### Perbaikan Label & Deskripsi AI Advisor (v0.2.12)
- **Frontend (`MasterControlAiAdvisorCard.vue`):** Mengganti teks deskripsi menjadi `For action recommendations and remediation guidance only` dan mengganti label checkbox yang sebelumnya berubah-ubah (`Disabled`/`Enabled`) menjadi label tetap `Enable AI Advisor`.


### Versi v0.2.11
- **Standardisasi Label AI Advisor (Frontend & Backend):** Mengganti seluruh label `AI Incident Advisor (Read-Only)` menjadi `AI Advisor` pada panel pengaturan Master Control, panel analisis insiden, dan pesan error API, serta memperluas batas detail error provider menjadi 500 karakter.


### Versi v0.2.10
- **Penyederhanaan Judul Modal AI Advisor (Frontend):** Menghapus akhiran `(Read-Only)` pada `IncidentView.vue` dan `AiAdvisoryModal.vue` agar judul modal lebih ringkas dan konsisten.


### Versi v0.2.9
- **Perbaikan Batas Panjang Log & Pesan Error Modal AI Advisor (Frontend):** Memperbaiki `useAiAdvisoryModal.js` agar mereset state `analysis`/`metaLabel` sebelum permintaan baru dan memformat error array Pydantic dengan jelas, serta membatasi `logText` di `WorkspaceLogsTab.vue` maksimal 11.500 karakter.


### Versi v0.2.8
- **Detail Error Provider AI Advisor (Backend):** Memperbarui `_raise_for_provider_status` pada `ai_advisor_service.py` untuk menyertakan pesan error ter-redaksi dari provider pada respons `HTTP 429` dan `401/403`.


### Versi v0.2.7
- **Penyempurnaan AI Advisor — Host Health, Log Analysis & Assets Briefing:**
  - **Backend:** Menambahkan `POST /api/servers/{sid}/ai-health-summary`, `POST /api/servers/{sid}/ai-log-analyze`, dan `POST /api/problems/ai-briefing` pada `ai_advisor_service.py` dan `ai_context_service.py` dengan RBAC, *secret redaction*, caching, *rate limiting*, dan *audit logging*.
  - **Frontend:** Menambahkan komponen `AiAdvisoryModal.vue` dan `useAiAdvisoryModal.js`, serta tombol pemicu di `WorkspaceOverviewTab.vue`, `WorkspaceLogsTab.vue`, dan `IncidentView.vue`.
  - **SOP:** Memperjelas aturan SemVer di `.agents/skills/sop-pantau/SKILL.md` bahwa penyempurnaan fitur yang sudah ada menggunakan rilis patch.


### Versi v0.2.6

### Perbaikan Batas Timeout & Pesan Error AI Advisor (v0.2.6)
- **Backend (`server/schemas/ai_advisor.py`):** Menaikkan batas maksimal `timeout_seconds` pada `AiAdvisorConfigUpdate` dari 90 menjadi 300 detik agar inferensi AI lokal di CPU dengan `CPUQuota` terbatas tidak terputus.
- **Frontend (`MasterControlAiAdvisorCard.vue`, `useAiAdvisorConfig.js`):** Menyesuaikan batas input `max="300"` dan menambahkan `formatDetailError()` agar error validasi HTTP 422 tampil jelas alih-alih `[object Object]`.


### Versi v0.2.5
- **Auto-Refresh Host Workspace & Proteksi Baseline FIM:**
  - **Frontend (`ServerWorkspaceModal.vue`, `useWorkspaceState.js`):** Menambahkan polling latar belakang senyap setiap 10 detik saat modal workspace terbuka dan aktif agar daftar insiden, status FIM, dan metrik host selalu sinkron otomatis.
  - **Agen (`agent_pantau.py`):** Memperbaiki logika FIM agar hanya me-rebaseline file akun saat akun baru dibuat atau belum memiliki hash SHA-256 baseline, sehingga status anomali FIM tidak tertimpa saat Web Terminal dibuka.


### Versi v0.2.4

- **Label Consistency**: Renamed `Diagnose & Details` in `WorkspaceProblemActionMenu.vue` and its tooltip in `WorkspaceProblemsTab.vue` to `Incident Details`.


### Versi v0.2.3

- **Global Incident Details Modal**: Centralized `ProblemDetailModal` and its action handlers (`Acknowledge`, `Ignore`, `Terminate SSH`, `Open Host Workspace`, `Endpoint History`) in `controlPlane` store and `App.vue`, eliminating duplicate modal state in `DashboardView.vue`.
- **Incidents Page & Host Full Report Integration**: Added row-click and action triggers to `ActiveIncidentsTable.vue`, `ResolvedIncidentsTable.vue`, and `ServerReportIncidentsSection.vue` (backed by enriched incident fields in `report_service.py`) so both active and closed/resolved incidents open `Incident Details` directly.
- **Closed Incident Context**: `ProblemDetailModal.vue` now displays `resolved_note` in the closed status banner and uses `z-[30000]` to layer cleanly above `ServerFullReportModal`.


### Versi v0.2.2

- **AI Incident Advisor Prompt Hygiene:** Mengganti istilah 'host criticality' menjadi 'host environment' dan melarang frasa 'Production criticality' di `server/services/ai_advisor_service.py`.


### Versi v0.2.1

Menyaring daftar model AI berdasarkan model yang benar-benar didukung API penyedia secara otomatis saat Settings dibuka, serta menambahkan validasi urutan SemVer pada skrip rilis.


### Versi v0.5.1

Patch pada fitur AI Advisor: otomatis memuat daftar model yang tersedia berdasarkan API/provider yang dikonfigurasi dan menampilkan daftar model live dari API tanpa mencampur preset statis saat daftar model berhasil diambil.


### Versi v0.5.0

Menyelaraskan versi SemVer ke v0.5.0 sesuai peta jalan DEVELOPMENT.md (Fase 1-4 selesai penuh: Dashboard/RBAC, Workspace Control Panels, Terminal/File Manager, FIM/Probes/SNMP/Sites/Database, serta Fase 5: AI Incident & Infrastructure Advisor).


### Versi v0.2.0

Menyelaraskan versi SemVer minor ke v0.2.0 untuk fitur baru AI Incident & Infrastructure Advisor (Read-Only) serta menambahkan dukungan --minor dan --major pada tools/sop_release.py.


### Versi v0.1.314

Menaikkan batas max_tokens/maxOutputTokens ke 4096 agar output JSON terstruktur tidak terpotong di model reasoning, membersihkan cache saat konfigurasi AI diubah, serta mencegah JSON mentah tampil di UI jika respons terpotong.


### Versi v0.1.313

Mengubah kode status HTTP error upstream AI dari 502 ke 422 agar reverse proxy (Cloudflare/Nginx) tidak menimpa pesan error JSON dengan halaman HTML 502 Bad Gateway.


### Versi v0.1.312

Menambahkan dropdown pemilih model AI beserta tombol Fetch Models untuk mengambil daftar model langsung dari penyedia (Gemini, OpenAI-compatible/Groq, Ollama lokal).


### Versi v0.1.311

Mengganti pengiriman field mentah tier (1/2/3) pada konteks AI Advisor menjadi label resmi Pantau Server (Production, Production Standard, Non-Production) agar AI tidak menyebut istilah tier.


### Versi v0.1.310

Memperbaiki kegagalan simpan konfigurasi AI Advisor di MySQL akibat kolom system_settings.updated_at tidak memiliki default value, serta menambahkan parsing respons HTTP yang aman pada panel AI Advisor.


### Versi v0.1.309

Menambahkan fitur AI Incident & Infrastructure Advisor (V1) secara terpusat dan 100% read-only di Pantau Server: pengaturan multi-provider terenkripsi (Gemini, OpenAI-compatible/Groq, Ollama lokal), penyusun konteks insiden dengan penyaringan rahasia, analisis terstruktur (Root Causes, Impacts, Ordered Solutions) di Incident Details, serta tanya jawab lanjutan.


### Versi v0.1.308

- Penyesuaian severity `nd_iface_errors` di `server/services/snmp_service.py`: tunnel virtual dengan `err_delta < 500` berstatus `info`, sedangkan `>= 500` atau port fisik berstatus `warning`.


### Versi v0.1.307

- Memperbarui pesan dan rekomendasi `nd_iface_errors` di `server/services/snmp_service.py`: menampilkan rincian `RX +X, TX +Y` serta membedakan tunnel virtual (`wg*`, `tun*`, dll.) dengan port fisik agar operator tidak diarahkan memeriksa kabel pada interface VPN virtual.


### Versi v0.1.306

- Menangani `network_device_id` pada `handleOpenWorkspace` (`useIncidentView.js`), `IncidentView.vue`, `ResolvedIncidentsTable.vue`, dan `ActiveIncidentsTable.vue` agar klik aksi pada insiden perangkat jaringan membuka `NetworkDeviceDetailModal`.
- Menambahkan pengecekan regresi `network_device_id` pada `tools/quality_gate.py`.


### Versi v0.1.305

- Mengganti kueri `func.max(SystemSnapshot.id)` pada `server/services/server_inventory_service.py` dan `server/services/report_service.py` menjadi `order_by(desc(SystemSnapshot.timestamp), desc(SystemSnapshot.id)).first()` agar memanfaatkan indeks `idx_sys_snapshots_server_ts` (O(1) per host) dan tidak lagi memicu kelelahan pool koneksi `QueuePool`.


### Versi v0.1.304

- Menambahkan `min-w-[215px] w-max`, `text-left`, dan `whitespace-nowrap` pada `AssetActionDropdown.vue` agar seluruh item menu aksi sejajar rata kiri satu baris.
- Menyeragamkan kapitalisasi `Refresh Host Metrics` pada `frontend/src/i18n/en.js`.


### Versi v0.1.303

- Perbaikan tombol Dismiss pada `PotentialRisksPanel` (`frontend/src/components/incidents/IncidentView.vue`): menambahkan `handleDismissRisk` ke destructuring `useIncidentView()`.
- Menambahkan pengecekan regresi `handleDismissRisk` pada `tools/quality_gate.py`.


### Versi v0.1.302

- Pembersihan Audit Trail (`audit_service.py`, `problem_service.py`): mengecualikan dan menghentikan pencatatan `incident_detected`/`incident_resolved` ke `audit_logs` agar Audit Trail murni berisi aksi operator/sistem.
- Pengecualian folder/file FIM (`agent/src/05_security_fim_logs.py`, `02_http_and_actions.py`, `models/fim.py`, `schema_sync.py`, `telemetry_service.py`, `server_fim_service.py`, `WorkspaceFimTab.vue`, `useWorkspaceFim.js`): operator kini dapat mengatur pola pengecualian (mis. `wp-content/cache, *.log, object-cache.php`) saat menambah atau mengedit path FIM.
- Gerbang uji otomatis (`tools/quality_gate.py`): dijalankan otomatis oleh `tools/sop_release.py` sebelum setiap rilis.


### Versi v0.1.301

- Menambahkan normalisasi status `DETECTED` untuk `incident_detected` pada `server/services/audit_formatters.py` (sebelumnya jatuh ke `SUCCESS`).
- Memperbarui `AuditTable.vue` dan `AuditView.vue` agar badge `DETECTED` berwarna amber dan kolom detail menampilkan pesan `meta` kejadian.


### Versi v0.1.300

- Menambahkan klasifikasi subsistem `Endpoint`, `Network`, dan `Connectivity` (`agent_stale`) di `server/services/problem_query_service.py`.
- Mengubah label resolusi `auto` dari `Auto-Fixed` menjadi `Auto-Resolved` di `frontend/src/utils/filterHelpers.ts`.


### Versi v0.1.299

- Hasil audit menyeluruh seluruh basis kode (`server/`, `agent/src/`, `frontend/src/`): mengubah sisa pesan user-facing berbahasa Indonesia pada modul agen (`02_http_and_actions.py`, `04_system_and_packages.py`, `05_security_fim_logs.py`) menjadi Bahasa Inggris baku NOC.


### Versi v0.1.298

- Merapikan teks Early Warnings pada `server/services/problem_query_service.py`: menghapus catatan kurung `(excluding Pantau-initiated actions)` yang tidak relevan bagi operator dan menyederhanakan judul/detail untuk pola disconnect berulang maupun service flapping.


### Versi v0.1.297

- Menambahkan `swap_used` dan `swap_total` pada `server/services/server_inventory_service.py`.
- Memperbarui tooltip kolom RAM pada `frontend/src/components/dashboard/DashboardAssetsTable.vue` agar menampilkan rincian penggunaan RAM dan Swap secara bersamaan.


### Versi v0.1.296

- Penekanan false-positive `agent_outdated` pada `server/services/problem_service.py` selama jendela startup server (180 detik) dan aktivitas OTA `update_agent`/`restart_agent` (240 detik).
- Penyesuaian ambang batas `disk_io_latency` pada `server/services/problem_service.py` dari 20 ms (2 snapshot) menjadi >= 50 ms (warning) dan >= 100 ms (critical prod) selama 4 heartbeat berturut-turut (exit histeresis < 35 ms) agar lonjakan mikro I/O normal tidak membanjiri `RESOLVED INCIDENTS`.


### Versi v0.1.295

- Perbaikan sinkronisasi UI tab FIM di `Host Workspace` (`frontend/src/utils/useWorkspaceActions.js`): menambahkan follow-up refresh pada 6,5 detik dan 12 detik setelah aksi asinkron agen (seperti `fim_rebaseline`) agar status path langsung berubah dari `CHANGED` menjadi `VALID` tanpa perlu refresh manual.


### Versi v0.1.294

- Standarisasi terminologi baku `Host` vs `Assets` serta penghapusan istilah `armada`/`fleet` pada aturan proyek (`GEMINI.md`, `AGENTS.md`), skill (`security-audit`, `sop-pantau`), backend (`user.py`, `audit_formatters.py`), agent (`06_kernel_and_diagnostics.py`), dan antarmuka Vue/i18n.
- Sinkronisasi pembacaan ambang batas metrik dinamis (`frontend/src/utils/useThresholds.js`) di Dashboard, Workspace, IncidentView, dan Master Control.


### Versi v0.1.293

- **Network Devices Tooltips:** Menambahkan tooltip penjelasan pada `NetworkDevicesTab.vue`, `NetworkDeviceFormModal.vue`, dan `NetworkDeviceDetailModal.vue`.


### Versi v0.1.292

- **Network Devices UI Auto-Refresh:** Menambahkan interval refresh otomatis 15 detik pada `NetworkDevicesTab.vue` agar status perangkat selalu sinkron dengan siklus polling SNMP backend.


### Versi v0.1.291

- **Universal SNMP Network Device Monitoring:** Menambahkan model `NetworkDevice`, `NetworkInterface`, `NetworkMetric`, enkripsi kredensial SNMP (`core/crypto.py`), poller asinkron `pysnmp` (`services/snmp_service.py`), API `/api/network-devices`, integrasi insiden terpadu, serta UI tab `Network Devices` + modal inspeksi bandwidth ISP.


### Versi v0.1.290

Fix ReferenceError (k is not defined) in formatIncidentTip when rendering service/disk/other incidents in UI.


### Versi v0.1.289

Concise context-rich incident messages (thresholds, totals, load), sustained Disk I/O latency trigger, and Service crash-loop detection.


### Versi v0.1.288

Otomatis menciutkan jendela File Manager ke dock chip saat tombol Terminal atau Open Terminal Here diklik di dalam File Manager, dan langsung menampilkan Web Terminal yang sedang aktif tanpa memicu dialog konfirmasi tutup terminal.


### Versi v0.1.287

Menambahkan tombol Minimize pada header Remote File Manager untuk menciutkan jendela menjadi dock chip di pojok kanan bawah tanpa memutus sesi atau posisi direktori, sehingga operator bisa kembali ke Host Workspace (Asset Details) dan memulihkan File Manager kapan saja.


### Versi v0.1.286

Menyamakan label tooltip dan aria-label tombol header File Manager menjadi Full Screen / Exit Full Screen dan Close seperti pada Web Terminal.


### Versi v0.1.285

Menambahkan destructuring fileManagerLeaseSeconds pada ServerWorkspaceModal.vue agar badge hitung mundur durasi otorisasi (MM:SS) pada header File Manager tampil aktif.


### Versi v0.1.284

Menghapus tombol duplikat Fullscreen dan tombol Pop-out Window yang rusak pada File Manager, menyisakan satu tombol Maximize/Restore jendela, menambahkan badge hitung mundur durasi otorisasi (MM:SS), serta menyelaraskan ikon Lock dan Close agar seragam dan ringkas seperti Web Terminal.


### Versi v0.1.283

Mengembalikan tampilan Storage Analyzer ke format Top Directories + Largest Files (>= 10 MB) tanpa Disk Explorer bertingkat, dengan tetap mempertahankan mesin scan 1-pass bergaya ncdu dan resolusi mount point otomatis.


### Versi v0.1.282

Mengadaptasikan mekanisme kerja ncdu (1-pass os.scandir + st_blocks*512 + deduplikasi hardlink + -xdev, nol dependensi eksternal) ke Storage Analyzer, lengkap dengan Disk Explorer interaktif (drill-down folder, breadcrumb, persentase bar) dan tab Largest & Deleted Files.


### Versi v0.1.281

Memperbaiki Storage Analyzer agar saat dibuka dari subdirektori File Manager (mis. /home/operator), agen otomatis meresolusi path ke mount point partisi induknya (/ atau mount terkait) sehingga Top Directories dan Largest Files selalu tampil lengkap.


### Versi v0.1.280

Menambahkan pemindaian 15 file terbesar (>= 10 MB) beserta path direktori lengkapnya pada Storage Analyzer tanpa bergantung pada waktu modifikasi 60 menit.


### Versi v0.1.279

Mengembalikan eksekusi File Manager ke wrapper audit berhak sistem dengan guardrail ketat (dapat memantau/mengaudit seluruh direktori klien seperti /home/* dan /var/www, tetap mulai di /home/operator, dan tetap memblokir modifikasi/penghapusan /root serta berkas sistem kritis).


### Versi v0.1.278

Memperbaiki pemetaan data Storage Analyzer (partition, space_hogs, runaway_files, ghost_files, reclaimables), menyeragamkan label tombol menjadi Analyze Storage dan judul modal Storage Analyzer, serta memastikan user operator dapat mengakses direktori non-sistem selain /root dan direktori sistem terlindungi.


### Versi v0.1.277

Menutup jendela Web Terminal & File Manager serta memunculkan kembali modal otorisasi saat masa hak akses habis, menyeragamkan label menjadi Authorize Web Terminal / Authorize File Manager (menghapus label Root Terminal), serta menjalankan File Manager sebagai user operator (/home/operator).


### Versi v0.1.276

### v0.1.276 - Pengecualian Flapping Massal & Ikon Lucide Early Warnings
- Backend (problem_query_service.py, problem_service.py): Mengecualikan agent_stale yang terjadi bersamaan pada >= 2 host dalam rentang 30 detik (indikasi restart/gangguan sisi pantau-server) serta insiden sesaat < 15 detik dari Early Warnings flapping_instability, dan memperhitungkan SERVER_STARTED_AT pada grace window check_server_stale.
- Frontend (PotentialRisksPanel.vue): Menggunakan komponen ikon resmi BellOff dari lucide-vue-next pada tombol Snooze 24h.


### Versi v0.1.275

### v0.1.275 - Penekanan Aksi Internal & Pengelolaan Early Warnings
- Backend (problem_service.py, problem_helpers.py, time_utils.py): Menambahkan startup grace window 90 detik saat pantau-server mulai/restart agar tidak memicu agent_stale palsu, serta menandai resolved_note = suppressed_self_action bila agent_stale atau service_down:* beririsan dengan perintah internal Pantau.
- Early Warnings (problem_query_service.py, models/problem.py, routers/problems.py, core/schema_sync.py): Mengecualikan insiden akibat aksi internal/maintenance/ignored dari kalkulasi flapping_instability, menampilkan rincian penyebab berulang (mis. disconnect (2x), nginx (2x)), menambahkan tabel early_warning_dismissals, dan endpoint POST /api/problems/risks/dismiss untuk snooze 24 jam.
- Frontend (PotentialRisksPanel.vue, IncidentView.vue, useIncidentView.js): Menambahkan tombol aksi Snooze 24h khusus Operator/Admin serta navigasi langsung ke tab Host Workspace yang relevan.


### Versi v0.1.274

- **Full-App Copywriting Overhaul:** Cleaned 89 i18n keys in `frontend/src/i18n/en.js`, hardcoded copy across 40+ Vue components/modals/tabs, `frontend/src/utils/formatters.js`, and backend messages in `problem_service.py`, `auto_fix_service.py`, `server_actions_service.py`, `server_inventory_service.py`, and `agent_dispatch_service.py` into concise, professional NOC English.


### Versi v0.1.273

- **UI Copywriting Polish:** Simplified stiff AI-sounding phrasing in `WorkspaceFimTab.vue`, `WorkspaceFimEventsCard.vue`, `WorkspaceOverviewTab.vue`, and `frontend/src/i18n/en.js` (e.g., `Path`, `SHA-256`, `Last Checked`, `Scan Now`, `Update Baseline`, `Clean`, `Change History`, `Impact`, `Host Notes`).


### Versi v0.1.272

- **Fix (Error 524 / QueuePool Exhaustion):** Updated `/api/activity/stream` in `server/routers/audit.py` to authenticate and resolve `mask_names` inside a short-lived `SessionLocal()` context manager before returning `StreamingResponse`, preventing SSE clients from holding DB connections open indefinitely.


### Versi v0.1.271

- **Security & Guardrails:** Fixed `AppSession` import in `terminal_bridge_service.py` (restoring `/ws/servers/{sid}/terminal`), masked `master-admin` in `user_service.py` and `activity_stream.py`, extended Proxmox HA/2FA guardrails to `shutdown_host`, enforced `assert_unprotected_paths` across all File Manager mutating routes, and aligned `auto_fix_service` self-action suppression.
- **Backend Hygiene:** Removed premature intermediate commits in `problem_service.py`, `server_inventory_service.py`, and `agent_dispatch_service.py`, and added logging to previously silent `except` blocks.
- **Agent:** Checked `_exec_restart_agent()` return status in `03_ota_and_system.py` and standardized agent log/error strings to English.
- **Frontend & Modals:** Reduced oversized modals below 250 lines, wired `RemoteFileManagerModal` Esc handling to `handleEsc`, unified `SevDetailModal` actions and `zIndex: 9999` floating dropdowns, removed `uppercase` from table headers, enforced global `button:disabled` `opacity: 0.38`, replaced non-SVG symbols with SVG icons, and added `aria-label` on modal/toolbar icon buttons.


### Versi v0.1.270

- Refactor sistem tema UI ke semantic design tokens di frontend/src/style.css dan komponen utama untuk mendukung Midnight NOC, Obsidian OLED, Deep Space, Light Mode, dan 5 Accent Color secara konsisten.
- Perbaikan sticky topbar (overflow-x: clip), pembersihan copywriting & tooltip ganda, penyederhanaan pesan agent_stale pada ringkasan insiden, serta label Target dan status RESOLVED untuk insiden selesai di Audit Trail.


### Versi v0.1.269

### Incident Intelligence
- **Self-Action Suppression:** Added `_has_recent_pantau_action()` in `problem_helpers.py` and integrated grace windows in `problem_service.py` so `update_agent`, `restart_agent`, and `restart_service`/`start_service` never open false-positive `agent_stale`, `fim_anomaly`, or `service_down` incidents.
- **Agent FIM Re-baseline:** Extended `collect_fim()` version-transition re-baselining to Pantau-managed files (`/etc/pantau`, `/etc/sudoers.d`, `/etc/profile.d`).
- **Project Rule:** Recorded Self-Action Suppression as a permanent invariant in `GEMINI.md`.


### Versi v0.1.268

### Bug Fixes
- **Agent FIM Scanner:** Restored scanning of symlinks pointing to regular files (`stat.S_ISREG`) in `_scan_dir_tree()` and `_inspect_fim_target()` while continuing to skip FIFOs, sockets, device files, and broken symlinks.


### Versi v0.1.267

### Security Hardening
- **Agent & File Manager:** Removed unguarded write allowlist bypasses in `pantau-file`, blocked `/usr/local/sbin` and `/etc/pantau` from remote File Manager RPCs, enforced `check_path_protection` on read/duplicate, added `O_NOFOLLOW`/symlink checks, and pinned OTA downloads to `server_url`.
- **Auth, RBAC & Step-Up:** Required `current_password` (and active TOTP) on 2FA confirm/recovery regeneration, gated `LogRequest(unit='SHELL')` with `can_terminal` + step-up lease, added `AppSession` `jti` + `Origin` checks on WebSocket terminal, scoped `get_authorized_target_user`, and masked `master_admin` `created_by`.
- **API Key, Probes & Infra:** Disabled `sha256:`-prefixed fallback in `process_telemetry_report`, invalidated `_AGENT_KEY_CACHE` on key rotation/deletion, added fail-closed DNS + 2 MB stream cap in `probe_service.py`, chunked upload reads, CSV formula escaping in `useUserActivity.js`, and restricted permissions in `backup_db.sh`.


### Versi v0.1.266

Memperbaiki nama kolom Command.result pada run_retention_prune dan menambahkan unit test otomatis.


### Versi v0.1.265

Perapian pasca-QA: normalisasi seluruh sisa new Date() ke parseUtcDate, pembersihan 55 karakter em dash (antislop R-02), penggantian 3 except-pass backend dengan logger.debug, timeout otomatis perintah executing > 10 menit, dan penghapusan 7 skrip uji usang di tools/.


### Versi v0.1.264

Menghapus seluruh karakter em dash dari teks antarmuka di formatters.js, WorkspaceCommandDeck.vue, dan useWorkspaceConsole.js sesuai standar antislop R-02.


### Versi v0.1.263

Perbaikan menyeluruh hasil audit browser live: IgnoreIncidentModal current-user & @terminate-ssh, kontras Light Mode .th-input, endpoint JSON /api/system/version, normalisasi UTC parseUtcDate di seluruh tampilan/ekspor, pagination 'all' EndpointInventoryTab, sinkronisasi input threshold swap_average/swap_danger & validasi urutan, preset RBAC can_apt/can_reports, rasio services Dashboard, serta penanganan 401/403 polling.


### Versi v0.1.262

Menonaktifkan tombol Web Terminal & File Manager saat agen host offline/stale (dengan tooltip alasan spesifik) serta menolak terminal unlock/WebSocket dengan HTTP 409/4409 di backend.


### Versi v0.1.261

Menambahkan lock evaluasi stale dan auto-deduplikasi insiden agent_stale agar tidak pernah muncul ganda, serta memperbaiki formatIncidentMessage agar langsung menampilkan status Server Offline vs Server Online — Agent Down.


### Versi v0.1.260

Menambahkan diagnosa spesifik 4-kondisi saat aset offline (operator_reboot, agent_down, ssh_unreachable, network_or_host_down) beserta korelasi metrik pra-offline, perbaikan tampilan detail dampak & rekomendasi semua jenis insiden di ProblemDetailModal, serta panel Potential Risks (GET /api/problems/risks) di halaman Incidents.


### Versi v0.1.259

Menambahkan isolasi database uji (pantau_schema_check) di tools/run_ci.py, memecah sumber agent ke agent/src/*.py dengan builder deterministik tools/build_agent.py, serta menambahkan fitur Logout All Devices dan opt-in public_label untuk halaman status publik.


### Versi v0.1.258

Migrasi token sesi dari localStorage dan URL WebSocket ke HttpOnly cookie (pantau_session) dengan proteksi CSRF double-submit (pantau_csrf / X-CSRF-Token), perbaikan suite uji RBAC/Proxmox HA untuk validasi sesi jti, serta pemecahan chunk tab ServerWorkspaceModal secara lazy-load.


### Versi v0.1.257

- **Security & Session Hardening:** Pengetatan TTL token akses menjadi 24 jam, kewajiban `jti` sesi aktif di `get_current_user`, pencabutan sesi otomatis saat ubah/reset kata sandi maupun nonaktifkan/hapus akun, serta penambahan header `Content-Security-Policy` pada middleware HTTP.
- **Centralized Online Threshold:** Penyatuan batas waktu online aset menjadi `AGENT_ONLINE_SECONDS = 90` via `is_agent_online()` dengan normalisasi `naive_utc()` di seluruh layanan backend, serta perapian `check_server_stale`.
- **CI & Testing:** Penambahan `tools/test_time_utils.py`, pembaruan `tools/test_control_plane_suite.py` untuk sesi `jti` dan CSP, serta alur CI dasar di `tools/run_ci.py`.


### Versi v0.1.256

- Menambahkan sesi server-side yang dapat dicabut: token membawa `jti`, tabel `sessions` dibuat otomatis, dan logout menghapus sesi aktif.
- `get_current_user` menolak token yang sesinya sudah dicabut atau kedaluwarsa; token lama tanpa `jti` tetap diterima sampai kedaluwarsa untuk transisi.
- `SECRET_KEY` kosong kini menghasilkan kunci persisten di `server/.secret_key` (mode 0600) alih-alih kunci acak per proses.
- Halaman status publik tidak lagi mengirim hostname, group, atau nama probe asli; diganti label `Asset N` dan `Endpoint N`.
- Memperbaiki `run_retention_prune` yang gagal karena `text` tidak di-import.
- Menyeragamkan perbandingan waktu dengan `naive_utc` pada laporan, status publik, maintenance window, dan helper masalah.
- Mengganti pola `except Exception: pass` dengan log yang sesuai atau komentar best-effort beralasan.
- Mengganti `print` pada loop latar belakang dengan logger `pantau`.


### Versi v0.1.255

- Removed the Sites tab, Vhost Editor, Database Manager (HeidiSQL), backend sites/databases modules, and agent RPC handlers.


### Versi v0.1.254

- Replaced remaining em-dashes in backend problem/audit messages and README with standard punctuation.


### Versi v0.1.253

- Added global focus-visible outlines, pointer cursor base rules, prefers-reduced-motion support, and cleaned document title.


### Versi v0.1.252

- Replaced decorative separator banners and numbered/all-caps comments with concise sentence-case comments across backend, agent, and frontend.


### Versi v0.1.251

- Replaced prose em-dashes with colons/parentheses and removed step-narration comments across Vue components.


### Versi v0.1.250

- Removed decorative status dots beside page/modal headings, endless pulse/glow animations, excessive backdrop-blur, gradient progress bars, and heavy shadows on flat panels across frontend components.


### Versi v0.1.249

Replaced remaining apiFetch calls with apiJson across SitesListPane, WebServerConfigPane, DbHeidiDataPane, and DbHeidiQueryPane; widened search input to prevent placeholder clipping; hid redundant window/popout controls in standalone tab mode.


### Versi v0.1.248

Added conditional Test Config action to monitored web server entries in WorkspaceServiceActionMenu.vue.


### Versi v0.1.247

Restricted vhost read/save paths to allowlisted web server directories, separated Sites vs Databases RBAC checks on backend and UI sub-tabs, and standardized disabled button opacity/tooltips in DbHeidiModals.


### Versi v0.1.246

Moved vhost scanning into privileged pantau-file (with dynamic nginx include discovery), split SitesListPane and DbHeidiPane under 250 lines, enforced Tier-3 26x26px SVG row actions and 0.38 disabled tooltips, and eliminated standalone double-render.


### Versi v0.1.245

Fixed comment-line vhost parsing, isolated vhost .bak backups, added Caddy/httpd/OLS domain mapping, decoupled RBAC from File Manager, added synchronous webserver reload RPC, and completed HeidiSQL row CRUD, indexes, and error handling.


### Versi v0.1.244

Moved test_webserver_config execution into auto-updated pantau-file wrapper so non-root pantau agents run nginx -t / apache2ctl -t / lswsctrl configtest without sudo password errors.


### Versi v0.1.243

Fixed apiFetch vs apiJson response parsing bug across Sites/Vhost/DB/Services components, replaced non-SVG symbols with SVG icons, added disabled tooltips and useModalEsc.


### Versi v0.1.242

Fixed unsigned server_id FK type and added idempotent table creation in core/schema_sync.py.


### Versi v0.1.241

Fixed get_current_user and dispatch_server_action_entry imports in sites/databases routers.


### Versi v0.1.240

Added Sites tab in Asset Details with SitesManagerModal (List, Vhost, Database), conditional Test Config in Services tab, and granular RBAC permissions.


### Versi v0.1.239

### Fixed & Improved (v0.1.239)
- **Universal Tooltip Engine (`frontend/src/utils/tooltip.js`):** Memperbaiki bug tooltip tersangkut saat hover cepat (`<160ms`), menambahkan listener `scroll` fase *capture* untuk kontainer berscroll, mengganti cache `dataset.pantauTip` dengan mekanisme *restore* `title` + `MutationObserver` agar perubahan `:title` dinamis langsung diperbarui, menambahkan dukungan navigasi keyboard (`focusin`/`focusout` + `aria-describedby`), serta posisi panah indikator (`data-placement`).
- **Tooltip Theme & Pointer Hygiene (`frontend/src/style.css`):** Menambahkan variabel CSS semantik (`--tip-bg`, `--tip-text`, `--tip-border`, `--tip-shadow`) untuk kontras optimal pada Dark Mode & Light Mode, indikator panah arah, dan `pointer-events: none` saat tersembunyi.
- **Workspace Titlebar (`WorkspaceTitlebar.vue`):** Memperbaiki tooltip tombol refresh agar menampilkan status *Refresh* saat idle dan *Syncing...* saat memuat.


### Versi v0.1.238

Fixed _is_server_online in auto_fix_service.py to evaluate Server.last_seen rather than a non-existent status column.


### Versi v0.1.237

Replaced Auto-Heal with deterministic Smart Auto-Fix engine (auto_fix_service.py), added root-cause classification and guardrails for service_down, failed_logins, disk_usage (cleanup_disk_safe in agent_pantau.py), and agent_outdated, plus AutoFixPolicyModal.vue and 1-click Run Auto-Fix in ActiveIncidentsTable.vue.


### Versi v0.1.236

- Standardized AssetServersTable.vue row action dropdown trigger to 26x26px icon-only vertical dots button without text label.


### Versi v0.1.235

- Removed ip.is_loopback block from _validate_probe_host in probe_service.py so local loopback synthetic probes (127.0.0.1) remain operational.


### Versi v0.1.234

- Fixed regression in probe_service.py (_validate_probe_host) where ip.is_private blocked legitimate internal LAN/VPN synthetic probe targets (172.30.1.x).


### Versi v0.1.233

- Fixed missing timedelta import in system_service.py causing 500 on /api/status-page/summary.
- Hardened SPA fallback in main.py against path traversal.
- Hardened probe_service.py (SSRF loopback/private IP block, ICMP -- separator & timeout process kill, socket context manager).
- Enforced can_terminal on terminal lock, can_audit on alias FIM ack routes, allowed_server_ids on probe server list, and 400 validation for duration_minutes.
- Fixed Proxmox HA auto-revive uptime lookup, added DB rollback on commit/session errors, and TTL eviction for stale detached terminal sessions.
- Fixed frontend deep-linking (ssh/storage), Workspace double-fetch & AbortController race condition, auth token retention on transient errors, timer/resize listener leaks, and modal line-count/disabled-button compliance.


### Versi v0.1.232

Resolved RBAC report scope bypass, X-Forwarded-For brute-force bypass, repeating maintenance reset, agent command/telemetry locking, PTY zombie reaping, frontend polling/WebSocket races, and AssetServersTable action uniformity.


### Versi v0.1.231

Restored MaintenanceWindow type annotation import in server/routers/maintenance.py.


### Versi v0.1.230

Removed hardcoded credentials/ports/versions, fixed remote SSH key no-op and master-admin report masking, extracted router logic to services, standardized agent English logs, and cleaned up UI/tools.


### Versi v0.1.229

- Added `parseUtcDate` in `frontend/src/utils/formatters.js` so naive UTC timestamps parse accurately as UTC (with Vitest regression test).
- Fixed Light Mode badge/pill background and text contrast in `frontend/src/style.css`.


### Versi v0.1.228

- Fixed MySQL InnoDB 1213 deadlock on `GET /api/commands` in `agent_dispatch_service.py` by checking stale OTA rows via lock-free `SELECT` before updating.


### Versi v0.1.227

- Added `tools/test_browser_e2e.py` for automated authenticated headless-browser E2E verification across all 5 routes, `ServerWorkspaceModal`, and `ServerFullReportModal`.


### Versi v0.1.226

- Fixed missing `AUDIT_CATEGORIES` import in `audit_service.py` (`/api/audit/meta`) and expanded `tools/test_control_plane_suite.py`.


### Versi v0.1.225

- Added Vitest unit test suite (`frontend/vitest.config.ts`, `src/__tests__/controlPlane.spec.ts`) integrated into `tools/ci_check.sh`.
- Added Alembic migration setup (`server/alembic/`, baseline stamped on `pantau_db`) and `alembic>=1.13.0` in `requirements.txt`.
- Added `X-Request-ID` and `X-Process-Time-Ms` response tracing in `server/main.py`, `filterHelpers.ts`, and `tools/backup_db.sh`.


### Versi v0.1.224

- Fixed missing constant imports (`_NON_DAEMON_UNITS`, `CRITICAL_SERVICES`, `_SERVICE_ALIASES`, `_NON_HEALABLE_DB_SERVICES`) in `problem_service.py`.


### Versi v0.1.223

- Added route-level lazy loading in `router/index.ts`, async `ServerWorkspaceModal`, and `manualChunks` in `vite.config.js` (zero chunk-size warnings).
- Added `server/core/time_utils.py` (`utcnow()`) and replaced deprecated `datetime.utcnow()` across 29 backend modules.
- Added `.github/workflows/ci.yml` for automated Python compile, quality gate, TypeScript typecheck, and Vite production build.


### Versi v0.1.222

- Extracted `server/services/audit_formatters.py` from `audit_service.py` and `server/services/problem_helpers.py` from `problem_service.py`.
- Converted `useModalEsc.ts`, `useFloatingDropdown.ts`, and `useToast.ts` to strict TypeScript.
- Added `tools/test_control_plane_suite.py` covering auth, RBAC, report schemas, status codes, and SPA routes.


### Versi v0.1.221

- Replaced cyber-HUD corner brackets (`.hud-corner-tr`/`bl`), neon glows, and background grid with clean enterprise NOC panels (`.noc-panel`) across `style.css` and 40 Vue components.
- Added strict TypeScript `frontend/src/utils/api.ts` (`apiFetch`, `apiJson`, `extractErrorMessage`).
- Moved remaining `maintenance.py` and `settings.py` queries into `maintenance_service.py` and `system_service.py`.


### Versi v0.1.220

- Included `action_history` in `build_server_full_report_payload`, `ServerReportSecuritySections.vue`, and `exportReports.js` (CSV & PDF).
- Moved `status_page.py` summary logic into `system_service.py` and `get_server_note_entry` into `server_inventory_service.py`.
- Added full Light Mode contrast rules for `bg-noc-*` theme tokens in `style.css`.


### Versi v0.1.219

- Migrated frontend navigation and global state to `vue-router` (`src/router/index.ts`) and `pinia` (`src/stores/controlPlane.ts`) with TypeScript (`tsconfig.json`, `src/types/api.ts`, `vue-tsc --noEmit`).
- Replaced 441 hardcoded hex background/border classes across 101 components with centralized Tailwind v4 `@theme inline` CSS tokens (`noc-void`, `noc-surface`, `noc-card`, `noc-card-hover`) in `style.css`.


### Versi v0.1.218

- Standardized incident report column header from 'Handled By' to 'Acknowledged By' in `ServerReportIncidentsSection.vue` and `exportReports.js`.


### Versi v0.1.217

- Added search input and dropdown filters (Operator, Action, Status, Reset) to `WorkspaceActionHistoryTable.vue`.


### Versi v0.1.216

- Separated `ServerFullReportModal.vue` into two report modes/buttons: **Host & System Report** and **Incident History Report** (`ServerReportIncidentsSection.vue`), with dedicated CSV and PDF exporters (`exportServerHostReportCsv`/`printServerHostReportHtml` and `exportServerIncidentsReportCsv`/`printServerIncidentsReportHtml`).


### Versi v0.1.215

- Added `ServerReportCoreSections.vue` and `ServerReportSecuritySections.vue` so `ServerFullReportModal.vue` displays every diagnostic section (host specs, SMART disks, storage, network MAC/IP, services, top CPU processes, listening ports, firewall rules, accounts, pending packages, SSL certs, cron jobs/timers, FIM, and full incidents list) matching CSV/PDF exports.


### Versi v0.1.214

- Expanded per-server report payload (`build_server_full_report_payload`), CSV/PDF exporters (`exportReports.js`), and `ServerFullReportModal.vue` to include complete diagnostic details (hardware disks, storage, network, services, listening ports, firewall, user accounts, cron jobs, pending packages, SSL certs, FIM, top processes, and up to 200 incidents).


### Versi v0.1.213

### v0.1.213 (2026-12-02)
- **NOC Label Hygiene:** Replaced exaggerated `Full Server Report` / `Full Report (PDF)` labels with concise, accurate NOC-standard labels (`Server Report`, `Save PDF`, `Server Diagnostic & SLA Summary`) across `WorkspaceTitlebar.vue`, `ServerFullReportModal.vue`, and `exportReports.js`.


### Versi v0.1.212

### v0.1.212 (2026-12-02)
- **Clear Separation of App Management vs Server Control:** Grouped `Download Full Server Report`, `Edit Server`, and `Delete Server` together in `WorkspaceTitlebar.vue`, keeping `WorkspaceCommandDeck.vue` strictly for direct server-control actions.


### Versi v0.1.211

### v0.1.211 (2026-12-02)
- **Workspace Toolbar & Blueprint Parity:** Relocated `Download Full Server Report` trigger to `WorkspaceTitlebar.vue` (keeping `WorkspaceCommandDeck.vue` strictly for host control/management actions), and added `Edit Server` and `Delete Server` buttons in `WorkspaceCommandDeck.vue` wired to `EditHostModal` and `DeleteHostModal` inside `WorkspaceChildModals.vue`.


### Versi v0.1.210

### v0.1.210 (2026-12-02)
- **Full Per-Server Report:** Added `build_server_full_report_payload` in `server/services/report_service.py` and `GET /api/reports/server/{sid}` in `server/routers/reports.py`, `exportServerFullReportCsv` / `printServerFullReportHtml` in `exportReports.js`, `ServerFullReportModal.vue`, and wired the `Download` trigger into `WorkspaceCommandDeck.vue` / `ServerWorkspaceModal.vue` / `WorkspaceChildModals.vue`.


### Versi v0.1.209

### v0.1.209 (2026-12-02)
- **Unified Download Trigger:** Consolidated `Export CSV` and `SLA Report` in `AssetTableView.vue` into a single `Download` button that opens `ReportPreviewModal.vue` with `Export CSV` and `SLA Report (PDF)` actions.


### Versi v0.1.208

### v0.1.208 (2026-12-02)
- **Contextual Server vs Endpoint SLA Report:** Passed `:scope="assetCategory"` from `AssetTableView.vue` into `ReportPreviewModal.vue` and `printSlaReportHtml` in `exportReports.js`, so the `Servers` tab renders/exports the Server SLA & Health Report and the `Endpoints & Network` tab renders/exports the Endpoint SLA & Availability Report.


### Versi v0.1.207

### v0.1.207 (2026-12-02)
- **Asset Inventory SLA Report Visibility:** Removed `v-if="assetCategory === 'servers'"` from the `SLA Report` button in `AssetTableView.vue` so it remains accessible in the Asset Inventory header, and updated `ReportPreviewModal.vue` labels to `Server SLA & Health Report`.


### Versi v0.1.206

### v0.1.206 (2026-12-02)
- **SLA Report Scoping:** Removed SLA Report trigger/modal from `IncidentView.vue` (retaining CSV export), and scoped `SLA Report` in `AssetTableView.vue` and `exportReports.js` strictly to Server assets.


### Versi v0.1.205

### v0.1.205 (2026-12-02)
- **SLA Report Performance Optimization (~5,000x Faster):** Refactored `server/services/report_service.py` to aggregate metrics from `SysSnapshotHour` rollups and compute incident/MTTR statistics directly via SQL `GROUP BY` (`10–71 ms` across all ranges `today`/`24h`/`7d`/`30d`/`90d`), preventing reverse-proxy 524 HTML timeouts; added content-type guard in `ReportPreviewModal.vue`.


### Versi v0.1.204

### v0.1.204 (2026-12-02)
- **CSV Export Accuracy Fixes:** Enforced `ACTIVE`/`CLOSED` status in `IncidentView.vue` CSV export (leaving `Ignored` in its dedicated column), normalized CSV timestamps for Excel, and aligned `AuditView.vue` CSV fields with `/api/audit` response keys.


### Versi v0.1.203

### v0.1.203 (2026-12-02)
- **Reporting & Export Suite:** Added `server/services/report_service.py` and `server/routers/reports.py` (`GET /api/reports/sla`), `frontend/src/utils/exportReports.js` (UTF-8 BOM CSV + formula-injection guard + A4 print-to-PDF HTML generator), and `ReportPreviewModal.vue`; wired contextual `Export CSV` and `SLA Report` buttons into `IncidentView.vue`, `AssetTableView.vue`, and `AuditView.vue`.


### Versi v0.1.203

### v0.1.203 (2026-12-02)
- **Reporting & Export Suite:** Added `server/services/report_service.py` and `server/routers/reports.py` (`GET /api/reports/sla`), `frontend/src/utils/exportReports.js` (UTF-8 BOM CSV + formula-injection guard + A4 print-to-PDF HTML generator), and `ReportPreviewModal.vue`; wired contextual `Export CSV` and `SLA Report` buttons into `IncidentView.vue`, `AssetTableView.vue`, and `AuditView.vue`.


### Versi v0.1.202

### v0.1.202 (2026-12-02)
- **Fix `user.is_viewer` Property Access:** Replaced 13 invalid `user.is_viewer()` method calls with `user.is_viewer` property access in `server/routers/servers.py` (12 endpoints including `fim/ack-all`, `fim/ack`, `services`, `cron`, `packages`, `ssl`, `storage`) and `server/services/agent_dispatch_service.py`.


### Versi v0.1.201

### v0.1.201 (2026-12-01)
- **Service History & Chart Fixes:** Filtered `(`-prefixed internal helper names in `telemetry_service.py` and `workspace_service.py`, fixed `useWorkspaceServices.js` to reset `historyTarget` on host switch, fixed `ms` Y-axis integer ticks in `usePerfCharts.js`, enabled 1-point rendering in `NocChartCard.vue`, and added timeline timestamps under `WorkspaceServiceHistoryPanel.vue`.


### Versi v0.1.200

### v0.1.200 (2026-12-01)
- **Range Order Consistency & Service History Charts:** Standardized `PERF_RANGES` order (`Today`, `1h`, `6h`, `24h`, `7d`, `30d`) across `usePerfCharts.js` and `WorkspaceServiceHistoryPanel.vue`, and replaced empty Service History polylines with `NocChartCard` interactive charts for Response Time (ms) and Active Connections.


### Versi v0.1.199

### v0.1.199 (2026-12-01)
- **Network Throughput Fix:** Updated `_extract_net_ifaces` in `server/services/workspace_service.py` to read `iface`, `rx_rate`, and `tx_rate` keys emitted by `pantau-agent` (with fallback to `name`/`rx_bps`/`tx_bps`), resolving `0 B/s` network throughput charts.


### Versi v0.1.198

### v0.1.198 (2026-12-01)
- **Chart Crosshair Timestamp Snapping:** Replaced index-based hover lookup with timestamp-based `findNearestPointIndex` in `NocChartCard.vue` / `usePerfCharts.js` so crosshair & dot stay aligned with the mouse cursor on `7d`/`30d` ranges, positioned tooltips dynamically above hovered points, and fixed `server.hardware.cpu.cores` capacity badge lookup in `WorkspacePerfCharts.vue`.


### Versi v0.1.197

### v0.1.197 (2026-12-01)
- **Performance Chart Blueprint Parity:** Refined `NocChartCard.vue` and `WorkspacePerfCharts.vue` with centered compact legend pills (`showLegend` only on multi-series/disk/network charts), mount size labels in Disk Usage, glowing outer hover ring, and centered floating tooltip.


### Versi v0.1.196

### v0.1.196 (2026-12-01)
- **Compact Proportional Real-Time Metrics:** Redesigned `WorkspaceMetricsStrip.vue` into a single compact card with inline label/value chips, dynamic min/max auto-scaled 10m sparklines (fixing `mem_pct` hover readout), and balanced `7:5` grid proportions in `WorkspaceOverviewTab.vue`.


### Versi v0.1.195

### v0.1.195 (2026-12-01)
- **WorkspaceCommandDeck Alignment:** Aligned the unified workspace control bar to the right (`justify-end`) in `WorkspaceCommandDeck.vue`.


### Versi v0.1.194

### v0.1.194 (2026-12-01)
- **UI/UX Ergonomics & Layout:** Relocated Dashboard NOC Wallboard Fullscreen toggle to top-right `Navbar.vue`, standardized all table `Actions` triggers to `26x26px` icon-only buttons, and unified `WorkspaceCommandDeck.vue` controls into a single toolbar layout.
- **Asset Incidents Workflow:** Updated `ProblemDetailModal.vue` (`insideWorkspace` prop & `isClosed` state) so closed incidents opened from `WorkspaceProblemsTab.vue` display a `CLOSED` status banner/badge and hide `Open Asset Details`, `Acknowledge`, `Ignore Incident`, and `Terminate SSH Session`, leaving only `Close`.
- **Interactive Performance Charts:** Enriched `/api/servers/{sid}/perf` in `server/services/workspace_service.py` with `load5`, `load15`, per-mount disk percentages, and per-interface network rates; added `NocChartCard.vue` and upgraded `WorkspacePerfCharts.vue` with Catmull-Rom cubic splines, Y/X axis ticks, capacity badges, network interface selector, clickable series legends with Cur/Avg/Max stats, and floating hover tooltips.


### Versi v0.1.193

Refactored servers.py (1932->362L), users.py (736->187L), files.py (716->249L), api_agent.py (648->147L), terminal.py (642->209L), problems.py (576->105L), and probes.py (464->81L) into dedicated service modules.


### Versi v0.1.192
- Modularized `App.vue` (<250 lines via `WorkspaceShelfTray.vue` and `useAppControlPlane.js`), locked the 250-line Vue component lint gate, and updated `DEVELOPMENT.md`.


### Versi v0.1.191
- Modularized remaining Vue components under 250 lines (`useWorkspaceOverview`, `useWorkspaceServices`, `useWorkspaceProblems`, `useWorkspacePorts`, `useWorkspacePackages`, `useWorkspaceFirewall`, `useWorkspaceCron`, `useWorkspaceAccounts`, `useWorkspaceFim`, `usePerfCharts`, `useIncidentView`).


### Versi v0.1.190
- Modularized `UserActivityModal.vue`, `AptTaskRunnerModal.vue`, `Navbar.vue`, and `EndpointFormModal.vue` under 250 lines.


### Versi v0.1.189
- Modularized `MasterControlSection.vue`, `AddUserModal.vue`, and `EditPermsModal.vue` under 250 lines.


### Versi v0.1.188
- Modularized `WorkspacePortsTab.vue`, `WorkspacePackagesTab.vue`, `WorkspaceOverviewTab.vue`, and `WorkspaceFirewallTab.vue` under 250 lines.


### Versi v0.1.187
- Modularized `ServiceLogModal`, `WorkspaceFimTab.vue`, and `WorkspaceAccountsTab.vue` under 250 lines.


### Versi v0.1.186
- Modularized `WorkspaceServicesTab.vue` under 250 lines (extracting `WorkspaceMonitoredServicesCard.vue`, `WorkspaceServiceActionMenu.vue`, `WorkspaceServiceHistoryPanel.vue`, and `WorkspaceServiceLogModal.vue`).


### Versi v0.1.185
- Modularized `WorkspaceProblemsTab.vue` under 250 lines (extracting `WorkspaceProblemActionMenu.vue`).


### Versi v0.1.184
- Extracted `TerminalTitlebar.vue` and `useWorkspaceTerminal.js` from `ServerWorkspaceTerminal.vue`.


### Versi v0.1.183
- Extracted `useFileManagerNav.js` and `useFileManagerOps.js` composables from `RemoteFileManagerModal.vue`.


### Versi v0.1.182
- Extracted `FileManagerTable.vue` and `FileManagerItemMenu.vue` from `RemoteFileManagerModal.vue`.


### Versi v0.1.181
- Extracted `FileManagerNavBar.vue` and `FileManagerActionBar.vue` from `RemoteFileManagerModal.vue`.


### Versi v0.1.180
- Extracted `FileManagerCreateRenameModals.vue` and `FileManagerPermissionsUploadModals.vue` from `RemoteFileManagerModal.vue`.


### Versi v0.1.179
- Extracted `FileManagerHeaderBar.vue` and `FileManagerTextEditorOverlay.vue` from `RemoteFileManagerModal.vue`.


### Versi v0.1.178

Extracted WorkspaceChildModals.vue and useWorkspaceState.js from ServerWorkspaceModal.vue, reducing ServerWorkspaceModal.vue from 1683 lines originally to <250 lines.


### Versi v0.1.177

Extracted WorkspaceTabsBody.vue (<180 lines) and useWorkspaceConsole.js (<100 lines) from ServerWorkspaceModal.vue, reducing ServerWorkspaceModal.vue from 837 to ~627 lines.


### Versi v0.1.176

Extracted useWorkspaceActions.js (<130 lines) from ServerWorkspaceModal.vue, reducing ServerWorkspaceModal.vue from 1073 to ~837 lines.


### Versi v0.1.175

Extracted WorkspaceAptBanners.vue, WorkspaceSubTabsBar.vue, and useWorkspaceApt.js from ServerWorkspaceModal.vue, reducing ServerWorkspaceModal.vue from 1389 to ~1070 lines.


### Versi v0.1.174

Extracted WorkspaceTitlebar.vue (<250 lines) and WorkspaceCommandDeck.vue (<250 lines) from ServerWorkspaceModal.vue, reducing ServerWorkspaceModal.vue from 1676 to ~1389 lines.


### Versi v0.1.173

Extracted SettingsProfile2FaGrid.vue, SettingsUsersDirectory.vue, SettingsUserActionDropdown.vue, and useSettingsUsers.js, reducing SettingsView.vue from 894 lines to 122 lines.


### Versi v0.1.173

Extracted SettingsProfile2FaGrid.vue, SettingsUsersDirectory.vue, SettingsUserActionDropdown.vue, and useSettingsUsers.js, reducing SettingsView.vue from 894 lines to ~115 lines.


### Versi v0.1.172

Extracted AssetServersTable.vue, AssetActionDropdown.vue, and useAssetColumns.js from AssetTableView.vue, reducing AssetTableView.vue from 1020 lines to <250 lines.


### Versi v0.1.172

Extracted AssetServersTable.vue, AssetActionDropdown.vue, and useAssetColumns.js from AssetTableView.vue, reducing AssetTableView.vue from 1020 lines to <250 lines.


### Versi v0.1.171

Extracted DashboardAssetsToolbar.vue and useDashboardIncidents.js, moved LED meter CSS to style.css, reducing DashboardView.vue to ~195 lines (<250).


### Versi v0.1.170

Extracted DashboardAssetsTable.vue (<250 lines) from DashboardView.vue, reducing DashboardView.vue from 864 to ~571 lines.


### Versi v0.1.169

Teleported TerminalCloseConfirmModal and TerminalLockConfirmModal above fullscreen terminal (z-100050), fixed xterm.js Ctrl+V double-paste/HTTP paste and added copy fallback, and removed inconsistent count badges from ServerWorkspaceModal tabs.


### Versi v0.1.168

Extracted DashboardAssetGrid.vue (104 lines) from DashboardView.vue and removed non-standard 'UP //' prefix.


### Versi v0.1.167

Extracted DashboardKpiBanner.vue (190 lines) and DashboardIncidentsPanel.vue (175 lines) from DashboardView.vue, verified with lint_i18n.py, build, and automated RBAC/2FA/Proxmox-HA runtime tests.


### Versi v0.1.166

Added descriptive title/:title attributes to all 24 disabled buttons across AddHostModal, EndpointFormModal, WorkspaceAccountsTab, WorkspaceCronTab, WorkspaceFimTab, WorkspaceServicesTab, and WorkspaceSslTab, and enforced this check in tools/lint_i18n.py.


### Versi v0.1.165

Translated agent_pantau.py pantau-file, pantau-apt, and pantau-shell UI-facing error messages to standard NOC English, and expanded tools/lint_i18n.py to enforce backend API English, docs clean-slate rules, and agent err_exit English.


### Versi v0.1.164
- Enforced project rules in the release gate (`en.js` parity and modal `Esc` handling checks).


### Versi v0.1.163
- Replaced non-standard `Mark Handled` / `HANDLED` labels with `Acknowledge` / `ACKNOWLEDGED`.


### Versi v0.1.162
- Detached Web Terminal UI without killing the PTY session on close so reopening restores the active shell state.


### Versi v0.1.161
- Rendered `AptTaskRunnerModal` inline inside Asset Details (`ServerWorkspaceModal`) when minimized.


### Versi v0.1.160
- Added minimize/maximize docking to Asset Details (`ServerWorkspaceModal`) and disabled close while an APT task is running.


### Versi v0.1.159
- Unified filter bars inside table cards across Audit, Assets, and Endpoints, and fixed incident count pill padding.


### Versi v0.1.158
- Extracted `schema_sync` and `workspace_service`, deduplicated `isViewerUser`, and split workspace guardrail/maintenance modals.


### Versi v0.1.157
- Fixed OTA key leak, silent error swallowing, `GET /api/servers` N+1 blocking, and introduced shared `isViewerUser` helper.


### Versi v0.1.156
- Resolved modal z-index overlap, auth token key handling, `Esc` ref cleanup, viewer data leaks, permission checks, and action confirmations.


### Versi v0.1.155
- Hid empty workspace action deck for Viewer accounts and sampled initial CPU load in Master Control.


### Versi v0.1.154
- Wrapped long audit result text cleanly instead of horizontal clipping.


### Versi v0.1.153
- Optimized `/services` 15s query via covering indexes, non-blocking workspace load, and table text clipping.


### Versi v0.1.152
- Activated theme, accent, and density CSS rules and fixed HUD corner bracket alignment.


### Versi v0.1.151
- Rendered workspace tab badges, APT summary banner, always-visible service history, `Sub-State`, and resolved `Component` column.


### Versi v0.1.150
- Wired `ProblemDetailModal` actions, fixed `SevDetailModal` endpoint click, RAM sparkline, SMART/OOM indicators, and endpoint 24h uptime filter.


### Versi v0.1.149
- Restored square HUD brackets with crisp 2px corners.


### Versi v0.1.148
- Aligned HUD corner brackets with card `border-radius`.


### Versi v0.1.147
- Removed misaligned square corner brackets on rounded cards.


### Versi v0.1.146
- Fixed missing `watch` import and removed undefined `terminalTabs` check in `App.vue`.


### Versi v0.1.145

Compacted WorkspaceOverviewTab.vue top row into a 2-column layout with interactive hover 10m CPU/RAM sparklines; added deferred auto-reload on modal close in App.vue when a new server version is deployed.


### Versi v0.1.144

Removed duplicate Hardware summary card in WorkspaceOverviewTab.vue so Hardware & OS Platform is the single unified hardware section.


### Versi v0.1.143

Fixed remaining Server #null fallbacks in SevDetailModal, IgnoreProblemModal, and IgnoreIncidentModal for standalone endpoints, and unified PackageLogsModal Escape handling onto useModalEsc.


### Versi v0.1.142

Added used/total RAM & Swap display, 10m CPU & RAM live trend sparklines, and clean empty-tags hiding in WorkspaceOverviewTab.vue.


### Versi v0.1.141

Added WorkspaceHardwareCard.vue (CPU, Memory/OOM, Platform/Virt, OS, Storage Devices SMART table) and WorkspaceNetworkCard.vue (Gateway/DNS/IP pills and per-interface traffic stats), plus Disk I/O R/W and % Disk I/O columns in WorkspaceOverviewTab.vue.


### Versi v0.1.140

Isolated probe incidents from server status counts in servers.py; changed probe_degraded severity to warning in probe_service.py; renamed ProblemDetailModal to Incident Details and routed endpoint incidents to EndpointHistoryModal; converted ServerWorkspaceModal command deck to compact icon-only buttons; surfaced WorkspaceServiceHistoryPanel with service selector in WorkspaceServicesTab.


### Versi v0.1.139

Added missing Audit Log action labels and historical Indonesian result translations in audit_service.py, and extended descriptive target formatting to escalation and historical incident keys.


### Versi v0.1.138

Formatted incident_detected/incident_resolved Audit Log entries into descriptive action labels and clean targets; removed duplicate queued AuditLog writes in servers.py; removed redundant LIMIT selector from AuditFilterBar and duplicate Severity dropdown from ActiveIncidentsFilterBar; made Wallboard button a compact icon toggle in DashboardView.


### Versi v0.1.137

Unified AGENT_VERSION in agent/agent_pantau.py with APP_VERSION inside tools/sop_release.py so server and agent always share a single SemVer.


### Versi v0.1.136

Synchronized README.md with all v0.1.x capabilities, hotkeys, and 4-level severity taxonomy; reset AGENT_VERSION in agent_pantau.py to clean 1.0.0.


### Versi v0.1.135

Removed all count and severity pill indicators from ServerWorkspaceModal tab labels.


### Versi v0.1.134

Cleaned ActiveIncidentsTable & ResolvedIncidentsTable headers; removed inline incident pills and Agent/Packages column from AssetTableView; aligned ServerWorkspaceModal Incidents tab badge color to highest active severity and made Users & SSH tab count neutral; removed redundant ACTIVE badge from WorkspaceProblemsTab.


### Versi v0.1.133

Excluded non-daemon/oneshot/protocol-label units from service_down and added redis/redis-server alias; changed APT upgradable badge in AssetTableView to blue (sky); removed misleading yellow dot/counter from ActiveIncidentsTable header.


### Versi v0.1.132

Fixed service_down evaluation in problem_service.py for stopped services (list[str] units + Service table + aliases) and auto_healed AuditLog recording; added live polling to IncidentView.vue & EndpointInventoryTab.vue plus version-sync auto-reload in App.vue; unified severityBadgeClass & severityDotClass across WorkspaceProblemsTab, ResolvedIncidentsTable, SevDetailModal, and ProblemDetailModal.


### Versi v0.1.131

Phase 2 Controlled Auto-Heal: added auto_heal_enabled column & UI toggle in AddHostModal/EditHostModal, implemented _attempt_service_auto_heal with 2x/15m circuit breaker and maintenance/operator-stop/OOM/DB guardrails, and documented Phase 2 in DEVELOPMENT.md.


### Versi v0.1.130

Phase 1 Smart Incident Triage: distinguished Agent Down (Host Reachable) vs Host Offline via TCP/22 + ICMP, extracted systemd journal root-cause lines for service_down, suppressed linked-endpoint alarms during host Maintenance/power actions with service correlation, and added Section 14 full feature/workflow/operator documentation in DEVELOPMENT.md.


### Versi v0.1.129

Included probe_id and probe_name in /api/problems; routed endpoint incident view actions in IncidentView.vue, ActiveIncidentsTable.vue, and ResolvedIncidentsTable.vue to EndpointHistoryModal while keeping Asset Details for linked servers.


### Versi v0.1.128

Restored Asset Details title, shortened verbose workspace/incident labels in en.js, and removed redundant upgradable package count badge from Upgrade OS buttons.


### Versi v0.1.127

Shortened 'View History & Chart' action label in EndpointInventoryTab.vue to 'History'.


### Versi v0.1.126

Fixed EndpointInventoryTab.vue Teleport Actions dropdown width (w-[178px]) and added automatic dropup flip when space below is less than menu height + footer bar.


### Versi v0.1.125

Upgraded /api/probes/{pid}/history to return probe details, avg_latency_ms stats, and chronological chart series; upgraded EndpointHistoryModal.vue with 4 mini KPI cards and SVG latency line/area chart; made EndpointInventoryTab.vue rows clickable to open History & Chart directly and refined responsive KPI/filter layout.


### Versi v0.1.124

### v0.1.124 — Perbaikan Default created_at pada ProbeTarget & Safe JSON Error Parsing
- **Fix Insert ProbeTarget (server/models/probe.py, server/routers/probes.py)**: Mengubah created_at dan checked_at memakai default Python datetime.utcnow serta mengisi created_at eksplisit saat POST /api/probes.
- **Safe JSON Parsing (EndpointFormModal.vue, AddHostModal.vue)**: Menggunakan res.json().catch(() => ({})) agar respons non-JSON tidak memicu error parse JSON.


### Versi v0.1.123

### v0.1.123 — Dukungan Tombol Fisik Escape di Seluruh Modal
- **Global Escape Stack (frontend/src/utils/useModalEsc.js)**: Menambahkan composable useModalEsc berbasis capture-phase stack agar tombol fisik Esc selalu menutup modal paling atas secara instan, termasuk saat fokus berada di luar input.
- **Cakupan Penuh 26 Modal**: Menerapkan useModalEsc pada seluruh modal Assets, Incidents, Dashboard, Settings/RBAC, Terminal Confirm/Unlock, AptTaskRunner, RemoteFileManager, ServiceLog, dan NocConfirmModal.


### Versi v0.1.122

### v0.1.122 — Izinkan Target Lokal/Loopback & Uji Otomatis Saat Simpan Endpoint
- **Target Lokal/Loopback (server/services/probe_service.py)**: Mengizinkan probing ke 127.0.0.1/localhost untuk layanan lokal NOC sambil tetap memblokir cloud metadata/link-local (169.254.x.x), multicast, dan unspecified.
- **Auto-Verify Saat Simpan (server/routers/probes.py)**: POST /api/probes dan PUT /api/probes/{pid} kini langsung mengeksekusi probe sebelum merespons sehingga status dan latensi langsung terbarui saat disimpan.


### Versi v0.1.121

### v0.1.121 — Perbaikan Content-Type JSON di apiFetch & Error Formatting
- **Auto Content-Type JSON (frontend/src/utils/api.js)**: apiFetch kini otomatis menambahkan header Content-Type application/json ketika body berupa string JSON, serta menambahkan helper extractErrorMessage.
- **Anti-[object Object] Toast (useToast.js, EndpointFormModal.vue, AddHostModal.vue)**: Menjamin array/objek error validasi FastAPI (422) selalu diformat menjadi pesan teks yang terbaca.


### Versi v0.1.120

### v0.1.120 — Model Severity 3-Tingkat, Insiden Endpoint, RBAC Scoped & Linked Endpoints di Dasbor
- **Model Severity 3-Tingkat (problem_service.py, probe_service.py, AddHostModal, EditHostModal, EndpointFormModal)**: Mendukung tier 1 (Production Crucial: Danger/Critical), tier 3 (Production Standard: Critical/Warning), dan tier 2 (Non-Production: Warning).
- **Insiden Endpoint Otomatis (probe_service.py, problems.py)**: Endpoint down/degraded kini otomatis membuat dan me-resolve ServerProblem (probe_failed / probe_degraded) serta tampil di Active & Resolved Incidents termasuk endpoint standalone.
- **RBAC Scoped Operator & UX (EndpointFormModal.vue, AssetTableView.vue, AddHostModal.vue)**: Menyembunyikan opsi Standalone/External dan memilih otomatis aset pertama untuk operator terbatas, menyimpan posisi sub-tab, serta panduan setup 2-langkah di AddHostModal.
- **Linked Endpoints di Dasbor (servers.py, DashboardView.vue)**: Menampilkan badge pasif dengan tooltip daftar endpoint pada kolom Asset (mode Tabel) dan daftar mini endpoint pada kartu server (mode Grid).


### Versi v0.1.119

### v0.1.119 — Perbaikan Modal Tambah Endpoint & Paritas Blueprint AddHostModal
- **Perbaikan Mounting Modal Endpoint (AssetTableView.vue)**: Memindahkan EndpointFormModal keluar dari blok kondisional servers agar tombol + Add Endpoint dan Edit berfungsi penuh.
- **Paritas Blueprint Add Server (AddHostModal.vue, servers.py)**: Melengkapi form pendaftaran server dengan chip pilihan grup, tags, notes, platform_override, proteksi Proxmox HA dinamis, is_isolated_net, allow_web_terminal, dan perintah printf satu baris untuk /etc/pantau/agent.conf.


### Versi v0.1.118

### v0.1.118 — Sub-Tab Klasifikasi Aset (Servers & Endpoints/Network) di Asset Inventory
- **Backend Probing ()**: Menambahkan endpoint `POST /api/probes/test-adhoc`, dukungan penyimpanan field `tier`, dan filter protokol `web` (`http`/`https`).
- **Sub-Tab Klasifikasi Aset (, )**: Menyatukan inventaris **Servers** dan **Endpoints & Network** (Web HTTP/HTTPS, ICMP Ping, TCP Port) dalam satu halaman *Asset Inventory* lengkap dengan KPI strip, filter protokol/status, dan menu `Actions ▾`.
- **Modal Endpoint & Riwayat (, , )**: Menambahkan form dinamis Tambah/Edit Endpoint dengan tombol **Test Connection** sebelum simpan, visualisasi tren latensi riwayat pengecekan, serta perintah setup agen siap salin di `AddHostModal`.


### Versi v0.1.117

### v0.1.117 — Peningkatan Skala UI & Kerapian Spasi Tabel/KPI untuk Zoom 150%
- **Skala Global Moderat ()**: Menetapkan `html { font-size: 17px; overflow-x: hidden; }` dan `body { font-size: 14.5px; }`, serta menaikkan breakpoint `.dash-kpi-grid` ke `max-width: 1220px`.
- **Spasi Tepi Tabel & KPI ()**: Memberikan padding tepi `pl-4`/`pr-4` dan `px-3.5` pada kolom metrik tabel *Asset Status & Performance* serta *Active Incidents*, `flex-wrap` pada kartu KPI 1, dan membatasi lebar deskripsi insiden (`max-w-md xl:max-w-xl`).
- **Proteksi Tinggi Modal ()**: Mengubah `min-h-[620px]` menjadi `min-h-[min(620px,90vh)]` agar aman pada layar laptop di zoom 150%.


### Versi v0.1.116

### v0.1.116 — Standardisasi Total Output Agen ke Bahasa Inggris (Agent v4.11.31)
- **Agen v4.11.31 ()**: Menerjemahkan seluruh sisa output Bahasa Indonesia pada `get_package_logs`, `clear_package_cache`, `_run_apt_inner`, `fetch_log_lines`, `collect_available_logs`, `collect_fim`, `pantau-file`, dan error terminal ke Bahasa Inggris baku NOC.


### Versi v0.1.115

### v0.1.115 — Standardisasi Bahasa Inggris pada Seluruh Output Agen
- **Output Agen Baku NOC ()**: Mengubah seluruh pesan hasil perintah, error firewall, manajemen user/TTY, port health check, FIM, OTA update, kontrol host, dan error  ke Bahasa Inggris baku agar konsisten di seluruh antarmuka web.


### Versi v0.1.114

### v0.1.114 — Perbaikan Token Autentikasi pada Modal Riwayat Paket
- **Perbaikan Auth Token ()**: Mengubah pembacaan token dari `localStorage.getItem('token')` menjadi `localStorage.getItem('pantau_token')` agar header `Authorization: Bearer` terkirim ke `/api/logs/request`.


### Versi v0.1.113

### v0.1.113 — Standardisasi Istilah Acknowledge Incident pada Audit Log
- **Standardisasi Label & Pesan Audit (, )**: Mengganti `Mark Incident Handled` menjadi `Acknowledge Incident` serta `Incident marked as handled` / `handled mark cleared` menjadi `Incident acknowledged` / `Incident acknowledgement cleared`.


### Versi v0.1.112

### v0.1.112 — Sinkronisasi Status Acknowledged Saat Insiden Diabaikan
- **Auto-Acknowledge pada Ignore Insiden ()**: Endpoint `POST /api/problems/{pid}/ignore` kini otomatis mengisi `acknowledged_at` dan `acknowledged_by` jika belum ditangani sebelumnya.
- **Auto-Acknowledge pada Ignore Service & Pewarisan Kebijakan (, )**: Pengabaian service yang memiliki insiden aktif `service_down` serta insiden baru yang mewarisi kebijakan *ignore* aktif kini juga otomatis menandai status `acknowledged`.


### Versi v0.1.111

### v0.1.111 — Perbaikan Kelelahan Pool Koneksi DB & Pemblokiran Event Loop
- **Non-Blocking Long-Poll Agent ()**: Mengganti `Depends(get_server_by_agent_key)` pada `/api/agent/file-requests` dengan `_get_cached_server_id` via `asyncio.to_thread` sehingga sesi DB tidak ditahan selama 15 detik *long-poll*.
- **Pembersihan Sesi Tak Terpakai ()**: Menghapus `Depends(get_db)` yang tidak terpakai pada `api_agent_terminal_stdout` dan `api_agent_terminal_close`, serta menjalankan `_get_cached_server_id` melalui `asyncio.to_thread`.
- **Isolasi Threadpool Background Loop (, `server/services/probe_service.py`)**: Memindahkan eksekusi kueri DB sinkron di `_stale_monitor_loop`, `_retention_loop`, dan `run_due_probes` ke `asyncio.to_thread` agar *asyncio event loop* tetap responsif.


### Versi v0.1.110

Audit dan penyelarasan penuh fitur Packages: perbaikan penyimpanan hasil PKG_LIST dan antrean otomatis pasca-upgrade di api_agent.py, pelestarian status runtime systemd pada get_server_packages di servers.py, penambahan tombol Refresh (PKG_LIST), Upgrade All, sorting kolom, filter status runtime, dropdown Actions (Upgrade/View Logs/Clear Cache), serta modal PackageLogsModal (PKG_LOGS).


### Versi v0.1.109

Penegakan aturan global modal: seluruh 28 komponen modal tidak lagi tertutup saat klik backdrop luar (hanya via Close/Esc dan proses latar belakang tetap berjalan), pembukuan aturan di GEMINI.md, serta penyatuan sistem notifikasi terpadu pada useToast.js & NocToastContainer.vue (kartu notifikasi kaya dengan badge host, durasi, jeda saat hover, klik untuk buka konsol tugas, dan notifikasi desktop).


### Versi v0.1.108

Penyempurnaan workflow background task Update/Upgrade OS Packages: banner di ServerWorkspaceModal kini menampilkan nama tugas yang jelas serta timer MM:SS live, dan membuka ulang AptTaskRunnerModal tidak lagi me-reset timer ke 00:00.


### Versi v0.1.107

Penyempurnaan lanjutan FIM: filter is_active == 1 di problem_service.py agar path kustom yang dihapus tidak menyisakan insiden, penambahan endpoint POST /{sid}/fim/{event_id}/unack, menu Actions seragam pada baris event FIM (Acknowledge/Unacknowledge, Scan Now, Rebaseline), dan pembaruan badge tab Integrity agar menampilkan jumlah anomali aktif.


### Versi v0.1.106

Sinkronisasi rilis v0.1.106 untuk perbaikan SSL/TLS, custom cert path, dan paritas akses read-only viewer.


### Versi v0.1.104

Audit menyeluruh sisa tab Workspace: perbaikan pemetaan field SSL/TLS (domains/subject, not_after, path, status EXPIRED/CRITICAL/WARNING/VALID), penambahan + Add Cert Path & Remove (ssl_path_add/ssl_path_remove), paginasi tabel SSL, penghapusan prefiks //, serta penyelarasan akses read-only viewer pada Packages, SSL/TLS, dan Logs.


### Versi v0.1.105

- Memperbaiki `ensure_pantau_apt_updated()` di `agent/agent_pantau.py` (v4.11.30) agar membandingkan isi penuh `PANTAU_APT_SCRIPT_BODY` sehingga wrapper `/usr/local/sbin/pantau-apt` di seluruh node ikut diperbarui dengan flag `--allow-releaseinfo-change`.


### Versi v0.1.104

- Menambahkan flag `--allow-releaseinfo-change` pada perintah `apt-get update` non-interaktif di `agent/agent_pantau.py` agar pembaruan indeks paket tidak gagal saat repositori hulu mengubah metadata Label/Suite.


### Versi v0.1.103

Penyempurnaan penuh File Integrity Monitoring (FIM): penyerapan payload fim ke tabel fim_paths & fim_events di telemetry_service.py, perbaikan GET /{sid}/fim + endpoint ack/ack-all serta izin fim_path_add/fim_path_remove di servers.py, dan pembaruan WorkspaceFimTab.vue dengan kartu Monitored Paths (+ Add Path, Scan, Copy SHA-256, Rebaseline, Remove) serta Integrity Change History (filter New/Ack, Ack, Acknowledge All).


### Versi v0.1.102

Penyempurnaan penuh tab Cron Jobs: perbaikan pemetaan cron_run -> cron_run_now serta penambahan izin cron_add/cron_toggle/cron_delete di servers.py, serta pembaruan WorkspaceCronTab.vue dengan form Add Cron Job (preset jadwal), kolom Status & badge Managed, menu Actions (Run Now, Pause/Enable, Delete), dan tabel Systemd Timers.


### Versi v0.1.101

Peningkatan informatif & interaktif pada UserActivityModal.vue: 4 kartu ringkasan akun (UID/GID, Groups, Home/Shell, Sesi Aktif), chip filter kategori interaktif dengan jumlah live, dropdown jenis event, kolom Directory (PWD), paginasi otomatis, serta tombol Terminate Session langsung di header modal.


### Versi v0.1.100

Perbaikan bug kosongnya tabel UserActivityModal.vue: membaca key parsed.logins dari payload USER_ACTIVITY agen serta memetakan field ts, from, cmd, dan method.


### Versi v0.1.99

Perbaikan bug Bad Unicode escape in JSON at position 60000 pada agent_pantau.py: memangkas daftar entri logins sebelum json.dumps() alih-alih memotong string JSON mentah [:60000] agar payload USER_ACTIVITY selalu valid.


### Versi v0.1.98

Penyempurnaan penuh tab Users & SSH: penyimpanan system_groups di telemetry_service.py, penyelarasan aksi user_create/lock/unlock/delete di servers.py & agent_pantau.py, penyamaran password pada AuditLog, serta pembaruan WorkspaceAccountsTab.vue + WorkspaceGroupsTable.vue dengan sub-nav Users/Groups, filter kategori, form Add User, badge Sudoer/Locked, dan menu Actions.


### Versi v0.1.98

Penyempurnaan penuh tab Users & SSH: penyimpanan system_groups di telemetry_service.py, penyelarasan aksi user_create/lock/unlock/delete di servers.py & agent_pantau.py, penyamaran password pada AuditLog, serta pembaruan WorkspaceAccountsTab.vue + WorkspaceGroupsTable.vue dengan sub-nav Users/Groups, filter kategori, form Add User, badge Sudoer/Locked, dan menu Actions.


### Versi v0.1.97

Penambahan form aturan cepat Allow Port / Block Port (TCP/UDP) langsung di WorkspaceFirewallTab.vue agar operator dapat membuka/menutup port meskipun layanan belum berjalan, terhubung ke firewall_port_rule dan guardrail port 22/8400.


### Versi v0.1.96

Perbaikan jeda pembaruan status pasca-aksi Firewall: api_command_result kini langsung menyimpan snapshot firewall dari agen, tombol aksi menampilkan status Enabling/Processing (terkunci sementara), dan dispatchAction melakukan re-poll otomatis pada 1.6s, 3.4s, dan 5.5s.


### Versi v0.1.95

Perbaikan bug kritis Firewall: penyelarasan aksi ufw_*/firewall_* di servers.py & agent_pantau.py, dukungan parameter ip tunggal dan ips list pada block_ip/unblock_ip di agent_pantau.py, serta pembaruan WorkspaceFirewallTab.vue dengan 3 kartu KPI, tabel Firewall Rules, dan tabel Blocked IP Blacklist (iptables DROP) lengkap dengan Unblock & salin IP.


### Versi v0.1.94

Perbaikan bug kritis pada agent_pantau.py yang sebelumnya menurunkan SIGKILL/SIGSTOP/SIGCONT menjadi TERM, pelestarian field state proses serta penggabungan CPU/MEM pada GET /processes, dan penyempurnaan WorkspaceProcessesTab.vue (kolom Status R/S/T/Z, sortir kolom interaktif, tombol Refresh, proteksi proses kritis, serta penyesuaian status tombol SIGSTOP/SIGCONT).


### Versi v0.1.93

Penyempurnaan tab Ports (WorkspacePortsTab.vue): penambahan badge klik cepat jumlah port publik, sortir kolom Proto/Port/Access, serta deteksi status Already Monitored pada menu Actions.


### Versi v0.1.92

Penyempurnaan penuh workflow modal log per-service pada WorkspaceServiceLogModal.vue: Live Tail 4 detik otomatis dengan pause saat scroll, tombol Jump to Latest di statusbar footer, Copy ke clipboard, pencocokan alias log dinamis, serta tombol Open in Full Logs Tab yang meneruskan sumber log ke WorkspaceLogsTab.vue.


### Versi v0.1.91

Penambahan konsol log kontekstual per-service (WorkspaceServiceLogModal.vue) dengan deteksi otomatis sumber journald unit, proses, dan berkas log terkait saat operator memilih View Logs di tab Services.


### Versi v0.1.90

Pemisahan tab Services dan Ports secara mandiri, penambahan Monitored Services + Service History Panel, perbaikan pemetaan *_service di agent_pantau.py & telemetry_service.py, serta penambahan Actions dropdown pada tab Ports dengan guardrail port manajemen 22/8400.


### Versi v0.1.90

Pemisahan tab Services dan Ports secara mandiri, penambahan Monitored Services + Service History Panel, perbaikan pemetaan *_service di agent_pantau.py & telemetry_service.py, serta penambahan Actions dropdown pada tab Ports dengan guardrail port manajemen 22/8400.


### Versi v0.1.89

- **Streamlined Incident Diagnostics Modal:** Removed action/status mutation buttons from ProblemDetailModal.vue footer so only Open Workspace and Close remain.


### Versi v0.1.88

- **Root Cause Column in Host Incidents Table:** Added formatIncidentRootCause() in formatters.js, replaced Solution column with Root Cause in WorkspaceProblemsTab.vue while keeping full recommendations and CLI commands in ProblemDetailModal.vue (z-[20000], read-only footer for closed incidents).


### Versi v0.1.87

- **Host Incidents Tab Fixes:** Fixed frozen duration on closed incidents (formatters.js), separated active vs ignored counts, added Inspect Storage action in Actions dropdown, enabled View Details on closed rows, standardized Triggered At header, and removed // prefix in WorkspaceProblemsTab.vue.


### Versi v0.1.86

- **Fix Performance Chart Crosshair, Storage Analysis & Loading Indicator:** Added preserveAspectRatio=none and vector-effect=non-scaling-stroke to WorkspacePerfCharts.vue SVGs plus visible loading spinner; fixed StorageTriageModal :is-open prop and z-[20000]; fixed Disk Partitions filesystem type (d.type) and avail calculation in WorkspaceOverviewTab.vue.


### Versi v0.1.85

- **Editable Host Description & Notes:** Added Edit button and EditNoteModal inside WorkspaceOverviewTab.vue with live workspace refresh and z-[20000] stacking order.


### Versi v0.1.84

- **Performance History Charts & Storage Analysis:** Added GET /api/servers/{sid}/perf in server/routers/servers.py, created WorkspacePerfCharts.vue (2x2 symmetrical grid + standalone Network Throughput card with range selector and interactive hover crosshair), wired StorageTriageModal to Disk Partitions in WorkspaceOverviewTab.vue, and removed // prefixes.


### Versi v0.1.84

- **Performance History Charts & Storage Analysis:** Added GET /api/servers/{sid}/perf in server/routers/servers.py, created WorkspacePerfCharts.vue (2x2 symmetrical grid + standalone Network Throughput card with range selector and interactive hover crosshair), wired StorageTriageModal to Disk Partitions in WorkspaceOverviewTab.vue, and removed // prefixes.


### Versi v0.1.83

- **Power Off & Proxmox HA Auto-Detection:** Implemented Proxmox HA auto-revive detection in telemetry_service.py (auto-enables is_proxmox_ha=1 when a host revives within 5 minutes of poweroff_host with uptime <180s) and kept operator-initiated poweroff_host incidents visible as active warning (is_ignored=0) per blueprint.


### Versi v0.1.82

- **Reboot & Power Control Guardrail Hardening:** Enforced operator password and 2FA/TOTP verification on reboot_host and poweroff_host in server/routers/servers.py and ServerWorkspaceModal.vue, fixed Proxmox HA policy to allow reboot_host (blocking only poweroff_host), added offline and duplicate-pending guards, and added disabled states on offline hosts.


### Versi v0.1.81

- **Complete OS Package Upgrade Workflow:** Added active background task banner with View Output re-attach, background completion polling/toast, toolbar busy guards, and one-click APT_FIX repair button in AptTaskRunnerModal.vue and ServerWorkspaceModal.vue.


### Versi v0.1.80

- **Fix APT Result Sync:** Fixed ServerProblem column references (resolved_at, started_at, updated_at, last_active_at) in _sync_apt_state_from_result so APT_UPDATE and APT_UPGRADE tasks complete and sync cleanly.


### Versi v0.1.79

- **Isolated OS Package Task Runner & Sync:** Wired Update OS, Upgrade OS, and per-package Upgrade to /api/logs/request with can_apt authorization, 409 busy guard, active task resume (/api/servers/{sid}/apt/active), automatic ServerExtras and pkg_updates incident sync on completion, xterm.js live streaming via AptTaskRunnerModal.vue, and disabled state guards.


### Versi v0.1.78

- **File Manager Step-Up Auth & Batch Operations:** Enforced Terminal-parity password/TOTP lease unlock (status/unlock/lock) in server/routers/files.py and ServerWorkspaceModal.vue, fixed FileManagerDispatcher stale pending queue cleanup on timeout, and added chown, atomic batch-rm (with PROTECTED_SYSTEM_PATHS validation), and batch-chmod in backend and RemoteFileManagerModal.vue.


### Versi v0.1.77

- **Clickable Operator Profile Menu:** Consolidated UI Settings and Sign Out into a floating dropdown menu triggered by clicking the operator profile badge in Navbar.vue.


### Versi v0.1.76

- **Remove Activity Console Toggle & Drawer:** Removed the Activity Console button from Navbar.vue, deleted ActivityConsoleDrawer.vue, and cleaned up its state and keyboard shortcut in App.vue.


### Versi v0.1.76

- **Remove Activity Console Toggle & Drawer:** Removed the Activity Console button from Navbar.vue, deleted ActivityConsoleDrawer.vue, and cleaned up its state and keyboard shortcut in App.vue.


### Versi v0.1.75

- **Clear Activity Console Icon:** Replaced the terminal prompt SVG icon on the Activity Console toggle in Navbar.vue with an Activity waveform icon to eliminate ambiguity with SSH terminal controls.


### Versi v0.1.74

- **Clean Main Navigation Tabs:** Removed all counter and status indicator badges from the main navigation tabs in Navbar.vue so every primary tab displays clean text only.


### Versi v0.1.73

- **Streamlined Main Navigation Tabs:** Removed Probing, Maintenance, and Status Page tabs from  and , deleted their unused frontend components, and updated keyboard hotkeys (–) to map directly to Dashboard, Incidents, Asset Inventory, Audit Trail, and Settings.


### Versi v0.1.72

Memastikan respons ls dari agen remote selalu menyertakan field path dan items agar UI Remote File Manager menampilkan direktori dan riwayat navigasi dengan benar.


### Versi v0.1.71

Menambahkan riwayat & grafik latensi Probe, tes koneksi ad-hoc sebelum simpan, mode Wallboard fullscreen di Dasbor, pintasan buka Terminal dari File Manager, serta rotasi API Key agen di Edit Asset.


### Versi v0.1.71

Menambahkan riwayat & grafik latensi Probe, tes koneksi ad-hoc sebelum simpan, mode Wallboard fullscreen di Dasbor, pintasan buka Terminal dari File Manager, serta rotasi API Key agen di Edit Asset.


### Versi v0.1.70

Perbaikan keamanan remote File Manager RPC, penonaktifan terminal/exec lokal, pengetatan RBAC & SSRF, perbaikan navigasi & modal UI, Activity Console, Theme Customizer, Storage Analysis, dan User Activity.


### Versi v0.1.70

Perbaikan keamanan remote File Manager RPC, penonaktifan terminal/exec lokal, pengetatan RBAC & SSRF, perbaikan navigasi & modal UI, Activity Console, Theme Customizer, Storage Analysis, dan User Activity.


### Versi v0.1.69

- **Normalisasi Bahasa Inggris Penuh Audit Trail (`audit_service.py`, `problems.py`, `problem_service.py`):** Mengubah seluruh penulisan `AuditLog` di `problems.py` dan `problem_service.py` ke Bahasa Inggris NOC baku, melengkapi seluruh `AUDIT_ACTION_LABELS` (termasuk `service_recovered`), menormalkan aktor `sistem` menjadi `System`, memperbaiki target `{}` menjadi `-`, serta menambahkan `_translate_legacy_result()` untuk menerjemahkan string hasil historis/agen ke Bahasa Inggris saat pembacaan.


### Versi v0.1.68

- **Penyempurnaan Audit Trail End-to-End (`audit_service.py`, `routers/audit.py`, `AuditView.vue`, `AuditTable.vue`, `AuditFilterBar.vue`):** Memisahkan status `EXECUTING` dari `PENDING`, melengkapi kamus `AUDIT_ACTION_LABELS` dan 8 kategori filter (`cat:system` baru), memperketat Zero-Knowledge `master_admin` masking lintas `target`/`result_detail`/`meta`, menerapkan SQL push-down untuk `status` & `q` serta header `X-Total-Count`/`X-Truncated`, menambahkan live auto-polling 5 detik (`live · HH:MM:SS`) tanpa wipe tabel, `AbortController`, sinkronisasi URL query params, dan kolom `Result / Response`.


### Versi v0.1.67

- **Hotfix Backend (`problem_service.py`):** Menambahkan `from typing import Optional` untuk anotasi tipe `sync_maintenance_state`.


### Versi v0.1.66

- **Penguatan Keamanan & Logika Backend (`server/`):** Menutup celah brute-force pada `/api/auth/login-2fa` dengan `trial.fails` & pencatatan `last_login_ip`, memperbaiki bug senyap `TypeError` pada audit `update_user` + menambahkan audit lengkap lifecycle user, menerapkan allowlist `_ACTION_PERMISSION_MAP` di `dispatch_server_action` (normalisasi `terminate_session` agar muat di kolom `varchar(20)`), membaca `get_global_thresholds(db)` di `problem_service.py`, menambahkan `db.rollback()` aman & helper bersama `sync_maintenance_state`, menyatukan validasi threshold via `validate_and_save_thresholds`, mendorong filter `audit_service.py` ke level SQL sebelum `LIMIT`, memfilter `Server.is_active == 1`, serta menormalkan pesan API & izin ke Bahasa Inggris NOC baku.
- **Eliminasi Dialog Native & Konsolidasi Utilitas (`frontend/`):** Mengganti seluruh 41 pemanggilan `alert()`/`confirm()`/`prompt()` dengan sistem toast non-blocking (`NocToastContainer.vue` + `useToast.js`) dan modal konfirmasi asinkron (`NocConfirmModal.vue`), mengonsolidasikan helper (`formatters.js`, `useFloatingDropdown.js`, `api.js`), memperbaiki nama bulan `May/Aug/Oct/Dec`, mengganti `<details>` terpotong di `ActiveIncidentsTable.vue` menjadi dropdown `Teleport` mengambang, membersihkan sisa teks lokal & simbol mentah, serta memperbaiki aksi `apt_update`/`apt_upgrade` pada `ServerWorkspaceModal.vue`.


### Versi v0.1.65

- **Kompakness Kolom Incidents Dasbor (`DashboardView.vue`):** Menghapus lencana teks redundan `HANDLED` dari kolom `Incidents` pada tabel status aset serta footer kartu Grid dasbor agar kolom tetap ramping dan hanya menampilkan indikator hitung keparahan insiden (penandaan status penanganan cukup tersedia pada baris Active Incidents dan pusat triase Incidents).


### Versi v0.1.64

- **Standardisasi Environment Tunggal (`Production` & `Non-Production`)**: Mengeliminasi sepenuhnya istilah ambigu `Tier 1`, `Tier 2`, `Environment Tier`, `3-Tier`, dan `4-Tier` pada kamus `en.js`/`id.js`, `AssetFilterBar.vue`, `AssetTableView.vue`, `EditHostModal.vue`, dan dokumentasi aktif `DEVELOPMENT.md`.
- **Eliminasi Fallback Data Palsu & Normalisasi Log**: Menghapus fallback statis `Default` / `DEFAULT` pada aset tanpa grup (`DashboardView.vue`, `AssetTableView.vue`, `EditHostModal.vue`, `WorkspaceOverviewTab.vue`, `servers.py`) menjadi `Ungrouped` / kosong, menghapus fallback tags statis pada `WorkspaceOverviewTab.vue`, serta menormalkan grup dan nama `available_logs` agen ke Bahasa Inggris NOC baku via `_normalize_available_logs()`.
- **Pemurnian Sub-Tab Workspace Sesuai Konsep Induk**: Menghapus kontrol dropdown filter spekulatif di luar konsep induk pada `WorkspaceProcessesTab.vue`, `WorkspaceAccountsTab.vue`, `WorkspaceFirewallTab.vue`, dan `WorkspaceCronTab.vue` sambil mempertahankan pencarian `Tasks` & `Users` serta paginasi tabel.


### Versi v0.1.63

- **Unified Filtering Architecture (`NocFilterPanel`)**: Penerapan komponen filter standar seragam dengan reset kontekstual, pencarian multi-field, dan preset rentang waktu (`Today`, `Last 24 Hours`, `Last 7 Days`, `Last 30 Days`) di halaman Incidents, Asset Inventory, Audit Trail, Settings, dan seluruh sub-tab Workspace Modal.
- **Backend Query & Taxonomy Parity**: Penambahan `audit_service.py` (7 kategori optgroup aksi + Zero-Knowledge `master_admin` masking -> `System`), klasifikasi 7 tipe resolusi MTTR (`problems.py`), akurasi filter host tidak terkelompok (`""`), normalisasi soket loopback `127.0.0.*` pada endpoint Listening Ports, penggabungan daftar paket terpasang & upgradable, serta endpoint streaming log on-demand (`POST/GET /api/logs/request`).
- **Modular Frontend & Workspace Sub-Tabs**: Pemecahan komponen bersih (<250 baris per berkas Vue) pada filter bar dan tabel port, perbaikan klasifikasi `INTERNAL`/`PUBLIC`, sumber log riil berbasis telemetri agen (`available_logs`), serta dokumentasi arsitektur di Bagian 12 `DEVELOPMENT.md`.


### Versi v0.1.62

- **Universal NOC Pagination Engine (Blueprint Parity):** Membangun komponen terpadu `NocTablePagination.vue` (103 baris) dengan arsitektur 3-bagian: Zona Kiri (`Showing {start}–{end} of {total} {unitLabel}`), Zona Tengah (`« Previous`, `Page {current} of {total}`, `Next »`), dan Zona Kanan (`Show: <select>` limit [10, 25, 50, 100, 'All']).
- **Penegakan Aturan Baku Auto-Hide ($\le 10$ Baris):** Seluruh bilah paginasi tabel sekunder otomatis disembunyikan (`display: none` / `v-if`) jika total baris data $\le 10$, dan hanya tampil jika data $> 10$ baris tanpa toleransi opsi liar `alwaysShow: true`.
- **Proteksi Halaman Dasbor Bebas Paginasi (*Zero-Hidden Situational Awareness*):** Menjaga halaman `DashboardView.vue` murni tanpa paginasi agar seluruh node aset selalu terpantau seketika tanpa ada yang tersembunyi ke halaman berikutnya.
- **Integrasi Menyeluruh Tabel Sekunder:** Mengintegrasikan paginasi pada `ActiveIncidentsTable.vue`, `ResolvedIncidentsTable.vue`, `AssetTableView.vue`, `AuditView.vue`, `SevDetailModal.vue`, dan `WorkspaceProcessesTab.vue`.
- **Kepatuhan Batas Komponen Modular:** Seluruh komponen `.vue` yang dimodifikasi terbukti patuh pada batas ketat `<250` baris.
- **Dokumentasi Otonom di DEVELOPMENT.md:** Merekam Bab 11 khusus Arsitektur Mesin Paginasi Terpadu & Penegakan Parity Blueprint.


### Versi v0.1.61

### v0.1.61 — Penerapan Penuh Leksikon Komputasi Baku & Mandat Zero-Emoji (2026-11-25)

- **Standard Computing & Networking Lexicon Enforcement:**
  - Menstandarisasi seluruh istilah cakupan operator menjadi `Monitored Assets Scope` menggantikan istilah campuran.
  - Memastikan seluruh teks antarmuka menggunakan terminologi baku industri komputasi dan NOC.
- **Zero-Emoji Mandate (SVG Replacement):**
  - Mengganti seluruh sisa karakter emoji bawaan OS (`🔇`, `⚡`, `⚠`) dengan ikon vektor SVG monokromatik semantik pada `DashboardView.vue`, `WorkspaceProblemsTab.vue`, `MasterControlSection.vue`, dan `Navbar.vue`.
- **Pengujian & Kestabilan:**
  - 100% suite pengujian otomatis headless browser lulus tanpa regresi.


### Versi v0.1.60

### v0.1.60 — Antarmuka Eksklusif Bahasa Inggris & Standardisasi Ergonomi Tombol NOC (2026-11-25)

- **Strict English-Only Interface:**
  - Mengunci `frontend/src/i18n/index.js` secara eksklusif ke bahasa Inggris (`en`) dan mengabaikan nilai lokal lama di `localStorage`.
  - Menghapus tombol pengalih bahasa (i18n switcher) dari `Navbar.vue` dan `LoginModal.vue`.
  - Memperbaiki kamus `en.js` untuk kunci `inc_col_tindakan: 'Actions'` menggantikan kata bahasa Indonesia yang tersisa.
- **NOC Button Ergonomics Standard (Blueprint Parity):**
  - Mengonversi tombol aksi pada `ResolvedIncidentsTable.vue` dari tombol teks panjang menjadi tombol mikro icon-only baku 26x26px `[ 👁 ]` dengan tooltip informatif `Server Details`.
  - Memastikan peran Viewer pada `AssetTableView.vue` dan `ActiveIncidentsTable.vue` selalu menggunakan 1 tombol mikro 26x26px `[ 👁 ]` tanpa teks label.
  - Mempertahankan dropdown `Actions ▾` pada baris Operator dengan dimensi baku (~58px min-width, 24px height) dan elevasi z-index 9999.
- **Higienitas Komponen Vue:**
  - Memastikan 100% berkas komponen Vue yang diubah (`Navbar.vue`, `LoginModal.vue`, `ActiveIncidentsTable.vue`, `ResolvedIncidentsTable.vue`) berukuran strictly di bawah 250 baris.


### Versi v0.1.60

### v0.1.60 — Antarmuka Eksklusif Bahasa Inggris & Standardisasi Ergonomi Tombol NOC (2026-11-25)

- **Strict English-Only Interface:**
  - Mengunci `frontend/src/i18n/index.js` secara eksklusif ke bahasa Inggris (`en`) dan mengabaikan nilai lokal lama di `localStorage`.
  - Menghapus tombol pengalih bahasa (i18n switcher) dari `Navbar.vue` dan `LoginModal.vue`.
  - Memperbaiki kamus `en.js` untuk kunci `inc_col_tindakan: 'Actions'` menggantikan kata bahasa Indonesia yang tersisa.
- **NOC Button Ergonomics Standard (Blueprint Parity):**
  - Mengonversi tombol aksi pada `ResolvedIncidentsTable.vue` dari tombol teks panjang menjadi tombol mikro icon-only baku 26x26px `[ 👁 ]` dengan tooltip informatif `Server Details`.
  - Memastikan peran Viewer pada `AssetTableView.vue` dan `ActiveIncidentsTable.vue` selalu menggunakan 1 tombol mikro 26x26px `[ 👁 ]` tanpa teks label.
  - Mempertahankan dropdown `Actions ▾` pada baris Operator dengan dimensi baku (~58px min-width, 24px height) dan elevasi z-index 9999.
- **Higienitas Komponen Vue:**
  - Memastikan 100% berkas komponen Vue yang diubah (`Navbar.vue`, `LoginModal.vue`, `ActiveIncidentsTable.vue`, `ResolvedIncidentsTable.vue`) berukuran strictly di bawah 250 baris.


### Versi v0.1.59

### [v0.1.59] - Standarisasi 7 Kolom Tabel Insiden Aktif, Eliminasi Undo Handled, dan Aksi Dropdown Tunggal
- **Restrukturisasi 7 Kolom Baku ActiveIncidentsTable:** Mengembalikan susunan kolom canonical mencakup Triggered At, Asset Host, Severity, Incident Description (bukan Anomaly Event), Duration, Solution (Solusi via formatIncidentTip), dan Tindakan.
- **Eliminasi Total Tombol 'Undo Handled':** Menghapus seluruh tombol pembatalan handled di tabel insiden aktif, tab insiden workspace, SevDetailModal, dan ProblemDetailModal; status penanganan disajikan sebagai badge/status statis ✓ Ditangani (✓ Handled) dengan tooltip Ditangani oleh {operator}.
- **Standarisasi Dropdown Tindakan (Aksi ▾ / Actions ▾):** Menerapkan aturan GEMINI.md Bagian 3 bahwa tabel dengan >2 aksi wajib menggunakan dropdown seragam untuk menghindari kepadatan tombol inline pada baris data NOC.
- **Pembersihan Terminologi Mute:** Mengembalikan seluruh string i18n dan modal ke istilah baku Abaikan Insiden / Ignore Incident, DIABAIKAN / IGNORED, dan Pantau Kembali / Cancel Ignore.
- **Viewer RBAC Isolation:** Memastikan peran Viewer hanya menampilkan tombol ikon tunggal [ 👁 ] (Detail Server) tanpa menu mutasi.


### Versi v0.1.58

### v0.1.58
- **Incident Description Hygiene (DashboardView.vue & ActiveIncidentsTable.vue)**: Menghapus label redundan nama operator dari sel teks kolom Incident Description pada Dasbor dan tabel insiden aktif. Teks deskripsi insiden dikembalikan murni menampilkan pesan kejadian fisik. Nama operator yang menangani insiden ditegakkan secara baku pada atribut tooltip informatif di sub-badge keparahan ✓ DITANGANI.
- **Modal Drilldown Description Cleanup (SevDetailModal.vue)**: Menghilangkan label penanganan ganda pada sel deskripsi modal keparahan, menjaga tata letak tetap proporsional dan bersih.


### Versi v0.1.57

### v0.1.57
- **Dashboard Handled Badges & Situational Awareness (DashboardView.vue)**: Kolom Keparahan pada tabel Recent Incidents menyajikan sub-badge pasif ✓ DITANGANI (✓ HANDLED) dengan tooltip nama operator yang menangani, serta sub-badge 🔇 DIABAIKAN. Kolom status insiden armada menampilkan indikator ✓ DITANGANI apabila seluruh insiden pada host telah ditangani.
- **Workspace Incidents Tab Parity (WorkspaceProblemsTab.vue & ServerWorkspaceModal.vue)**: Tab mikro insiden pada modal taktis host menyajikan badge keparahan fisik, timestamp deteksi, status penanganan ✓ DITANGANI (oleh operator), serta tombol interaktif Tandai Ditangani dan Batal Ditangani.
- **Incident Diagnostics & Drilldown Modals (ProblemDetailModal.vue & SevDetailModal.vue)**: Tombol Tandai Ditangani dan pembatalan penanganan didukung penuh dengan proteksi RBAC Viewer.
- **Backend Telemetry Envelope (server/routers/servers.py)**: Endpoint GET /api/servers menghitung acknowledged_count dan all_acknowledged, serta endpoint GET /api/servers/{sid}/problems mengalirkan atribut acknowledged_by dan is_ignored secara utuh.


### Versi v0.1.56

- **Penegakan Tombol Baku 'Tandai Ditangani':** Menyeragamkan label tombol aksi 'Tandai Ditangani' (Mark Handled) pada tabel insiden aktif dan modal diagnosa insiden.
- **Dukungan Batal Ditangani (Unack):** Tombol interaktif dinamis [ ✓ <operator> ] dengan kemampuan pembatalan tanda penanganan (POST /api/problems/{id}/unack) bila terjadi kesalahan atau pergantian operator.
- **Integrasi Modal Diagnosa & Severity Drilldown:** Menyematkan tombol 'Tandai Ditangani' langsung pada footer ProblemDetailModal dan baris SevDetailModal.
- **Disiplin Modul <250 Baris:** Memastikan seluruh komponen modal dan tabel teroptimasi padat di bawah batas arsitektur 250 baris.


### Versi v0.1.55

- **Pusat Kendali & Penanganan Insiden (02 // Incidents):** Mengimplementasikan antarmuka dual-tabel terpadu untuk pemantauan insiden fisik aktif dan rekaman kronologis pemulihan (MTTR).
- **Protokol Minor vs Mayor Incident Triage:** Tombol 'Tangani' mencatat akuntabilitas operator tanpa mematikan alarm fisik; aksi 'Abaikan' menyetel jeda waktu (2j, 24j, 7h, 30h, permanen) dengan alasan operasional wajib; tombol 'Asset Details' memicu peluncuran modal taktis Workspace untuk perbaikan fisik.
- **Auto-Healing Lifecycle:** Penutupan insiden dilakukan murni melalui pelaporan telemetri kernel Linux agen klien tanpa manipulasi penutupan manual palsu.
- **Pita Statistik MTTR (Mean Time to Recovery):** Menghitung durasi pemulihan rata-rata, rasio auto-heal vs tindakan operator, serta histori insiden per periode.
- **Modal Ambang Batas Global (Thresholds Governance):** Pengaturan batas ambang alarm metrik (CPU, RAM, Disk, Swap, SSH) secara dinamis dari antarmuka.
- **RBAC Read-Only Isolation:** Memastikan akun peran Viewer/Guest terisolasi murni tanpa izin mutasi atau tombol penanganan insiden.
- **Pematuhan Aturan Modularitas & Paginasi:** Seluruh komponen di bawah 250 baris (ActiveIncidentsTable.vue, ResolvedIncidentsTable.vue, IncidentView.vue, IgnoreIncidentModal.vue, IncidentThresholdModal.vue) dan paginasi otomatis tersembunyi bila baris <= 10.


### Versi v0.1.54

- **Frontend / Assets (AssetTableView.vue & ColumnCustomizerDropdown.vue):** Mengeliminasi overflow clipping pada tabel matriks aset melalui optimasi kepadatan NOC (>340px ruang dihemat). Mengintegrasikan komponen pengelola kustomisasi kolom reaktif dengan Quick Presets (All, Performance, Inventory) dan persistensi localStorage. Menghilangkan redundansi string pada kolom Platform dan merampingkan klaster kolom Tindakan.


### Versi v0.1.53

### [v0.1.53] - 2026-11-25
#### Diperbaiki (Fixed)
- **Eliminasi Total Fallback Palsu Platform & Hardware (Root Cause Resolution):**
  - Mengatasi akar masalah di  (): menambahkan pengaliran data fisik lengkap dari  dan  yang sebelumnya terabaikan (, , , , , , , , x86_64, , , , , ).
  - Menghapus seluruh string hardcode dan fallback tiruan di  (menghapus , , , ).
  - Menghapus fallback tiruan di  dan menyajikan data CPU, cores, arch, dan model mesin riil dari .
  - Hasil verifikasi fisik: 7 aset teridentifikasi akurat sebagai *LXC Container* pada server HPE ProLiant Gen11 dan ASUS, 1 aset teridentifikasi akurat sebagai fisik *Baremetal* Dell PowerEdge R440, dan 2 aset sebagai *VM (KVM)* QEMU.


### Versi v0.1.52

### [v0.1.52] - 2026-11-25
#### Ditambahkan / Diperbarui (Added / Updated)
- **RBAC Kolom Tindakan Aset (AssetTableView.vue):** Viewer murni read-only tanpa tombol aksi mutasi (Probe Instant dan Dropdown ⋮ disembunyikan, menyisakan hanya View dan Metrics).
- **Standardisasi Header Kolom (GEMINI.md Aturan 3):** Menghapus class uppercase pada thead tr sehingga seluruh nama kolom mengikuti Title Case baku.
- **Paginasi Otomatis Tabel Sekunder (GEMINI.md Aturan 2 & AGENTS.md Aturan 7):** Paginasi universal (pageSize=10) disembunyikan otomatis jika <= 10 baris dan hanya tampil jika > 10 baris.
- **Interaktivitas Pengurutan Kolom:** Penambahan fitur klik pengurutan dua arah pada header Hostname, CPU, RAM, Storage, Uptime, dan Last Seen.
- **Eliminasi Total Emoji Kartun:** Menghapus seluruh emoji kartun OS dan menggantinya dengan SVG vektor monokromatik pada AssetTableView dan DeleteHostModal.
- **Verifikasi Multi-Role Puppeteer:** 100% lulus uji otomatis pada master-admin, op-sadri, dan guest.


### Versi v0.1.51

- Penegasan Prinsip Dasbor Zero-Hidden: Menetapkan aturan baku bahwa halaman dasbor (DashboardView.vue) mutlak dilarang memiliki paginasi; seluruh node armada dan insiden wajib tampil terbuka secara utuh seketika demi kecepatan baca situasi operator NOC tanpa distraksi.
- Eliminasi Paginasi pada DashboardView.vue: Menghapus seluruh variabel pemotongan paginasi (paginatedServers, currentServerPage, totalServerPages) dan markup bilah paginasi dari komponen dasbor.
- Kodifikasi Aturan Baku pada GEMINI.md, AGENTS.md, dan DEVELOPMENT.md: Membatasi penerapan paginasi universal hanya untuk tabel data sekunder (AssetTableView.vue, AuditView.vue, dan modal-modal rincian).


### Versi v0.1.50

- Audit Menyeluruh & Penguatan RBAC Dasbor: Menghubungkan konteks pengguna login (currentUser) ke DashboardView dan seluruh modal anak (ProblemDetailModal, SevDetailModal, IgnoreProblemModal).
- Proteksi Mutlak Akun Viewer (Read-Only): Menyembunyikan seluruh tombol mutasi (Ignore Problem, Unignore Problem, Terminate SSH Session) dari akun peninjau (viewer/guest/tamu) di UI modal.
- Pengerasan Backend Authorization (problems.py): Menambahkan proteksi penolakan HTTP 403 bagi akun viewer pada endpoint terminate-ssh, validasi cakupan akses server (can_access_server), dan penegakan izin granular can_users_sys bagi operator.
- Presisi Waktu WITA (Satellite Chrono): Mengimplementasikan kalkulasi jam sistem berpresisi tinggi berbasis zona waktu Asia/Makassar (UTC+8) via Intl.DateTimeFormat agar selalu akurat di zona waktu peramban mana pun.
- Paginasi Otomatis Tabel & Grid Armada: Menerapkan aturan baku Jika-Maka <= 10 baris otomatis disembunyikan tanpa kontrol kosong, dan hanya aktif jika baris data > 10 node.
- Konsistensi Filter Insiden Aktif: Menyelaraskan filter insiden pada SevDetailModal agar mengevaluasi p.is_active || !p.resolved_at secara ketat.


### Versi v0.1.49

### [v0.1.49] - 2026-11-25

#### Pembersihan Placeholder Textbox Login & Ketahanan Antarmuka
- **Eliminasi Placeholder Kaku & Generik:** Menghapus teks placeholder 'operator / master-admin' dan placeholder semu pada input username dan password di LoginModal.vue. Kotak masukan kini tampil bersih, netral, dan mengandalkan label semantik resmi tanpa pembocoran peran akun maupun teks pengisi generik.
- **Otomasi Sinkronisasi Versi Antarmuka:** Memperluas skrip otomasi tools/sop_release.py untuk secara otomatis memperbarui lencana versi SemVer pada LoginModal.vue secara sinkron bersama komponen lainnya.


### Versi v0.1.48

### [v0.1.48] - 2026-11-25

#### Perbaikan Skema Otentikasi & Ketahanan Login Modal
- **Penyelesaian Kendala 500 Internal Server Error pada Login Baru:** Menambahkan penanganan updated_at otomatis pada entitas LoginAttempt di server/models/user.py dan server/routers/auth.py, serta menetapkan DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP pada tabel login_attempts MySQL sehingga pencatatan percobaan login dari IP baru berjalan mulus tanpa kendala.
- **Penanganan Aman Respons JSON pada Login Modal:** Memperbarui fungsi handleLogin() dan handle2faVerify() pada LoginModal.vue dengan pembungkus try...catch saat mengurai respons res.json(), mencegah error penguraian teks non-JSON.


### Versi v0.1.47

### [v0.1.47] - 2026-11-25

#### Penyempurnaan Workflow Sesi Login & Resolusi Cakupan Armada Global
- **Proteksi Pra-Otentikasi Penuh (Zero Telemetry Leakage):** Antarmuka saat belum login kini menampilkan layar login mandiri berkepadatan tinggi tanpa kebocoran navbar, dasbor, tabel aset, maupun footer status di latar belakang.
- **Penyelesaian Bug Visibilitas Armada (0 Host Bug Resolution):** Memperbaiki evaluasi get_allowed_server_ids() di server/models/user.py di mana nilai NULL atau [] pada operator dan viewer diselesaikan secara benar sebagai None (Global Access), memulihkan visibilitas 100% armada (10 host) bagi operator dan viewer.
- **Pencegahan Layar Blank (Zero Blank Screen Guard):** Menambahkan pengaman reaktif pada rute tab dan fallback DashboardView di App.vue sehingga pengguna yang mengakses tautan hash terproteksi secara otomatis dialihkan ke Dasbor tanpa pernah mengalami layar hitam kosong.
- **Standardisasi Badge Peran di Navbar:** Menggantikan format lama OP // role dengan badge semantik resmi yang presisi (MASTER ADMIN, OPERATOR, VIEWER).
- **Penguatan Keamanan & Jejak Audit (Rate Limiting & Audit Trail):** Menerapkan pembatasan percobaan login berbasis tabel login_attempts, pencatatan audit log otomatis pada kejadian login dan logout, serta endpoint resmi POST /api/auth/logout.


### Versi v0.1.46

- **Enforce Zero-Knowledge Master Admin:** Akun `master-admin` disembunyikan secara absolut dari pandangan Operator (penyaringan baris pada `GET /api/users`, penyembunyian kartu KPI counter di UI, dan respons netral `404 Not Found` saat dicoba dimanipulasi oleh akun non-master-admin).
- **Audit Trail Masking:** Menyamarkan otomatis seluruh aktivitas Master Admin menjadi aktor `"Sistem"` dan menyembunyikan Master Admin dari filter pencarian bagi Operator.
- **Strict Permissions Guard:** Mengunci hak mengubah wewenang (`permissions`) operator lain secara eksklusif hanya untuk Master Admin.
- **Viewer Isolation Guard:** Memblokir seluruh akses mutasi, pengelolaan pengguna, pengaturan profil sendiri, dan audit trail bagi akun Viewer.


### Versi v0.1.45

- **Universal Teleport Action Dropdown:** Menerapkan `<Teleport to="body">` dan kalkulasi posisi `fixed` pintar (drop-up/drop-down) pada seluruh tabel aplikasi (`AssetTableView.vue`, `WorkspaceServicesPortsTab.vue`, `WorkspaceProcessesTab.vue`, `RemoteFileManagerModal.vue`), melenyapkan tuntas isu clipping batas scroll container.
- **Fix TDZ Runtime Bug:** Memperbaiki urutan inisialisasi `activeSSHSessions` sebelum `subTabs` pada `ServerWorkspaceModal.vue`.


### Versi v0.1.44

- **Fix Dropdown Clipping:** Mengimplementasikan `<Teleport to="body">` dan perhitungan posisi `fixed` pintar (drop-up/drop-down) pada menu dropdown tindakan tabel pengguna (`SettingsView.vue`), melenyapkan isu terpotong pada batas container `overflow-x-auto`.
- **Streamlined Modal Architecture:** Menyempurnakan alur kerja manajemen pengguna menjadi tabel satu kolom penuh (`full-width`) dengan seluruh mutasi berbasis modal terpadu (`AddUserModal.vue`, `EditSelfModal.vue`, `EditPermsModal.vue`, `ResetPasswordModal.vue`, `RecoveryCodesModal.vue`).


### Versi v0.1.43

### v0.1.43 (2026-11-24)
- **Blueprint Parity 2-Kolom Manajemen Pengguna:** Mengadopsi tata letak 2-kolom resmi dari `users.html` dengan Tabel Pengguna Terdaftar di kiri dan Kartu Tambah Pengguna Baru di kanan.
- **Pemisahan Modal Kredensial & Wewenang:** Tombol `Edit` mandiri pada profil aktif (`EditSelfModal`), aksi `Atur Izin` untuk matriks izin operator (`EditPermsModal`), dan `Reset Password` tanpa duplikasi tombol yang membingungkan.
- **Standar Ergonomi Kolom Tindakan:** Menggunakan tombol ikon SVG 3-titik vertikal murni tanpa label teks memanjang sesuai aturan ergonomi NOC.
- **Pembersihan Data Palsu (Zero-Fake Data):** Menghapus fallback array palsu pada tab FIM (`/etc/passwd`) dan tab SSL (`noc.pantau.internal`), menggantikannya dengan penanganan status kosong yang jujur tingkat kernel.
- **Paritas Kontrol Taktis Workspace:** Menambahkan aksi Start/Stop/Reload/Restart pada unit systemd, penanganan sinyal POSIX (SIGTERM, SIGKILL, SIGSTOP, SIGCONT) pada manajer proses, sakelar UFW & formulir blokir IP pada Firewall, serta eksekusi instan Cron.


### Versi v0.1.42

### [0.1.42] - 2026-11-24
#### Security & RBAC Hardening
- **Otorisasi Sub-Resource Menyeluruh Tanpa Celah**: Seluruh endpoint inspeksi dan kontrol di `server/routers/servers.py` (`/{sid}/services`, `/{sid}/processes`, `/{sid}/firewall`, `/{sid}/cron`, `/{sid}/packages`, `/{sid}/ssl`, `/{sid}/logs`, `/{sid}/fim`, `/{sid}/terminal/exec`, `/{sid}/maintenance`, `/{sid}/actions`, `/{sid}/inject-key`, `/{sid}/note`, `DELETE /{sid}`) kini menerapkan fungsi pengaman `check_server_access(user, sid)` serta penegakan izin granular (`can_services`, `can_processes`, `can_firewall`, `can_users_sys`, `can_cron`, `can_terminal`, `can_manage_servers`, `can_apt`, `can_ssl`, `can_audit`, `can_server_control`).
- **Isolasi Cakupan Armada (Host Scope Isolation)**: Endpoint `GET /api/servers` kini secara otomatis menyaring daftar host berdasarkan `user.can_access_server(s.id)`, sehingga operator terbatas hanya melihat aset yang diizinkan untuk akun mereka.
- **Simetri Kontrak Data Profil Auth**: Menambahkan atribut `permissions` dan `allowed_server_ids` ke dalam envelope respon `/api/auth/login`, `/api/auth/login-2fa`, dan `/api/auth/me` agar lapisan klien SPA memiliki sumber kebenaran otorisasi yang valid.
- **Penyelarasan UI Taktis Workspace & Inventaris**: Memperbarui `ServerWorkspaceModal.vue` dan `AssetTableView.vue` agar secara otomatis menyembunyikan tab dan tombol aksi yang tidak diizinkan bagi pengguna aktif.
- **Bukti Pengujian Menyeluruh**: Lulus 100% pengujian otomatis backend (`tools/test_rbac_scope_and_perms.py`) dan pengujian UI Puppeteer (`tools/test_v0142_rbac_workspace.js`).


### Versi v0.1.41

### v0.1.41 (2026-11-24) — Penegakan Autentikasi 2FA pada Login & Eliminasi Workaround
- **Enforced 2FA on Login Gatekeeper:** Mengamankan endpoint /api/auth/login agar merespons requires_2fa: true dan token pre-autentikasi bertanda tangan HMAC jika akun memiliki 2FA aktif. Menambahkan endpoint /api/auth/login-2fa untuk memvalidasi kode TOTP 6-digit maupun kode pemulihan darurat sekali pakai.
- **Two-Step Login Modal:** Memperbarui LoginModal.vue dengan transisi mulus dua tahap (kredensial dasar -> tantangan 2FA terisolasi).
- **Anti-Shortcut Cleanup:** Membuang jalan pintas auto-login hardcoded di App.vue demi kepatuhan penuh pada prinsip keamanan zero-hack.


### Versi v0.1.40

### v0.1.40 (2026-11-24) — Penyeragaman Alur Sunting Akun & Standarisasi Ergonomi Tombol Aksi
- **Unified Edit User Workflow:** Menghapus form inline akordeon redundan pada kartu profil pengguna aktif. Tombol Edit kartu profil dan baris tabel akun diri sendiri memanggil EditUserModal.vue dalam mode mandiri (Self Mode: Username, Current Password, New Password Optional, Confirm Password). Baris pengguna lain memanggil mode admin.
- **Anti-Slop Button Labels:** Mengeliminasi kata pemasaran generik (Now/Sekarang) pada seluruh tombol aksi, termasuk tombol 2FA menjadi Enable 2FA (Aktifkan 2FA).
- **Otomasi Pengujian:** Menambahkan skrip uji Puppeteer tools/test_v0140_unified_edit.js untuk validasi pemisahan mode modal dan integritas label tombol.


### Versi v0.1.40

### v0.1.40 (2026-11-24) — Penyeragaman Alur Sunting Akun & Standarisasi Ergonomi Tombol Aksi
- **Unified Edit User Workflow:** Menghapus form inline akordeon redundan pada kartu profil pengguna aktif. Tombol Edit kartu profil dan baris tabel akun diri sendiri memanggil EditUserModal.vue dalam mode mandiri (Self Mode: Username, Current Password, New Password Optional, Confirm Password). Baris pengguna lain memanggil mode admin.
- **Anti-Slop Button Labels:** Mengeliminasi kata pemasaran generik (Now/Sekarang) pada seluruh tombol aksi, termasuk tombol 2FA menjadi Enable 2FA (Aktifkan 2FA).
- **Otomasi Pengujian:** Menambahkan skrip uji Puppeteer tools/test_v0140_unified_edit.js untuk validasi pemisahan mode modal dan integritas label tombol.


### Versi v0.1.39

### v0.1.39 (2026-11-24) — Standardisasi Bahasa Inggris Baku, Tampilan 2FA Presisi, Alur Kerja Edit Akun, dan Tombol Aksi Ikon Murni
- **Standardisasi Penuh Bahasa Inggris Sysadmin:** Mengganti seluruh teks statis antarmuka pada Settings (RBAC & Master Control) dan Audit Trail ke Bahasa Inggris baku NOC dengan kamus i18n terpadu.
- **Perbaikan Total 2FA Setup (RFC 6238 TOTP):** Memperbaiki dependensi QR Code dan penanganan fallback SVG pada backend, menyajikan manual secret key dengan kontras tinggi (cyan-300 pada latar gelap) berpemisah spasi per 4 karakter, serta menghilangkan error 500.
- **Penyelarasan Alur Kerja Edit Akun (Blueprint Parity):** Menyederhanakan tombol profil menjadi 'Edit' murni untuk memperbarui username dan password secara langsung. Menambahkan input Username dan Password (Opsional) pada EditUserModal untuk pembaruan kredensial yang berfungsi penuh.
- **Ergonomi Kolom Tindakan Ikon Murni:** Menghapus label teks 'Actions ▾' / 'Aksi ▾' pada baris tabel direktori pengguna dan menggantinya dengan tombol ikon SVG monokromatik 3-titik vertikal demi efisiensi kepadatan data NOC.
- **Pengujian & Validasi Lapangan:** Memvalidasi kompilasi backend, build Vite frontend, dan verifikasi 100% armada server aktif.


### Versi v0.1.38

### Fitur & Penyempurnaan:
- **Menu Dropdown Baku Aksi ▾ Tabel Pengguna:** Mematuhi Aturan 3 GEMINI.md dengan menyediakan aksi Detail Pengguna, Kelola 2FA, Edit Pengguna, Reset Password, Kunci/Buka Kunci, dan Hapus Pengguna.
- **Modal Detail Pengguna (ViewUserModal):** Visualisasi lengkap dossier akun pengguna mencakup status aktif, status 2FA, login terakhir & IP, riwayat ubah password, tanggal & pembuat akun, cakupan server, serta matriks 16 izin granular aktif.
- **Dukungan Penuh 2FA / TOTP RFC 6238:** Setup 2FA mandiri via QR code, verifikasi 6-digit TOTP, 8 recovery codes pemulihan darurat, serta modal Admin2faModal bagi Master Admin.
- **Sub-Tab Master Control & Ambang Batas Insiden (Thresholds):** Konfigurasi ambang batas fisik deteksi masalah CPU, RAM, Disk, Swap, dan percobaan SSH gagal, inspeksi penyimpanan tabel MySQL InnoDB (pantau_db) dan SQL OPTIMIZE TABLE.
- **Penyelarasan Router Audit Trail (Tab 03):** Pembangunan endpoint /api/audit terhubung ke tabel audit_logs dengan filter pencarian instan dan filter periode.


### Versi v0.1.37

- Mengadopsi matriks 16 izin granular (OPERATOR_PERMISSIONS) pada backend server/routers/users.py dan frontend SettingsView.
- Menambahkan 4 preset wewenang operator: Sudo Penuh, Pemeliharaan, Monitoring L1, dan Kosongkan.
- Menerapkan pendelegasian cakupan server (Server Scope): Semua Server (Global) atau Server Tertentu via allowed_server_ids.
- Membangun Modal Edit Pengguna (EditUserModal.vue) untuk menyunting peran, status, izin modular, dan cakupan server secara interaktif.
- Menambahkan endpoint metadata /api/users/meta/metadata dan endpoint update user PUT /api/users/{id}.
- Memecah komponen modal secara modular: AddUserModal.vue, EditUserModal.vue, dan ResetPasswordModal.vue (<250 baris).
- Memutakhirkan seluruh kamus i18n bilingual untuk 16 izin, preset, dan cakupan server.


### Versi v0.1.36

- Membangun endpoint profil mandiri dan ganti password di server/routers/users.py.
- Membangun direktori akun pengguna di SettingsView.vue dengan kapabilitas tambah user, reset password, dan toggle status.
- Menerapkan proteksi integritas akun: larangan hapus akun sendiri dan master-admin.
- Melengkapi seluruh kamus bilingual i18n dan menambahkan sakelar bahasa terpadu di Navbar.
- Menyembunyikan otomatis bilah kontrol paginasi jika baris data <= 10.


### Versi v0.1.35

- Memperbaiki layout fullscreen terminal di ServerWorkspaceTerminal.vue menggunakan Teleport to body sehingga bebas dari containing block modal card (backdrop-filter & overflow: hidden).
- Menyelaraskan proporsi default tinggi terminal menjadi 320px (resizable hingga 60vh) agar subtabs dan telemetri host tetap terlihat nyaman.
- Menambahkan pencegahan penutupan modal tak sengaja saat sesi terminal masih aktif via konfirmasi penutupan resmi.
- Memastikan seluruh kontrol tombol titlebar (Clear, Fullscreen, Close, Lock) 100% terlihat dan tidak terpotong pada berbagai resolusi viewport.


### Versi v0.1.34

### v0.1.34 - Penyelarasan Estetika Visual & Ergonomi Web Terminal
- **Penyelarasan Tema & Warna Konsol xterm.js**: Menerapkan palet warna GitHub Dark (#0d1117 kanvas, #161b22 titlebar, #30363d border), kursor block (#58a6ff), dan 16 warna ANSI baku.
- **Ergonomi & Kepadatan Data Konsol**: Menyesuaikan padding internal layar terminal (10px 14px), tinggi default 480px (maksimal 65vh), scrollbar terintegrasi 8px, dan drag resize handle vertikal dengan grip bar.
- **Standarisasi Kontrol Titlebar**: Menyeragamkan tombol-tombol aksi titlebar terminal (.terminal-btn-icon) dengan status beacon aktif hijau, penghitung mundur masa sewa kuning, tombol lock merah, serta indikator status koneksi terhubung.


### Versi v0.1.33

### v0.1.33 - Standardisasi Bahasa Antarmuka & Integrasi Terminal Taktis Host
- **Standardisasi Respons API Exception**: Mengganti seluruh pesan kesalahan backend pada server/routers/terminal.py, auth.py, servers.py, problems.py, dan files.py menjadi Bahasa Inggris baku, serta menerapkan pemetaan dinamis translateError() di frontend agar pesan kesalahan otentikasi step-up terminal selalu adaptif terhadap bahasa aktif (EN default / ID).
- **Integrasi Terminal Taktis Host**: Mengembalikan alur kerja Web Terminal berbasis xterm.js langsung ke dalam jendela kerja aset (ServerWorkspaceModal.vue) dengan bilah judul lengkap: Beacon sesi aktif, Penghitung mundur masa sewa (lease timer), Tombol Kunci Terminal merah (Lock), Bersihkan layar, Mode layar penuh, dan Tombol Tutup (Close).
- **Dialog Konfirmasi Aksi Taktis**: Menambahkan modal konfirmasi penutupan terminal (TerminalCloseConfirmModal) yang menegaskan proses shell tetap berjalan di latar belakang, serta modal konfirmasi penguncian (TerminalLockConfirmModal) untuk pencabutan izin dan terminasi sesi.
- **Pembersihan Dock Mengambang**: Menghapus komponen dock terminal mengambang lepas dari App.vue sehingga konsol terminal tetap berada secara eksklusif dan aman di dalam inspeksi aset.


### Versi v0.1.32

#### Perbaikan Bug & Penyempurnaan Keamanan Terminal:
- **Modal Otentikasi Bertingkat (Step-Up Auth):** Menambahkan komponen `TerminalUnlockModal.vue` dan menghapus bypass `is_master_admin` pada endpoint status terminal backend, mewajibkan verifikasi password akun (+ TOTP jika aktif) sebelum sesi terminal diizinkan terbuka.
- **Pembersihan Layar Hitam (Black Canvas Fix):** Memperbaiki siklus hidup xterm.js di `TerminalDockModal.vue` dengan pemanggilan `term.refresh(0, term.rows - 1)` dan `fit.fit()` saat tab berganti, menghilangkan masalah kanvas hitam pekat saat berpindah antar aset.
- **Penyelarasan Antrean Polling Agen Multi-Node:** Memperkenalkan query `wait=false` pada `/api/agent/terminal-requests` agar agen di seluruh node fisik langsung menerima sinyal inisiasi sesi tanpa terhambat long-polling internal.


### Versi v0.1.31

- **Penyempurnaan Arsitektur Web Terminal (Multi-Node PTY Bridge):**
  - Mengintegrasikan modul TerminalSessionBridge dan TerminalBridgeDispatcher pada server/routers/terminal.py untuk mengalirkan I/O terminal secara instan ke agen telemetri aset target.
  - Menghapus eksekusi proses lokal tunggal /bin/bash di host server, sehingga setiap tab terminal yang dibuka dari modal rincian aset terhubung langsung secara fisik ke node aset yang bersangkutan.
  - Menyediakan endpoint streaming dua arah agen (/api/agent/terminal-requests, /api/agent/terminal/{session_id}/stdin, /api/agent/terminal/{session_id}/stdout, /api/agent/terminal/{session_id}/close) dengan escape sequence sanitization.
  - Mengimplementasikan _get_cached_server_id pada server/core/security.py dengan cache memori 120 detik untuk validasi API key agen secara efisien.


### Versi v0.1.30

### Keamanan & Pengetatan Akses Operasional (v0.1.30)
- **Pengamanan Akses Terminal (Eksklusif Modal Rincian Aset):** Menghapus seluruh tombol pemicu terminal terbuka di Navbar atas dan dropdown tabel inventaris aset.
- **Prinsip NOC Kritis:** Akses konsol web terminal kini sakral dan eksklusif hanya dapat diluncurkan dari dalam jendela kontrol taktis modal rincian aset (ServerWorkspaceModal).


### Versi v0.1.29

### Fitur & Penyempurnaan Taktis (v0.1.29)
- **Standardisasi Menu Aksi Host:** Menyelaraskan menu aksi baris inventaris aset sesuai cetak biru rujukan: Edit Host, Edit Host Note, Test Connection, Inject Key, Native Terminal, dan Delete Host.
- **Pembersihan Tombol Terminal Baris:** Menghapus tombol terminal inline pada baris tabel aset untuk menjaga keamanan dan kesucian terminal sesuai standar NOC.
- **Komponen Modal Mandiri:** Menambahkan 4 modal modular (<250 baris): EditHostModal, EditNoteModal, InjectKeyModal, dan DeleteHostModal.
- **Endpoint Backend Baru:** Menambahkan dukungan backend PUT /api/servers/{sid}, GET/PUT /api/servers/{sid}/note, POST /api/servers/{sid}/test-connection, POST /api/servers/{sid}/inject-key, dan DELETE /api/servers/{sid} dengan pencatatan audit trail menyeluruh.
- **Dukungan Penuh Dwi-Bahasa (i18n):** Kepatuhan 100% pada lint_i18n tanpa teks hardcode.


### Versi v0.1.28

- **Inventaris Aset**: Menghapus tombol terminal pada kolom Tindakan demi keamanan dan etika operasional shell terpusat.
- **Aksi Tabel**: Mengaktifkan tombol View, Metrics, Probe telemetri dengan animasi live spinner, dan dropdown taktis 'Aksi Lainnya ⋮' (Services, Tasks, Firewall, Mode Pemeliharaan, Salin IP).
- **Dasbor**: Mengonfirmasi dan mempertahankan status halaman dasbor murni pasif tanpa tombol tindakan atau pemicu terminal.
- **Modal Kontrol**: Mendukung deep-linking subtab dan pemicu dialog mode pemeliharaan via initialFloatingTool.


### Versi v0.1.27

### v0.1.27 (2026-11-24) — Dasbor Standar Baku NOC 10-Kolom, Gauge Baterai LED 10-Segmen & Badge Platform Real-Time

- **10-Kolom Tabel Dasbor Standar:** Menyinkronkan 10 kolom tabel operasional real-time: Aset, Status, Lingkungan (Shield/Flask), Platform / IP (Badge LXC/VM/Baremetal + Salin IP), Uptime, CPU (%), RAM (%), STORAGE (%), Services (rasio fisik), dan Insiden.
- **10-Segment LED Battery Gauge:** Visualisasi meter baterai LED 10-segmen dengan threshold warna dinamis (hijau, kuning, oranye, merah) untuk CPU, RAM, dan Storage.
- **Badge Platform Real-Time:** Penemuan dinamis platform host (LXC, VM KVM, Baremetal) dari kernel specs tanpa hardcoding.
- **Insiden Terkini Satu Baris:** Baris insiden padat satu baris dengan indikator status dot, nama host, badge grup aset, tingkat keparahan, deskripsi, dan durasi.
- **Waktu Sistem WITA:** Banner jam presisi tinggi dilengkapi penanda zona waktu WITA.


### Versi v0.1.26

### Perubahan v0.1.26:
- **Restorasi Kolom Lingkungan / Environment Baku:** Mengembalikan kolom Environment (Lingkungan) pada tabel dasbor dengan representasi visual ikonik baku: ikon Perisai Hijau (Level Produksi) dan ikon Lab Flask (Level Non-produksi) dengan tooltip informatif, 100% konsisten dengan blueprint awal.
- **Eliminasi Teks Ambigu:** Menghapus sepenuhnya teks statis TIER 1 dan TIER 2, menggantikannya dengan ikon semantik vektor monokromatik tanpa menimbulkan kebingungan interpretasi tingkatan.
- **Konsistensi Visual di Seluruh Tab:** Menerapkan lencana ikon lingkungan yang sama pada tabel inventaris aset (AssetTableView.vue) dan ringkasan aset workspace (WorkspaceOverviewTab.vue).


### Versi v0.1.25

### Perubahan v0.1.25:
- **Standardisasi Terminologi Tunggal Aset (Aset / Asset):** Menyeragamkan seluruh header kolom entitas yang dipantau menjadi Aset (ID) dan Asset (EN), mematuhi glosarium resmi sistem NOC Pantau Server.
- **Eliminasi Kolom Spekulatif Lingkungan / Tier:** Menghapus kolom Environment dan badge TIER 1 / TIER 2 / T1 / T2 yang spekulatif dan ambigu pada dasbor serta tabel inventaris aset.
- **Lokalisasi Bilingual Reaktif Insiden (formatIncidentMessage & formatIncidentTip):** Memastikan ketika antarmuka dalam mode Bahasa Inggris (en), 100% deskripsi insiden dan tip penanganan tampil dalam bahasa Inggris baku tanpa kebocoran teks lokal, serta sebaliknya dalam mode Bahasa Indonesia (id).
- **Perbaikan Reaktivitas Sakelar Bahasa (i18n):** Memperbaiki reaktivitas setLocale dan inisialisasi urutan kamus translations agar sakelar EN/ID berfungsi dinamis dan persistensinya tersimpan di localStorage.


### Versi v0.1.24

- **Perbaikan Layout Wrapping Kartu KPI Dasbor & Ergonomi Badge Telemetri**:
  - Memperbaiki judul kartu KPI yang sebelumnya terlalu panjang sehingga terlipat menjadi 2 baris (// ASSET INFRASTRUCTURE OVERVIEW -> // TOTAL ASET / // TOTAL ASSETS).
  - Menyelaraskan ukuran angka host ke text-2xl font-black dan membungkus badge up/down dengan inline-flex whitespace-nowrap shrink-0 agar angka dan teks tidak pernah terlipat vertikal.
  - Memperlebar kolom grid kartu KPI pertama menjadi minmax(260px, 300px) pada style.css untuk memastikan tata letak seimbang dan lega di berbagai resolusi layar.


### Versi v0.1.23

- **Penyempurnaan Maturitas Dasbor & Integrasi Modal Terpadu**:
  - Menyelaraskan kapitalisasi nama kolom seluruh tabel (Time, Server, Severity, Incident Description, Duration / Waktu, Server, Keparahan, Deskripsi Insiden, Durasi) ke standar Title Case baku sesuai GEMINI.md.
  - Menerapkan format waktu ringkas %H:%M pada tabel insiden dasbor dan rincian severity, dengan rincian lengkap tanggal dan detik dialihkan ke tooltip hover title="..." (formatFullTime).
  - Menambahkan penangan tombol global Escape pada DashboardView.vue yang menutup modal mengambang secara berurutan dan aman (Ignore Modal -> Diagnostic Modal -> Severity Detail Modal).
  - Memperkaya styling status ignored pada SevDetailModal.vue dengan tactical slate semantik (border-slate-500/50, bg-slate-900) dan menyelaraskan filter kueri severity fallback untuk info.
  - Mengintegrasikan denyut radar (radar-critical / radar-warning) pada dot dan badge baris insiden di dasbor agar hierarki urgensi visual konsisten.


### Versi v0.1.22

- **Pemulihan Efek Kedip Pelan Radar Pulse (.radar-warning, .radar-critical, .beacon-live)**:
  - Memastikan seluruh indikator titik status node aset dan badge insiden menerapkan denyut visual radar yang presisi.
  - Normal online: .beacon-live (denyut hijau lembut 2.2s).
  - Insiden Warning (Kuning): .radar-warning (denyut amber 1.8s) menandakan peringatan waspada/anomali.
  - Insiden Critical & Danger (Oranye & Merah) serta Status Node Offline: .radar-critical (denyut merah 1.6s) menandakan kondisi kritis/darurat.
  - Insiden Info (Biru) & Ignored (Abu-abu): Tetap statis tanpa animasi kedip untuk mencegah visual fatigue pada pemantauan makro.


### Versi v0.1.21

### [v0.1.21] - 2026-11-23
#### Diperbaiki (Fixed)
- **Layout Viewport & Spasi Bawah:** Memperbaiki bug cascade CSS Tailwind di mana shorthand sm:p-5 menimpa pb-24 pada layar desktop, menyebabkan baris terakhir tabel tertutup oleh footer fixed. Kontainer kini menggunakan sm:pb-32 eksplisit dan mb-8 pada seluruh kartu tabel utama.


### Versi v0.1.20

### [v0.1.20] - 2026-11-23
#### Diperbaiki (Fixed)
- **Breakdown Semantik Kolom Insiden:** Mengeliminasi hardcode badge warna kuning di dasbor dan tabel aset. Seluruh insiden kini dirender dengan warna semantik baku: Biru untuk Info (update paket), Kuning untuk Peringatan, Oranye untuk Kritis, Merah untuk Bahaya, dan Hijau untuk status Nihil.
- **Penyelarasan Agregasi API:** Memperbarui endpoint /api/servers untuk mengirim rincian jumlah insiden per severity dan pesan terkait secara efisien.
- **Logika Severity Produksi vs Non-Produksi:** Menegakkan pembatasan level keparahan maksimal ke tingkat warning untuk aset Tier 2 (Non-Produksi).


### Versi v0.1.19

### [v0.1.19] - 2026-11-23
#### Ditambahkan / Diubah (Added / Changed)
- **Standarisasi Terminologi Aset (assets):** Mengeliminasi penggunaan istilah fleet dan armada di seluruh antarmuka dan dokumentasi sistem. Istilah tunggal untuk seluruh perangkat yang dipantau adalah aset (assets).
- **Refaktorisasi Komponen AssetTableView.vue:** Memindahkan dan memodularisasi tabel inventaris utama ke frontend/src/components/assets/AssetTableView.vue.
- **Sinkronisasi Kamus i18n:** Memperbarui kamus bahasa Inggris (en.js) dan bahasa Indonesia (id.js).
- **Pembaruan Aturan Tetap:** Mencatat glosarium baku di GEMINI.md (Poin 20) dan AGENTS.md (Poin 10).


### Versi v0.1.18

- Menyelaraskan basis data operasional utama backend ke pantau_db sehingga seluruh 10 server klien armada Linux aktif langsung terpantau secara real-time via daemon systemd resmi.
- Menegakkan Kebijakan Kemurnian Dokumentasi (Zero-Mention Policy) pada README.md dan DEVELOPMENT.md.
- Memperbarui sistem pelaporan insiden, durasi insiden aktif, dan tooltip tindakan pada modal diagnosa insiden.
- Memperbarui pembukuan aturan permanen sistemik di GEMINI.md dan AGENTS.md.


### Versi v0.1.17

- Memperbaiki bug 405 Method Not Allowed pada /api/commands/{cmd_id}/status dan endpoint file/terminal requests agen.
- Memodularisasi 11 sub-tab modal workspace ke komponen terpisah di components/workspace/tabs/ sesuai aturan arsitektur (<250 baris).
- Menegakkan Quality Gate i18n Anti-Hardcode pada WorkspacePackagesTab dan menyinkronkan kamus bilingual en/id.
- Menguji integritas sistem dan algoritma telemetri dengan tingkat kelulusan 100%.


### Versi v0.1.16

### v0.1.16 - Fix Workspace Detail is_online State & Live Badge Parity
- Memperbaiki endpoint get_server_detail di server/routers/servers.py agar menghitung dan menyertakan atribut is_online, is_proxmox_ha, is_isolated_net, tags, dan notes.
- Menambahkan fungsi pengaman isServerOnline() pada ServerWorkspaceModal.vue sehingga status node LIVE atau DOWN selalu teruji akurat secara matematis dari last_seen.
- Mengonfirmasi badge status host tampil hijau [● LIVE] 100% sinkron antara dasbor, tabel armada, dan modal rincian aset.


### Versi v0.1.15

### v0.1.15 - Algorithmic Hardening, Tier-Aware Triaging & Performance Optimization
- Memperbaiki taksonomi insiden 4-tingkat keparahan (info, warning, critical, danger) dan menerapkannya pada matrix kartu KPI dasbor serta badge baris tabel.
- Menerapkan proteksi keparahan berbasis tier aset (Server Produksi vs Non-Produksi) dengan eskalasi danger hanya untuk produksi vital.
- Menerapkan deteksi server offline (agent_stale) otomatis dengan pemulihan seketika saat agen melapor kembali.
- Mengeliminasi N+1 query pada list_servers() dengan teknik agregasi batch loading (Zero N+1 Query).
- Memperbaiki penanganan peluncuran Web Terminal pada path direktori tertentu dari Remote File Manager.
- Menambahkan penanganan long-poll pada endpoint file-requests dan terminal-requests agen klien untuk efisiensi CPU dan I/O daemon.
- Mengintegrasikan koleksi skill anti-slop lokal dan test suite integritas sistem.


### Versi v0.1.14

### v0.1.14 - Pure Live Telemetry Ingestion & Official Glossary Enforcement
- Menghapus seluruh aset dummy dari database (hanya menyisakan node aktif nyata dari telemetri agen fisik).
- Memperbaiki parsing telemetri di telemetry_service.py dan servers.py agar membaca payload system, disks, procs, services, dan top_procs dari pantau-agent.
- Membersihkan fallback dummy 35% dan 85 procs di frontend Vue SPA.
- Membukukan glosarium resmi taksonomi insiden dan hierarki pengguna di GEMINI.md dan AGENTS.md.


### Versi v0.1.13

- Dialog taktis durasi pemeliharaan terukur (30m, 1h rekomendasi, 4h, 24h, atau manual).
- Input alasan pemeliharaan dan pencatatan audit log.
- Auto-expiry di basis data saat batas waktu tercapai.
- Peredaman evaluasi insiden/alarm baru di problem_service saat mode pemeliharaan aktif.
- Indikator status amber di header workspace, toolbar, tabel armada, dan dasbor makro pasif.


### Versi v0.1.12

Mengintegrasikan aksi 'Open Web Terminal at this path' dan 'Open in Terminal' folder agar mengangkat Terminal Dock ke lapisan teratas dan otomatis mengeksekusi cd ke direktori target.


### Versi v0.1.11

Memperbaiki kalkulasi posisi dropdown menu aksi pada Remote File Manager agar otomatis membuka ke atas (drop-up) jika ruang di bawah terbatas sehingga seluruh aksi tetap utuh di layar.


### Versi v0.1.10

### v0.1.10 — Dynamic Bookmarks Discovery & Modern 3-Dots Action Dropdown File Manager
- **Dynamic Bookmarks Detection:** Eliminasi hardcoding path bookmark. Jalur seperti /var/www, /opt, /var/log, /tmp dipindai secara fisik pada host aset klien dan hanya ditampilkan jika direktori fisik terbukti ada.
- **Modern 3-Dots Row Action Trigger:** Mengganti tombol teks kaku dengan ikon 3-dots (...) yang ramping dan ergonomis pada setiap baris berkas/folder.
- **Complete File Workflows:** Melengkapi alur Copy, Cut, Paste (bilah tempel & clipboard banner), Duplicate (penamaan timestamp aman), dan Upload File biner/teks dengan modal terintegrasi.


### Versi v0.1.9

- **Automated Quality Gate Anti-Hardcode**: Mengintegrasikan tools/lint_i18n.py ke dalam sop_release.py untuk memblokir rilis jika ditemukan string teks statis di template Vue.
- **Pembersihan Total Teks Mentah**: Menyelaraskan seluruh label tabel dan elemen UI ke kamus reaktif useI18n().
- **Verifikasi Pipa Otomatis**: Uji kompilasi, linter i18n, API lifecycle, dan UI Headless Chrome lulus 100%.


### Versi v0.1.8

- **Penegakan English Default**: Seluruh nama kolom dan tombol File Manager kini baku menggunakan Bahasa Inggris (Name, Size, Permissions, Owner : Group, Modified, Actions, Actions ▾).
- **Integrasi useI18n()**: Menghapus seluruh hardcode teks lokal dan menggantikannya dengan pemetaan dinamis en.js & id.js.
- **Uji E2E Puppeteer**: Memperbarui test_file_manager_ui.js untuk memvalidasi kepatuhan teks Bahasa Inggris.


### Versi v0.1.7

- **Eliminasi Tombol Redundant**: Menghapus tombol aksi 'Open Directory' yang tidak perlu; navigasi folder murni melalui klik nama folder atau tautan .. (Parent Directory) sesuai standar ergonomi file manager Linux.
- **Standarisasi Dropdown Tindakan**: Menerapkan menu dropdown seragam 'Aksi ▾' pada kolom 'Tindakan' untuk berkas dan direktori.
- **Dukungan Rename & Chmod**: Menambahkan modal Rename dan Permissions serta endpoint backend /rename dan /chmod.


### Versi v0.1.6

- **Remote File Manager Modular**: Ekstraksi modal berkas ke komponen mandiri RemoteFileManagerModal.vue dengan reaktivitas Vue 3 dan Tailwind CSS.
- **Kepatuhan Alur Kerja File Manager Baku**: Menyelaraskan navigasi breadcrumbs, bilah pintas folder cepat, dan status bar penyimpanan.
- **Backend File Ops & Backup**: Menambahkan endpoint /touch, /mkdir, /rm, /download, dan mekanisme pencadangan otomatis .bak sebelum penimpaan berkas.
- **Uji E2E Otomatis**: Menambahkan test_file_manager.py dan test_file_manager_ui.js.


### Versi v0.1.5

- Sinkronisasi Agen Resmi: Menempatkan agent/agent_pantau.py resmi di dalam repositori pantau-server dengan toleransi pembacaan config lokal tanpa izin root.
- Autentikasi Fleksibel API Key: Mendukung pencocokan API key raw maupun format ber-hash sha256: pada endpoint /api/report dan /api/commands.
- Telemetri Real-time Mandiri: Menjalankan pelaporan telemetri real-time host ke daemon server secara mandiri.


### Versi v0.1.4

- Perbaikan DetachedInstanceError PTY: Menyimpan nilai string atribut server dan user sebelum db.close() agar tidak memicu pemutusan sesi WebSocket mendadak.
- Auto-Open Host Default: Tombol terminal di navbar kini otomatis membuka sesi untuk host pertama di armada secara instan.
- Verifikasi Interaktif PTY: Memvalidasi aliran I/O shell /bin/bash interaktif secara end-to-end dengan uji eksekusi perintah.


### Versi v0.1.3

- Global Multi-Tab Web Terminal Dock: Arsitektur terminal dock mengambang multi-tab berbasis xterm.js dan FitAddon dengan PTY interaktif via WebSocket (/ws/servers/{sid}/terminal).
- Keep-Alive Shelf Tray: Kemampuan meminimalkan terminal dock ke bilah rak bawah tanpa memutus sesi PTY atau koneksi WebSocket aktif.
- Eliminasi Form Input Tiruan: Menghapus total form input perintah statis di ServerWorkspaceModal dan mengarahkannya ke dock terminal global.
- Multi-Host Fleet Switcher: Tab switcher dengan indikator status koneksi (hijau = aktif, kuning = menyambung, merah = putus), pencarian host armada, dan penambahan tab dinamis.
- Kontrol Jendela Standar: Dukungan tombol Clear Screen, Minimize to Dock, Maximize/Restore, Pop-out Window, dan Close Tab.


### Versi v0.1.2

- Web Terminal Live Execution: endpoint eksekusi shell real-time (/api/servers/{sid}/terminal/exec) dengan audit log dan safety guardrails.
- Remote File Manager Backend: endpoint penjelajahan direktori (/files), pembacaan berkas (/files/content), dan penyimpanan modifikasi berkas (/files/save) terhubung ke sistem berkas nyata.
- Kontrol Operasional & Maintenance: endpoint toggle status maintenance mode (/maintenance) dan dispatch perintah update_os / upgrade_os.
- Kelengkapan Subtab Telemetri: penyambungan endpoint data packages, ssl, logs, dan fim pada modal kerja aset.


### Versi v0.1.1

- Standarisasi kontrol window chrome: tombol ikon persegi seragam dengan SVG external-link pada konsol Web Terminal dan File Manager.
- Eliminasi total emoji kartun di seluruh antarmuka dan standardisasi vektor SVG monokromatik.
- Penegakan proteksi murni pasif pada dasbor (eliminasi kolom aksi dan tombol View di dasbor, navigasi pasif klik-baris).
- Standardisasi tombol aksi rincian armada menjadi 'View' dengan SVG Eye.
- Perombakan total berkas README.md menjadi standar dokumentasi produksi profesional.
- Pemulihan skrip otomatisasi rilis SemVer dan sinkronisasi versi aplikasi.


### Versi v0.1.0

- Peletakan fondasi arsitektur bersih (*Clean Architecture*) FastAPI dan database relasional mandiri (`pantau_db`).
- Rancang bangun antarmuka SPA Vue 3 berbasis tema *Tactical Cyber Command Room*.
- Banner metrik KPI asimetris, dasbor insiden pasif, dan tabel inventaris armada.
- Modal kerja aset mengambang (*Workspace Controller*) dengan sistem rak bawah (*shelf tray*).


### Pembaruan Keamanan, Alur Kerja & Stabilitas (Post-v0.1.69)

- **Keamanan & Isolasi Eksekusi Remote:**
  - Seluruh operasi berkas (`server/routers/files.py`) kini diteruskan ke node target melalui antrean RPC agen (`FileManagerDispatcher` & `/api/agent/file-requests`), termasuk analisis penyimpanan (`/storage-triage`, `/truncate-log`, `/storage-reclaim`).
  - Endpoint eksekusi shell lokal `/api/servers/{sid}/terminal/exec` dinonaktifkan (`410 Gone`) demi memusatkan akses shell pada WebSocket PTY teraudit (`/ws/servers/{sid}/terminal`).
  - Pengetatan otorisasi: validasi `allowed_server_ids` dan pembatasan penetapan izin pada pembuatan/pengubahan pengguna (`routers/users.py`), penegakan cakupan aset pada `probes.py` & `maintenance.py`, proteksi anti-SSRF pada `probe_service.py`, hashing API key agen tanpa *pass-the-hash*, penghapusan `SECRET_KEY` statis, penonaktifan `/api/docs`, pembatasan CORS, serta penambahan *security headers* HTTP di `main.py`.
- **Siklus Hidup Backend & Alur Operasional:**
  - Penambahan `_retention_loop` per jam di `main.py` (`run_retention_prune`) untuk memangkas sesi kedaluwarsa, metrik lama, log audit, perintah, dan insiden selesai.
  - Pengaktifan streaming progres & input interaktif APT/log (`/api/logs/{req_id}/progress` & `/input`), layanan aliran aktivitas live SSE (`services/activity_stream.py` + `/api/activity/recent` & `/stream`), rotasi kunci agen (`POST /{sid}/regenerate-key`), dan pengakuan event FIM (`ack` / `ack-all`).
- **Stabilitas & Paritas Antarmuka SPA:**
  - Pemisahan tab **Services** (`WorkspaceServicesTab.vue`) dan **Ports** (`WorkspacePortsTab.vue`) secara mandiri di `ServerWorkspaceModal.vue` dengan RBAC terpisah (`can_services` vs `can_services`/`can_processes`/`can_firewall`).
  - Penambahan **Monitored Services** (`POST /services/add`, `DELETE /services/{svc_id}`, `ignore`/`unignore`) beserta panel kontekstual **Service History** (`WorkspaceServiceHistoryPanel.vue` & `GET /services/{svc_id}/history`), serta penyelarasan aksi `*_service` di `agent/agent_pantau.py` dan `telemetry_service.py` (memisahkan `units` dari `services` dan mencatat sampel `Metric`).
  - Penambahan menu `Actions ▾` pada tab **Ports** (`Monitor as Service`, `Terminate PID`, `Block/Allow Port` via `firewall_port_rule` dengan guardrail proteksi port manajemen `22`/`8400`).
  - Perbaikan navigasi `probing`, `maintenance`, dan `status` di `App.vue`, perbaikan impor `useToast` di modal aset, penyelarasan prop/emit `ProblemDetailModal` & `confirmAction`, penghapusan dialog ganda *restart service*, serta *keep-alive* sesi terminal saat jendela workspace diminimalkan (`v-show`).
  - Penambahan **Mobile Navigation Drawer** (`Navbar.vue`), **Activity Console Drawer** (`Ctrl+\``), **Theme & Density Customizer**, **Storage Analysis** di File Manager, **User Activity Modal** di tab akun, serta pembersihan prefiks `// ` dan ikon non-SVG di seluruh antarmuka.

### Pembaruan Modularisasi Frontend & Quality Gate (`v0.1.165`–`v0.1.192`)

- **Modularisasi Komponen Vue (`<= 250` Baris per Berkas):**
  - Seluruh komponen di `frontend/src/components/` dan `frontend/src/App.vue` (`148` baris via `WorkspaceShelfTray.vue` + `useAppControlPlane.js`) dipecah menjadi sub-komponen terfokus dan *composables* di `frontend/src/utils/use*.js` (`useDashboardIncidents.js`, `useAssetColumns.js`, `useAssetTableFilters.js`, `useSettingsUsers.js`, `useWorkspaceState.js`, `useWorkspaceApt.js`, `useWorkspaceActions.js`, `useWorkspaceConsole.js`, `useWorkspaceModalNav.js`, `useFileManagerNav.js`, `useFileManagerOps.js`, `useWorkspaceTerminal.js`, `useWorkspaceProblems.js`, `useWorkspaceServices.js`, `useServiceLogModal.js`, `useWorkspaceFim.js`, `useWorkspaceAccounts.js`, `useWorkspacePorts.js`, `useWorkspacePackages.js`, `useWorkspaceFirewall.js`, `useMasterControl.js`, `useUserActivity.js`, `useAptTaskRunner.js`, `useEndpointForm.js`, `useEndpointInventory.js`, `useWorkspaceCron.js`, `usePerfCharts.js`, `useWorkspaceProcesses.js`, `useIncidentView.js`, `useAppControlPlane.js`).
  - Seluruh berkas `.vue` di `frontend/src/` kini berada pada `<= 250` baris dan dikunci otomatis oleh `tools/lint_i18n.py`.
- **Otomasi Quality Gate & Uji Runtime (`tools/lint_i18n.py` & `tools/sop_release.py`):**
  - `tools/lint_i18n.py` menegakkan: batas `<= 250` baris per berkas `.vue`, bahasa Inggris baku NOC pada template UI, respons API backend, dan `agent/agent_pantau.py`, larangan emoji/prefiks `// `, aturan `NocTablePagination`, keamanan modal (`Esc` wajib, larangan *backdrop click-to-close*), serta kewajiban `title`/`:title` pada setiap tombol `:disabled`.
  - `tools/sop_release.py` menjalankan `tools/lint_i18n.py`, `py_compile`, `npm run build`, serta suite uji runtime `test_v0146_zero_knowledge_and_rbac.py`, `test_2fa_login_security.py`, dan `test_proxmox_ha_and_guardrails.py` sebelum membuat commit, tag, dan GitHub Release.

### Pembaruan Pemisahan Lapisan Backend (`v0.1.193`)

- **Pemisahan Ketat `routers/` (Transport Only) vs `services/` (Domain Logic & DB Queries):**
  - `server/routers/servers.py` (`1,932` → `362` baris): logika inventaris, provisioning SSH, inspeksi workspace, aksi ber-guardrail, dan FIM diekstrak ke `server_inventory_service.py`, `server_provisioning_service.py`, `server_workspace_inspect_service.py`, `server_actions_service.py`, dan `server_fim_service.py` (sekaligus memperbaiki pemanggilan `user.is_viewer()` pada endpoint ack FIM).
  - `server/routers/users.py` (`736` → `187` baris): manajemen pengguna, isolasi cakupan aset, kebijakan sandi, dan 2FA dipindahkan ke `server/services/user_service.py`.
  - `server/routers/files.py` (`716` → `249` baris): `FileManagerDispatcher`, step-up lease auth, dan helper RPC dipindahkan ke `server/services/file_manager_service.py`.
  - `server/routers/api_agent.py` (`648` → `147` baris): antrean command OTA, sinkronisasi status APT, dan task log interaktif dipindahkan ke `server/services/agent_dispatch_service.py`.
  - `server/routers/terminal.py` (`642` → `209` baris): `TerminalBridgeDispatcher`, otorisasi WebSocket PTY, dan step-up lease terminal dipindahkan ke `server/services/terminal_bridge_service.py`.
  - `server/routers/problems.py` (`576` → `105` baris) & `server/routers/probes.py` (`464` → `81` baris): kueri insiden/MTTR/triase dipindahkan ke `server/services/problem_query_service.py` dan CRUD/eksekusi probe ke `server/services/probe_crud_service.py`.

### Manajemen Sites, Vhost Web Server & Database Gaya HeidiSQL (V1)

- **Model & RBAC (`server/models/site_db.py`, `server/security_auth.py`):**
  - Menambahkan tabel `server_sites` (`ServerSite`) untuk inventaris aplikasi/situs terdeteksi otomatis maupun manual (dengan perlindungan `is_overridden` & tombstone `is_deleted`), serta `server_db_profiles` (`ServerDbProfile`) untuk profil koneksi MySQL/MariaDB lokal yang kata sandinya dienkripsi simetris terautentikasi (`SHA-256 CTR + HMAC-SHA256`) berbasis `settings.SECRET_KEY`.
  - Menambahkan izin granular `can_manage_sites` dan `can_manage_databases` pada `OPERATOR_PERMISSIONS`.
- **Eksekusi Agen Lokal (`agent/agent_pantau.py`):**
  - Menambahkan handler RPC `detect_sites` (memindai vhost Nginx, Apache2, dan OpenLiteSpeed), `test_webserver_config` (`nginx -t`, `apache2ctl -t`, `lswsctrl configtest`), dan `db_exec` (mengeksekusi query, inspeksi skema/tabel/data, manajemen user, dan `mysqldump`/import SQL melalui berkas kredensial sementara `0600` yang langsung dihapus pada blok `finally`).
- **Backend API (`server/routers/sites.py`, `server/routers/databases.py`, `server/services/site_db_service.py`):**
  - Endpoint `/api/servers/{sid}/sites/*` untuk sinkronisasi/CRUD situs, baca/simpan konfig vhost, `Test Config`, dan `Reload`/`Restart` layanan web server.
  - Endpoint `/api/servers/{sid}/databases/*` untuk profil koneksi, penjelajahan skema/tabel/data, eksekusi SQL, mutasi baris, manajemen user DB, serta export/import SQL.
- **Antarmuka Frontend (`frontend/src/components/workspace/`):**
  - Tab `Sites` di `Asset Details` membuka `SitesManagerModal.vue` (mendukung mode modal, *Full Window*, dan pop-out tab browser baru `?standalone=sites`) dengan 3 sub-tab: `List` (`SitesListPane.vue` 5 kolom + klik path langsung ke `RemoteFileManagerModal` + `Actions ▾`), `Vhost` (`WebServerConfigPane.vue`), dan `Database` (`DbHeidiPane.vue`, `DbHeidiTree.vue`, `DbHeidiQueryPane.vue`, `DbHeidiModals.vue`).
  - Menambahkan aksi `Test Config` pada `WorkspaceServiceActionMenu.vue` dan `WorkspaceServicesTab.vue` khusus untuk unit layanan web server (`nginx`, `apache2`, `httpd`, `lsws`, `lshttpd`, `openlitespeed`).

### AI Incident & Infrastructure Advisor (V1)

- **Konsep & Batasan Keamanan (*Read-Only Evidence-Grounded Advisor*):**
  - AI berjalan 100% terpusat di `pantau-server` (`server/services/ai_advisor_service.py` & `server/services/ai_context_service.py`) tanpa mengubah `agent/agent_pantau.py` dan tanpa jalur eksekusi perintah apa pun ke host target.
  - Kunci API penyedia AI dienkripsi simetris (Fernet berbasis `settings.effective_secret_key`) di tabel `system_settings` (`ai_advisor_config`) dan disamarkan pada respons API `GET`.
  - Seluruh payload konteks disaring (`redact_secrets`) dari token, kata sandi, private key, serta identitas `master-admin`, dibungkus pagar isolasi `<TELEMETRY_DATA>` (*anti prompt-injection*), dan dipilah berdasarkan jenis insiden (`problem.key`) agar hemat token.
- **Backend API & Skema (`server/schemas/ai_advisor.py`, `server/routers/settings.py`, `server/routers/problems.py`):**
  - `GET /api/settings/ai-advisor/status` (status kesiapan AI bagi UI), `GET/POST /api/settings/ai-advisor` & `POST /api/settings/ai-advisor/test` (khusus Master Admin; mendukung `gemini`, `openai_compatible`, dan `ollama`).
  - `POST /api/problems/{pid}/ai-analyze` (mengembalikan JSON terstruktur: `summary`, `root_causes[]`, `impacts[]`, `solutions[]` berurutan, dengan cache TTL 10 menit & rate limit per user) serta `POST /api/problems/{pid}/ai-ask` (tanya jawab lanjutan berbasis konteks insiden).
- **Antarmuka Frontend (`MasterControlAiAdvisorCard.vue`, `ProblemAiAnalysisPanel.vue`):**
  - Pengaturan penyedia AI terintegrasi di `MasterControlSection.vue`, dan tombol `Analyze with AI` + panel hasil terstruktur + tanya jawab lanjutan terintegrasi di `ProblemDetailModal.vue` (`<= 250` baris per berkas `.vue`).

### Agen Go (`agent-go/`) & One-Line Installer (`/install`)

- **Arsitektur `agent-go/` (Single Static Binary):**
  - Implementasi ulang `pantau-agent` dalam bahasa Go (`cmd/pantau-agent/main.go` + paket modular di `internal/`: `config`, `httpclient`, `services`, `sysinfo`, `packages`, `accounts`, `security`, `fim`, `report`, `commands`, `logs`, `filemgr`, `interactive`) dengan kompatibilitas penuh terhadap seluruh payload dan worker `pantau-server`.
  - Mendukung eksekusi non-root (via `/usr/local/sbin/pantau-*` + `sudo`) maupun fallback native root secara langsung pada host Linux minimal tanpa `sudo` atau wrapper Python (termasuk `APT_*` JSON envelope, `USER_ACTIVITY`, `storage_triage`, operasi berkas lengkap, indikator `busy` PTY via `TIOCGPGRP`, dan OTA binary self-update).
- **Distribusi & One-Line Installer (`GET /install`, `GET /api/agent/binary`, `GET /api/agent/binary/sha256`):**
  - `server/routers/api_agent.py` & `server/services/agent_dispatch_service.py` melayani skrip instalasi satu baris (`curl -fsSL <server>/install | sudo bash -s -- --key <API_KEY>`), verifikasi SHA-256 otomatis, pembuatan user `pantau`/`root` adaptif, dan konfigurasi `agent_pantau.service`.
  - `AddHostModal.vue` dan `EditHostModal.vue` menampilkan perintah instalasi satu baris siap salin (*Copy*).
- **Peredam Insiden Host Baru & `APT_UPGRADE` (`server/services/problem_service.py`):**
  - Host yang baru didaftarkan (`last_seen IS NULL`) tidak memicu insiden `agent_stale` sebelum agen terhubung pertama kali; tugas `APT_UPGRADE`, `APT_DIST_UPGRADE`, dan `APT_FIX` di `log_requests` tercakup ke dalam jendela `restart_grace` agar restart layanan selama pembaruan OS tidak memicu insiden palsu `service_down`.
