# Panduan Aturan, Parameter & Batasan Alur Kerja — Pantau Server

Dokumen referensi tunggal yang merangkum **seluruh aturan, angka default, batas proteksi, dan alur kerja nyata** di Pantau Server (`v0.5.47+`). Seluruh angka dan ketentuan di bawah **berasal langsung dari kode aplikasi yang aktif**, bukan asumsi.

- Untuk instalasi server & agen: lihat [`README.md`](file:///home/bos/pantau-server/README.md).
- Untuk riwayat rilis & arsitektur detail: lihat [`DEVELOPMENT.md`](file:///home/bos/pantau-server/DEVELOPMENT.md).

---

## 1. Peta Halaman & Batas Fungsi (Supaya Tidak Salah Tempat)

| Halaman / Area | Tujuan Utama | Yang **Tidak** Ada di Sini |
|---|---|---|
| **Dashboard** | Pemantauan cepat 24/7 (KPI 3 kartu, daftar insiden aktif, tabel/grid semua host tanpa paginasi). Klik baris host untuk membuka **Server Details**. | Tidak ada tombol ubah/restart/hapus di layar ini. |
| **Incidents** | Pusat penanganan gangguan: **Assets Briefing**, **Early Warnings**, **Active Incidents**, **Resolved Incidents (MTTR)**, serta pengaturan **Thresholds** & **Auto-Fix Policy**. | Tidak ada aksi manajemen akun atau instalasi server. |
| **Asset Inventory** | Daftar lengkap **Servers** (host Linux), **Endpoints** (HTTP/ICMP/TCP), dan **Network Devices** (SNMP). Tambah/edit/hapus aset & unduh laporan SLA. | Tidak ada kontrol proses/service per host (ada di **Server Details**). |
| **Server Details (Host Workspace)** | Pusat inspeksi & kendali penuh 1 host: performa, insiden host, services, ports, processes, firewall, users & SSH, cron & timers, FIM, OS packages, SSL, logs, settings per host, **Web Terminal**, dan **File Manager**. | Tidak mengatur akun pengguna Pantau Server. |
| **Audit Trail** | Riwayat kronologis seluruh tindakan operator & perintah jarak jauh beserta hasil dan filter waktu/host/aktor. | Tidak menampilkan aktivitas internal `master-admin` kepada non-master (disamarkan sebagai `System`). |
| **Settings** | Profil akun sendiri, 2FA TOTP, manajemen akun Operator/Viewer, cakupan aset per operator, Trusted SSH global, dan (khusus Master Admin) **Master Control** (KPI server, **Global Thresholds**, **AI Advisor**, dan **Optimize Database**). | Tidak mengatur *Auto-Fix Policy* (ada di halaman **Incidents**). |

---

## 2. Peran, Hak Akses & Keamanan Akun (RBAC 3-Tier)

| Peran | Hak Utama | Batasan Tegas |
|---|---|---|
| **Master Admin** (`master_admin` / `master-admin`) | Akses penuh ke seluruh aset, seluruh 16 izin, dan tab **Master Control**. | Disembunyikan total dari Operator & Viewer (tabel, hitungan, API membalas `404`, Audit Trail disamarkan sebagai `System`). |
| **Operator** | Mengikuti **16 izin granular** dan daftar aset yang diizinkan (`allowed_server_ids`). | Tidak boleh mengubah izin operator lain, tidak boleh menghapus dirinya sendiri atau Master Admin, tidak boleh reset sandi dirinya sendiri dari daftar user. Jika daftar akses aset kosong (`[]`) atau format rusak, sistem menutup akses (*fail-closed*). |
| **Viewer** | Murni **baca saja** di seluruh halaman & laporan non-sensitif. | Tidak bisa mengubah apa pun, tidak bisa membuka tab `Logs`, tidak bisa memicu analisis AI baru, dan tidak bisa mengedit dirinya sendiri. |

### Daftar 16 Izin Granular Operator
`can_terminal`, `can_file_manager`, `can_services`, `can_processes`, `can_firewall`, `can_users_sys`, `can_cron`, `can_ssl`, `can_server_control`, `can_apt`, `can_ota`, `can_manage_servers`, `can_audit`, `can_manage_users`, `can_manage_viewers`, `can_probing`.

> **Catatan Purge Service:** Menghapus layanan (`purge_service`) mewajibkan **dua izin sekaligus** (`can_services` **dan** `can_apt`), host harus online, dan nama konfirmasi wajib sama persis dengan nama unit.

### Kebijakan Kata Sandi, 2FA & Cakupan Aset
- **Kata Sandi (NIST SP 800-63B):** panjang **`12–128`** karakter, wajib kombinasi huruf besar, huruf kecil, angka, dan karakter spesial, serta diperiksa terhadap daftar blokir kata sandi umum.
- **2FA (RFC 6238 TOTP):** kode 6 digit (berlaku 30 detik), **`8`** *recovery codes* sekali pakai (hash SHA-256), dan token pra-autentikasi berbatas waktu **`300 detik`**.
- **Cakupan Aset (`allowed_server_ids`):** `None`/`null` = akses global semua host; daftar ID `[1, 2]` = hanya host tersebut; `[]` atau JSON rusak = **tertutup total (`0` akses / *fail-closed*)**.

### Step-up Lease (Terminal & File Manager)
- Sebelum membuka **Web Terminal** atau **Remote File Manager**, operator wajib verifikasi ulang sandi akun (+ kode TOTP 2FA bila aktif).
- Sesi terisolasi per pasangan `(pengguna, host)` dan otomatis terkunci kembali saat waktu *lease* habis.

---

## 3. Klasifikasi Aset, Environment & Severity

### 3 Environment (Batas Eskalasi Keparahan)
| Nilai | Nama Environment | Aturan Keparahan |
|---|---|---|
| `tier=1` | **Production (Crucial / Core)** | Eskalasi penuh hingga **`Danger`**. |
| `tier=3` | **Production (Standard / Supporting)** | Host offline dibatasi maksimal **`Critical`** (tidak naik ke `Danger`). |
| `tier=2` | **Non-Production (Staging / Test)** | Seluruh gangguan dibatasi maksimal **`Warning`**. |

### 4 Tingkat Keparahan (Severity)
| Tingkat | Warna | Arti |
|---|---|---|
| **Info** | Biru | Informasi non-ancaman (contoh: pembaruan paket OS tersedia). |
| **Warning** | Kuning | Potensi gangguan atau aset non-produksi bermasalah. |
| **Critical** | Oranye | Layanan inti terganggu/mati, SSH tidak tepercaya, atau host Production Standard offline. |
| **Danger** | Merah | Host Production Crucial offline, disk *read-only*, *kernel panic*, atau pelanggaran berat. |

---

## 4. Ambang Batas Insiden Default & Konektivitas

- **Batas agen dianggap online:** laporan terakhir diterima dalam **`≤ 90 detik`** (`AGENT_ONLINE_SECONDS = 90`).
- **Probe otomatis saat agen diam (`check_server_stale`):** bila agen diam **`≥ 60 detik`**, backend melakukan probe cepat **TCP/22 + ICMP Ping** (maksimal tiap **`30 detik`**) untuk membedakan:
  - **`Agent Down`**: TCP/22 merespons (mesin hidup, agen mati).
  - **`SSH Unreachable`**: hanya ICMP merespons.
  - **`Server Offline`**: keduanya gagal.
- **Anti-flapping hysteresis:** lonjakan CPU, RAM, Swap, dan Disk I/O latency wajib bertahan **`3` snapshot beruntun** sebelum membuka insiden.
- **Ambang batas bawaan (`DEFAULT_THRESHOLDS`, dapat diubah global di *Incidents* atau *Settings → Master Control*, atau per host di *Server Details → Settings*):**

| Metrik | Warning | Critical (`average`) | Danger |
|---|---:|---:|---:|
| **CPU (%)** | `85.0%` | `90.0%` | `95.0%` |
| **RAM (%)** | `85.0%` | `90.0%` | `95.0%` |
| **Disk (%)** | `90.0%` | `92.5%` | `95.0%` |
| **Swap (%)** | `80.0%` | `86.0%` | `92.0%` |
| **Gagal Login SSH** | `5` percobaan | — | `12` percobaan |

---

## 5. Smart Auto-Fix (Pemulihan Otomatis Terbatas)

Smart Auto-Fix bersifat **deterministik (tanpa AI/LLM)** dan bisa diatur mode per kategori: `off`, `suggest` (1 klik), atau `auto` (otomatis).

| Kategori | Mode Bawaan | Batas Default (Rentang Izinkan) |
|---|---|---|
| `service_down` | `auto` | Maks **`2`** restart (`1–5`) dalam **`15`** menit (`5–60`), jeda **`120`** detik (`30–600`). |
| `failed_logins` | `suggest` | Blokir jika gagal **`≥ 10`** (`3–100`), maks **`5`** IP per siklus (`1–10`). |
| `disk_usage` | `suggest` | Jeda per *mount* **`6`** jam (`1–48`). |
| `agent_outdated` | `auto` | Maks **`2`** percobaan OTA per 24 jam (`1–5`). |

### Yang Tidak Pernah Disentuh Auto-Fix
- **Database inti:** `mysql`, `mysqld`, `mariadb`, `postgresql`, `postgres`, `mongod`, `mongodb`.
- **Layanan sistem inti:** `sshd`, `ssh`, `dbus`, `networking`, `networkmanager`, `pantau-server`, `agent_pantau`, `pantau-agent`, `systemd-journald`, `systemd-udevd`, `systemd-logind`, `systemd-networkd`.
- **Kondisi aman:** dilewati saat *Maintenance Mode*, penghentian manual oleh operator, kejadian OOM, atau saat error mengindikasikan kesalahan sintaks konfigurasi / bentrok port.

---

## 6. Batas Proteksi Sistemik (Guardrails)

| Area | Dilarang / Dilindungi |
|---|---|
| **Port Firewall (Blokir/Deny/Reject)** | Port **`22`** (SSH) dan **`SERVER_PORT`** (default **`8400`**), termasuk rentang port yang mencakup keduanya (`lo–hi`). |
| **Proses OS (`kill` / `suspend`)** | PID `≤ 1` dan proses: `sshd`, `ssh`, `agent_pantau`, `agent-pantau`, `pantau-server`, `systemd`, `init`. |
| **Layanan (`stop` / `disable` / `purge`)** | `agent_pantau`, `agent-pantau`, `pantau-agent`, `pantau-server`, `sshd`, `ssh`, `systemd`, `dbus`, `networkmanager`, `networking`, `udev`, `journald`, `polkit`, `getty`, `logind`. |
| **File Manager (Path Sistem)** | `/`, `/root`, `/home`, `/etc`, `/var`, `/usr`, `/bin`, `/sbin`, `/boot`, `/dev`, `/sys`, `/proc`, `/lib`, `/lib64`, `/run` (serta file agen/sudoers `/opt/pantau`, `agent_pantau.service`, `/etc/sudoers.d/pantau-agent`). |
| **Host Proxmox HA (`is_proxmox_ha = 1`)** | Dilarang dimatikan via `Power OFF` (tombol nonaktif + ditolak backend). Penandaan otomatis HA hanya terjadi bila perintah `poweroff_host` sebelumnya berstatus **`success`/`executed`** lalu host hidup kembali `< 5 menit` dengan uptime `< 180 detik`. |
| **Self-Action Suppression** | Aktivitas internal Pantau Server (OTA `update_agent`, `restart_agent`, restart layanan terotorisasi, rebaseline FIM) tidak boleh membuka insiden palsu baru. |

---

## 7. Trusted SSH & Maintenance Mode

- **Trusted SSH Sources:**
  - Cakupan aturan: **`session`** (sekali pakai, otomatis dihapus saat sesi SSH berakhir — tidak pernah menimpa aturan `permanent`), **`temporary`** (berbatas waktu), atau **`permanent`**.
  - Mendukung IP tunggal, CIDR, atau hostname; bisa per host atau global (`server_id = NULL`).
- **Maintenance Mode:**
  - Jenis jadwal: **`once`**, **`daily`**, dan **`weekly`** (mendukung jendela lintas tengah malam, mis. `22:00–04:00`).
  - Cakupan: **`all`**, **`single`**, **`group`**, atau **`multi`**.
  - Jika beberapa jendela bertumpuk, `maintenance_until` mengikuti waktu selesai paling akhir.

---

## 8. Telemetri, Update Agen OTA & Retensi Data

| Parameter | Nilai Aktif |
|---|---|
| **Batas ingest layanan per laporan** | **`500`** layanan (bila terpotong, penandaan `down` massal otomatis dilewati). |
| **Batas ingest jalur FIM per laporan** | **`1.000`** jalur (bila terpotong, penandaan nonaktif otomatis dilewati). |
| **Batas *event* FIM per laporan** | **`100`** event (deduplikasi 65 detik). |
| **Cooldown OTA per host (hash sama)** | **`60 detik`** setelah `success`, **`300 detik`** setelah `failed`. |
| **Timeout perintah OTA `executing`** | **`2 menit`** sejak waktu mulai eksekusi (`COALESCE(executed_at, created_at)`). |
| **Timeout perintah umum `executing`** | **`10 menit`**. |
| **Timeout sesi `SHELL` `executing`** | Idle **`> 2 jam`** dan umur **`> 6 jam`**. |
| **Agregasi `sys_snapshots_hourly`** | Maks **`168 jam`** per siklus retensi, beserta pengisian `disk_max_pct`. |
| **Fallback laporan SLA ke data mentah** | Maks **`2 jam`** terakhir (mencegah pemindaian jutaan baris). |
| **Kotak pesan operator** | Retensi **`30 hari`**, maks **`150`** pesan aktif terlihat. |

### Masa Simpan Data Otomatis (`run_retention_prune`)
| Tabel | Masa Simpan |
|---|---:|
| `login_attempts` | `1 hari` |
| `metrics` (layanan) | `7 hari` |
| `resolved_problems` (auto/cepat) | `7 hari` (ignore `permanent`/belum kedaluwarsa tetap dilindungi) |
| `sys_snapshots` (mentah) | `14 hari` |
| `resolved_problems` (lainnya) | `30 hari` |
| `log_requests` | `30 hari` |
| `probe_logs` | `30 hari` |
| `network_metrics` (`recorded_at`) | `30 hari` |
| `fim_events` | `90 hari` |
| `commands` | `180 hari` |
| `audit_logs` | `365 hari` |

---

## 9. Standar Tombol, Tooltip, Dropdown, Modal & Paginasi

### 9.1 Tipologi 4-Tier Tombol (Resmi dari `AGENTS.md`)
| Tier | Format Wajib | Kapan Dipakai & Contoh |
|---|---|---|
| **Tier 1** | **Ikon SVG + Tooltip + `aria-label`** | Aksi universal (*minimize*, *maximize/restore*, *close*, *clear screen*, *refresh*, *chevrons*, *download*). **Tidak valid** membiarkan tombol apa pun tanpa `title` dan `aria-label` yang jelas. |
| **Tier 2** | **Ikon + Label** | Tab navigasi & kontrol domain: `Maintenance Mode`, `Performance`, `Services & Ports`, `Terminal`, `File Manager`. |
| **Tier 3** | **Ikon Saja + Tooltip** | Aksi baris tabel padat berukuran baku **`26×26px`** (`border-radius: 4px`, ikon SVG `13–14px`), **atau** dropdown `Actions ▾` (`height: 24px`, `min-width: 58px`, `z-index: 9999`). |
| **Tier 4** | **Ikon + Label + Tooltip Konsekuensi** | Aksi kritis sistemik yang berdampak besar: `Update OS`, `Upgrade OS`, `Reboot`, `Power OFF`. |

### 9.2 Keseragaman Aksi Baris Tabel (Resmi dari `GEMINI.md`)
- Tabel dengan **`> 2` jenis aksi** → **wajib seragam memakai dropdown `Actions ▾`** (`height: 24px`, `min-width: 58px`, `z-index: 9999`).
- Tabel dengan **`1–2` jenis aksi** → **wajib memakai tombol inline `26×26px`**.
- Peran **Viewer** → hanya ikon lihat `26×26px`.
- **Dilarang mencampur** tombol inline dan dropdown dalam satu tabel.
- Header kolom wajib **Title Case** (`Actions`, `Triggered At`, `Incident Description`, `Severity`, `Duration`, `Solution`).

### 9.3 Status Nonaktif (*Disabled*) & Tooltip (Wajib Informatif)
- **Tombol nonaktif:** wajib `opacity: 0.38`, `cursor: not-allowed`, klik diblokir, dan `title="..."` berisi **alasan spesifik** mengapa tombol tidak bisa ditekan.
- **Aturan Tooltip — Dilarang Cuma Mengulang Label:**
  - ❌ **Salah (temuan nyata di `frontend/src/i18n/en.js:526-532`):**
    - `tooltip_terminal_btn: 'Web Terminal'`
    - `tooltip_fm_btn: 'File Manager'`
    - `tooltip_maint_btn: 'Maintenance Mode'`
    - `tooltip_reboot_btn: 'Reboot host'`
    - `tooltip_poweroff_btn: 'Power off host'`
  - ✅ **Benar:** jelaskan **aksi + dampak/konsekuensi**, contoh:
    - `"Open an interactive root/operator shell session (requires password/2FA re-auth)."`
    - `"Enable Maintenance Mode to mute new alerts on this host and its linked endpoints."`
    - `"Restart the host operating system (~4s delay). Active SSH and service sessions will disconnect briefly."`
    - `"Power OFF blocked: this host is protected by Proxmox HA."`

> **Temuan penyimpangan nyata saat ini (belum diubah, menunggu persetujuan):**
> 1. `WorkspaceCommandDeck.vue` merender tombol **Tier 2** (`Terminal`, `File Manager`, `Maintenance Mode`) dan **Tier 4** (`Update OS`, `Upgrade OS`, `Reboot`, `Power OFF`) sebagai ikon `28×28px` tanpa label — **melanggar aturan Tier 2 & Tier 4 di `AGENTS.md`**.
> 2. 5 tooltip di `frontend/src/i18n/en.js:526-532` masih sekadar mengulang nama tombol tanpa menjelaskan konsekuensi/dampak.

### 9.4 Dropdown, Modal, Paginasi & Bahasa
- **Dropdown wajib `NocSelect.vue`:** dilarang memakai `<select>` bawaan browser di seluruh komponen Vue (ditegakkan otomatis oleh `tools/quality_gate.py`).
- **Paginasi tabel sekunder:** disembunyikan otomatis jika jumlah baris `≤ 10` (dilarang `alwaysShow: true`). Dashboard utama tanpa paginasi.
- **Proteksi modal:** seluruh modal (kecuali modal login) **tidak tertutup** saat klik area luar; hanya via tombol **Close** atau **`Esc`**. Saat dropdown `NocSelect` terbuka, `Esc` menutup dropdown dulu sebelum modal induk.
- **Ikon:** wajib vektor SVG tipis (dilarang emoji).
- **Bahasa UI & API:** Bahasa Inggris baku NOC/sysadmin; dilarang kata `fleet`/`armada` (gunakan `Assets`/`Host`).

---

## 10. Pemeriksaan Wajib Sebelum Setiap Rilis (`tools/quality_gate.py`)

Setiap perubahan kode aplikasi wajib lulus seluruh gerbang ini sebelum dirilis via `tools/sop_release.py`:
1. `compileall -q server` (sintaksis Python).
2. `go test -count=1 ./...` & `CGO_ENABLED=0 go build` (agen Go statis).
3. `npm run typecheck --prefix frontend` (`vue-tsc`) & `npm test --prefix frontend` (`vitest`).
4. `tools/quality_gate.py`: kebersihan teks/leksikon, **nol `<select>` bawaan browser**, seluruh tes regresi bug historis.
5. `npm run build --prefix frontend` (build produksi).
6. Restart `pantau-server.service` dan verifikasi SQL bahwa seluruh aset online melapor pada versi terbaru dalam `≤ 60 detik`.
