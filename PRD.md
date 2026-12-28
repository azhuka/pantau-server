# Product Requirements Document (PRD): Platform Kendali NOC/SOC (Tahap 0 / *Greenfield*)

## 1. Visi, Tujuan & Target Keberhasilan

### Ketentuan
1. Bangun platform *self-hosted* **NOC/SOC Control Plane** untuk memantau, menyelidiki, dan mengendalikan infrastruktur Linux multi-node, endpoint jaringan/web, serta perangkat SNMP dari satu konsol terpusat.
2. Terapkan tiga pilar produk:
   - **Kendali di atas pengamatan:** satukan pemantauan metrik fisik dengan aksi mitigasi aman.
   - **Kemandirian *self-hosted*:** server pusat, basis data relasional, dan agen berjalan penuh di infrastruktur sendiri.
   - **Data fisik nyata:** seluruh angka berasal langsung dari kernel Linux (`/proc`, `/sys`, `systemd`, soket jaringan), probe sintetik nyata, atau polling SNMP.
3. Target keberhasilan (KPI):
   - **MTTD (deteksi host/layanan mati):** ≤ 90 detik (laporan telemetri agen tiap 5 detik).
   - **Alarm palsu dari aktivitas internal:** 0 insiden palsu.
   - **Keamanan akses sensitif:** 100% akses Web Terminal dan File Manager melewati *Step-up Lease* (+ 2FA bila aktif) dan tercatat di Audit Trail.
   - **Kemandirian agen:** satu *static binary* tanpa dependensi runtime eksternal, dapat diperbarui otomatis (*Auto-OTA*).

### Pelarangan
- **Dilarang** bergantung pada layanan SaaS pihak ketiga untuk telemetri inti atau penyimpanan data.
- **Dilarang** menampilkan data simulasi, angka fiktif, atau placeholder pada metrik, status, maupun insiden.

---

## 2. Pengguna, Peran (RBAC) & Klasifikasi Aset

### Ketentuan
1. Terapkan **3 peran pengguna (RBAC 3-Tier)**:
   - **`master_admin` (`master-admin`):** akun root aplikasi dengan otoritas penuh atas seluruh aset, seluruh 16 izin, konfigurasi global, dan optimasi DB. Disembunyikan mutlak dari Operator dan Viewer (*Zero-Knowledge*).
   - **`operator`:** akun operasional dengan **16 izin granular** dan cakupan aset spesifik (`allowed_server_ids`; `null` = global, `[]` atau rusak = *fail-closed* / nol akses).
   - **`viewer`:** observasi pasif murni (*read-only*).
2. Daftar **16 izin granular Operator**: `can_terminal`, `can_file_manager`, `can_services`, `can_processes`, `can_firewall`, `can_users_sys`, `can_cron`, `can_ssl`, `can_server_control`, `can_apt`, `can_ota`, `can_manage_servers`, `can_audit`, `can_manage_users`, `can_manage_viewers`, `can_probing`.
3. Terapkan **3 kategori `Assets`**:
   - **`Servers` (Host Linux):** mesin fisik/VM/LXC yang menjalankan agen telemetri.
   - **`Endpoints`:** target HTTP/HTTPS, ICMP Ping, dan TCP Port (mandiri atau tertaut ke suatu Host induk).
   - **`Network Devices`:** router/switch/gateway via SNMP (`v2c` / `v3`).
4. Terapkan **3 tingkat `Environment`** (membatasi eskalasi keparahan insiden):
   - **`Production (Crucial / Core)` (`tier=1`):** eskalasi penuh hingga `Danger`.
   - **`Production (Standard / Supporting)` (`tier=3`):** offline maksimal `Critical`.
   - **`Non-Production (Staging / Test)` (`tier=2`):** seluruh gangguan dibatasi maksimal `Warning`.
5. Terapkan **4 tingkat `Severity`**: `Info` (biru), `Warning` (kuning), `Critical` (oranye), `Danger` (merah).
6. Gunakan kebijakan autentikasi:
   - Akun awal **`master-admin`** dibuat saat bootstrap/instalasi aplikasi (tanpa SSO eksternal).
   - Kata sandi NIST SP 800-63B (12–128 karakter, kombinasi huruf besar/kecil, angka, simbol, cek daftar blokir kata sandi umum).
   - **2FA TOTP RFC 6238** (6 digit / 30 detik) + 8 *recovery codes* sekali pakai (hash SHA-256) **wajib tersedia di sistem**, namun **opsional diaktifkan** per pengguna.
   - *Step-up Lease* terpisah berbatas waktu (`15` / `30` / `60` menit) untuk Web Terminal dan Remote File Manager.
   - *Double-submit* CSRF token pada semua metode mutasi berbasis cookie, ditambah header keamanan (`CSP`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Cache-Control: no-store` untuk `/api/*`).

### Pelarangan
- **Dilarang** menampilkan akun `master-admin` kepada peran lain (*Zero-Knowledge*): sembunyikan dari statistik, tabel pengguna, balas `404 Not Found` saat diakses non-master, dan samarkan sebagai `"System"` di `Audit Log`.
- **Dilarang** mengizinkan `operator` menyentuh akun `master-admin`, mengubah izin sesama operator, atau menghapus/menonaktifkan dirinya sendiri.
- **Dilarang** mengizinkan `viewer` melakukan mutasi apa pun, memicu permintaan AI baru, atau mengedit akun/sandi/2FA miliknya sendiri.
- **Dilarang** menggunakan istilah *fleet* atau *armada* di UI, kode, maupun dokumen — wajib gunakan `Assets` (inventaris/otorisasi) dan `Host` (mesin target).

---

## 3. Narasi Cara Aplikasi Digunakan (Alur Operasional)

### Ketentuan
Rancang alur kerja yang mendukung 7 skenario penggunaan harian berikut dari awal hingga selesai:

1. **Skenario A — Hari Pertama (Setup & Onboarding Host):**
   Administrator memasang server pusat dan DB, login sebagai `master_admin`, mengaktifkan 2FA, lalu mengatur ambang batas default (CPU/RAM/Disk/Swap/SSH), kebijakan *Smart Auto-Fix*, dan (opsional) *AI Advisor*. Operator menambahkan Host lewat **`Add Server`**, menandai Environment serta proteksi `Proxmox HA` bila relevan, menerima **API key sekali-tampil** dan perintah instalasi satu baris. Agen diunduh, diverifikasi SHA-256, berjalan sebagai user non-root dengan wrapper `sudo` terbatas, lalu langsung melapor tiap 5 detik hingga berstatus `UP`. Endpoint dan Network Device ditambahkan di tab masing-masing.
2. **Skenario B — Awal Shift NOC (`Dashboard` Wallboard):**
   Operator membuka `Dashboard` (mendukung *Fullscreen*) yang murni pasif. Ia meninjau 3 kartu KPI (`Total Assets`, `Active Incidents` dengan kotak `Danger`/`Critical`/`Warning`/`Info`/`Ignored`, dan `System Clock`), panel insiden aktif, dan daftar aset (`Table`/`Grid`). Saat ada alarm `Danger`, *Global Danger Banner* muncul di bawah navbar; operator berpindah cepat ke `Incidents` (hotkey `2`).
3. **Skenario C — Insiden Layanan Mati (`service_down`):**
   Saat layanan web mati, agen melapor ≤ 5 detik. Bila *Smart Auto-Fix* dalam mode `auto` dan layanan aman untuk di-restart (bukan DB/unit inti OS), sistem mencoba restart terbatas (maks 2x dalam 15 menit, jeda 120 detik). Bila gagal atau berstatus `config_error`/`port_conflict`, tiket insiden dibuka. Operator membaca detail + bukti `journalctl` + hasil analisis *AI Advisor* (*read-only*), menekan `Acknowledge`, membuka **Host Workspace → Services**, memperbaiki masalah lewat Web Terminal, dan me-restart layanan. Saat pulih, tiket otomatis tertutup dan mencatat **MTTR**.
4. **Skenario D — Insiden Keamanan SOC (SSH Brute Force & Ilegal):**
   Gagal login berulang (jendela geser 15 menit) memicu `Warning` (≥ 5) hingga `Critical` (> 12). Login berhasil pasca-brute-force, login `root` saat `PermitRootLogin=no`, atau login akun terbatas langsung memicu `Danger`. Jika ancaman nyata, operator memutus sesi (`Terminate SSH Session`) dan memblokir IP di tab `Firewall`. Jika sesi resmi operator, ia memilih **`Approve SSH`** (`This Session`, `Temporary`, atau `Permanent`; IP/CIDR/hostname) sehingga insiden otomatis tertutup dan sesi diberi lencana `Trusted`.
5. **Skenario E — Pemeliharaan, Upgrade OS & Akses Bertingkat:**
   Operator mengaktifkan **`Maintenance Mode`** untuk meredam alarm baru pada host dan *linked endpoints*. Ia menjalankan **`Update OS`** lalu **`Upgrade OS`** (log live `xterm.js` tetap berjalan di latar belakang saat diminimalkan). Jika kernel butuh restart (`reboot_required = true`), tombol **`Reboot Host`** muncul. Untuk akses Terminal/File Manager, sistem meminta ulang sandi + 2FA (*Step-up Lease*). Menutup jendela terminal menjaga sesi PTY tetap hidup (*keep-alive*); hanya **`Lock`** yang mencabut lease dan memutus PTY. Saat disk penuh, operator memakai **`Storage Analysis`** untuk melihat berkas terbesar, *deleted open files*, dan memangkas log aman di `/var/log/`.
6. **Skenario F — Integritas Berkas (FIM) & Host Tidak Terjangkau:**
   FIM memantau checksum SHA-256 berkas kritis OS dan mencatat *diff* tepat per file (ukuran, hash, izin, pemilik). Jika agen diam ≥ 60 detik, server pusat melakukan probe cepat **TCP/22 + ICMP Ping** (tiap 30 detik) untuk membedakan **`Agent Down`**, **`SSH Unreachable`**, dan **`Server Offline`**.
7. **Skenario G — Audit, Laporan SLA & Auto-OTA Agen:**
   Auditor/operator berizin memfilter **Audit Trail** berdasarkan operator, aset, aksi, status, dan rentang tanggal lalu mengekspor **CSV**. Laporan SLA & teknis rentang `Today`/`24h`/`7d`/`30d`/`90d` diekspor ke **CSV/PDF**. Saat versi agen baru rilis, server pusat mengantrekan OTA otomatis; agen memverifikasi SHA-256 + ELF, melakukan *atomic rename*, rebaseline FIM, lalu restart dengan jeda aman.

### Pelarangan
- **Dilarang** memutus sesi PTY atau menghentikan task `APT` yang sedang berjalan hanya karena jendela UI ditutup/diminimalkan.
- **Dilarang** memicu insiden palsu akibat pembaruan OTA internal, restart layanan terotorisasi, atau sinkronisasi baseline FIM (*Self-Action Suppression*).

---

## 4. Ruang Lingkup Produk

### Ketentuan (*In-Scope* V1)
- Autentikasi, RBAC 3-peran + 16 izin, TOTP 2FA, CSRF, dan *Step-up Lease*.
- Dasbor makro pasif (3 kartu KPI, insiden aktif, aset `Table`/`Grid`).
- Inventaris Aset: `Servers` (Linux), `Endpoints` (HTTP/HTTPS, ICMP, TCP), `Network Devices` (SNMP v2c/v3).
- Pusat Insiden: 4-severity, 3 Environment, *hysteresis*, probe konektivitas, `Acknowledge`, `Ignore Incident`, *Early Warnings*, *Smart Auto-Fix*, *AI Advisor* (*read-only*).
- Host Workspace mengambang (12 sub-tab: `Performance`, `Incidents`, `Services`, `Ports`, `Tasks`, `Firewall`, `Users & SSH`, `Cron Jobs`, `Integrity/FIM`, `Packages`, `SSL/TLS`, `Logs`).
- Web Terminal PTY (`xterm.js`) & Remote File Manager (*Storage Analysis* + editor file backup `.bak`).
- Trusted SSH Sources, Operator Message Box & Notification Popups, Audit Trail, Settings & Master Control.
- Agen static binary Go dengan *Control WebSocket* persisten dan Auto-OTA SHA-256.
- Ekspor laporan CSV & PDF SLA, serta kustomisasi tema/gaya desain.

### Pelarangan (*Out-of-Scope* V1 — Ditunda ke V2)
- **Dilarang** membangun eksekusi perintah otomatis oleh AI/LLM pada V1 (AI wajib 100% *read-only*).
- **Dilarang** memasukkan agen native Windows/macOS, clustering multi-master server pusat, kanal notifikasi eksternal (Telegram/Slack/Email), atau aplikasi mobile native ke cakupan V1.

---

## 5. Kebutuhan Fungsional per Modul

### 5.1 Autentikasi, Navigasi & Dashboard (`FR-AUTH`, `FR-DASH`)
- **Ketentuan:**
  - Gerbang login wajib (kredensial + langkah 2FA bila aktif).
  - Menu utama berupa **`TopBar`** dengan 5 halaman: **`Dashboard`**, **`Assets`**, **`Incidents`**, **`Audit Log`**, dan **`Settings & Configurations`**.
  - Hotkey navigasi: `1` Dashboard, `2` Assets, `3` Incidents, `4` Audit Log, `5` Settings & Configurations; `Esc` menutup modal paling atas.
  - Tata letak visual detail (proporsi kartu, grafik, warna, dan wireframe tiap halaman) ditetapkan pada dokumen desain terpisah (`DESIGN.md`).
- **Pelarangan:**
  - **Dilarang** mengganti menu utama `TopBar` menjadi `Sidebar` tanpa persetujuan.
  - **Dilarang** menambahkan tombol mutasi atau paginasi di halaman `Dashboard`.
  - **Dilarang** mengaktifkan hotkey angka saat fokus berada di kolom input atau saat layar penuh terbuka.

### 5.2 Inventaris Aset & Pelaporan (`FR-AST`)
- **Ketentuan:**
  - `Servers`: form tambah/edit dengan 3 pilihan Environment, platform override, flag `Proxmox HA`, `Isolated Network`, `Web Terminal`, `Auto-Fix`, dan API key sekali-tampil.
  - `Endpoints`: tata letak *split-pane*, *heartbeat bar*, grafik latensi SVG, *hysteresis* latensi, uji ICMP 3 paket RTT, dan validasi langsung saat simpan.
  - `Network Devices`: SNMP `v2c`/`v3`, CPU/RAM/Uptime, ping gateway ISP (dedup cache 20 detik), `ISP Cap (Mbps)` & penanda `WAN`, *hysteresis* 3 siklus.
  - Laporan CSV & PDF SLA untuk rentang `Today`/`24h`/`7d`/`30d`/`90d`.
- **Pelarangan:**
  - **Dilarang** menampilkan kembali plaintext API key agen setelah pendaftaran awal (kecuali aksi `Regenerate API Key` oleh `master_admin`).
  - **Dilarang** membuka insiden dari satu lonjakan latensi/ping sesaat tanpa melewati ambang *hysteresis*.

### 5.3 Pusat Insiden, Smart Auto-Fix & AI Advisor (`FR-INC`)
- **Ketentuan:**
  - Agen online jika `last_seen ≤ 90s`; probe `TCP/22` + `ICMP` (tiap `30s`) berjalan saat diam `≥ 60s`.
  - Dukung `Acknowledge`, `Ignore Incident` (durasi + alasan wajib), `Cancel Ignore`, *Early Warnings* (dismiss 24h), dan statistik MTTR.
  - *Smart Auto-Fix* deterministik dengan 4 playbook: `service_down` (`auto`, maks 2x/15m, jeda 120s), `failed_logins` (`suggest`, maks 5 IP/siklus + whitelist), `disk_usage` (`suggest`, jeda 6h), `agent_outdated` (`auto`, maks 2x/24h).
  - *AI Advisor* (*read-only*): mendukung Gemini, OpenAI-compatible, dan Ollama; API key terenkripsi Fernet; sanitasi rahasia (`redact_secrets`); pagar `<TELEMETRY_DATA>`; *context hash*; *rate limit* 10 req/menit/user; simpan hasil di DB; refresh otomatis *debounce* 60s untuk *Host Health* dan *Assets Briefing*.
- **Pelarangan:**
  - **Dilarang** menjalankan Auto-Fix pada database stateful (`mysql`/`mysqld`/`mariadb`/`postgresql`/`postgres`/`mongod`/`mongodb`), unit inti OS, host dalam *Maintenance Mode*, penghentian manual operator, kejadian OOM, atau `config_error`/`port_conflict`.
  - **Dilarang** menghambat pembuatan/triase insiden jika penyedia AI gagal atau lambat.
  - **Dilarang** memberi AI jalur eksekusi perintah ke host target atau menyarankan perintah di luar konteks host.

### 5.4 Host Workspace, Terminal & File Manager (`FR-WKS`, `FR-TRM`)
- **Ketentuan:**
  - Jendela mengambang (`Minimize`, `Maximize/Restore`, navigasi `[`/`]`) dengan 12 sub-tab (`Performance`, `Incidents`, `Services`, `Ports`, `Tasks`, `Firewall`, `Users & SSH`, `Cron Jobs`, `Integrity/FIM`, `Packages`, `SSL/TLS`, `Logs`).
  - *Maintenance Mode* (30m / 1h / 4h / 24h / Manual) meredam alarm host dan *linked endpoints*.
  - Web Terminal PTY (`xterm.js`) & Remote File Manager berjalan di atas *Control WebSocket* persisten dengan *Step-up Lease* terpisah.
  - Editor file membuat cadangan `.bak`; `Storage Analysis` menyediakan daftar direktori/berkas terbesar, *deleted open files*, dan *truncate* log aman di `/var/log/`.
- **Pelarangan:**
  - **Dilarang** membolehkan `Power OFF` pada host `is_proxmox_ha = 1` (tolak di UI dan backend).
  - **Dilarang** memblokir port manajemen `22` atau port server pusat (`8400`) melalui aturan firewall.
  - **Dilarang** menghentikan/menghapus PID `≤ 1`, proses/unit inti sistem (`sshd`, `systemd`, `dbus`, `networking`, `networkmanager`, `journald`, `udevd`, `logind`, serta proses server pusat dan agen).
  - **Dilarang** menghapus/memodifikasi direktori akar sistem (`/`, `/etc`, `/var`, `/usr`, `/bin`, `/sbin`, `/boot`, `/dev`, `/sys`, `/proc`, `/lib`, `/run`) maupun direktori konfigurasi/wrapper agen.

### 5.5 Trusted SSH, Message Box, Audit, Settings & Agen Go (`FR-SYS`, `FR-AGT`)
- **Ketentuan:**
  - *Trusted SSH*: cakupan `This Session` (`session_key`), `Temporary` (`4h`/`24h`/`7d`/`30d`), `Permanent`; IP/CIDR/hostname; per-host/global; *upsert* atomik; langsung menutup tiket `ssh_active_session:*` yang cocok.
  - *Severity SSH*: gagal login 15m → `Warning` (≥ 5), `Critical` (> 12); `Danger` untuk brute-force tembus, login `root` saat `PermitRootLogin=no`, atau login akun terbatas.
  - *Message Box*: sinkronisasi *Early Warnings* + `Critical`/`Danger`, pop-up kanan atas (*auto-dismiss* 60s), retensi 30 hari / maks 150 pesan aktif.
  - *Audit Trail*: auto-polling 5s, filter SQL *push-down*, sinkronisasi URL query, ekspor CSV.
  - *Agen Go*: *single static binary* (`CGO_ENABLED=0`), installer `/install` (`amd64`/`arm64`, `systemd`), laporan 5s, command/log worker 1s, WebSocket heartbeat 20s (`backoff 1s–30s`, maks baca 16 MiB), user non-root + wrapper `sudo` terbatas (`!requiretty, !syslog, !pam_session`).
  - *Auto-OTA*: verifikasi SHA-256 + ELF magic/`e_machine`, `fsync` + *atomic rename*, rebaseline FIM, jeda restart ≥ 4s, timeout `executing > 2m`, cooldown per-host hash sama `60s` (`success`) / `300s` (`failed`).
- **Pelarangan:**
  - **Dilarang** membuat duplikasi aturan `Trusted SSH` untuk kombinasi `(server_id, ssh_user, source_ip)` yang sama.
  - **Dilarang** menjalankan agen dengan dependensi runtime eksternal (Python/Node) di host target.
  - **Dilarang** menghapus biner agen lama sebelum biner baru lolos verifikasi SHA-256/ELF dan siap di-rename secara atomik.
  - **Dilarang** memasang cooldown OTA global yang memblokir host lain atau rilis baru.

---

## 6. Standar Non-Fungsional, Ergonomi & Tombol

### 6.1 Performa, Reliabilitas & Retensi Data
- **Ketentuan:**
  - Dirancang untuk skala awal **puluhan aset** (host Linux, endpoint, dan perangkat jaringan) dengan ruang tumbuh ke ratusan tanpa ubah arsitektur dasar.
  - Koneksi DB selalu menggunakan zona waktu `UTC` (`+00:00`) dan transaksi atomik untuk operasi multi-langkah.
  - Batas ingest per laporan agen: maks `500` layanan, `1.000` jalur FIM, `120` port listening, `100` FIM event (dedup `65s`).
  - Agregasi historis per jam (`sys_snapshots_hourly`) berjalan berkala untuk pelaporan jangka panjang.
  - Jadwal retensi otomatis (tiap 1 jam): `login_attempts` `1h` | `metrics` `7d` | `resolved_problems` auto/cepat `7d` | `sys_snapshots` `14d` | `resolved_problems` lain, `log_requests`, `probe_logs`, `network_metrics` `30d` | `fim_events` `90d` | `commands` `180d` | `audit_logs` `365d`.
- **Pelarangan:**
  - **Dilarang** menandai layanan/jalur FIM sebagai hilang (`down`) apabila payload laporan agen terpotong (*truncated*) atau kosong.

### 6.2 Aturan Umum Antarmuka, Dropdown, Paginasi & Modal
- **Ketentuan:**
  - Bahasa default seluruh UI web dan pesan respons adalah **Bahasa Indonesia baku**, dengan tetap mempertahankan istilah teknis komputer/sysadmin standar dunia (CPU, RAM, SSH, DNS, SNMP, UFW, Systemd, Root, Sudo, NVMe, S.M.A.R.T., dll.) dan dukungan *i18n* opsional untuk Bahasa Inggris.
  - Seluruh dropdown menggunakan komponen kustom bertema konsisten.
  - Tabel sekunder menyembunyikan bilah paginasi otomatis apabila baris `≤ 10`.
  - Modal (selain login) ditutup melalui tombol `Close` atau `Esc`.
- **Pelarangan:**
  - **Dilarang** memakai `<select>` bawaan browser, emoji/simbol bergambar non-SVG, atau tombol melayang yang menutupi teks log/tabel.
  - **Dilarang** menutup modal formulir/investigasi secara tidak sengaja ketika area luar (*backdrop*) diklik.

### 6.3 Standar & Katalog Tombol (Desain UI Umum NOC/SOC)

#### Ketentuan
1. **Perbedaan elemen interaktif:**
   - **Menu navigasi utama** (`Dashboard`, `Incidents`, `Assets`, `Audit Trail`, `Settings`) adalah tautan pindah halaman (`<a>`), bukan tombol aksi.
   - **Tab internal** (`Performance`, `Services`, `Ports`, `Servers`, `Endpoints`) adalah kontrol tab (`role="tab"`).
   - **Pemicu dropdown** (`⋮`, menu profil, kotak pesan) dan **item di dalamnya** adalah `<button>` (`aria-haspopup="menu"`, `aria-expanded`).
   - **Metadata baca-saja** (`UP`, jumlah item, nama OS) tampil sebagai teks/titik status biasa.
2. **Keseragaman mutlak dalam satu kelompok tombol:**
   - Satu baris/kelompok tombol wajib seragam: jika memakai **ikon saja**, maka **seluruh** tombol di baris itu (termasuk tombol fitur baru seperti `Maintenance Mode`) wajib **ikon saja + tooltip**. Jika memakai **ikon + label** (mis. `Save Changes` / `Cancel`), maka seluruh tombol di kelompok itu memakai label.
3. **Aksi universal & kritis:**
   - Tombol yang umum dikenali (termasuk `Close`, `Minimize`, `Refresh`, `Copy`, `Download`, `Reboot`, `Power OFF`, dan `Delete`) boleh **ikon SVG saja** selama memiliki `aria-label`, tooltip, dan **modal konfirmasi** untuk aksi kritis/permanen.
   - Bedakan bentuk ikon atau pisahkan posisi `Refresh` vs `Reboot`. Satu ikon selalu berarti satu fungsi di seluruh aplikasi.
4. **Kolom `Actions` pada tabel padat:**
   - **1–2 jenis aksi:** tampilkan langsung sebagai tombol ikon inline `26×26px` berdampingan.
   - **> 2 jenis aksi:** gabungkan ke dalam satu tombol pemicu dropdown ikon **`⋮`** (`26×26px`, `aria-haspopup="menu"`).
   - Peran `viewer` hanya menampilkan 1 ikon lihat (`26×26px`).
5. **Format Tooltip (ringkas teknis):**
   - Muncul saat `hover` maupun fokus keyboard dengan format **`<Nama Aksi> (<konteks teknis/efek/shortcut>)`**.
   - Contoh: `Web Terminal (step-up auth)`, `Remote File Manager (step-up auth)`, `Update OS package index (apt update)`, `Reboot host (disconnects sessions)`, `Maintenance Mode (suppress alerts)`.
   - Untuk tombol **nonaktif (*disabled*)**, tooltip cukup menyebut **alasan spesifik** (mis. `Proxmox HA protected` atau `Requires can_services`).
6. **Hierarki warna, 6 status wajib & aksesibilitas (WCAG 2.2 AA):**
   - **Hierarki:** *Primary* (solid aksen, maks 1 per layar/modal), *Secondary* (outlined/netral), *Ghost/Tertiary* (ringan/ikon saja), *Danger* (merah, khusus aksi berdampak tinggi/permanen).
   - **6 status wajib:** `Default`, `Hover`, `Focus-visible`, `Active/Pressed`, `Loading/Busy` (terkunci sementara + `aria-busy="true"` cegah klik ganda), dan `Disabled` (`opacity: 0.38–0.45`, `cursor: not-allowed`, klik diblokir, tooltip alasan).
   - **Target klik & kontras:** minimal `24×24px` (desktop padat, standar `26×26px`), minimal `44×44px` (sentuh), jarak `4–8px`, kontras teks ≥ `4.5:1` dan ikon/border ≥ `3:1`.
   - **Konfirmasi spesifik:** sebut target persis (mis. `Delete host web-01?` dengan tombol `Delete Host`).
7. **Katalog tombol & tooltip baku (Bahasa Indonesia baku + istilah teknis standar):**

| Kelompok | Tombol | Format (ikuti keseragaman grup) | Tooltip Baku |
| :--- | :--- | :--- | :--- |
| **Kontrol Jendela & Modal** | Perkecil / Perbesar / Pulihkan | Ikon saja | `Perkecil (tetap berjalan)` / `Perbesar` / `Pulihkan ukuran` |
| | Layar Penuh / Tutup | Ikon saja | `Layar penuh (Esc keluar)` / `Tutup (Esc)` |
| | Bersihkan Layar / Salin | Ikon saja | `Bersihkan layar terminal` / `Salin ke papan klip` |
| **Navigasi & Filter** | Segarkan | Ikon saja | `Segarkan data` |
| | Reset / Kolom / Sebelumnya / Berikutnya | Sesuai grup | `Reset filter aktif` / `Atur kolom tabel` / `Halaman sebelumnya` / `Halaman berikutnya` |
| | Tabel / Grid / Padat / Standar / Riwayat Penuh | Sesuai grup | `Tampilan tabel` / `Tampilan grid` / `Kerapatan padat` / `Kerapatan standar` / `Buka halaman Insiden` |
| **Panel Kontrol Host** | Terminal / File Manager | Ikon saja (sesuai grup) | `Terminal Web (verifikasi ulang)` / `Manajer Berkas (verifikasi ulang)` |
| | Mode Pemeliharaan | Ikon saja (sesuai grup) | `Mode Pemeliharaan (redam peringatan)` |
| | Update OS / Upgrade OS | Ikon saja (sesuai grup) | `Perbarui indeks paket OS (apt update)` / `Tingkatkan paket OS (apt upgrade)` |
| | Reboot / Power OFF | Ikon saja *(konfirmasi)* | `Mulai ulang host (memutus sesi)` / `Matikan host (hentikan OS)` |
| **Baris Operasional Host** | Jalankan / Hentikan / Restart / Muat Ulang / Aktifkan / Nonaktifkan | `26×26px` / `⋮` | `Jalankan layanan` / `Hentikan layanan` / `Mulai ulang layanan` / `Muat ulang konfigurasi` / `Aktifkan saat boot` / `Nonaktifkan saat boot` |
| | Log Layanan / Blokir-Buka Port / Blokir-Buka IP | `26×26px` / `⋮` | `Lihat log journalctl` / `Blokir port (UFW)` / `Blokir IP (aturan DROP)` |
| | Hentikan PID / Putus Sesi SSH | `26×26px` *(konfirmasi)* | `Hentikan proses (SIGTERM / SIGKILL)` / `Putus sesi SSH (hentikan PTY)` |
| | Jalankan Sekarang / Pindai Sekarang / Perbarui Baseline / Analisis Storage | Sesuai grup | `Jalankan jadwal sekarang` / `Pindai berkas FIM sekarang` / `Terima baseline SHA-256 saat ini` / `Analisis pemakaian disk` |
| **Sesi Aman (*Step-up Lease*)** | Buka Kunci / Kunci | Sesuai grup | `Buka kunci sesi (sandi + 2FA)` / `Kunci sesi (cabut akses & putus PTY)` |
| **Triase Insiden** | Akui / Abaikan / Batal Abaikan / Tutup Peringatan | Sesuai grup | `Akui insiden` / `Abaikan insiden sementara` / `Aktifkan kembali pantauan insiden` / `Sembunyikan peringatan (24 jam)` |
| | Jalankan Auto-Fix / Analisis AI / Tanya AI | Sesuai grup | `Jalankan playbook Auto-Fix` / `Analisis AI (baca-saja)` / `Tanya AI soal insiden ini` |
| **Kelola Aset, Laporan & Sistem** | Tambah Server / Endpoint / Perangkat / Pengguna | Sesuai grup | `Tambah host Linux` / `Tambah target probe` / `Tambah perangkat SNMP` / `Tambah akun pengguna` |
| | Ubah / Hapus | `26×26px` / `⋮` / ikon saja | `Ubah <entitas>` / `Hapus <entitas> (permanen)` |
| | Uji Koneksi / Uji SNMP / Jeda / Lanjutkan | Sesuai grup / `26×26px` | `Uji keterjangkauan endpoint` / `Uji koneksi SNMP` / `Jeda pemantauan` / `Lanjutkan pemantauan` |
| | Simpan / Batal / Unduh / Ekspor CSV / PDF | Label / ikon saja | `Simpan perubahan` / `Batal (Esc)` / `Unduh laporan` / `Ekspor CSV` / `Ekspor PDF` |
| | Optimalkan Database / Keluar Semua Sesi / Masuk / Keluar | Sesuai grup | `Jalankan optimasi tabel database` / `Cabut semua sesi aktif` / `Masuk ke sistem` / `Akhiri sesi saat ini` |

### Pelarangan
- **Dilarang** mencampur tombol ikon saja dan tombol berlabel dalam satu baris/kelompok tombol yang sama (termasuk saat menambahkan fitur baru).
- **Dilarang** mencampur tombol inline `26×26px` dan dropdown `⋮` dalam satu tabel.
- **Dilarang** menggunakan `<div>`/`<span>` sebagai tombol atau memberi border/kotak menyerupai tombol pada teks status baca-saja.
- **Dilarang** menulis tooltip panjang yang menggurui, memakai label ambigu (`OK`, `Yes`), atau membiarkan tombol ikon saja tanpa `aria-label`.
- **Dilarang** menampilkan aksi berbahaya tanpa modal konfirmasi yang menyebut target spesifik.

---

## 7. Arsitektur Teknis (Mulai dari Tahap 0)

### Ketentuan
| Lapisan | Teknologi | Tanggung Jawab |
| :--- | :--- | :--- |
| **Backend API** | **Go** (HTTP/WebSocket server + driver PostgreSQL) | Transport HTTP/WebSocket, logika domain, triase insiden, penjadwal probe/SNMP, Auto-OTA |
| **Database** | **PostgreSQL** (`UTC`, transaksi atomik) | Penyimpanan relasional aset, telemetri, insiden, perintah, FIM, pesan, dan `Audit Log` |
| **Frontend SPA** | **Vue 3 + TypeScript + Vite + Tailwind CSS** | Komponen modular per domain (`dashboard/`, `assets/`, `incidents/`, `audit/`, `settings/`, `common/`) |
| **Agen Klien** | **Go** (*static binary*, `CGO_ENABLED=0`) | Kolektor telemetri 5s, worker command/log 1s, *Control WebSocket* PTY & file manager, Auto-OTA |

### Pelarangan
- **Dilarang** menaruh kueri kompleks atau logika bisnis di `routers/`.
- **Dilarang** mengakses relasi *lazy-loaded* SQLAlchemy setelah sesi DB ditutup.
- **Dilarang** memakai SQLite sebagai pengganti MySQL/MariaDB untuk produksi maupun pengujian utama.

---

## 8. Peta Jalan Pembangunan (Tahap 0 → V1.0)

### Ketentuan
| Fase | Fokus Utama | Bukti Lulus (*Gate*) |
| :--- | :--- | :--- |
| **Fase 1: Fondasi & Keamanan** | Skema InnoDB, auth, RBAC 3-peran + 16 izin, 2FA TOTP, CSRF, *Zero-Knowledge*, Audit Trail | Uji unit auth/RBAC lulus; akses tanpa izin ditolak |
| **Fase 2: Agen Go & Telemetri** | Biner statis agen, installer `/install`, laporan 5s, Dashboard pasif & Inventaris `Servers` | Host Linux nyata melapor ≤ 5s dengan metrik akurat |
| **Fase 3: Triase Insiden & Pesan** | 4-severity + 3 Environment, *hysteresis*, probe TCP/22+ICMP, `Acknowledge`/`Ignore`, Message Box | Simulasi gangguan membuka & menutup insiden otomatis |
| **Fase 4: Kontrol Host & Akses** | Workspace 12 tab, *Control WebSocket*, Terminal PTY & File Manager (*Step-up Lease*), *Maintenance Mode*, guardrail Proxmox HA | Terminal *keep-alive* berjalan; `Power OFF` Proxmox HA ditolak UI & API |
| **Fase 5: Jaringan, Otomasi & AI** | Endpoints (HTTP/ICMP/TCP), SNMP Devices, Trusted SSH, Smart Auto-Fix, AI Advisor (*read-only*), Auto-OTA SHA-256 | OTA sukses tanpa insiden palsu; kegagalan AI tidak menghambat triase |
| **Fase 6: Hardening & Rilis V1.0** | Retensi otomatis, laporan CSV/PDF SLA, tema UI, *quality gate*, uji E2E & dokumentasi | 100% tes lulus; seluruh aset melapor stabil pada versi rilis |

### Pelarangan
- **Dilarang** melompat ke fase berikutnya sebelum bukti lulus fase sebelumnya terverifikasi oleh output uji/runtime nyata.

---

## 9. Daftar Larangan Keras (Global Checklist untuk AI)

Daftar ringkas untuk dicek ulang sebelum setiap perubahan kode maupun rilis:
1. **Dilarang** membuat data dummy, stub/placeholder, *workaround* sementara, atau menyembunyikan error secara diam-diam.
2. **Dilarang** mencetak, menyimpan, atau meng-commit kredensial, token, atau API key.
3. **Dilarang** membocorkan keberadaan `master_admin` kepada non-master.
4. **Dilarang** mengizinkan `Power OFF` pada host `is_proxmox_ha = 1` atau mematikan DB/unit inti OS lewat Auto-Fix.
5. **Dilarang** memberi AI Advisor kemampuan eksekusi perintah ke server target.
6. **Dilarang** mencampur tombol ikon saja dengan tombol berlabel dalam satu baris/kelompok, atau mencampur tombol inline `26×26px` dengan `⋮` dalam satu tabel.
7. **Dilarang** menambahkan UI/fitur di luar ruang lingkup yang diminta atau belum berfungsi penuh.
8. **Dilarang** menyatakan selesai tanpa bukti hasil pemeriksaan sintaksis, unit test, build frontend, dan verifikasi runtime nyata.

---

## 10. Keputusan Awal Terkunci
1. **Autentikasi:** akun lokal dengan bootstrap `master-admin` + **2FA TOTP** wajib tersedia (opsional diaktifkan per pengguna), tanpa SSO pada V1.
2. **Skala Awal:** dirancang untuk **puluhan aset** (host Linux, endpoint, perangkat jaringan).
3. **AI Advisor:** termasuk dalam V1 (*read-only*, mendukung penyedia lokal maupun API cloud dengan API key terenkripsi).
4. **Notifikasi Eksternal (Telegram / Slack / Email):** ditunda ke **V2** agar V1 tetap fokus dan cepat selesai (notifikasi dalam aplikasi sudah tercakup lewat kotak pesan & pop-up).
5. **Bahasa UI:** seragam **Bahasa Indonesia baku** dengan istilah teknis standar dunia (`CPU`, `RAM`, `SSH`, `APT`, `PTY`, `UFW`, `SNMP`, `SHA-256`, `IP`).
