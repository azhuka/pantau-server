# Pantau Server — Spesifikasi Model Frontend (Perancangan hingga Operasional)

Dokumen ini menjelaskan secara menyeluruh bagaimana frontend **Pantau Server** (`frontend/`, `v0.5.79`) dirancang, dibangun, diverifikasi, dirilis, dan digunakan dalam operasional sehari-hari. Setiap konsep didefinisikan di **satu tempat** tanpa pengulangan, memisahkan **fakta aktual sistem (*as-is*)** dari **target perombakan (*to-be*)**.

---

## 1. Gambaran Sistem & Peran Frontend

Pantau Server adalah *control plane* monitoring dan operasi Linux self-hosted untuk NOC dan sysadmin. Frontend bertindak sebagai **antarmuka tunggal operator** di atas backend FastAPI, database MySQL/MariaDB (`pantau_db`), dan agen Go (`pantau-agent`).

```text
pantau-agent (Go static binary) ──► FastAPI Backend (server/routers/*) ──► MySQL (pantau_db)
                                              ▲
                                              │ REST JSON (cookie + CSRF) / WebSocket (PTY)
                                              ▼
                                    Vue 3 SPA (frontend/)
```

**Prioritas perangkat:**
1. **Desktop NOC (`≥ 1280px` sampai ultra-wide)** — layar utama: navigasi penuh, tabel padat terbaca sekali pandang, terminal SSH & file manager nyaman.
2. **Tablet (`768px–1279px`)** — sidebar otomatis *collapse* ke mode ikon.
3. **Mobile (`< 768px`)** — fokus pemantauan dan respons darurat (ringkasan status, insiden aktif, detail host baca-saja, acknowledge, reboot bila berizin).

**Hierarki aturan:** Aturan Global → [`GEMINI.md`](../GEMINI.md) → [`AGENTS.md`](../AGENTS.md) → dokumen ini. Setiap perubahan desain yang mengubah aturan lama (misalnya pola navigasi host atau struktur dashboard) wajib disinkronkan di `GEMINI.md` sebelum implementasi.

---

## 2. Stack Teknologi & Perkakas Pengembangan

| Lapisan | Teknologi (`frontend/package.json`) | Peran |
|---|---|---|
| Framework | Vue `^3.5.44` (Composition API) | Rendering SPA reaktif |
| Build | Vite `^8.3.6` + `@vitejs/plugin-vue` | Dev server, HMR, bundle produksi |
| Routing | Vue Router `^4.6.5` (`createWebHistory`) | Navigasi halaman & guard RBAC |
| State | Pinia `^3.0.4` | State terpusat lintas halaman |
| Styling | Tailwind CSS `^4.3.5` + CSS variables | Layout utility & token semantik |
| Ikon | `lucide-vue-next ^1.0.0` | Ikon vektor konsisten (tanpa emoji) |
| Terminal | `xterm ^5.3.0` + `xterm-addon-fit` | Web PTY `/bin/bash` interaktif |
| Kualitas | TypeScript `^6.0.3`, `vue-tsc`, Vitest `^5.1.2`, `@vue/test-utils`, `happy-dom` | Type-check & unit test |

**Celah teknis saat ini (*as-is*):**
- Campuran file `.js` dan `.ts` (sebagian composable dan formatter masih JS).
- Duplikasi inline `<svg>` di samping `lucide-vue-next`.
- Belum ada pemeriksaan statis untuk menolak warna hardcode Tailwind di luar file token.

**Target (*to-be*):**
- Pertahankan stack inti; seragamkan ikon ke `lucide-vue-next`, migrasikan `.js` → `.ts` bertahap, dan gunakan struktur folder jelas: `layouts/` (shell), `views/` (route), `components/ui/` (primitif), `components/domain/` (fitur NOC), `stores/` (per domain), `styles/tokens.css` (satu sumber token).

---

## 3. Integrasi Backend, Keamanan & Model Peran

### 3.1 Kontrak API & Autentikasi (`frontend/src/utils/api.ts`)
- Seluruh panggilan HTTP memakai `apiFetch` / `apiJson` dengan `credentials: 'include'`.
- Permintaan mutasi (`POST`, `PUT`, `PATCH`, `DELETE`) otomatis menyertakan header `X-CSRF-Token` yang dibaca dari cookie `pantau_csrf`.
- Domain router backend (`server/routers/`) yang dikonsumsi frontend:
  - **Sesi & Akses:** `auth`, `users`, `trusted_ssh`, `audit`
  - **Inventaris & Telemetri:** `servers`, `probes`, `network_devices`, `status_page`
  - **Insiden & Notifikasi:** `problems`, `messages`, `maintenance`, `reports`
  - **Kontrol Langsung & Pengaturan:** `terminal` (WebSocket PTY), `files`, `settings`
- Error API dinormalisasi oleh `extractErrorMessage()` dari field `detail`, `error`, atau `message`.

### 3.2 Hierarki Peran (RBAC) & Proteksi Operasional
| Peran | Akses Halaman | Hak & Batasan |
|---|---|---|
| **Master Admin** (`is_master_admin`) | Semua halaman | Akses penuh. Identitas disembunyikan mutlak (*zero-knowledge*) dari peran lain di counter, tabel, API (`404`), dan audit trail (disamarkan sebagai `System`). |
| **Operator** | Dasar + `Audit` (`can_audit`) / `Settings` (`can_manage_users` atau `can_manage_viewers`) | Aksi host sesuai 16 izin granular (`can_server_control`, `can_manage_servers`, `can_terminal`, `can_file_manager`, `can_apt`, `can_probing`, dll.). Dilarang mengubah izin operator lain atau menghapus diri sendiri/Master Admin. |
| **Viewer** (`is_viewer`) | Pemantauan dasar | Murni *read-only*, tanpa *self-edit*, hanya aksi `View` pada baris tabel. |

**Pengaman aktif:**
- **Step-up Lease + TOTP 2FA:** Melindungi akses Web Terminal dan Remote File Manager.
- **Proteksi Proxmox HA (`is_proxmox_ha = 1`):** `Power OFF` non-aktif di UI dan ditolak di backend.
- **Respons `401`/`403`:** Langsung memicu `resetSessionState()` (batalkan request *in-flight*, kosongkan memori, tutup overlay, arahkan ke login).
- **Validasi akses aset:** Link dari insiden/pesan divalidasi terhadap daftar aset yang boleh diakses pengguna.
- **Keamanan rendering:** Larang `v-html` untuk log atau data eksternal tanpa sanitasi.
- **Target:** Satukan pengecekan izin ke satu helper `can(permission)` yang dipakai bersama oleh route guard, menu, dan tombol.

---

## 4. Arsitektur Informasi, Navigasi & Alur Data

### 4.1 Peta Halaman (Routes)
| Route | Peran Halaman | Status Saat Ini |
|---|---|---|
| `/login` | Masuk operator (dengan TOTP 2FA bila aktif) | Masih modal kondisional (`LoginModal.vue`) |
| `/` | **Dashboard:** ringkasan makro pasif (KPI 3-kartu, insiden aktif, inventaris utuh) | Aktif (`DashboardView.vue`) |
| `/incidents` | **Incidents:** Active, Resolved, Potential Risks | Aktif (`IncidentView.vue`) |
| `/assets` | **Asset Inventory:** Servers, Endpoints, Network Devices | Aktif (`AssetTableView.vue`) |
| `/hosts/:id/:tab?` | **Host Workspace:** inspeksi & kontrol satu host dengan URL shareable | **Belum ada route** — masih dikelola state Pinia di `App.vue` |
| `/audit` | **Audit Trail:** kronologi aktivitas operator | Aktif (`AuditView.vue`) |
| `/settings/:section?` | **Settings:** profil, 2FA, direktori pengguna, Master Control, thresholds, AI Advisor | Aktif (`SettingsView.vue`) |

### 4.2 Navigasi & Sub-Tab Host
- **Menu utama** (`src/config/navigation.ts` sebagai sumber tunggal):
  - *Monitoring:* `Dashboard` (`1`), `Incidents` (`2`, dengan angka insiden aktif bila `> 0`)
  - *Inventory:* `Asset Inventory` (`3`)
  - *Administration:* `Audit Trail` (`4`), `Settings` (`5`)
- **Sub-navigasi Host** (`WorkspaceSubTabsBar.vue`):
  - *Monitoring:* `overview`, `problems`, `logs`
  - *System & Network:* `services`, `ports`, `processes`, `cron`, `packages`
  - *Security:* `firewall`, `accounts`, `fim`, `ssl`
  - *Administration:* `settings`
- **Celah saat ini:** Auto-routing insiden di `controlPlane.ts` mengarah ke `ssh` dan `storage`, tetapi keduanya tidak terdaftar pada `CATEGORY_MAP` di `WorkspaceSubTabsBar.vue`. Wajib disatukan dalam satu peta resmi `INCIDENT_KEY -> TARGET_TAB`.

### 4.3 Alat Operator (Tools) & Relasi Antar-Fitur
- **Akses & Operasi Langsung:** Terminal SSH (`xterm.js`), Remote File Manager + Text Editor.
- **Pemeliharaan Sistem:** Maintenance Mode, `Update OS`, `Upgrade OS` (`AptTaskRunner` yang dapat lanjut ke Fix / Reboot), `Reboot`, `Power OFF`.
- **Investigasi & Laporan:** Server Full Report, Storage Analysis (`StorageTriageModal.vue`), User Activity, Service/Package Logs, AI Health Advisory.
- **Tindak Lanjut Insiden:** Problem Detail, Acknowledge, Ignore, Approve SSH, Terminate SSH, Endpoint History.
- **Alur lintas-fitur:** Navigasi dari Dashboard / Incidents / Message Box ke Host atau Tab Logs wajib meneruskan konteks lewat URL query (`?from=incidents&tab=logs&source=nginx`) agar pengguna selalu bisa kembali dengan tombol *Back*.

### 4.4 State Management, Sinkronisasi & Persistensi
- **Kondisi saat ini:** Satu store besar (`controlPlane.ts`) mencampur auth, domain data (`servers`, `problems`, `messages`), polling, dan state modal.
- **Target:** Pisah menjadi `authStore`, `assetsStore`, `incidentsStore`, `messagesStore`, `uiStore`.
- **Polling & kesegaran data:**
  - Data utama disinkronkan tiap `3 detik` dengan `AbortController` dan pengaman anti-tumpang tindih.
  - Deteksi versi `/api/system/version` tiap `20 detik` — tampilkan banner *"New version available — Reload"*, jangan reload paksa di tengah pekerjaan operator.
  - **Target:** Perlambat/jeda polling saat tab browser tidak aktif (*Page Visibility API*).
- **Pembagian persistensi state:**
  - *URL / Route:* host ID, tab aktif, filter utama, sort, nomor halaman.
  - *`localStorage`:* tema, kepadatan tabel, collapse sidebar, preferensi kolom tabel.
  - *Memori Pinia:* data telemetri live, toast, draft form sementara.

---

## 5. Tata Letak Ruang & Sistem Visual

### 5.1 Shell Tunggal Aplikasi (Mengganti Layout Ganda)
- **Masalah saat ini:** `App.vue` memiliki `Navbar` horizontal + `footer` `fixed` (`pb-28 sm:pb-32`) + `max-w-[1650px]`, lalu saat membuka host muncul *layout kedua* (`WorkspaceTitlebar` + `WorkspaceCommandDeck` + sidebar sticky) beserta tray melayang kanan bawah (`z-[100040]`).
- **Target (1 Shell Konsisten):**
  - **Kiri (Sidebar, `220px–240px`, *collapse* ke `56px`):** navigasi utama; saat di `/hosts/:id`, menampilkan sub-navigasi host terstruktur.
  - **Atas (Header Tunggal, `48px–52px`):** kiri = judul/breadcrumb & host switcher; kanan = status kesegaran data (`Live` / `Stale` / `Offline`), pesan operator, dan menu akun.
  - **Tengah (Canvas):** lebar penuh untuk tabel/monitoring padat; batas lebar baca (`max-w`) khusus untuk form & laporan.
  - **Bawah:** tanpa footer `fixed` dan tanpa tray melayang; status koneksi ada di header, progres tugas panjang di banner atas konten.
  - **Kanan:** *slide-over drawer* opsional untuk detail cepat; pojok kanan bawah khusus untuk `Toast`.

### 5.2 Kedalaman, Radius & Skala Z-Index
- **Surface:** flat/solid tanpa radial gradient dan tanpa `backdrop-filter: blur` pada panel data. Kedalaman cukup lewat 3 tingkat surface + border tipis `1px`; shadow hanya untuk elemen melayang (modal, dropdown, toast).
- **Border Radius:** `--radius-sm: 4px` (tombol tabel, tag), `--radius-md: 6px` (tombol, input, select, menu), `--radius-lg: 8px` (panel, kartu, tabel, modal), `--radius-full: 9999px` (dot status & avatar).
- **Z-Index (menggantikan nilai acak `z-30` s.d. `999999`):** `--z-base: 0` · `--z-sticky: 100` · `--z-nav: 200` · `--z-drawer: 300` · `--z-modal: 400` · `--z-popover: 500` · `--z-toast: 600`.

### 5.3 Warna & Tema
- **Masalah saat ini:** 4 sumbu kustomisasi (5 `uiStyle` × 8 `theme` × 5 `accent` × 2 `density` = **400 kombinasi**), banyak `!important`, dan kelas warna Tailwind mentah (`gray-*`, `slate-*`, `cyan-950`) di komponen.
- **Target:** **2 tema solid saja** (`Dark` default NOC + `Light`) dengan **1 aksen utama**. Semua komponen wajib memakai CSS variable semantik (`--bg-*`, `--text-*`, `--border-*`, `--status-*`, `--accent-*`).
- **Makna warna status (eksklusif untuk status nyata):**
  - `ok` (hijau): normal / online
  - `info` (biru): informasi non-ancaman
  - `warning` (kuning): potensi gangguan
  - `critical` (oranye): layanan utama terganggu/mati, SSH ilegal
  - `danger` (merah): host offline, disk read-only, kernel panic
  - `neutral` (abu): tidak aktif / ignored / metadata

### 5.4 Tipografi & Format Data
- **Font:** Sans sistem (`Inter`, `-apple-system`, `Segoe UI`, `Roboto`) untuk **seluruh teks UI**. Monospace (`JetBrains Mono` + `tabular-nums`) **hanya** untuk IP, hostname, port, path, kernel, versi, log, perintah, terminal, dan angka telemetri.
- **Skala ukuran (minimum `11px`, larang `9px`/`10px`):** `11px` (badge/micro), `12px` (metadata/header tabel), `13px` (isi tabel/nav), `14px` (body), `16px` (judul panel), `20–24px` (judul halaman & KPI utama).
- **Format baku (`src/utils/formatters.js`):**
  - Persentase: integer di tabel (`78%`), 1 desimal di grafik/tooltip (`78.4%`).
  - Byte: basis `1024`, 1 desimal (`B` s.d. `PB`).
  - Nilai tidak tersedia: `—` (jangan ganti `0`).
  - Waktu: 24 jam (`DD Mon HH:mm` di tabel; lengkap + zona waktu dinamis di tooltip, hapus hardcode `WITA`).
  - Relatif: `Xs/m/h/d ago` atau `Never`. Durasi/uptime: `Xd Yh`, `Xh Ym`, `Xm`, `Xs`.

---

## 6. Bahasa, Istilah & Kontrak Komponen

### 6.1 Bahasa & Glosarium Baku
- UI eksklusif **Bahasa Inggris baku NOC/sysadmin** (hapus sisa [`src/i18n/id.js`](../frontend/src/i18n/id.js) dan `nav_switch_lang`).
- Kapitalisasi: **Title Case** untuk judul, menu, tab, header tabel, label tombol; **Sentence case** untuk deskripsi, tooltip, toast, dan empty state.
- Istilah wajib: `Assets` (semua perangkat; dilarang `fleet`/`armada`), `Host` (mesin Linux; dilarang `node`/`Asset Host`), `Endpoint`, `Network Device`, `Tools` (`Alat`), `Host Workspace` / `Server Details` (dilarang `Investigate`), `Active Incidents`, `Active SSH Sessions`, `Terminate SSH Session`, `Storage Analysis`, `Acknowledge` / `Acknowledged` (dilarang `Handled`), `Triggered At` (bukan `Time`), status host `Online` / `Offline` / `Stale` / `Maintenance` (buang `up`/`down`), severity 4-tingkat `Danger` / `Critical` / `Warning` / `Info` (buang `High`).

### 6.2 Primitif Komponen & Indikator
- **Indikator (tanpa tampilan menyerupai tombol pada metadata pasif):**
  - Dot + teks polos untuk status host (`Online`, `Offline`, `Stale`, `Maintenance`).
  - Badge lembut untuk severity & status penanganan.
  - Bar tipis `4–6px` untuk utilitas CPU/RAM/Storage.
  - Teks polos untuk metadata statis (platform, versi agen, jumlah item, `Proxmox HA`).
- **Tombol (`BaseButton`):** 3 ukuran (`sm: 26px` tabel, `md: 32px` toolbar/form, `lg: 36px` modal/CTA), 4 varian (`primary`, `secondary`, `ghost`, `danger`). Aksi kritis (`Update OS`, `Upgrade OS`, `Reboot`, `Power OFF`) wajib ikon + label teks. Semua tombol ikon punya `title` + `aria-label`; non-aktif memakai `opacity: 0.38`, `cursor: not-allowed`, dan alasan di `title`.
- **Dropdown (`BaseSelect`, `BaseActionMenu`):** wajib `<Teleport to="body">`, auto-flip tepi layar, klik-luar menutup, navigasi keyboard penuh, tanpa `font-mono` pada teks menu.
- **Tabel & Paginasi (`BaseTable`, `NocTablePagination`):** header Title Case sticky; teks rata kiri, angka rata kanan (`tabular-nums`); kolom `Actions` seragam dalam satu tabel (1–2 aksi inline `26px`, >2 aksi dropdown `Actions ▾`, Viewer ikon `View`). Dashboard tetap tanpa mutasi dan tanpa paginasi. Paginasi tabel sekunder sembunyi otomatis jika total baris `≤ 10`, reset ke halaman `1` saat filter/sort berubah, dan membatasi ukuran halaman maksimum (`100`–`200`) pada log/dataset besar.
- **State (`StateBlock`):** 4 mode resmi untuk seluruh tabel & panel — `loading`, `empty`, `empty-filtered` (dengan tombol `Clear Filters`), dan `error` (dengan tombol `Retry`).

### 6.3 Interaksi, Umpan Balik & Aksesibilitas
- **Siklus Close / Exit & Konfirmasi:**
  - `Esc` (`useModalEsc.ts`) menutup tepat 1 lapis teratas; klik backdrop tidak menutup modal kerja.
  - Data baca-saja → langsung tutup; form/editor kotor → konfirmasi *Discard / Stay*; tugas latar belakang → pisah tombol **Hide (Keep Running)** vs **Cancel Task**; aksi destruktif (`Delete`, `Reboot`, `Power OFF`, `Terminate SSH`) → modal konfirmasi yang menyebut target host dan konsekuensi.
- **4 saluran umpan balik (tanpa tumpang tindih):**
  1. *Inline button state* → aksi cepat (`Saving...`, `Syncing...`).
  2. *Toast kanan bawah (4–6 detik)* → hasil aksi & info singkat.
  3. *Modal konfirmasi* → aksi berisiko.
  4. *Banner atas* → kondisi sistemik (`Danger` incident, `Stale`/`Offline` koneksi backend, tugas APT berjalan, versi baru tersedia).
- **Shortcut & Aksesibilitas:** `1`–`5` (halaman), `/` (cari), `[` / `]` (host sebelumnya/berikutnya), `Esc` (tutup lapis teratas), `?` (daftar shortcut). Ring `:focus-visible` global berbasis aksen, *focus trap* di modal, kontras teks `≥ 4.5:1` di kedua tema, dan nol emoji.

---

## 7. Siklus Pengembangan, Verifikasi & Rilis ke Produksi

Tahapan wajib dari perubahan kode sampai frontend aktif digunakan operator:

1. **Perancangan & Sinkronisasi Aturan:** Pastikan keputusan perubahan sudah tercatat di dokumen ini (dan `GEMINI.md` / `DEVELOPMENT.md` bila mengubah konvensi/arsitektur).
2. **Implementasi Bertahap:** Ubah kode pada lapisan yang tepat (token → primitif UI → layout → halaman/fitur → store) dengan diff sekecil mungkin.
3. **Verifikasi Lokal:**
   ```bash
   # Backend syntax check
   /home/bos/pantau-server/env/bin/python3 -m compileall -q /home/bos/pantau-server/server

   # Frontend typecheck, unit test, and production build
   npm --prefix /home/bos/pantau-server/frontend run typecheck
   npm --prefix /home/bos/pantau-server/frontend run test
   npm --prefix /home/bos/pantau-server/frontend run build
   ```
   Untuk perubahan UI visual, lakukan inspeksi runtime (prioritas Moli `moli-webfetch` / `moli-cdp-server`, cadangan Chrome DevTools) dan periksa state normal, empty, error, serta responsif.
4. **Otomasi Rilis (`tools/sop_release.py`):**
   Menyinkronkan versi SemVer pada seluruh berkas versi, menjalankan verifikasi build, membuat commit & tag Git, serta menerbitkan GitHub Release.
5. **Deploy & Restart Layanan:**
   Restart daemon `pantau-server` (systemd) agar aset hasil build `frontend/dist/` dan backend disajikan pada versi terbaru.
6. **Verifikasi Lapangan Pasca-Rilis:**
   - Pastikan operator menerima indikator pembaruan versi dan memuat aset baru.
   - Jika rilis turut menyentuh agen, verifikasi via SQL `pantau_db` bahwa 100% aset aktif melapor pada versi terbaru dalam `≤ 60` detik.

---

## 8. Operasional Sehari-hari (Cara Operator Menggunakan)

1. **Masuk & Verifikasi Sesi:** Operator login di `/login` (+ TOTP 2FA bila aktif). Sistem hanya memuat menu dan aset sesuai peran/izinnya.
2. **Pemantauan Makro (`/`):** Memantau status kesehatan keseluruhan, 4 tingkat severity, banner bahaya global, dan tabel/grid inventaris dalam satu pandangan tanpa paginasi.
3. **Triase Insiden (`/incidents`):** Menyaring insiden aktif/selesai/risiko potensial, membuka detail akar masalah, lalu `Acknowledge`, `Ignore`, `Approve SSH`, `Terminate SSH`, atau lompat langsung ke host terkait.
4. **Manajemen Inventaris (`/assets`):** Mengelola daftar Servers, Endpoints, dan Network Devices beserta filter grup/status dan kolom kustom.
5. **Investigasi & Kontrol Host (`/hosts/:id/:tab`):** Menginspeksi metrik, layanan, port, proses, firewall, akun, cron, FIM, SSL, paket, dan log; serta menjalankan Terminal SSH, File Manager, Maintenance Mode, Update/Upgrade OS, atau kontrol daya sesuai izin.
6. **Audit & Administrasi (`/audit`, `/settings`):** Meninjau kronologi aktivitas, mengelola akun/izin operator & viewer, threshold alert, dan konfigurasi AI Advisor.

---

## Keputusan Terbuka Sebelum Perombakan Frontend

| # | Keputusan | Rekomendasi | Status |
|---|---|---|---|
| 1 | Shell & navigasi host | 1 Shell (sidebar kiri + header tunggal) + route `/hosts/:id/:tab` | Terbuka |
| 2 | Tema & token visual | 2 tema solid (`Dark` + `Light`), 1 aksen, hapus 400 kombinasi, blur, gradient | Terbuka |
| 3 | Footer & minimize tray | Hapus footer `fixed` & tray `z-[100040]`; pindahkan status ke header | Terbuka |
| 4 | Bahasa & istilah | Inggris baku NOC; hapus `id.js`, `up`/`down`, `High`, `WITA` hardcode | Terbuka |
| 5 | Fokus perangkat | Desktop NOC utama, Tablet collapse, Mobile darurat | Terbuka |
| 6 | Primitif komponen | Bangun `BaseButton`, `BaseSelect`, `BaseActionMenu`, `BaseTable`, `StateBlock` | Terbuka |
| 7 | Konsolidasi kode | Pisah store per domain, `.js` → `.ts`, ikon tunggal `lucide-vue-next` | Terbuka |
| 8 | Sinkronisasi aturan | Perbarui `GEMINI.md` & `AGENTS.md` sesuai keputusan akhir | Terbuka |
