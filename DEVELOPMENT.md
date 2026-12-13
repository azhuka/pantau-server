# Panduan Arsitektur, Filosofi & Arah Pembangunan: Pantau Server

Berkas ini adalah **Manifes Rekayasa, Rujukan Arsitektur Utama, dan Peta Jalan Pembangunan Permanen** untuk proyek pembangunan ulang **Pantau Server** (`/home/bos/pantau-server`). Dokumen ini mencatat secara menyeluruh definisi, filosofi, fungsi, konsep dasar, dan arah evolusi sistem agar selalu menjadi kompas bagi seluruh pengembang dan arsitek perangkat lunak yang berkontribusi pada proyek ini.

> [!NOTE]
> Berkas ini berbeda fungsi dengan `README.md` (yang ditujukan bagi pengguna akhir/sysadmin) dan berkas aturan agen (`GEMINI.md` / `AGENTS.md` yang berfungsi sebagai tata kelola kendali asisten AI). Berkas ini adalah **buku putih arsitektur perangkat lunak (*software architecture whitepaper*)**.

---

## 1. Definisi, Identitas & Hakikat Sistem (System Essence)

### 1.1 Definisi
**Pantau Server** adalah platform pusat kendali operasional NOC (*Network Operations Center Control Plane*) generasi baru yang bertugas mengawal ketersediaan, performa, dan keamanan armada server Linux multi-node mandiri secara *real-time* dengan akurasi fisik tingkat kernel (*kernel-grade precision*).

### 1.2 Filosofi Dasar Rekayasa
1. **Pengendalian di Atas Sekadar Pengamatan (*Control Over Mere Monitoring*):** Pantau Server bukan sekadar penampil grafik metrik statis, melainkan stasiun kerja taktis tempat operator dapat melakukan investigasi mendalam dan mengambil tindakan mitigasi instan (menghentikan proses anomali, me-restart unit layanan bermasalah, memutus sesi penyusupan SSH) langsung dari antarmuka sentral.
2. **Kemandirian Tanpa Vendor Lock-In (*Self-Hosted Independence*):** Menolak ketergantungan pada layanan cloud berbayar atau SaaS pihak ketiga. Seluruh telemetri, basis data, dan kendali berada 100% di bawah kedaulatan infrastruktur pengguna sendiri.
3. **Kejujuran Data Mutlak (*Absolute Data Integrity — Zero-Fake Data*):** Sistem hanya menampilkan dan menyimpan fakta fisik yang diukur langsung dari kernel Linux (`/proc`, `/sys`, socket, systemd). Tidak ada tebak-tebakan, manipulasi visual semu, atau data buatan yang menyesatkan operator.
4. **Kesederhanaan Murni & Anti-Monolit (*Simplicity First & Anti-Monolith*):** Setiap modul perangkat lunak memiliki satu tanggung jawab yang jelas (*Single Responsibility Principle*). Mengharamkan penumpukan belasan ribu baris kode campuran HTML/JS/CSS ke dalam satu berkas raksasa.

### 1.3 Standar Perancangan & Batasan Arsitektur
- **Kematangan Workflow & UX Baku:** Konsep dasar, hierarki fitur, alur kerja operasional (*workflow*), dan pengalaman pengguna (*UX*) Pantau Server berakar pada standar operasional NOC mandiri yang dirancang matang, presisi, dan tangguh untuk pengawasan infrastruktur multi-node.
- **Standar Arsitektur Modular:** Memisahkan secara mutlak antara antarmuka visual (Vue 3 SPA, komponen terisolasi `<250` baris, Tailwind CSS v4, xterm.js) dan backend kontrol (FastAPI, SQLAlchemy, MariaDB/MySQL `pantau_db`).
- **Kompas Rekayasa Mutlak:** Seluruh rancangan modul dan alur interaksi operator wajib mengedepankan kepadatan data (*NOC Data Density*), kecepatan respons, stabilitas jangka panjang 24/7/365, dan kejujuran data fisik tanpa memperkenalkan abstraksi spekulatif atau alur kerja buatan yang tidak perlu.

---

## 2. Prinsip Arsitektur: Fondasi Clean Architecture & Pemisahan Tanggung Jawab

Pantau Server dirancang dari nol (*from first principles*) dengan standar rekayasa perangkat lunak kelas industri untuk menyelesaikan tantangan operasional NOC modern:
* **Anti-Monolitik Spaghetti:** Memisahkan secara tegas antara antarmuka visual (Vue 3 SPA komponen kecil <250 baris), pengontrol API (FastAPI Routers tipis), logika evaluasi telemetri (Domain Services murni), dan persistensi data (SQLAlchemy Repositories). Mengharamkan penumpukan kode campuran HTML, CSS, dan skrip ke dalam berkas monolitik raksasa.
* **Ergonomi Tanpa Disrupsi (*Zero-Disruption Navigation*):** Menolak keras pola navigasi halaman penuh (*full page reload*) saat memeriksa rincian host. Navigasi halaman penuh memutus sesi Web Terminal aktif, menghilangkan posisi scroll armada, dan membuang waktu investigasi operator.
* **Integritas Skema & Normalisasi Data:** Basis data menggunakan skema relasional InnoDB yang ternormalisasi secara ketat. Dilarang menyimpan telemetri penting ke dalam kolom JSON mentah tak berstruktur yang rentan korupsi dan tidak dapat diindeks.

---

## 3. Paradigma Inti Antarmuka & Interaksi NOC (Core Interaction Paradigm)

Sistem antarmuka Pantau Server mengadopsi standar kontrol taktis mutakhir:

### A. Jendela Kerja Mengambang (*Floating Workspace Modal*)
* **Inspeksi Mikro Tanpa Kehilangan Konteks Makro:** Jendela taktis interaktif berdimensi luas (`85vw x 85vh`) yang terbuka mengambang di atas dasbor armada tanpa berpindah halaman atau memutus koneksi terminal.
* **Host Switcher Terintegrasi:** Berpindah antar server secara langsung dari bilah atas modal menggunakan pintasan keyboard `[` dan `]` atau pencarian cepat, menghemat waktu triase insiden.
* **Workspace Shelf (Bilah Rak Bawah):** Kemampuan meminimalkan jendela kerja ke rak bawah layar saat memantau dasbor dan membukanya kembali seketika tanpa kehilangan status tab aktif atau posisi scroll.
* **Zero-Flicker Reactive Rendering:** Pembaruan data terjadi di memori Virtual DOM tanpa kedipan visual yang mengganggu mata saat telemetri masuk setiap 3–5 detik.

### B. Dasbor Triase Murni Pasif
* **Observasi Situasional 24/7/365:** Dasbor dikhususkan sebagai layar pemantauan makro, menampilkan banner KPI 3-kartu asimetris (Total Servers, Active Incidents 5-strip Zabbix, Jam Presisi Sistem) dan tabel insiden pasif. Dilarang keras menambahkan tombol aksi aktif atau mutasi di halaman dasbor.
* **Kesetaraan Wewenang Operasional (*RBAC Parity*):** Operator berakses penuh memiliki kesetaraan fungsional dalam melakukan kontrol teknis armada, dengan proteksi mutlak terhadap integritas akun master dan akun diri sendiri.

---

## 4. Arsitektur Perangkat Lunak (Clean Architecture Breakdown)

Sistem dibangun dengan pemisahan lapisan tanggung jawab yang ketat (*Strict Separation of Concerns*):

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PRESENTATION LAYER (Vue 3 SPA)                         │
│  Navbar • DashboardView (Pasif) • FleetTableView • WorkspaceModal • i18n    │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ REST API (JSON) / WebSocket
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                    TRANSPORT LAYER (FastAPI Routers)                        │
│          routers/servers.py • routers/problems.py • routers/auth.py         │
│          (Hanya memvalidasi request/response via Pydantic Schemas)          │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ DTOs / Business Calls
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                    BUSINESS DOMAIN & SERVICE LAYER                          │
│          services/server_service.py • services/problem_service.py           │
│        (Evaluasi anomali, ambang batas, kalkulasi metrik & orkestrasi)      │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ Session Queries / Commits
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                  DATA PERSISTENCE LAYER (SQLAlchemy 2.0)                    │
│             models/server.py • models/problem.py • Clean Slate DB           │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Lapisan Antarmuka (Frontend - Vue 3 + Tailwind CSS + Vite)
* Dibangun sebagai Single Page Application (SPA) mandiri.
* Ukuran komponen dijaga modular (< 150–250 baris per sub-komponen).
* Desain visual bertema gelap pekat (*Tactical Slate NOC*): Kanvas `#06090f`, Kartu `#0c121e`, Garis tepi tegas `#1f2937`, dan aksen semantik status (*Emerald, Amber, Rose, Cyan*).
* **Standar Keterbacaan 100% Zoom (Anti-Pixel Blindness):**
  - Base font menggunakan Sans-serif modern (`Inter` / system UI) untuk kenyamanan baca jangka panjang.
  - Font Monospace dikhususkan hanya untuk nilai teknis: IP, port, PID, angka telemetri, dan kode status.
  - Dilarang keras menggunakan font mikroskopis (<12px). Seluruh hierarki teks (12px badge/label, 13.5px–14px isi tabel, 15px–16px judul, 24px–30px KPI) terbaca tajam pada skala 100%.

### 4.2 Lapisan Transportasi (Backend - FastAPI)
* Backend murni melayani REST API berotentikasi JWT dan WebSocket, tanpa me-render template HTML di sisi server (*no server-side Jinja rendering*).
* Routers bersifat tipis (*thin controllers*), hanya bertugas memetakan rute HTTP dan memvalidasi kontrak skema input/output.
* Penanganan aset statis dikompilasi ke direktori `frontend/dist/` dan disajikan langsung oleh FastAPI, menghasilkan **arsitektur binary/daemon tunggal** yang mudah dipelihara via `systemd`.

### 4.3 Kebijakan Penyimpanan Data Bersih (*Clean Slate Persistence*)
* Sistem beroperasi dengan skema mandiri yang dibangun bersih dari nol (*clean slate*).
* Basis data menggunakan skema relasional InnoDB yang ternormalisasi secara elegan, di mana relasi antar Server, Snapshot Metrik, Tiket Insiden, dan Log Audit terhubung dengan *foreign keys* yang valid dan integritas referensial yang kuat.

---

## 5. Model Kontrol Akses Berbasis Peran (Role-Based Access Control & Security Policy)

Untuk menegakkan tata kelola keamanan operasional *enterprise*, integritas multi-operator, dan prinsip pemisahan tugas (*segregation of duties*), Pantau Server menerapkan sistem otorisasi dan kontrol akses berbasis peran (*Role-Based Access Control* - RBAC) yang kokoh.

```mermaid
flowchart TD
    subgraph MasterAdmin["1. Master Admin (Root Mutlak)"]
        MA["Otoritas Penuh Seluruh Modul"]
        MA_Audit["Audit Trail Transparan Penuh"]
        MA_Ctrl["Akses Eksklusif Master Control & DB Optimize"]
        MA_Perms["Hak Eksklusif Edit Wewenang Operator"]
    end

    subgraph Operator["2. Operator (Staff Operasional Harian / SRE)"]
        OP["Wewenang Operasional Didelegasikan Granular"]
        OP_Perms["16 Matriks Izin: Terminal, Services, File Manager, dll."]
        OP_Scope["Cakupan Aset: Global atau Terbatas (allowed_server_ids)"]
        OP_Viewer["Dapat Kelola Akun Viewer (Bila Memiliki Izin)"]
    end

    subgraph Viewer["3. Viewer / Guest (Pengawas & Auditor Eksternal)"]
        VW["Akses Observasi Murni (Read-Only)"]
        VW_Block["Blokir Mutlak Seluruh Aksi Mutasi & Kontrol"]
        VW_Managed["Kredensial Dikelola 100% dari Luar (Zero Self-Edit)"]
    end

    MasterAdmin -->|"Delegasikan Izin & Akun"| Operator
    MasterAdmin -->|"Buat & Kelola Akun"| Viewer
    Operator -.->|"Dapat Kelola (Jika can_manage_viewers)"| Viewer

    subgraph Visibilitas & Isolasi Informasi
        OP -. "X BLIND (Zero-Knowledge): Master Admin Tidak Terlihat" .-> MasterAdmin
        VW -. "X ISOLASI TOTAL: Tidak Melihat Akun Lain" .-> MasterAdmin
        VW -. "X ISOLASI TOTAL: Tidak Melihat Akun Lain" .-> Operator
    end
```

### 5.1 Hierarki dan Definisi Tiga Peran (*Role Hierarchy*)

1. **Master Administrator (`master_admin`):**
   - **Kedudukan:** Akun administratif tertinggi dan tunggal dengan wewenang setara *root* sistem.
   - **Otoritas:** Kontrol tak terbatas atas seluruh armada server, web terminal, file manager, eksekusi perintah, konfigurasi sistem, dan manajemen pengguna.
   - **Hak Khusus Eksklusif:**
     - Satu-satunya peran yang memiliki visibilitas atas kartu statistik dan baris akun Master Admin di antarmuka manajemen pengguna.
     - Satu-satunya peran yang berhak mengubah matriks wewenang granular (`permissions`) akun Operator.
     - Akses eksklusif ke modul Master Control (`/api/master-control/*`, inspeksi fragmentasi tabel database InnoDB, dan eksekusi `OPTIMIZE TABLE`).
     - Akses audit trail transparan penuh tanpa penyamaran nama aktor.
   - **Kekebalan Integritas:** Akun Master Admin tidak dapat dihapus, dinonaktifkan (`is_active = 0`), atau diubah perannya melalui antarmuka mana pun.

2. **Operator (`operator`):**
   - **Kedudukan:** Akun staf operasional harian NOC / *Site Reliability Engineer* (SRE).
   - **Konsep Otoritas Sudo Operator (*Sudo-like Authority*):** Mengadopsi prinsip pengguna Linux dalam grup `sudo` (*wheel*), Master Admin mendelegasikan wewenang operasional teknis kepada Operator melalui matriks izin granular. Hal ini memungkinkan pemeliharaan harian armada berjalan penuh tanpa perlu login menggunakan akun Master Admin.
   - **Tata Kelola Pengguna oleh Operator:**
     - Operator yang memiliki izin `can_manage_users` berhak menambah, mengedit profil, me-reset kata sandi, mengunci/membuka, dan menghapus akun sesama Operator dan Viewer.
     - Operator dengan izin `can_manage_viewers` (tanpa `can_manage_users`) hanya berwenang menambah dan mengelola akun berkategori `viewer`.
     - Operator dilarang keras mengedit matriks perizinan (`permissions`) akun operator lain.
   - **Batasan Integritas Diri:** Operator dilarang keras menghapus akun dirinya sendiri, dilarang menonaktifkan akun dirinya sendiri, dan dilarang mengubah perannya sendiri.

3. **Viewer (`viewer`):**
   - **Kedudukan:** Akun pengawas pasif untuk *stakeholder*, manajemen, tim auditor eksternal, atau peninjau teknis.
   - **Akses Observasi Murni (*Pure Read-Only*):** Seluruh formulir kontrol, tombol aksi eksekusi (restart service, kill task, power control, inject key, firewall), terminal, file manager, dan pengaturan sistem disembunyikan di antarmuka dan diblokir tegas di backend.

---

### 5.2 Prinsip *Zero-Knowledge Master Admin* (Stealth & Anti-User Enumeration)

Untuk menjamin keamanan tingkat tinggi dan mengisolasi informasi administratif sensitif dari staf operasional, Pantau Server memberlakukan prinsip *Zero-Knowledge* terhadap akun Master Admin:
1. **Peniadaan Visibilitas di Antarmuka Pengguna:**
   - Kartu counter statistik jumlah akun Master Admin disembunyikan secara otomatis dari pandangan Operator.
   - Baris akun Master Admin disaring keluar (*filtered out*) dari tabel direktori pengguna pada endpoint `GET /api/users` ketika diakses oleh Operator. Operator hanya melihat akun sesama Operator dan Viewer.
2. **Netralitas Respons API (*Anti-User Enumeration*):**
   - Jika Operator atau non-master-admin mencoba memanipulasi ID Master Admin secara sengaja via API/HTTP request (`PUT /api/users/{id}`, `DELETE /api/users/{id}`, atau endpoint 2FA), sistem **wajib merespons netral: `404 Not Found (User not found)`**, bukan `403 Forbidden`. Hal ini mencegah penyerang atau staf melakukan enumerasi keberadaan akun root melalui perbedaan kode status respons.
3. **Penyamaran Jejak pada Audit Trail (`/audit`):**
   - Pada halaman log audit akuntabilitas yang diakses oleh Operator, seluruh catatan aktivitas yang dijalankan oleh Master Admin disamarkan secara otomatis menjadi nama aktor `"Sistem"`.
   - String pencarian atau penyebutan username Master Admin digantikan secara otomatis menjadi `"Sistem"`.
   - Dropdown filter aktor pengguna pada antarmuka audit tidak memuat nama akun Master Admin.

---

### 5.3 Prinsip Isolasi Mutlak Akun Viewer (*Zero Administrative Authority*)

Akun Viewer dirancang sebagai entitas terkelola penuh dari luar (*managed credentials*):
1. **Peniadaan Akses Manajemen Pengguna:** Akun Viewer sama sekali tidak memiliki akses ke halaman atau modal manajemen akun (`/settings`).
2. **Peniadaan Akses Manajemen Profil Diri (*No Self-Edit*):**
   - Viewer tidak memiliki menu profil dan tidak dapat mengubah username sendiri.
   - Viewer **tidak dapat mengubah kata sandi sendiri** melalui antarmuka web.
   - Viewer **tidak dapat mengaktifkan atau menonaktifkan 2FA sendiri**.
   - Seluruh kredensial akun Viewer (pembuatan, perubahan kata sandi, aktivasi/deaktivasi) dikendalikan sepenuhnya dari luar oleh Master Admin atau Operator berwenang.

---

### 5.4 Matriks Perbandingan Otoritas & Kapabilitas Antar Peran

| Dimensi / Aksi | Master Admin (`master_admin`) | Operator Utama (`can_manage_users`) | Operator Terbatas (`can_manage_viewers`) | Viewer (`viewer`) |
|---|---|---|---|---|
| **Visibilitas Akun Master Admin** | **Terlihat Penuh** | **DISILUMANKAN** *(Zero-Knowledge)* | **DISILUMANKAN** *(Zero-Knowledge)* | **DIBLOKIR MUTLAK** |
| **Visibilitas Akun Operator** | **Terlihat Penuh** | **Terlihat** | **Disembunyikan** *(Hanya lihat Viewer)* | **DIBLOKIR MUTLAK** |
| **Visibilitas Akun Viewer** | **Terlihat Penuh** | **Terlihat** | **Terlihat** | **DIBLOKIR MUTLAK** |
| **Kartu Counter Master Admin** | **Tampil** | **Disembunyikan** | **Disembunyikan** | **Disembunyikan** |
| **Ganti Username / Password Sendiri** | **Bisa** *(Wajib current pwd)* | **Bisa** *(Wajib current pwd)* | **Bisa** *(Wajib current pwd)* | **DIBLOKIR MUTLAK** |
| **Kelola 2FA (TOTP) Sendiri** | **Bisa** | **Bisa** | **Bisa** | **DIBLOKIR MUTLAK** |
| **Hapus / Kunci Akun Sendiri** | **DILARANG KERAS** | **DILARANG KERAS** | **DILARANG KERAS** | **DILARANG KERAS** |
| **Tambah Akun Baru** | `operator` & `viewer` | `operator` & `viewer` | Khusus `viewer` saja | **DIBLOKIR** |
| **Promosikan ke `master_admin`** | **DILARANG** *(1 Root)* | **DILARANG KERAS** | **DILARANG KERAS** | **DILARANG KERAS** |
| **Edit Profil Pengguna Lain** | Operator & Viewer | Operator & Viewer | Khusus Viewer | **DIBLOKIR** |
| **Reset Kata Sandi Pengguna Lain** | Operator & Viewer | Operator & Viewer | Khusus Viewer | **DIBLOKIR** |
| **Edit Matriks Wewenang (`permissions`)** | **HAK EKSKLUSIF** | **DILARANG KERAS** | **DILARANG KERAS** | **DIBLOKIR** |
| **Kunci / Buka Pengguna Lain** | Operator & Viewer | Operator & Viewer | Khusus Viewer | **DIBLOKIR** |
| **Hapus Akun Pengguna Lain** | Operator & Viewer | Operator & Viewer | Khusus Viewer | **DIBLOKIR** |
| **Sentuh ID Master Admin** | Akun Sendiri | **404 Not Found** *(Stealth)* | **404 Not Found** *(Stealth)* | **403 Forbidden** |
| **Akses Master Control & DB Optimize** | **YA** | **403 Forbidden** | **403 Forbidden** | **403 Forbidden** |
| **Akses Log Audit Trail (`/audit`)** | Transparan Penuh | Wajib Izin `can_audit` *(Masking)* | **403 Forbidden** | **403 Forbidden** |

---

### 5.5 Matriks 16 Izin Granular Operator & Isolasi Cakupan Aset

Hak operasional teknis akun Operator diatur melalui 16 kunci wewenang terperinci (*granular permissions*):

| Kunci Izin (*Permission Key*) | Label Fungsional | Deskripsi Cakupan Wewenang |
|---|---|---|
| `can_terminal` | Terminal Shell Web | Akses konsol shell PTY (`/bin/bash`) interaktif multi-tab xterm.js ke host. |
| `can_file_manager` | File Manager Remote | Penjelajahan direktori, unduh, unggah, dan penyuntingan berkas remote. |
| `can_services` | Kontrol Services Systemd | Memulai (*start*), menghentikan (*stop*), dan me-restart unit *services* Linux. |
| `can_processes` | Manajer Proses (Tasks) | Mengirim sinyal terminasi (`SIGTERM`, `SIGKILL`) atau suspensi (`SIGSTOP`, `SIGCONT`). |
| `can_firewall` | Kontrol Firewall (UFW) | Mengelola status UFW, aturan port masuk/keluar, dan blokir/buka IP. |
| `can_users_sys` | User Sistem Linux Host | Membuat akun OS baru, mengunci (*lock*), membuka, dan menghapus akun Linux host. |
| `can_cron` | Tugas Terjadwal (Cron) | Menambah jadwal crontab, mengaktifkan/menonaktifkan, atau eksekusi instan. |
| `can_ssl` | Sertifikat SSL | Mendaftarkan path sertifikat SSL lokal dan memantau masa berlaku sertifikat. |
| `can_server_control` | Kontrol Daya Host | Menjalankan instruksi *Reboot* atau *Power Off* pada mesin target. |
| `can_apt` | Pembaruan Paket OS | Menjalankan pembaruan *cache* repo (`apt update`) dan instalasi paket (`apt upgrade`). |
| `can_ota` | Dorong Pembaruan Agen | Mengirim perintah dorong pembaruan biner agen OTA (*Over-The-Air*) massal. |
| `can_manage_servers` | Kelola Metadata Aset | Mendaftarkan server baru, mengubah hostname/IP/catatan, dan menyetel mode pemeliharaan. |
| `can_audit` | Akses Audit Trail | Membuka dan menelusuri catatan akuntabilitas aktivitas sistem pada halaman Audit Trail. |
| `can_manage_users` | Manajemen Pengguna Sistem | Membuat akun staf, mengubah kata sandi, dan mengatur status aktivasi pengguna. |
| `can_manage_viewers` | Kelola Akun Viewer | Izin terfokus untuk membuat dan mengelola akun pemantau berkategori Viewer. |
| `can_probing` | Synthetic Network Probing | Menambah, mengubah, dan menguji target probe jaringan HTTP, TCP, dan ICMP ping. |

#### Isolasi Cakupan Aset Server (`allowed_server_ids`)
Selain matriks izin fungsional di atas, setiap akun Operator dibekali atribut isolasi cakupan aset:
- **Akses Global (`allowed_server_ids = None`):** Operator berwenang mengeksekusi izin aktifnya di seluruh node server yang terdaftar di sistem.
- **Akses Terbatas (`allowed_server_ids = [id1, id2, ...]`):** Operator hanya dapat melihat telemetri, metrik, dan mengeksekusi tindakan pada daftar server spesifik yang ditentukan. Seluruh endpoint inspeksi dan kontrol sub-resource (`/api/servers/{sid}/*`) memvalidasi kepemilikan cakupan ini melalui pengaman `check_server_access()`.

---

## 6. Spesifikasi Teknis Agen Klien (`agent_pantau`)

Daemon agen di server klien adalah ujung tombak pengumpulan telemetri armada. Agen dirancang dengan prinsip rekayasa presisi:
* **Zero External Dependencies:** Beroperasi murni menggunakan pustaka standar Python 3.10+ tanpa memerlukan dependensi paket pihak ketiga (seperti `psutil`, `requests`, atau `curl`).
* **Target Desain Ramping:** Berukuran ringkas (< 600–800 baris Python modular) dengan konsumsi memori sangat hemat (RAM < 15–20 MB) dan beban CPU terukur < 0.1%.
* **Prinsip Operasional Kernel Langsung:** Membaca data langsung dari kernel interface Linux (`/proc/stat`, `/proc/meminfo`, `/proc/net/dev`, socket netlink) tanpa memicu pemanggilan *subprocess* berulang-ulang yang memboroskan sumber daya sistem produksi.
* **Protokol Telemetri Asinkron:** Mengirimkan payload snapshot terkompresi secara berkala (default interval 5 detik) melalui HTTP POST aman ke endpoint `/api/report`, dan menerima instruksi kendali melalui `/api/commands`.

---

## 7. Arsitektur Pusat Kendali & Siklus Hidup Insiden (Incident Command & Resolution Architecture)

Manajemen insiden pada Pantau Server dirancang berdasarkan prinsip **kewaspadaan situasional tinggi (*high situational awareness*)** dan **penanganan berbasis bukti fisik tingkat kernel (*evidence-based mitigation*)**. Platform memisahkan secara tegas antara pemantauan makro pasif di Dasbor dan eksekusi mitigasi taktis di Pusat Kendali Insiden (*Incident Command Center*).

```mermaid
flowchart TD
    subgraph Detection["1. Deteksi Dinamis & Evaluasi (problem_service.py)"]
        Det_Agent["Telemetri Agen /proc, systemd, /proc/net"] --> Det_Eval["Evaluasi Ambang Batas & State Mesin"]
        Det_Eval --> Det_Sev["Klasifikasi 4 Tingkat Keparahan (Environment-Aware)"]
    end

    subgraph ActiveState["2. Triase & Penanganan Insiden Aktif (IncidentView.vue)"]
        Det_Sev --> Act_Ticket["Penerbitan Tiket Insiden (server_problems)"]
        Act_Ticket --> Act_Triage["Pil Triase: Danger, Critical, Warning, Info, Diabaikan"]
        Act_Triage --> Act_Ack["Tangani (Acknowledge) - Tandai Sedang Ditangani Operator"]
        Act_Triage --> Act_Ignore["Abaikan Berbatas Waktu (2h, 24h, 7d, perm) + Alasan"]
        Act_Triage --> Act_Mitigate["Aksi Langsung: Putus Sesi SSH, Restart Service, Workspace"]
    end

    subgraph AutoHeal["3. Pemulihan Otomatis & Penutupan Tiket (Auto-Healing)"]
        Act_Mitigate --> Auto_Check["Kondisi Fisik Normal Terdeteksi Kembali"]
        Act_Ticket --> Auto_Check
        Auto_Check --> Auto_Close["Penutupan Tiket Atomik (resolved_at = now)"]
        Auto_Close --> Auto_Audit["Pencatatan Audit Trail Masalah Selesai"]
    end

    subgraph Archive["4. Arsip Riwayat & Metrik Kinerja NOC (Resolved Archive)"]
        Auto_Close --> Res_Arch["Tabel Rekapitulasi Riwayat Insiden Teratasi"]
        Res_Arch --> Res_MTTR["Kalkulasi Waktu Pemulihan Rata-Rata (MTTR)"]
        Res_Arch --> Res_Filter["Filter Rentang Tanggal (Hari ini, 24j, 7h, Kustom)"]
    end
```

### 7.1 Filosofi Pemisahan Tanggung Jawab: Dasbor Pasif vs Pusat Insiden
1. **Dasbor Murni Pasif (`DashboardView.vue`):** Berfungsi eksklusif sebagai layar pengawasan makro 24/7/365 (*overview situational awareness*). Dasbor memuat banner KPI 3-kartu, ringkasan insiden pasif satu baris, dan tabel armada utuh tanpa tombol aksi/mutasi.
2. **Pusat Kendali Insiden Terdedikasi (`IncidentView.vue`):** Berdiri sebagai stasiun kerja mandiri pada rute navigasi utama (`02 // Incidents`), dilengkapi indikator *live badge* dinamis di navbar (`[ ⚠️ 2 ]`). Halaman ini memberikan ruang leluasa bagi operator untuk melakukan triase massal, menelaah panduan solusi (*remediation tips*), meninjau frekuensi insiden kambuh (*flapping detection*), mengeksekusi mitigasi langsung, menyetel ambang batas (*thresholds*), serta menganalisis efektivitas pemulihan sistem (MTTR).

---

### 7.2 Taksonomi 4-Tingkat Keparahan Baku (Severity Taxonomy)

Sistem menolak taksonomi rancu dan menetapkan 4 tingkatan keparahan semantik baku berpedoman pada warna tematik NOC:

| Tingkat Keparahan | Warna Semantik | Denyut Visual | Kriteria & Kondisi Lapangan Terukur |
|---|---|---|---|
| **`info`** | **Biru Muda** (`#38bdf8`) | Statis (Tanpa Kedip) | Pemberitahuan pembaruan non-ancaman, ketersediaan paket pembaruan OS (`apt_updates`), atau pembaruan konfigurasi rutin. |
| **`warning`** | **Kuning Amber** (`#f59e0b`) | `.radar-warning` (Denyut Lembut) | Potensi gangguan operasional ringan di mana layanan inti tetap berjalan normal: koneksi SSH legal pengguna terdaftar, utilisasi CPU/RAM/Disk tinggi pada server **Non-Production**, atau disk melewati ambang 85%. |
| **`critical`** | **Oranye Pekat** (`#ea580c`) | `.radar-critical` (Denyut Cepat) | Layanan krusial terganggu atau mati: Nginx/MariaDB/Docker berstatus *failed*, koneksi SSH mencurigakan (akses langsung root dari IP asing), atau node **Production** tidak melapor selama 60–180 detik. |
| **`danger`** | **Merah Crimson** (`#ef4444`) | `.radar-critical` (Denyut Cepat) | Kelumpuhan sistem total atau ancaman integritas fisik: server **Production** offline (> 180 detik), partisi penyimpanan *read-only* (`disk_ro_root`), memori/CPU habis (> 95% pada node Production), atau *kernel panic*. |

> [!IMPORTANT]
> **Environment-Aware Triaging (`Production` vs `Non-Production`):** Node **Non-Production** (lab, staging, pengujian) dibatasi tingkat keparahan maksimalnya hingga tingkat `warning`. Tingkat `critical` dan `danger` dikhususkan secara eksklusif bagi node **Production** vital untuk membasmi kelelahan alarm (*alert fatigue*). Dilarang keras memakai istilah tingkatan numerik spekulatif (*Tier 1*, *Tier 2*, dan sejenisnya) pada antarmuka maupun dokumentasi.

---

### 7.3 Siklus Hidup Insiden Penuh (The 6-Stage Incident Lifecycle)

1. **Tahap 1: Deteksi Dinamis & Evaluasi Mandiri (`evaluate_server_problems`)**
   - Dievaluasi otomatis setiap kali agen melapor (siklus 3–5 detik) atau melalui pengecekan keheningan node (`check_all_servers_stale`).
   - Mengevaluasi layanan systemd krusial, sesi interaktif login `/dev/pts`, partisi mount point, status read-only, ketersediaan paket keamanan OS, dan utilisasi sumber daya.
   - Peredaman Otomatis (*Maintenance Suppression*): Node dalam status `is_maintenance = 1` diredam evaluasi alarmnya agar tidak memicu insiden palsu selama jendela pemeliharaan resmi.

2. **Tahap 2: Triase & Penanganan Operator (*Acknowledge / Tangani*)**
   - Operator dapat menandai insiden sebagai **"Ditangani" (*Acknowledged*)** untuk memberikan sinyal kepada seluruh personel NOC bahwa anomali sedang dalam proses investigasi teknis aktif.
   - Nama operator dan waktu penanganan dicatat secara permanen di basis data (`acknowledged_by`, `acknowledged_at`).

3. **Tahap 3: Pengabaian Berbatas Waktu (*Timed Ignore System*)**
   - Untuk insiden yang diketahui penyebabnya namun belum dapat diselesaikan seketika (misal lonjakan CPU akibat backup terjadwal), operator dapat mengabaikan insiden dengan batas waktu terukur:
     - `2 Jam`, `24 Jam` (rekomendasi), `7 Hari`, `30 Hari`, atau `Permanen / Hingga Pulih`.
   - **Wajib Alasan & Audit:** Operator wajib memasukkan alasan pengabaian yang dicatat ke `AuditLog`.
   - **Pencegahan Alarm Macet (*Auto-Expiry*):** Begitu batas waktu tercapai (`ignored_until < now`), sistem secara otomatis membatalkan status pengabaian dan mengembalikan insiden ke antrean aktif tanpa campur tangan manual.

4. **Tahap 4: Mitigasi Lapangan Taktis (*Direct Action Mitigation*)**
   - Tiket insiden menyediakan tindakan mitigasi terarah:
     - **Putus Sesi SSH:** Memutuskan sambungan paksa sesi penyusupan SSH seketika melalui transmisi perintah aman ke agen klien (`/api/problems/{pid}/terminate-ssh`).
     - **Investigasi Workspace Terfokus:** Mengarahkan operator langsung membuka *Server Workspace Modal* pada tab yang bersangkutan (misal insiden *service down* langsung membuka tab *Services*, insiden utilisasi CPU langsung membuka tab *Tasks/Process*).

5. **Tahap 5: Pemulihan Otomatis Bebas Residu (*Auto-Healing & Auto-Close*)**
   - Begitu kondisi fisik normal kembali terdeteksi dari laporan agen (service berjalan kembali, beban CPU/RAM normal, sesi SSH ditutup, atau koneksi host tersambung ulang):
     - Sistem secara atomik menutup tiket (`resolved_at = now`) dan membubuhkan catatan pemulihan fisik (`resolved_note`: `service_up`, `server_online`, `session_closed`, `auto`).
     - Sistem mencatat log audit peristiwa `masalah_selesai`.
     - Operator tidak perlu menutup tiket secara manual, membasmi masalah tiket "zombie" yang tertinggal.

6. **Tahap 6: Arsip Riwayat & Analisis Waktu Pemulihan (MTTR Engine)**
   - Tiket yang telah teratasi diarsipkan ke tabel riwayat resolusi permanen.
   - **Kalkulasi MTTR (*Mean Time to Resolve*):** Sistem menghitung durasi rata-rata pemulihan anomali (waktu mulai s/d waktu selesai), membedakan antara insiden yang pulih otomatis versus ditangani manual oleh operator.
   - **Deteksi Insiden Kambuh (*Flapping Detection*):** Menghitung frekuensi kemunculan insiden dengan kunci identik dalam rentang 24 jam terakhir (`count_24h`), membantu mendeteksi layanan yang mengalami *restart-loop* atau ketidakstabilan hardware kronis.

---

### 7.4 Spesifikasi Antarmuka Terdedikasi: `IncidentView.vue` (Komponen Modular <250 Baris)

Sesuai standar batas ukuran berkas, halaman Pusat Insiden didekomposisi menjadi arsitektur modular yang terisolasi:

```
frontend/src/components/incidents/
  ├── IncidentView.vue              # Kontainer utama & bilah sub-tab navigasi (<180 baris)
  ├── ActiveIncidentsTab.vue        # Tabel insiden aktif, pil triase, filter host & aksi (<250 baris)
  ├── ResolvedIncidentsTab.vue      # Tabel arsip teratasi, banner MTTR, & filter rentang (<250 baris)
  └── modals/
        ├── IgnoreIncidentModal.vue     # Dialog pemilihan durasi pengabaian & alasan (<150 baris)
        ├── IncidentThresholdModal.vue  # Formulir ambang batas global CPU/RAM/Disk/SSH (<200 baris)
        └── ProblemDetailModal.vue      # Modal inspeksi diagnosa mendalam & data teknis (<250 baris)
```

#### Komponen Sub-Tab 1: Insiden Aktif (`ActiveIncidentsTab.vue`)
- **Pil Triase Cepat:** `Semua`, `Kritis (Danger)`, `Gawat (Critical)`, `Peringatan (Warning)`, `Info`, `Diabaikan`.
- **Filter Multi-Kriteria:** Filter Server, Filter Grup Aset, dan Kolom Pencarian reaktif.
- **Tabel Kepadatan Tinggi (High NOC Density):**
  - Kolom: Waktu Mulai, Aset, Tingkat Keparahan, Kejadian & Lencana Kambuh (`kambuh X×`), Durasi Aktif, Panduan Solusi Taktis (*Remediation Tip*), dan Klaster Tindakan.
  - Aksi Baris: Tombol Rincian / Workspace, Tangani (*Acknowledge*), Abaikan (*Ignore*), dan aksi mitigasi langsung.

#### Komponen Sub-Tab 2: Riwayat Teratasi (`ResolvedIncidentsTab.vue`)
- **Banner Statistik Pemulihan:** Total Teratasi, MTTR Rata-rata Tim NOC, Jumlah Penanganan Manual Operator.
- **Filter Periode:** `Hari Ini (Today)`, `24 Jam Terakhir`, `7 Hari`, `30 Hari`, dan `Rentang Tanggal Kustom`.
- **Paginasi Universal:** Tunduk pada aturan baku $\le 10$ baris disembunyikan otomatis, $> 10$ baris menampilkan kontrol paginasi.

---

### 7.5 Matriks Penegakan Keamanan & Kontrol Akses RBAC

| Aksi / Kapabilitas Insiden | Master Admin (`master_admin`) | Operator Berwenang (`operator`) | Viewer / Guest (`viewer`) |
|---|---|---|---|
| **Melihat Insiden Aktif & Riwayat** | **YA** (Global) | **YA** (Sesuai `allowed_server_ids`) | **YA** (Observasi Murni) |
| **Menandai Ditangani (*Acknowledge*)** | **YA** | **YA** (Tercatat atas nama operator) | **DIBLOKIR MUTLAK** *(Hidden & 403)* |
| **Abaikan Insiden (*Timed Ignore*)** | **YA** | **YA** (Wajib izin `can_manage_servers`) | **DIBLOKIR MUTLAK** *(Hidden & 403)* |
| **Aktifkan Kembali (*Unignore*)** | **YA** | **YA** (Wajib izin `can_manage_servers`) | **DIBLOKIR MUTLAK** *(Hidden & 403)* |
| **Putus Sesi SSH dari Tiket** | **YA** | **YA** (Wajib izin `can_users_sys`) | **DIBLOKIR MUTLAK** *(Hidden & 403)* |
| **Konfigurasi Ambang Batas (*Thresholds*)** | **YA** | **YA** (Khusus `operator_utama` / `can_manage_servers`) | **DIBLOKIR MUTLAK** *(Hidden & 403)* |

---

## 8. Standar Versi SemVer & Peta Jalan Fase Pengembangan

Penomoran versi proyek mengikuti kaidah **Semantic Versioning (SemVer)**: `vMAJOR.MINOR.PATCH`.
* **Baseline Terkini:** **`v0.2.1`** (Seluruh fitur fondasi, panel kontrol, terminal, file manager, FIM, probe, dan SNMP pada jalur `v0.1.x`, ditambah fitur AI Incident & Infrastructure Advisor pada jalur `v0.2.x`).

```
Jalur v0.1.x (SELESAI — v0.1.0 s.d. v0.1.314):
  ├── Fondasi FastAPI, Vue 3 SPA, i18n, Dashboard, Asset Table, Audit & RBAC
  ├── Panel Kontrol Workspace (Services, Processes, Ports, Firewall, Cron, Users & SSH)
  ├── Terminal Web (xterm.js), File Manager, Storage Analyzer, Diagnostic Reports
  └── FIM, Smart Auto-Fix, Probes (HTTP/TCP/ICMP/DNS), & Perangkat Jaringan SNMP

Jalur v0.2.x (AKTIF — v0.2.0+):
  ├── AI Incident & Infrastructure Advisor (100% Read-Only: Gemini, OpenAI-Compatible, Ollama)
  └── Analisis terstruktur multi-penyebab, dampak, solusi berurutan, tanya jawab & live model filter

Target Produksi Penuh (v1.0.0):
  ├── Pengalihan penuh lalu lintas operasional produksi ke Pantau Server
  └── Penonaktifan resmi daemon lama dengan jaminan zero-downtime
```

---

## 9. Standar Leksikon & Terminologi Komputasi, Jaringan & Server (Standard Computing & Networking Lexicon)

Pantau Server menetapkan kebijakan terminologi yang ketat untuk mencegah ambiguitas operasional (*semantic drift*) dan memastikan seluruh operator NOC memiliki pemahaman teknis yang seragam, presisi, dan sesuai dengan konvensi internasional industri komputasi:

### 9.1 Glosarium Baku Domain NOC & Server Engineering
1. **Entitas Terpantau (Monitored Infrastructure):**
   - **`Assets` / `Hosts` / `Nodes`**: Istilah tunggal untuk server, container, router, dan gateway. Menolak istilah informal atau metaforis seperti *"fleet"* atau *"armada"* pada teks antarmuka.
2. **Triase & Siklus Insiden (Incident Triaging):**
   - **`Incident`**: Peristiwa gangguan atau anomali fisik kernel/layanan.
   - **`Active Incidents`**: Insiden yang sedang berlangsung secara fisik di node target.
   - **`Resolved Incidents`**: Riwayat insiden yang telah pulih secara otomatis (*auto-healed*) atau diselesaikan manual.
   - **`Incident Description`**: Uraian spesifik gangguan (bukan *"anomaly event"* atau istilah karangan lainnya).
   - **`Severity`**: Tingkat keparahan 4 level semantik (`Danger`, `Critical`, `Warning`, `Info`).
   - **`Environment`**: Klasifikasi lingkungan aset hanya terdiri dari dua nilai baku: **`Production`** dan **`Non-Production`** (dilarang keras menggunakan istilah `Tier 1`, `Tier 2`, dll.).
   - **`Triggered At`**: Stempel waktu insiden pertama kali terpicu.
   - **`Duration`**: Lama waktu gangguan berlangsung sejak terpicu.
   - **`Solution`**: Rekomendasi mitigasi teknis terukur.
   - **`MTTR (Mean Time to Recovery)`**: Durasi pemulihan rata-rata dari terpicu hingga tertangani.
3. **Aksi Kontrol & Mitigasi (Tactical Controls):**
   - **`Actions` / `Actions ▾`**: Header dan tombol pemicu aksi tunggal terpadu.
   - **`Server Details`**: Aksi inspeksi membuka Workspace Modal aset.
   - **`Mark Handled` / `HANDLED BY <user>`**: Penandaan bahwa tiket sedang dalam penanganan aktif operator.
   - **`Ignore Incident` / `IGNORED UNTIL <time>` / `Cancel Ignore`**: Pembisuan notifikasi sementara berbasis waktu (bukan istilah *"mute"*).
4. **Subsistem & Layanan Sistem Operasi (OS Subsystems):**
   - **`Services` / `Units`**: Unit layanan systemd Linux (`active`, `running`, `failed`, `inactive`).
   - **`Processes` / `PID`**: Proses eksekusi Linux (`kill`, `SIGTERM`, `SIGKILL`, `nice`, `priority`).
   - **`Listening Ports` / `Sockets`**: Soket jaringan terbuka (`TCP`, `UDP`, `bind IP`, `0.0.0.0` vs `127.0.0.1`, `Public` vs `Internal`).
   - **`Firewall Rules`**: Aturan penyaringan paket iptables/UFW (`ALLOW`, `DENY`, `LIMIT`, `direction`, `port`).
   - **`Cron Tasks`**: Penjadwalan tugas berkala crontab dan systemd timers.
   - **`Storage / Mount Points`**: Partisi dan titik kait filesystem (`/`, `/boot`, `/data`, persentase disk).
5. **Telemetri & Metrik Jaringan (Telemetry & Metrics):**
   - **`Telemetry` / `Heartbeat`**: Sinyal denyut status periodik dari agen klien.
   - **`Load Average`**: Beban antrean komputasi CPU 1, 5, dan 15 menit (`load1`, `load5`, `load15`).
   - **`Latency` / `Throughput`**: Waktu tempuh paket jaringan (ms) dan kecepatan transfer data (KB/s, MB/s).
   - **`Uptime`**: Waktu aktif sistem Linux sejak proses boot terakhir.

---

## 10. Mandat Dokumentasi Otonom & Tata Kelola Pengetahuan Arsitektur

Dokumen `DEVELOPMENT.md` adalah **Manifes Rekayasa, Buku Putih Arsitektur, dan Rujukan Tertinggi** bagi kelangsungan sistem Pantau Server.

### 10.1 Prinsip Dokumentasi Mandiri Tanpa Perintah
- **Pencatatan Otonom:** Seluruh pengetahuan baru, konvensi teknis, perumusan ergonomi antarmuka, spesifikasi keamanan, alur kerja operasional (*workflows*), dan penerapan metode *best practice* **WAJIB dicatat dan diperbarui ke dalam `DEVELOPMENT.md` secara otomatis dan mandiri pada setiap iterasi/rilis, bahkan tanpa harus diperintah oleh operator**.
- **Anti-Knowledge Drift:** Tidak boleh ada aturan atau logika fungsional yang berjalan di kode tanpa memiliki dasar penjelasan tertulis di dalam `DEVELOPMENT.md`.

---

## 11. Arsitektur Mesin Paginasi Terpadu & Penegakan Parity Blueprint

Sistem paginasi pada Pantau Server mengadopsi formulasi baku NOC yang teruji matang (*Blueprint Pagination Parity*), memberikan kendali navigasi data yang presisi, informatif, dan hemat ruang.

### 11.1 Tata Letak Standar 3-Bagian (`.table-pagination-bar`)
Setiap bilah paginasi tabel sekunder menggunakan kontainer flexbox terpadu dengan 3 zona fungsional:
1. **Zona Kiri (Informasi Data Terbaca — `.table-pagination-info`):**
   - Format: `Showing {start}–{end} of {total} {unitLabel}` (contoh: `Showing 1–10 of 42 incidents`, `Showing 1–25 of 100 activities`, `Showing 1–10 of 26 processes`).
   - Memberikan kepastian posisi kursor pembacaan operator tanpa ambigu.
2. **Zona Tengah (Navigasi Halaman — `.table-pagination-nav`):**
   - Terdiri dari tombol `« Previous`, teks indikator `Page {current} of {total}`, dan tombol `Next »`.
   - Menggunakan tombol mikro ergonomis dengan status non-aktif (`disabled:opacity-35 disabled:cursor-not-allowed`) saat berada di batas awal atau akhir halaman.
3. **Zona Kanan (Pemilih Limit Baris — `.table-pagination-limit`):**
   - Format: `Show: <select>` dengan opsi limit berbasis satuan entitas (contoh: `[10 activities]`, `[25 activities]`, `[50 activities]`, `[100 activities]`, `[All activities]`).
   - Memungkinkan operator memperluas atau mempersempit densitas data seketika tanpa me-reload antarmuka.

### 11.2 Aturan Baku Sembunyi/Tampil Universal (Aturan $\le 10$ Baris)
- **Logika Otomatis Sembunyi:**
  - JIKA total baris data pada tabel bernilai kurang dari atau sama dengan batas limit terkecil (default $\le 10$), MAKA bilah kontrol paginasi (`.table-pagination-bar`) **wajib otomatis disembunyikan total (`display: none` / `v-if="shouldShow"`)**.
  - Bilah paginasi **HANYA boleh tampil JIKA** total baris data melebihi batas limit ($> 10$), atau jika tabel memiliki opsi `alwaysShow: true` yang diatur eksplisit.
- **Larangan `alwaysShow: true` Liar:** Opsi `alwaysShow: true` dilarang disematkan secara bebas tanpa instruksi tertulis demi mencegah pemborosan ruang layar pada tabel-tabel kecil.

### 11.3 Pengecualian Mutlak Halaman Dasbor (*Absolute Zero-Pagination on Dashboard*)
- Berkas `DashboardView.vue` adalah area pemantauan makro situasional 24/7/365 yang dilindungi mutlak.
- Paginasi **MUTLAK DILARANG** pada halaman dasbor, baik dalam mode Tabel maupun Grid.
- Seluruh aset yang dipantau wajib ditampilkan secara utuh dan seketika tanpa ada yang disembunyikan di balik halaman berikutnya (*Zero-Hidden Situational Awareness*).

### 11.4 Komponen Modular Terpadu `NocTablePagination.vue`
- Komponen Vue 3 mandiri `<110` baris (`frontend/src/components/common/NocTablePagination.vue`) yang menerapkan seluruh aturan paginasi di atas.
- Mendukung *two-way binding* penuh via `v-model:page` dan `v-model:pageSize`.
- Terintegrasi secara menyeluruh pada seluruh tabel sekunder:
  1. `ActiveIncidentsTable.vue` (`unitLabel="incidents"`)
  2. `ResolvedIncidentsTable.vue` (`unitLabel="incidents"`)
  3. `AssetTableView.vue` (`unitLabel="servers"`)
  4. `AuditView.vue` (`unitLabel="activities"`)
  5. `SevDetailModal.vue` (`unitLabel="incidents"`)
  6. `WorkspaceProcessesTab.vue` (`unitLabel="processes"`)

---

## 12. Arsitektur Mesin Filtering Terpadu NOC (`NocFilterPanel`)

Sistem penyaringan data Pantau Server menggunakan primitif modular terstandar **NocFilterPanel** (`frontend/src/components/common/NocFilterPanel.vue`) dan utilitas bersama `frontend/src/utils/filterHelpers.js` guna menjamin konsistensi ergonomi, keterbacaan, dan akurasi penyaringan di seluruh pandangan antarmuka.

### 12.1 Struktur Primitif `.noc-filter-panel`
1. **Baris Utama Split-Grid (`filter-row-main`):**
   - Zona Kiri (`noc-filter-fields`): Kumpulan kolom filter berlabel atas (`noc-filter-label` 10px uppercase) dengan tinggi kontrol seragam `32px` (`.noc-filter-select`, `.noc-filter-search-box`, `.noc-date-range`).
   - Zona Kanan (`noc-filter-actions`): Tombol **Reset** kondisional (otomatis tampil saat filter/pencarian aktif), kontrol pelengkap (Column Customizer), serta ringkasan hitungan hasil (`X of Y ...`).
2. **Baris Sekunder Opsional (`noc-filter-sub`):**
   - Dipisahkan oleh divider halus dan memuat tombol **Quick Period Presets** (`All`, `Today`, `Last 24 Hours`, `Last 7 Days`, `Last 30 Days`, dan `Custom` aktif otomatis saat rentang tanggal dipilih) serta ringkasan periode.

### 12.2 Cakupan Multi-Kriteria per Modul
- **Dashboard (`DashboardView.vue`):** Filter Grup (mencakup opsi eksplisit `Ungrouped` via `__none__`), pencarian komprehensif (`hostname`, `ip_address`, `net_iface`, `group_name`, `tags`, `os_label`, `platform`, `notes`), tombol Reset pasif, serta tetap mematuhi Zero-Pagination.
- **Incident Center (`ActiveIncidentsTable.vue` & `ResolvedIncidentsTable.vue`):**
  - *Active Incidents:* Triage Pills dengan live counter real-time tersinkron 2-arah ke dropdown `Severity`, ditambah filter `Asset`, `Group`, `Search`, `Reset`, dan live count.
  - *Resolved Incidents:* Filter `Asset`, `Severity`, `Resolution Mode` (7 kategori: `Auto-Healed`, `Remediated by Operator`, `Host Reconnected`, `Service Restored`, `Closed (Host Offline)`, `SSH Session Terminated`, `Deduplicated`), `Custom Date Range`, `Quick Presets`, `Search`, dan `Reset`.
- **Asset Inventory (`AssetTableView.vue` & `AssetFilterBar.vue`):** Filter `Group` dengan hitungan per grup, `Status` (`All`, `Online`, `Offline`, `With Incidents`, `Maintenance`), `Environment` (`Production`, `Non-Production`), pencarian metadata lengkap, Column Customizer, dan `Reset`.
- **Audit Trail (`AuditView.vue`, `AuditTable.vue`, `AuditFilterBar.vue`, `services/audit_service.py`):** Metadata `/api/audit/meta` + penyaringan multi-kriteria dengan SQL push-down atas gabungan `AuditLog` dan `Command`: `Operator` (Zero-Knowledge Master Admin masking across `username`, `target`, `result_detail`, & `meta`), `Asset`, `Action` 8 kategori `<optgroup>`, `Status` (`SUCCESS`, `FAILED`, `EXECUTING`, `PENDING`), `Date Range`, `Debounced Search` (250ms), `Quick Presets`, pemilih `Limit` (100/300/500) + header `X-Total-Count`/`X-Truncated`, `AbortController` race guard, sinkronisasi URL query params, live background polling 5 detik (`live · HH:MM:SS`) tanpa table wipe, kolom `Result / Response`, dan `Reset`.
- **Workspace Sub-Tabs (`ServerWorkspaceModal.vue`):**
  - *Incidents:* Filter `Severity` + `Search` + `Reset`.
  - *Services & Ports:* Systemd filter `Status`, `Boot Startup` (`enabled`, `disabled`, `static/masked`), klik badge status, serta Ports filter `Protocol` (`TCP`/`UDP`), `Access Scope` (`Public`/`Local` akurat berbasis deteksi loopback `127.*` / `::1`), dan `Search`.
  - *Tasks (Processes):* Pencarian proses (`#proc-search-input` PID/user/command) & paginasi otomatis.
  - *Packages:* Menggabungkan `installed_packages` & `apt_packages` dengan filter `Package Type` (`User Installed`/`System`), `Status` (`Upgradable`/`Installed`), klik badge upgradable, serta paginasi otomatis.
  - *Logs:* Mengonsumsi daftar `available_logs` dari agen klien (dengan normalisasi label Bahasa Inggris NOC baku), mendukung on-demand log streaming via `POST /api/logs/request` + `GET /api/logs/request/{rid}`, filter `Log Source`, `Lines`, `Log Level` (`Error/Critical`, `Warning`, `HTTP 4xx/5xx`, `Info/Notice`), pencarian kata kunci, dan render baris-demi-baris presisi `.noc-log-row`.
  - *Firewall, Cron Jobs, Users & SSH:* Pencarian akun lokal (`#acc-search-input`) dan paginasi otomatis.

### 12.3 Prinsip Supremasi Konsep Teruji & Penyempurnaan Best Practice
- **Standar Terminologi Tunggal Lingkungan:** Hanya mengakui **`Production`** dan **`Non-Production`**. Kolom skema internal `tier` (`1` = Production, `2` = Non-Production) dipertahankan semata demi integritas skema MySQL `pantau_db`, sementara seluruh antarmuka, filter, modal, dan dokumentasi dilarang memuat istilah numerik seperti `Tier 1` / `Tier 2`.
- **Anti-Spekulasi Konsep:** Pengembangan dilarang menciptakan fitur atau kontrol spekulatif di luar konsep induk yang telah mapan; seluruh iterasi rekayasa berfokus menyempurnakan keandalan telemetri, menghilangkan teks/data jatuh (*default fallback* seperti `'Default'`, `'core, production'`), menjaga modularitas `<250` baris, serta menerapkan *best practice* verifikasi terukur.

---

## 13. Konvensi Rekayasa & Standar Kontribusi Git

Seluruh commit ke repositori Git wajib menggunakan standar **Conventional Commits**:

```
<type>(<scope>): <deskripsi lugas dalam bahasa baku>

[catatan rincian jika ada]
```

* **Types:**
  - `feat`: Penambahan fitur atau kapabilitas baru.
  - `fix`: Perbaikan bug atau penanganan kesalahan logika.
  - `docs`: Pembaruan atau penambahan dokumentasi.
  - `refactor`: Restrukturisasi kode tanpa mengubah fungsionalitas eksternal.
  - `perf`: Optimasi performa dan efisiensi sumber daya.
  - `style`: Penyesuaian styling, indentasi, atau tipografi.
  - `chore`: Pemeliharaan dependensi, konfigurasi build, atau skrip pembantu.
* **Scope:** `ui`, `api`, `auth`, `agent`, `fleet`, `workspace`, `i18n`, `core`.
* **Contoh:** `feat(workspace): tambahkan konfirmasi terminasi proses pada sub-tab tasks (v0.1.0)`.

---

## 14. Katalog Fitur Lengkap, Mekanisme Teknis, Alur Kerja & Panduan Operator

Bagian ini merangkum seluruh fitur aktif **Pantau Server**, mekanisme kerja di balik layar, alur kerja (*workflow*), serta panduan penggunaan oleh operator.

### 14.1 Dasbor Pemantauan Makro (`DashboardView.vue`)
- **Mekanisme & Alur Kerja:** Mengonsumsi snapshot telemetri berkala dari backend tanpa paginasi (*zero-hidden situational awareness*). Mendukung dua mode tampilan: **Table** dan **Grid**.
- **Endpoint Terhubung (*Linked Endpoints*):** Endpoint yang terhubung ke sebuah server tampil langsung sebagai indikator ringkas pada kolom `Asset` (tooltip saat kursor diarahkan) dan tampil utuh pada kartu mode **Grid**.
- **Panduan Operator:** Gunakan Dasbor murni untuk pengawasan cepat status seluruh aset. Klik baris/kartu aset untuk membuka jendela **Asset Details**.

### 14.2 Inventaris Aset Server & Endpoints (`AssetTableView.vue`, `EndpointInventoryTab.vue`)
- **Sub-Tab `Servers`:** Menampilkan seluruh node Linux terdaftar, versi agen, status online/offline, lingkungan (`Production — Crucial`, `Production — Standard`, `Non-Production`), serta menu `Actions ▾` (buka Workspace, Edit, Inject SSH Key, Push OTA, Hapus).
- **Sub-Tab `Endpoints & Network`:** Memantau target **HTTP/HTTPS**, **ICMP Ping**, dan **TCP Port**.
  - **Validasi Langsung:** Saat membuat atau menyunting endpoint (`POST/PUT /api/probes`), sistem langsung mengeksekusi probe sebelum merespons sehingga status awal dan latensi langsung terukur.
  - **Klasifikasi Keparahan 3-Tingkat:**
    1. `Production — Crucial`: Down → `Danger`, Degraded → `Critical`.
    2. `Production — Standard`: Down → `Critical`, Degraded → `Warning`.
    3. `Non-Production`: Down/Degraded → maksimal `Warning`.
  - **Riwayat & Grafik Latensi (`EndpointHistoryModal.vue`):** Klik baris endpoint mana pun (atau pilih `History` pada `Actions ▾`) untuk melihat 4 kartu KPI (`Current Status`, `Avg Latency`, `24h Uptime`, `30d Uptime`), grafik garis/area SVG interaktif, serta log pengecekan terakhir.
- **Isolasi Cakupan Operator Terbatas:** Operator dengan `allowed_server_ids` hanya dapat melihat server dan endpoint yang terhubung pada cakupan aset miliknya dan dilarang menambah/menghapus aset baru.

### 14.3 Smart Incident Triage & Maintenance Guardrails (`problem_service.py`, `probe_service.py`, `IncidentView.vue`)
```mermaid
flowchart TD
    S["Heartbeat Terhenti / Anomali"] --> G{"Maintenance Mode / Perintah Operator?"}
    G -- "Ya" --> SUP["Tahan Alarm & Tahan Eskalasi"]
    G -- "Tidak" --> P{"Probe Cepat Server: TCP/22 & ICMP"}
    P -- "Host Merespon" --> AD["Agent Down (Host Reachable) + Saran Cek Agent"]
    P -- "Tidak Merespon" --> HO["Host Unreachable / Offline + Saran Cek Hypervisor"]
```
- **Pembedaan `Agent Down` vs `Host Offline`:** Saat heartbeat aset berhenti ($\ge 60$ detik) dan tidak ada `Maintenance Mode` maupun perintah `reboot`/`poweroff` operator dalam 30 menit terakhir, server melakukan probe cepat TCP Port 22 & ICMP Ping (dibatasi ulang tiap 30 detik agar ringan). Jika host merespon, insiden bertanda **`Agent Down (Host Reachable)`** disertai perintah awal `systemctl status pantau-agent`; jika gagal, dilaporkan sebagai **`HOST OFFLINE`**.
- **Ekstraksi Akar Masalah Service Down:** Ketika agen mengirim `failed_excerpts` (`journalctl -u <unit>`), `problem_service.py` menyaring baris error paling relevan dan menampilkannya langsung di kolom **Solution / Root Cause**.
- **Smart Auto-Fix Engine (`auto_fix_service.py`, `IncidentView.vue`, `AutoFixPolicyModal.vue`):**
  - Menggantikan *Auto-Heal* dengan mesin **Smart Auto-Fix** deterministik (tanpa ketergantungan AI/LLM eksternal) yang dilengkapi *Pre-Flight Guardrails*, *Root-Cause Classifier*, *Playbook Resolver*, dan *Adaptive Circuit Breaker*.
  - Operator dapat mengaktifkan opt-in **`Auto-Fix Enabled`** (`auto_fix_enabled`) per aset pada modal **Add / Edit Host** serta menyetel kebijakan global (**Off / Suggest 1-Click / Auto-Execute** per kategori + **Protected IP Whitelist**) melalui tombol **Auto-Fix Policy** di halaman Incidents.
  - **4 Playbook Terkendali:**
    1. `service_down`: Mengklasifikasikan akar masalah dari `journalctl` (*transient_crash*, *config_error*, *port_conflict*, *oom_killed*, *operator_stopped*); memblokir auto-restart jika *config_error*, *port_conflict*, unit inti OS, atau database stateful (`mysql`, `mariadb`, `postgresql`, `mongodb`), serta membatasi maksimal 2x restart dalam 15 menit (jeda adaptif 120 detik).
    2. `failed_logins`: Memilih IP penyerang SSH yang melampaui ambang batas (maks 5 IP/siklus) dengan proteksi wajib *IP Whitelist* (loopback, IP server sendiri, dan daftar CIDR/IP admin) via `block_ip`.
    3. `disk_usage`: Menjalankan pembersihan aman non-destruktif (`cleanup_disk_safe`: `journalctl --vacuum-size=200M`, `apt-get clean`/`dnf clean`, dan prune file `/tmp` $>7$ hari) dengan cooldown ketat 6 jam.
    4. `agent_outdated`: Mengantrekan OTA `update_agent` dengan batas gagal maksimal 2x dalam 24 jam.
- **Guardrail Maintenance & Korelasi Endpoint:**
  - Jika server induk berada dalam `Maintenance Mode` atau sedang `reboot`/`poweroff` oleh operator, probe endpoint terhubung tetap mencatat log grafik latensi, tetapi **menahan pembuatan alarm insiden**.
  - Jika endpoint terhubung mengalami `DOWN` sementara server induk memiliki insiden `service_down:*` aktif, keterangan insiden endpoint otomatis menautkan nama layanan yang sedang down.
- **Navigasi Aksi di Halaman Incidents:** Klik `Endpoint History` (atau ikon mata pada insiden endpoint) untuk membuka grafik & log endpoint, dan gunakan `Asset Details` untuk memeriksa server induknya.

### 14.4 Asset Details Workspace (`ServerWorkspaceModal.vue`)
- Jendela kontrol mengambang (`85vw–92vw`, mendukung tombol fisik `Esc`, tanpa *backdrop click-to-close*) yang memuat tab inspeksi real-time: **Overview**, **Performance**, **Incidents**, **Services** (start/stop/restart/logs `journalctl`), **Processes** (kill/signal), **Ports**, **Firewall (UFW)**, **Cron & Timers**, **SSH Sessions** (putus sesi aktif), **Accounts**, **Storage**, dan **Packages** (`Update OS` / `Upgrade OS` via `AptTaskRunnerModal.vue`).
- **Proteksi Proxmox HA:** Aset dengan flag `is_proxmox_ha = 1` otomatis memblokir aksi `Power Off` di UI maupun backend.

### 14.5 Web Terminal Multi-Tab & Remote File Manager (`TerminalDock.vue`, `RemoteFileManagerModal.vue`)
- **Web Terminal (`xterm.js`):** Mendukung multi-tab PTY `/bin/bash`, *minimize/keep-alive* di rak bawah layar, *pop-out*, serta pembersihan proses PTY otomatis saat sesi ditutup.
- **Remote File Manager:** Penjelajahan direktori, unggah/unduh, buat folder/berkas, dan penyuntingan berkas jarak jauh sesuai izin `can_file_manager`.

### 14.6 Keamanan, RBAC, Audit Log & Otomasi Rilis
- **RBAC 3-Peran + Zero-Knowledge Master Admin:** `master-admin` (tersembunyi total dari non-master), `operator` (16 izin granular + `allowed_server_ids`), dan `viewer` (read-only). Mendukung autentikasi **2FA (TOTP)**.
- **Audit Log (`AuditView.vue`):** Mencatat seluruh aksi operator, perubahan izin, eskalasi insiden, dan status pemulihan secara kronologis.
- **Otomasi OTA & Rilis (`tools/sop_release.py`):** Sinkronisasi SemVer lintas berkas, validasi `lint_i18n.py`, `py_compile`, `vite build`, tag/GitHub Release, serta pembaruan agen ke seluruh aset Linux.

---

Dokumen ini menjadi pegangan permanen bagi kelangsungan evolusi **Pantau Server**. Setiap penambahan fitur atau perombakan kode wajib tunduk pada filosofi dan arah arsitektur yang telah ditetapkan dalam dokumen ini.

---

## Catatan Perubahan (Changelog)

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

### v0.3.3\n- **UX Modal Upgrade OS ():** Mengubah tombol `Reboot Host` agar hanya dirender dan aktif ketika `isUpgradeTask`, `status === 'success'`, `rebootRequired === true`, dan pengguna memiliki izin `can_server_control` (menghilangkan tombol non-aktif yang tidak perlu).


### Versi v0.3.2

### v0.3.2\n- **Fix Modal Upgrade OS (, ):** Menghapus kondisi `rebootRequired` dari `v-if` tombol `Reboot Host` dan mewajibkan `isUpgradeTask` pada `canTriggerReboot` serta catatan footer agar tombol tidak muncul saat `APT_UPDATE`.


### Versi v0.3.1

### v0.3.1\n- **Post-Upgrade Reboot Indicator (, ):** Agen mengecek  (serta ) saat mengumpulkan status apt 2.8.4 (amd64)
Usage: apt [options] command

apt is a commandline package manager and provides commands for
searching and managing as well as querying information about packages.
It provides the same functionality as the specialized APT tools,
like apt-get and apt-cache, but enables options more suitable for
interactive use by default.

Most used commands:
  list - list packages based on package names
  search - search in package descriptions
  show - show package details
  install - install packages
  reinstall - reinstall packages
  remove - remove packages
  autoremove - automatically remove all unused packages
  update - update list of available packages
  upgrade - upgrade the system by installing/upgrading packages
  full-upgrade - upgrade the system by removing/installing/upgrading packages
  edit-sources - edit the source information file
  satisfy - satisfy dependency strings

See apt(8) for more information about the available commands.
Configuration options and syntax is detailed in apt.conf(5).
Information about how to configure sources can be found in sources.list(5).
Package and version choices can be expressed via apt_preferences(5).
Security details are available in apt-secure(8).
                                        This APT has Super Cow Powers.. Modal *Upgrade OS* selalu menampilkan tombol  di *footer* (non-aktif saat belum diperlukan, dan aktif dengan catatan paket pemicu ketika reboot dibutuhkan, terhubung ke modal konfirmasi ).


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

### v0.2.11 - Standardisasi Label AI Advisor\n- **Frontend & Backend:** Mengganti seluruh label `AI Incident Advisor (Read-Only)` menjadi `AI Advisor` pada panel pengaturan Master Control, panel analisis insiden, dan pesan error API, serta memperluas batas detail error provider menjadi 500 karakter.


### Versi v0.2.10

### v0.2.10 - Penyederhanaan Judul Modal AI Advisor\n- **Frontend:** Menghapus akhiran `(Read-Only)` pada `IncidentView.vue` dan `AiAdvisoryModal.vue` agar judul modal lebih ringkas dan konsisten.


### Versi v0.2.9

### v0.2.9 - Perbaikan Batas Panjang Log & Pesan Error Modal AI Advisor\n- **Frontend:** Memperbaiki `useAiAdvisoryModal.js` agar mereset state `analysis`/`metaLabel` sebelum permintaan baru dan memformat error array Pydantic dengan jelas, serta membatasi `logText` di `WorkspaceLogsTab.vue` maksimal 11.500 karakter.


### Versi v0.2.8

### v0.2.8 - Detail Error Provider AI Advisor\n- **Backend:** Memperbarui `_raise_for_provider_status` pada `ai_advisor_service.py` untuk menyertakan pesan error ter-redaksi dari provider pada respons `HTTP 429` dan `401/403`.


### Versi v0.2.7

### v0.2.7 - Penyempurnaan AI Advisor (Host Health, Log Analysis & Assets Briefing)\n- **Backend:** Menambahkan `POST /api/servers/{sid}/ai-health-summary`, `POST /api/servers/{sid}/ai-log-analyze`, dan `POST /api/problems/ai-briefing` pada `ai_advisor_service.py` dan `ai_context_service.py` dengan RBAC, secret redaction, caching, rate limiting, dan audit logging.\n- **Frontend:** Menambahkan komponen `AiAdvisoryModal.vue` dan `useAiAdvisoryModal.js`, serta tombol pemicu di `WorkspaceOverviewTab.vue`, `WorkspaceLogsTab.vue`, dan `IncidentView.vue`.\n- **SOP:** Memperjelas aturan SemVer di `.agents/skills/sop-pantau/SKILL.md` bahwa penyempurnaan fitur yang sudah ada menggunakan rilis patch.


### Versi v0.2.6

### Perbaikan Batas Timeout & Pesan Error AI Advisor (v0.2.6)
- **Backend (`server/schemas/ai_advisor.py`):** Menaikkan batas maksimal `timeout_seconds` pada `AiAdvisorConfigUpdate` dari 90 menjadi 300 detik agar inferensi AI lokal di CPU dengan `CPUQuota` terbatas tidak terputus.
- **Frontend (`MasterControlAiAdvisorCard.vue`, `useAiAdvisorConfig.js`):** Menyesuaikan batas input `max="300"` dan menambahkan `formatDetailError()` agar error validasi HTTP 422 tampil jelas alih-alih `[object Object]`.


### Versi v0.2.5

### Auto-Refresh Host Workspace & Proteksi Baseline FIM (v0.2.2)\n- **Frontend (, , ):** Menambahkan polling latar belakang senyap setiap 10 detik saat modal  terbuka dan aktif agar daftar insiden, status FIM, dan metrik host selalu sinkron otomatis.\n- **Agen ():** Memperbaiki  agar hanya me-rebaseline  dan  ketika akun  baru dibuat atau belum memiliki hash SHA-256 baseline, sehingga status anomali  tidak tertimpa saat Web Terminal dibuka.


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

- Menangani `network_device_id` pada `handleOpenWorkspace` (`useIncidentView.js`), `IncidentView.vue`, `ResolvedIncidentsTable.vue`, dan `ActiveIncidentsTable.vue` agar klik aksi pada insiden perangkat jaringan membuka `NetworkDeviceDetailModal`.\n- Menambahkan pengecekan regresi `network_device_id` pada `tools/quality_gate.py`.


### Versi v0.1.305

- Mengganti kueri `func.max(SystemSnapshot.id)` pada `server/services/server_inventory_service.py` dan `server/services/report_service.py` menjadi `order_by(desc(SystemSnapshot.timestamp), desc(SystemSnapshot.id)).first()` agar memanfaatkan indeks `idx_sys_snapshots_server_ts` (O(1) per host) dan tidak lagi memicu kelelahan pool koneksi `QueuePool`.


### Versi v0.1.304

- Menambahkan `min-w-[215px] w-max`, `text-left`, dan `whitespace-nowrap` pada `AssetActionDropdown.vue` agar seluruh item menu aksi sejajar rata kiri satu baris.\n- Menyeragamkan kapitalisasi `Refresh Host Metrics` pada `frontend/src/i18n/en.js`.


### Versi v0.1.303

- Perbaikan tombol Dismiss pada `PotentialRisksPanel` (`frontend/src/components/incidents/IncidentView.vue`): menambahkan `handleDismissRisk` ke destructuring `useIncidentView()`.\n- Menambahkan pengecekan regresi `handleDismissRisk` pada `tools/quality_gate.py`.


### Versi v0.1.302

- Pembersihan Audit Trail (`audit_service.py`, `problem_service.py`): mengecualikan dan menghentikan pencatatan `incident_detected`/`incident_resolved` ke `audit_logs` agar Audit Trail murni berisi aksi operator/sistem.\n- Pengecualian folder/file FIM (`agent/src/05_security_fim_logs.py`, `02_http_and_actions.py`, `models/fim.py`, `schema_sync.py`, `telemetry_service.py`, `server_fim_service.py`, `WorkspaceFimTab.vue`, `useWorkspaceFim.js`): operator kini dapat mengatur pola pengecualian (mis. `wp-content/cache, *.log, object-cache.php`) saat menambah atau mengedit path FIM.\n- Gerbang uji otomatis (`tools/quality_gate.py`): dijalankan otomatis oleh `tools/sop_release.py` sebelum setiap rilis.


### Versi v0.1.301

- Menambahkan normalisasi status `DETECTED` untuk `incident_detected` pada `server/services/audit_formatters.py` (sebelumnya jatuh ke `SUCCESS`).\n- Memperbarui `AuditTable.vue` dan `AuditView.vue` agar badge `DETECTED` berwarna amber dan kolom detail menampilkan pesan `meta` kejadian.


### Versi v0.1.300

- Menambahkan klasifikasi subsistem `Endpoint`, `Network`, dan `Connectivity` (`agent_stale`) di `server/services/problem_query_service.py`.\n- Mengubah label resolusi `auto` dari `Auto-Fixed` menjadi `Auto-Resolved` di `frontend/src/utils/filterHelpers.ts`.


### Versi v0.1.299

- Hasil audit menyeluruh seluruh basis kode (`server/`, `agent/src/`, `frontend/src/`): mengubah sisa pesan user-facing berbahasa Indonesia pada modul agen (`02_http_and_actions.py`, `04_system_and_packages.py`, `05_security_fim_logs.py`) menjadi Bahasa Inggris baku NOC.


### Versi v0.1.298

- Merapikan teks Early Warnings pada `server/services/problem_query_service.py`: menghapus catatan kurung `(excluding Pantau-initiated actions)` yang tidak relevan bagi operator dan menyederhanakan judul/detail untuk pola disconnect berulang maupun service flapping.


### Versi v0.1.297

- Menambahkan `swap_used` dan `swap_total` pada `server/services/server_inventory_service.py`.\n- Memperbarui tooltip kolom RAM pada `frontend/src/components/dashboard/DashboardAssetsTable.vue` agar menampilkan rincian penggunaan RAM dan Swap secara bersamaan.


### Versi v0.1.296

- Penekanan false-positive `agent_outdated` pada `server/services/problem_service.py` selama jendela startup server (180 detik) dan aktivitas OTA `update_agent`/`restart_agent` (240 detik).\n- Penyesuaian ambang batas `disk_io_latency` pada `server/services/problem_service.py` dari 20 ms (2 snapshot) menjadi >= 50 ms (warning) dan >= 100 ms (critical prod) selama 4 heartbeat berturut-turut (exit histeresis < 35 ms) agar lonjakan mikro I/O normal tidak membanjiri `RESOLVED INCIDENTS`.


### Versi v0.1.295

- Perbaikan sinkronisasi UI tab FIM di `Host Workspace` (`frontend/src/utils/useWorkspaceActions.js`): menambahkan follow-up refresh pada 6,5 detik dan 12 detik setelah aksi asinkron agen (seperti `fim_rebaseline`) agar status path langsung berubah dari `CHANGED` menjadi `VALID` tanpa perlu refresh manual.


### Versi v0.1.294

- Standarisasi terminologi baku `Host` vs `Assets` serta penghapusan istilah `armada`/`fleet` pada aturan proyek (`GEMINI.md`, `AGENTS.md`), skill (`security-audit`, `sop-pantau`), backend (`user.py`, `audit_formatters.py`), agent (`06_kernel_and_diagnostics.py`), dan antarmuka Vue/i18n.\n- Sinkronisasi pembacaan ambang batas metrik dinamis (`frontend/src/utils/useThresholds.js`) di Dashboard, Workspace, IncidentView, dan Master Control.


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

- **Security & Guardrails:** Fixed `AppSession` import in `terminal_bridge_service.py` (restoring `/ws/servers/{sid}/terminal`), masked `master-admin` in `user_service.py` and `activity_stream.py`, extended Proxmox HA/2FA guardrails to `shutdown_host`, enforced `assert_unprotected_paths` across all File Manager mutating routes, and aligned `auto_fix_service` self-action suppression.\n- **Backend Hygiene:** Removed premature intermediate commits in `problem_service.py`, `server_inventory_service.py`, and `agent_dispatch_service.py`, and added logging to previously silent `except` blocks.\n- **Agent:** Checked `_exec_restart_agent()` return status in `03_ota_and_system.py` and standardized agent log/error strings to English.\n- **Frontend & Modals:** Reduced oversized modals below 250 lines, wired `RemoteFileManagerModal` Esc handling to `handleEsc`, unified `SevDetailModal` actions and `zIndex: 9999` floating dropdowns, removed `uppercase` from table headers, enforced global `button:disabled` `opacity: 0.38`, replaced non-SVG symbols with SVG icons, and added `aria-label` on modal/toolbar icon buttons.


### Versi v0.1.270

- Refactor sistem tema UI ke semantic design tokens di frontend/src/style.css dan komponen utama untuk mendukung Midnight NOC, Obsidian OLED, Deep Space, Light Mode, dan 5 Accent Color secara konsisten.\n- Perbaikan sticky topbar (overflow-x: clip), pembersihan copywriting & tooltip ganda, penyederhanaan pesan agent_stale pada ringkasan insiden, serta label Target dan status RESOLVED untuk insiden selesai di Audit Trail.


### Versi v0.1.269

### Incident Intelligence\n- **Self-Action Suppression:** Added `_has_recent_pantau_action()` in `problem_helpers.py` and integrated grace windows in `problem_service.py` so `update_agent`, `restart_agent`, and `restart_service`/`start_service` never open false-positive `agent_stale`, `fim_anomaly`, or `service_down` incidents.\n- **Agent FIM Re-baseline:** Extended `collect_fim()` version-transition re-baselining to Pantau-managed files (`/etc/pantau`, `/etc/sudoers.d`, `/etc/profile.d`).\n- **Project Rule:** Recorded Self-Action Suppression as a permanent invariant in `GEMINI.md`.


### Versi v0.1.268

### Bug Fixes\n- **Agent FIM Scanner:** Restored scanning of symlinks pointing to regular files (`stat.S_ISREG`) in `_scan_dir_tree()` and `_inspect_fim_target()` while continuing to skip FIFOs, sockets, device files, and broken symlinks.


### Versi v0.1.267

### Security Hardening\n- **Agent & File Manager:** Removed unguarded write allowlist bypasses in `pantau-file`, blocked `/usr/local/sbin` and `/etc/pantau` from remote File Manager RPCs, enforced `check_path_protection` on read/duplicate, added `O_NOFOLLOW`/symlink checks, and pinned OTA downloads to `server_url`.\n- **Auth, RBAC & Step-Up:** Required `current_password` (and active TOTP) on 2FA confirm/recovery regeneration, gated `LogRequest(unit='SHELL')` with `can_terminal` + step-up lease, added `AppSession` `jti` + `Origin` checks on WebSocket terminal, scoped `get_authorized_target_user`, and masked `master_admin` `created_by`.\n- **API Key, Probes & Infra:** Disabled `sha256:`-prefixed fallback in `process_telemetry_report`, invalidated `_AGENT_KEY_CACHE` on key rotation/deletion, added fail-closed DNS + 2 MB stream cap in `probe_service.py`, chunked upload reads, CSV formula escaping in `useUserActivity.js`, and restricted permissions in `backup_db.sh`.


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

- Fixed missing timedelta import in system_service.py causing 500 on /api/status-page/summary.\n- Hardened SPA fallback in main.py against path traversal.\n- Hardened probe_service.py (SSRF loopback/private IP block, ICMP -- separator & timeout process kill, socket context manager).\n- Enforced can_terminal on terminal lock, can_audit on alias FIM ack routes, allowed_server_ids on probe server list, and 400 validation for duration_minutes.\n- Fixed Proxmox HA auto-revive uptime lookup, added DB rollback on commit/session errors, and TTL eviction for stale detached terminal sessions.\n- Fixed frontend deep-linking (ssh/storage), Workspace double-fetch & AbortController race condition, auth token retention on transient errors, timer/resize listener leaks, and modal line-count/disabled-button compliance.


### Versi v0.1.232

Resolved RBAC report scope bypass, X-Forwarded-For brute-force bypass, repeating maintenance reset, agent command/telemetry locking, PTY zombie reaping, frontend polling/WebSocket races, and AssetServersTable action uniformity.


### Versi v0.1.231

Restored MaintenanceWindow type annotation import in server/routers/maintenance.py.


### Versi v0.1.230

Removed hardcoded credentials/ports/versions, fixed remote SSH key no-op and master-admin report masking, extracted router logic to services, standardized agent English logs, and cleaned up UI/tools.


### Versi v0.1.229

- Added `parseUtcDate` in `frontend/src/utils/formatters.js` so naive UTC timestamps parse accurately as UTC (with Vitest regression test).\n- Fixed Light Mode badge/pill background and text contrast in `frontend/src/style.css`.


### Versi v0.1.228

- Fixed MySQL InnoDB 1213 deadlock on `GET /api/commands` in `agent_dispatch_service.py` by checking stale OTA rows via lock-free `SELECT` before updating.


### Versi v0.1.227

- Added `tools/test_browser_e2e.py` for automated authenticated headless-browser E2E verification across all 5 routes, `ServerWorkspaceModal`, and `ServerFullReportModal`.


### Versi v0.1.226

- Fixed missing `AUDIT_CATEGORIES` import in `audit_service.py` (`/api/audit/meta`) and expanded `tools/test_control_plane_suite.py`.


### Versi v0.1.225

- Added Vitest unit test suite (`frontend/vitest.config.ts`, `src/__tests__/controlPlane.spec.ts`) integrated into `tools/ci_check.sh`.\n- Added Alembic migration setup (`server/alembic/`, baseline stamped on `pantau_db`) and `alembic>=1.13.0` in `requirements.txt`.\n- Added `X-Request-ID` and `X-Process-Time-Ms` response tracing in `server/main.py`, `filterHelpers.ts`, and `tools/backup_db.sh`.


### Versi v0.1.224

- Fixed missing constant imports (`_NON_DAEMON_UNITS`, `CRITICAL_SERVICES`, `_SERVICE_ALIASES`, `_NON_HEALABLE_DB_SERVICES`) in `problem_service.py`.


### Versi v0.1.223

- Added route-level lazy loading in `router/index.ts`, async `ServerWorkspaceModal`, and `manualChunks` in `vite.config.js` (zero chunk-size warnings).\n- Added `server/core/time_utils.py` (`utcnow()`) and replaced deprecated `datetime.utcnow()` across 29 backend modules.\n- Added `.github/workflows/ci.yml` for automated Python compile, quality gate, TypeScript typecheck, and Vite production build.


### Versi v0.1.222

- Extracted `server/services/audit_formatters.py` from `audit_service.py` and `server/services/problem_helpers.py` from `problem_service.py`.\n- Converted `useModalEsc.ts`, `useFloatingDropdown.ts`, and `useToast.ts` to strict TypeScript.\n- Added `tools/test_control_plane_suite.py` covering auth, RBAC, report schemas, status codes, and SPA routes.


### Versi v0.1.221

- Replaced cyber-HUD corner brackets (`.hud-corner-tr`/`bl`), neon glows, and background grid with clean enterprise NOC panels (`.noc-panel`) across `style.css` and 40 Vue components.\n- Added strict TypeScript `frontend/src/utils/api.ts` (`apiFetch`, `apiJson`, `extractErrorMessage`).\n- Moved remaining `maintenance.py` and `settings.py` queries into `maintenance_service.py` and `system_service.py`.


### Versi v0.1.220

- Included `action_history` in `build_server_full_report_payload`, `ServerReportSecuritySections.vue`, and `exportReports.js` (CSV & PDF).\n- Moved `status_page.py` summary logic into `system_service.py` and `get_server_note_entry` into `server_inventory_service.py`.\n- Added full Light Mode contrast rules for `bg-noc-*` theme tokens in `style.css`.


### Versi v0.1.219

- Migrated frontend navigation and global state to `vue-router` (`src/router/index.ts`) and `pinia` (`src/stores/controlPlane.ts`) with TypeScript (`tsconfig.json`, `src/types/api.ts`, `vue-tsc --noEmit`).\n- Replaced 441 hardcoded hex background/border classes across 101 components with centralized Tailwind v4 `@theme inline` CSS tokens (`noc-void`, `noc-surface`, `noc-card`, `noc-card-hover`) in `style.css`.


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

### v0.1.213 (2026-12-02)\n- **NOC Label Hygiene:** Replaced exaggerated `Full Server Report` / `Full Report (PDF)` labels with concise, accurate NOC-standard labels (`Server Report`, `Save PDF`, `Server Diagnostic & SLA Summary`) across `WorkspaceTitlebar.vue`, `ServerFullReportModal.vue`, and `exportReports.js`.


### Versi v0.1.212

### v0.1.212 (2026-12-02)\n- **Clear Separation of App Management vs Server Control:** Grouped `Download Full Server Report`, `Edit Server`, and `Delete Server` together in `WorkspaceTitlebar.vue`, keeping `WorkspaceCommandDeck.vue` strictly for direct server-control actions.


### Versi v0.1.211

### v0.1.211 (2026-12-02)\n- **Workspace Toolbar & Blueprint Parity:** Relocated `Download Full Server Report` trigger to `WorkspaceTitlebar.vue` (keeping `WorkspaceCommandDeck.vue` strictly for host control/management actions), and added `Edit Server` and `Delete Server` buttons in `WorkspaceCommandDeck.vue` wired to `EditHostModal` and `DeleteHostModal` inside `WorkspaceChildModals.vue`.


### Versi v0.1.210

### v0.1.210 (2026-12-02)\n- **Full Per-Server Report:** Added `build_server_full_report_payload` in `server/services/report_service.py` and `GET /api/reports/server/{sid}` in `server/routers/reports.py`, `exportServerFullReportCsv` / `printServerFullReportHtml` in `exportReports.js`, `ServerFullReportModal.vue`, and wired the `Download` trigger into `WorkspaceCommandDeck.vue` / `ServerWorkspaceModal.vue` / `WorkspaceChildModals.vue`.


### Versi v0.1.209

### v0.1.209 (2026-12-02)\n- **Unified Download Trigger:** Consolidated `Export CSV` and `SLA Report` in `AssetTableView.vue` into a single `Download` button that opens `ReportPreviewModal.vue` with `Export CSV` and `SLA Report (PDF)` actions.


### Versi v0.1.208

### v0.1.208 (2026-12-02)\n- **Contextual Server vs Endpoint SLA Report:** Passed `:scope="assetCategory"` from `AssetTableView.vue` into `ReportPreviewModal.vue` and `printSlaReportHtml` in `exportReports.js`, so the `Servers` tab renders/exports the Server SLA & Health Report and the `Endpoints & Network` tab renders/exports the Endpoint SLA & Availability Report.


### Versi v0.1.207

### v0.1.207 (2026-12-02)\n- **Asset Inventory SLA Report Visibility:** Removed `v-if="assetCategory === 'servers'"` from the `SLA Report` button in `AssetTableView.vue` so it remains accessible in the Asset Inventory header, and updated `ReportPreviewModal.vue` labels to `Server SLA & Health Report`.


### Versi v0.1.206

### v0.1.206 (2026-12-02)\n- **SLA Report Scoping:** Removed SLA Report trigger/modal from `IncidentView.vue` (retaining CSV export), and scoped `SLA Report` in `AssetTableView.vue` and `exportReports.js` strictly to Server assets.


### Versi v0.1.205

### v0.1.205 (2026-12-02)\n- **SLA Report Performance Optimization (~5,000x Faster):** Refactored `server/services/report_service.py` to aggregate metrics from `SysSnapshotHour` rollups and compute incident/MTTR statistics directly via SQL `GROUP BY` (`10–71 ms` across all ranges `today`/`24h`/`7d`/`30d`/`90d`), preventing reverse-proxy 524 HTML timeouts; added content-type guard in `ReportPreviewModal.vue`.


### Versi v0.1.204

### v0.1.204 (2026-12-02)\n- **CSV Export Accuracy Fixes:** Enforced `ACTIVE`/`CLOSED` status in `IncidentView.vue` CSV export (leaving `Ignored` in its dedicated column), normalized CSV timestamps for Excel, and aligned `AuditView.vue` CSV fields with `/api/audit` response keys.


### Versi v0.1.203

### v0.1.203 (2026-12-02)\n- **Reporting & Export Suite:** Added `server/services/report_service.py` and `server/routers/reports.py` (`GET /api/reports/sla`), `frontend/src/utils/exportReports.js` (UTF-8 BOM CSV + formula-injection guard + A4 print-to-PDF HTML generator), and `ReportPreviewModal.vue`; wired contextual `Export CSV` and `SLA Report` buttons into `IncidentView.vue`, `AssetTableView.vue`, and `AuditView.vue`.


### Versi v0.1.203

### v0.1.203 (2026-12-02)\n- **Reporting & Export Suite:** Added `server/services/report_service.py` and `server/routers/reports.py` (`GET /api/reports/sla`), `frontend/src/utils/exportReports.js` (UTF-8 BOM CSV + formula-injection guard + A4 print-to-PDF HTML generator), and `ReportPreviewModal.vue`; wired contextual `Export CSV` and `SLA Report` buttons into `IncidentView.vue`, `AssetTableView.vue`, and `AuditView.vue`.


### Versi v0.1.202

### v0.1.202 (2026-12-02)\n- **Fix `user.is_viewer` Property Access:** Replaced 13 invalid `user.is_viewer()` method calls with `user.is_viewer` property access in `server/routers/servers.py` (12 endpoints including `fim/ack-all`, `fim/ack`, `services`, `cron`, `packages`, `ssl`, `storage`) and `server/services/agent_dispatch_service.py`.


### Versi v0.1.201

### v0.1.201 (2026-12-01)\n- **Service History & Chart Fixes:** Filtered `(`-prefixed internal helper names in `telemetry_service.py` and `workspace_service.py`, fixed `useWorkspaceServices.js` to reset `historyTarget` on host switch, fixed `ms` Y-axis integer ticks in `usePerfCharts.js`, enabled 1-point rendering in `NocChartCard.vue`, and added timeline timestamps under `WorkspaceServiceHistoryPanel.vue`.


### Versi v0.1.200

### v0.1.200 (2026-12-01)\n- **Range Order Consistency & Service History Charts:** Standardized `PERF_RANGES` order (`Today`, `1h`, `6h`, `24h`, `7d`, `30d`) across `usePerfCharts.js` and `WorkspaceServiceHistoryPanel.vue`, and replaced empty Service History polylines with `NocChartCard` interactive charts for Response Time (ms) and Active Connections.


### Versi v0.1.199

### v0.1.199 (2026-12-01)\n- **Network Throughput Fix:** Updated `_extract_net_ifaces` in `server/services/workspace_service.py` to read `iface`, `rx_rate`, and `tx_rate` keys emitted by `pantau-agent` (with fallback to `name`/`rx_bps`/`tx_bps`), resolving `0 B/s` network throughput charts.


### Versi v0.1.198

### v0.1.198 (2026-12-01)\n- **Chart Crosshair Timestamp Snapping:** Replaced index-based hover lookup with timestamp-based `findNearestPointIndex` in `NocChartCard.vue` / `usePerfCharts.js` so crosshair & dot stay aligned with the mouse cursor on `7d`/`30d` ranges, positioned tooltips dynamically above hovered points, and fixed `server.hardware.cpu.cores` capacity badge lookup in `WorkspacePerfCharts.vue`.


### Versi v0.1.197

### v0.1.197 (2026-12-01)\n- **Performance Chart Blueprint Parity:** Refined `NocChartCard.vue` and `WorkspacePerfCharts.vue` with centered compact legend pills (`showLegend` only on multi-series/disk/network charts), mount size labels in Disk Usage, glowing outer hover ring, and centered floating tooltip.


### Versi v0.1.196

### v0.1.196 (2026-12-01)\n- **Compact Proportional Real-Time Metrics:** Redesigned `WorkspaceMetricsStrip.vue` into a single compact card with inline label/value chips, dynamic min/max auto-scaled 10m sparklines (fixing `mem_pct` hover readout), and balanced `7:5` grid proportions in `WorkspaceOverviewTab.vue`.


### Versi v0.1.195

### v0.1.195 (2026-12-01)\n- **WorkspaceCommandDeck Alignment:** Aligned the unified workspace control bar to the right (`justify-end`) in `WorkspaceCommandDeck.vue`.


### Versi v0.1.194

### v0.1.194 (2026-12-01)\n- **UI/UX Ergonomics & Layout:** Relocated Dashboard NOC Wallboard Fullscreen toggle to top-right `Navbar.vue`, standardized all table `Actions` triggers to `26x26px` icon-only buttons, and unified `WorkspaceCommandDeck.vue` controls into a single toolbar layout.\n- **Asset Incidents Workflow:** Updated `ProblemDetailModal.vue` (`insideWorkspace` prop & `isClosed` state) so closed incidents opened from `WorkspaceProblemsTab.vue` display a `CLOSED` status banner/badge and hide `Open Asset Details`, `Acknowledge`, `Ignore Incident`, and `Terminate SSH Session`, leaving only `Close`.\n- **Interactive Performance Charts:** Enriched `/api/servers/{sid}/perf` in `server/services/workspace_service.py` with `load5`, `load15`, per-mount disk percentages, and per-interface network rates; added `NocChartCard.vue` and upgraded `WorkspacePerfCharts.vue` with Catmull-Rom cubic splines, Y/X axis ticks, capacity badges, network interface selector, clickable series legends with Cur/Avg/Max stats, and floating hover tooltips.


### Versi v0.1.193

Refactored servers.py (1932->362L), users.py (736->187L), files.py (716->249L), api_agent.py (648->147L), terminal.py (642->209L), problems.py (576->105L), and probes.py (464->81L) into dedicated service modules.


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

### v0.1.124 — Perbaikan Default created_at pada ProbeTarget & Safe JSON Error Parsing\n- **Fix Insert ProbeTarget (server/models/probe.py, server/routers/probes.py)**: Mengubah created_at dan checked_at memakai default Python datetime.utcnow serta mengisi created_at eksplisit saat POST /api/probes.\n- **Safe JSON Parsing (EndpointFormModal.vue, AddHostModal.vue)**: Menggunakan res.json().catch(() => ({})) agar respons non-JSON tidak memicu error parse JSON.


### Versi v0.1.123

### v0.1.123 — Dukungan Tombol Fisik Escape di Seluruh Modal\n- **Global Escape Stack (frontend/src/utils/useModalEsc.js)**: Menambahkan composable useModalEsc berbasis capture-phase stack agar tombol fisik Esc selalu menutup modal paling atas secara instan, termasuk saat fokus berada di luar input.\n- **Cakupan Penuh 26 Modal**: Menerapkan useModalEsc pada seluruh modal Assets, Incidents, Dashboard, Settings/RBAC, Terminal Confirm/Unlock, AptTaskRunner, RemoteFileManager, ServiceLog, dan NocConfirmModal.


### Versi v0.1.122

### v0.1.122 — Izinkan Target Lokal/Loopback & Uji Otomatis Saat Simpan Endpoint\n- **Target Lokal/Loopback (server/services/probe_service.py)**: Mengizinkan probing ke 127.0.0.1/localhost untuk layanan lokal NOC sambil tetap memblokir cloud metadata/link-local (169.254.x.x), multicast, dan unspecified.\n- **Auto-Verify Saat Simpan (server/routers/probes.py)**: POST /api/probes dan PUT /api/probes/{pid} kini langsung mengeksekusi probe sebelum merespons sehingga status dan latensi langsung terbarui saat disimpan.


### Versi v0.1.121

### v0.1.121 — Perbaikan Content-Type JSON di apiFetch & Error Formatting\n- **Auto Content-Type JSON (frontend/src/utils/api.js)**: apiFetch kini otomatis menambahkan header Content-Type application/json ketika body berupa string JSON, serta menambahkan helper extractErrorMessage.\n- **Anti-[object Object] Toast (useToast.js, EndpointFormModal.vue, AddHostModal.vue)**: Menjamin array/objek error validasi FastAPI (422) selalu diformat menjadi pesan teks yang terbaca.


### Versi v0.1.120

### v0.1.120 — Model Severity 3-Tingkat, Insiden Endpoint, RBAC Scoped & Linked Endpoints di Dasbor\n- **Model Severity 3-Tingkat (problem_service.py, probe_service.py, AddHostModal, EditHostModal, EndpointFormModal)**: Mendukung tier 1 (Production Crucial: Danger/Critical), tier 3 (Production Standard: Critical/Warning), dan tier 2 (Non-Production: Warning).\n- **Insiden Endpoint Otomatis (probe_service.py, problems.py)**: Endpoint down/degraded kini otomatis membuat dan me-resolve ServerProblem (probe_failed / probe_degraded) serta tampil di Active & Resolved Incidents termasuk endpoint standalone.\n- **RBAC Scoped Operator & UX (EndpointFormModal.vue, AssetTableView.vue, AddHostModal.vue)**: Menyembunyikan opsi Standalone/External dan memilih otomatis aset pertama untuk operator terbatas, menyimpan posisi sub-tab, serta panduan setup 2-langkah di AddHostModal.\n- **Linked Endpoints di Dasbor (servers.py, DashboardView.vue)**: Menampilkan badge pasif dengan tooltip daftar endpoint pada kolom Asset (mode Tabel) dan daftar mini endpoint pada kartu server (mode Grid).


### Versi v0.1.119

### v0.1.119 — Perbaikan Modal Tambah Endpoint & Paritas Blueprint AddHostModal\n- **Perbaikan Mounting Modal Endpoint (AssetTableView.vue)**: Memindahkan EndpointFormModal keluar dari blok kondisional servers agar tombol + Add Endpoint dan Edit berfungsi penuh.\n- **Paritas Blueprint Add Server (AddHostModal.vue, servers.py)**: Melengkapi form pendaftaran server dengan chip pilihan grup, tags, notes, platform_override, proteksi Proxmox HA dinamis, is_isolated_net, allow_web_terminal, dan perintah printf satu baris untuk /etc/pantau/agent.conf.


### Versi v0.1.118

### v0.1.118 — Sub-Tab Klasifikasi Aset (Servers & Endpoints/Network) di Asset Inventory\n- **Backend Probing ()**: Menambahkan endpoint `POST /api/probes/test-adhoc`, dukungan penyimpanan field `tier`, dan filter protokol `web` (`http`/`https`).\n- **Sub-Tab Klasifikasi Aset (, )**: Menyatukan inventaris **Servers** dan **Endpoints & Network** (Web HTTP/HTTPS, ICMP Ping, TCP Port) dalam satu halaman *Asset Inventory* lengkap dengan KPI strip, filter protokol/status, dan menu `Actions ▾`.\n- **Modal Endpoint & Riwayat (, , )**: Menambahkan form dinamis Tambah/Edit Endpoint dengan tombol **Test Connection** sebelum simpan, visualisasi tren latensi riwayat pengecekan, serta perintah setup agen siap salin di `AddHostModal`.


### Versi v0.1.117

### v0.1.117 — Peningkatan Skala UI & Kerapian Spasi Tabel/KPI untuk Zoom 150%\n- **Skala Global Moderat ()**: Menetapkan `html { font-size: 17px; overflow-x: hidden; }` dan `body { font-size: 14.5px; }`, serta menaikkan breakpoint `.dash-kpi-grid` ke `max-width: 1220px`.\n- **Spasi Tepi Tabel & KPI ()**: Memberikan padding tepi `pl-4`/`pr-4` dan `px-3.5` pada kolom metrik tabel *Asset Status & Performance* serta *Active Incidents*, `flex-wrap` pada kartu KPI 1, dan membatasi lebar deskripsi insiden (`max-w-md xl:max-w-xl`).\n- **Proteksi Tinggi Modal ()**: Mengubah `min-h-[620px]` menjadi `min-h-[min(620px,90vh)]` agar aman pada layar laptop di zoom 150%.


### Versi v0.1.116

### v0.1.116 — Standardisasi Total Output Agen ke Bahasa Inggris (Agent v4.11.31)\n- **Agen v4.11.31 ()**: Menerjemahkan seluruh sisa output Bahasa Indonesia pada `get_package_logs`, `clear_package_cache`, `_run_apt_inner`, `fetch_log_lines`, `collect_available_logs`, `collect_fim`, `pantau-file`, dan error terminal ke Bahasa Inggris baku NOC.


### Versi v0.1.115

### v0.1.115 — Standardisasi Bahasa Inggris pada Seluruh Output Agen\n- **Output Agen Baku NOC ()**: Mengubah seluruh pesan hasil perintah, error firewall, manajemen user/TTY, port health check, FIM, OTA update, kontrol host, dan error  ke Bahasa Inggris baku agar konsisten di seluruh antarmuka web.


### Versi v0.1.114

### v0.1.114 — Perbaikan Token Autentikasi pada Modal Riwayat Paket\n- **Perbaikan Auth Token ()**: Mengubah pembacaan token dari `localStorage.getItem('token')` menjadi `localStorage.getItem('pantau_token')` agar header `Authorization: Bearer` terkirim ke `/api/logs/request`.


### Versi v0.1.113

### v0.1.113 — Standardisasi Istilah Acknowledge Incident pada Audit Log\n- **Standardisasi Label & Pesan Audit (, )**: Mengganti `Mark Incident Handled` menjadi `Acknowledge Incident` serta `Incident marked as handled` / `handled mark cleared` menjadi `Incident acknowledged` / `Incident acknowledgement cleared`.


### Versi v0.1.112

### v0.1.112 — Sinkronisasi Status Acknowledged Saat Insiden Diabaikan\n- **Auto-Acknowledge pada Ignore Insiden ()**: Endpoint `POST /api/problems/{pid}/ignore` kini otomatis mengisi `acknowledged_at` dan `acknowledged_by` jika belum ditangani sebelumnya.\n- **Auto-Acknowledge pada Ignore Service & Pewarisan Kebijakan (, )**: Pengabaian service yang memiliki insiden aktif `service_down` serta insiden baru yang mewarisi kebijakan *ignore* aktif kini juga otomatis menandai status `acknowledged`.


### Versi v0.1.111

### v0.1.111 — Perbaikan Kelelahan Pool Koneksi DB & Pemblokiran Event Loop\n- **Non-Blocking Long-Poll Agent ()**: Mengganti `Depends(get_server_by_agent_key)` pada `/api/agent/file-requests` dengan `_get_cached_server_id` via `asyncio.to_thread` sehingga sesi DB tidak ditahan selama 15 detik *long-poll*.\n- **Pembersihan Sesi Tak Terpakai ()**: Menghapus `Depends(get_db)` yang tidak terpakai pada `api_agent_terminal_stdout` dan `api_agent_terminal_close`, serta menjalankan `_get_cached_server_id` melalui `asyncio.to_thread`.\n- **Isolasi Threadpool Background Loop (, `server/services/probe_service.py`)**: Memindahkan eksekusi kueri DB sinkron di `_stale_monitor_loop`, `_retention_loop`, dan `run_due_probes` ke `asyncio.to_thread` agar *asyncio event loop* tetap responsif.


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

- **Enforce Zero-Knowledge Master Admin:** Akun `master-admin` disembunyikan secara absolut dari pandangan Operator (penyaringan baris pada `GET /api/users`, penyembunyian kartu KPI counter di UI, dan respons netral `404 Not Found` saat dicoba dimanipulasi oleh akun non-master-admin).\n- **Audit Trail Masking:** Menyamarkan otomatis seluruh aktivitas Master Admin menjadi aktor `"Sistem"` dan menyembunyikan Master Admin dari filter pencarian bagi Operator.\n- **Strict Permissions Guard:** Mengunci hak mengubah wewenang (`permissions`) operator lain secara eksklusif hanya untuk Master Admin.\n- **Viewer Isolation Guard:** Memblokir seluruh akses mutasi, pengelolaan pengguna, pengaturan profil sendiri, dan audit trail bagi akun Viewer.


### Versi v0.1.45

- **Universal Teleport Action Dropdown:** Menerapkan `<Teleport to="body">` dan kalkulasi posisi `fixed` pintar (drop-up/drop-down) pada seluruh tabel aplikasi (`AssetTableView.vue`, `WorkspaceServicesPortsTab.vue`, `WorkspaceProcessesTab.vue`, `RemoteFileManagerModal.vue`), melenyapkan tuntas isu clipping batas scroll container.\n- **Fix TDZ Runtime Bug:** Memperbaiki urutan inisialisasi `activeSSHSessions` sebelum `subTabs` pada `ServerWorkspaceModal.vue`.


### Versi v0.1.44

- **Fix Dropdown Clipping:** Mengimplementasikan `<Teleport to="body">` dan perhitungan posisi `fixed` pintar (drop-up/drop-down) pada menu dropdown tindakan tabel pengguna (`SettingsView.vue`), melenyapkan isu terpotong pada batas container `overflow-x-auto`.\n- **Streamlined Modal Architecture:** Menyempurnakan alur kerja manajemen pengguna menjadi tabel satu kolom penuh (`full-width`) dengan seluruh mutasi berbasis modal terpadu (`AddUserModal.vue`, `EditSelfModal.vue`, `EditPermsModal.vue`, `ResetPasswordModal.vue`, `RecoveryCodesModal.vue`).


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

- Mengadopsi matriks 16 izin granular (OPERATOR_PERMISSIONS) pada backend server/routers/users.py dan frontend SettingsView.\n- Menambahkan 4 preset wewenang operator: Sudo Penuh, Pemeliharaan, Monitoring L1, dan Kosongkan.\n- Menerapkan pendelegasian cakupan server (Server Scope): Semua Server (Global) atau Server Tertentu via allowed_server_ids.\n- Membangun Modal Edit Pengguna (EditUserModal.vue) untuk menyunting peran, status, izin modular, dan cakupan server secara interaktif.\n- Menambahkan endpoint metadata /api/users/meta/metadata dan endpoint update user PUT /api/users/{id}.\n- Memecah komponen modal secara modular: AddUserModal.vue, EditUserModal.vue, dan ResetPasswordModal.vue (<250 baris).\n- Memutakhirkan seluruh kamus i18n bilingual untuk 16 izin, preset, dan cakupan server.


### Versi v0.1.36

- Membangun endpoint profil mandiri dan ganti password di server/routers/users.py.\n- Membangun direktori akun pengguna di SettingsView.vue dengan kapabilitas tambah user, reset password, dan toggle status.\n- Menerapkan proteksi integritas akun: larangan hapus akun sendiri dan master-admin.\n- Melengkapi seluruh kamus bilingual i18n dan menambahkan sakelar bahasa terpadu di Navbar.\n- Menyembunyikan otomatis bilah kontrol paginasi jika baris data <= 10.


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

- Menyelaraskan basis data operasional utama backend ke pantau_db sehingga seluruh 10 server klien armada Linux aktif langsung terpantau secara real-time via daemon systemd resmi.\n- Menegakkan Kebijakan Kemurnian Dokumentasi (Zero-Mention Policy) pada README.md dan DEVELOPMENT.md.\n- Memperbarui sistem pelaporan insiden, durasi insiden aktif, dan tooltip tindakan pada modal diagnosa insiden.\n- Memperbarui pembukuan aturan permanen sistemik di GEMINI.md dan AGENTS.md.


### Versi v0.1.17

- Memperbaiki bug 405 Method Not Allowed pada /api/commands/{cmd_id}/status dan endpoint file/terminal requests agen.\n- Memodularisasi 11 sub-tab modal workspace ke komponen terpisah di components/workspace/tabs/ sesuai aturan arsitektur (<250 baris).\n- Menegakkan Quality Gate i18n Anti-Hardcode pada WorkspacePackagesTab dan menyinkronkan kamus bilingual en/id.\n- Menguji integritas sistem dan algoritma telemetri dengan tingkat kelulusan 100%.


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

- Dialog taktis durasi pemeliharaan terukur (30m, 1h rekomendasi, 4h, 24h, atau manual).\n- Input alasan pemeliharaan dan pencatatan audit log.\n- Auto-expiry di basis data saat batas waktu tercapai.\n- Peredaman evaluasi insiden/alarm baru di problem_service saat mode pemeliharaan aktif.\n- Indikator status amber di header workspace, toolbar, tabel armada, dan dasbor makro pasif.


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
