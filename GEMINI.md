# Project Rules: Pantau Server Application

> [!IMPORTANT]
> **WAJIB BACA — PANDUAN UTAMA INSIDEN, SEVERITY & NOTICE (`DEVELOPMENT.md` Bagian 7.5)**
> Setiap kali membahas, mengaudit, merancang, atau mengubah **Insiden, Severity, Notice/Announcement, maupun pemetaan Tier Aset**:
> 1. **WAJIB** baca [`DEVELOPMENT.md` Bagian 7.5](file:///home/bos/pantau-server/DEVELOPMENT.md) terlebih dahulu sebagai satu-satunya sumber kebenaran (*living document*).
> 2. **WAJIB** langsung memperbarui [`DEVELOPMENT.md` Bagian 7.5](file:///home/bos/pantau-server/DEVELOPMENT.md) setiap kali ada keputusan/perubahan baru yang disepakati pengguna — **jangan hanya disimpan di chat**.
> 3. **DILARANG** mencampur *draf usulan* dengan *keputusan final* maupun mengubah kode sebelum pemetaan di Bagian 7.5 disepakati.
> 4. **KEPUTUSAN FINAL:** `info` **BUKAN lagi insiden** (tidak masuk `active_total`/MTTR; label UI tetap **`Info`**). Insiden aktif hanya memiliki 3 tingkat severity: `warning`, `average`, `high`. Klasifikasi kekritisan aset memakai istilah **Environment**: `Production Core`, `Production Standard`, `Non-Production` (bukan *tier*). Kartu KPI dasbor atas berlabel **`Incident Summary`** (`Active: N`), halaman utama hanya berisi 3 Kartu KPI + Tabel Assets (tanpa panel `Active Incidents` duplikat), dan klik kotak severity membuka **Anchored Floating Popover** (`SevDetailPanel.vue`, tanpa backdrop, tombol `[ x ]`, tidak tutup saat klik luar), bukan modal.

Aturan teknis permanen (*always-on project rules*) untuk **Pantau Server** (`/home/bos/pantau-server`).
- Panduan operasional, peta folder, perintah harian, dan integrasi skill ada di [`AGENTS.md`](file:///home/bos/pantau-server/AGENTS.md).
- Ketentuan arsitektur dan spesifikasi sistem ada di [`DEVELOPMENT.md`](file:///home/bos/pantau-server/DEVELOPMENT.md).

---

## 0. Protokol Eksekusi Wajib Setiap Sesi (ATURAN = SOP)
Setiap sesi baru dan setiap tugas wajib menjalankan urutan ini tanpa terkecuali:
1. **Sebelum Bertindak:** Patuhi hierarki **Aturan Global $\rightarrow$ `GEMINI.md` $\rightarrow$ `AGENTS.md`**, lalu aktifkan skill yang sesuai (`ponytail` untuk solusi minimal, `antislop` untuk kebersihan UI/teks/kode, `security-audit` untuk auth/RBAC/API, `moli-webfetch`/`moli-cdp-server` untuk uji UI, `sop-pantau` untuk rilis).
2. **Saat Mengerjakan:** Terapkan seluruh aturan di Bagian 1–5 di bawah secara langsung pada kode dan respons.
3. **Sebelum Klaim Selesai:** Periksa ulang hasil kerja terhadap seluruh aturan di `GEMINI.md`, pastikan sintaksis backend (`compileall -q`) dan build frontend (`npm run build`) lulus **100%**, dan (untuk perubahan kode aplikasi) jalankan [`sop-pantau`](file:///home/bos/pantau-server/.agents/skills/sop-pantau/SKILL.md) hingga verifikasi SQL `pantau_db`.

---

## 1. Aturan Alur Kerja & Gerbang Penegakan Wajib
- **Prioritas Aturan:** Aturan Global Pengguna $\rightarrow$ `GEMINI.md` (aturan proyek) $\rightarrow$ `AGENTS.md` (panduan operasional) $\rightarrow$ Skill lokal.
- **Inspeksi Referensi & Zero-Touch App Lama:** Wajib memeriksa rujukan di `/home/bos/rj45` secara *read-only* sebelum mengubah/menambah UI atau alur kerja di `/home/bos/pantau-server`, tanpa pernah menyentuh atau memodifikasi satu byte pun berkas maupun proses di `/home/bos/rj45`.
- **Prioritas Browser:** Gunakan Moli (`moli-webfetch` / `moli-cdp-server`) terlebih dahulu untuk inspeksi/uji UI; Chrome DevTools hanya cadangan.
- **Otomasi Rilis Otonom (`sop-pantau`):** Setiap selesai perbaikan bug atau fitur (dan teruji `compileall -q` + `npm run build`), wajib langsung mengeksekusi [`sop-pantau`](file:///home/bos/pantau-server/.agents/skills/sop-pantau/SKILL.md) via [`tools/sop_release.py`](file:///home/bos/pantau-server/tools/sop_release.py), restart daemon `pantau-server`, dan verifikasi SQL 100% aset di `pantau_db`.
- **Eksekusi `/learn`:** Instruksi `/learn` langsung dibukukan ke aturan yang tepat (global vs proyek) tanpa menunda.
- **Klaim Berbasis Cakupan Audit:** Dilarang menyatakan keseluruhan aplikasi normal, bebas bug, atau layak penuh apabila pemeriksaan hanya dilakukan pada sebagian modul; wajib sebutkan cakupan pasti yang sudah diuji dan yang belum diuji.

---

## 2. Aturan Pemisahan Lapisan & Kemandirian Kode
- **Layering Backend & Frontend:** `routers/` khusus transport (validasi Pydantic, sesi DB, HTTP status; dilarang kueri rumit/logika bisnis); `services/` untuk logika domain & triase; `models/` untuk skema relasional InnoDB; `frontend/components/` disarankan `<250` baris per file `.vue` (sebagai **batas peringatan lunak**, bukan batas mutlak—boleh sedikit terlewati bila masih kohesif dan wajar tanpa memaksakan pemecahan artifisial).
- **Higienitas SQLAlchemy:** Dilarang mengakses atribut lazy-loaded setelah sesi DB ditutup (*DetachedInstanceError*); gunakan *eager loading* (`joinedload`/`selectinload`) atau petakan ke schema di dalam sesi aktif. Multi-step writes wajib transaksi atomik (`commit()`/`rollback()`).
- **Kemandirian Agen Klien:** `agent-go/` wajib terkompilasi sebagai *single static binary* (`CGO_ENABLED=0`) tanpa ketergantungan runtime eksternal di host target.
- **Zero-Workaround, Zero-Hack & Ponytail:** Dilarang memakai jalan pintas, SQLite, data dummy/palsu, placeholder/stub, atau label spekulatif. Hanya simpan dan tampilkan data terukur fisik dari kernel Linux. Jika membuat simplifikasi teknis yang disengaja, beri anotasi `# ponytail: <alasan>, <kapan harus di-upgrade>`.

---

## 3. Aturan Cakupan UI, Tabel, Paginasi & Ergonomi Tombol
- **Dasbor Murni Pasif & Zero-Hidden (`DashboardView.vue`):** Khusus pemantauan makro (KPI 3-kartu, insiden aktif, inventaris utuh). Dilarang menambah kolom/tombol aksi mutasi atau paginasi di dasbor; navigasi host hanya via klik baris pasif. Seluruh aksi kontrol per host berada eksklusif di `ServerWorkspaceModal.vue`.
- **Paginasi Tabel Sekunder ($\le 10$ Baris Sembunyi):** Pada tabel selain dasbor, bilah paginasi (`NocTablePagination`) wajib otomatis disembunyikan jika baris data $\le 10$. Dilarang `alwaysShow: true`.
- **Keseragaman Aksi Tabel:** Header kolom wajib Title Case (`Actions`, `Triggered At`, `Incident Description`, `Severity`, `Duration`, `Solution`). Tabel dengan $>2$ jenis aksi wajib seragam memakai dropdown `Actions ▾` (`z-index: 9999`); tabel dengan $1$–$2$ aksi memakai tombol inline `26x26px`; peran Viewer hanya ikon lihat `26x26px`. Dilarang mencampur tombol inline dan dropdown dalam satu tabel.
- **Disabled States, Zero-Emoji & Zero-Floating Overlays:** Tombol non-aktif wajib `opacity: 0.38`, `cursor: not-allowed`, klik diblokir, dan `title="..."` alasan spesifik. Dilarang memakai emoji bergambar/simbol non-SVG di UI (wajib ikon SVG vektor tipis). Dilarang menempatkan tombol melayang menutupi teks log/tabel; warna wajib memakai CSS variabel semantik.
- **Proteksi Penutupan Modal:** Seluruh modal (kecuali `LoginModal.vue`) dilarang tertutup saat mengklik area luar (*backdrop*); penutupan hanya via tombol *Close* atau tombol `Esc` (`useModalEsc`), dan proses latar belakang tidak boleh terhenti saat modal ditutup.
- **Zero-Unrequested UI:** Dilarang menambah tab, tombol, ikon, atau fitur UI yang tidak diminta atau belum berfungsi penuh.
- **Zero Button-Like Metadata:** Label informasi, jumlah item, atau nama platform baca-saja dilarang diberi kotak/border berwarna menyerupai tombol; tampilkan sebagai teks biasa atau indikator titik status.

---

## 4. Aturan Bahasa, Leksikon Baku & Dokumentasi
- **Bahasa Antarmuka Eksklusif Inggris:** Seluruh UI web dan pesan respons/error API maupun agen wajib Bahasa Inggris baku NOC/sysadmin; dilarang hardcode teks non-Inggris atau prefiks `// ` pada UI.
- **Glosarium & Taksonomi Baku:** Gunakan istilah resmi: `pantau-server`, `pantau-agent`, `Assets` (seluruh entitas/perangkat terdaftar di sistem dalam konteks inventaris, grup, dan otorisasi; dilarang *fleet*/*armada* di UI, kode, maupun dokumen), `Host` (mesin/server fisik maupun virtual yang menjalankan OS/kernel Linux dalam konteks telemetri, layanan, SSH, aksi daya, dan insiden), `Alat` / `Tools` (fitur spesifik yang digunakan operator untuk tugas pemantauan mendalam, investigasi, akses jarak jauh, probing jaringan, serta analisis/mitigasi—berbeda dari dasbor pasif, inventaris aset, audit trail, dan pengaturan RBAC; gunakan `Alat` dalam diskusi Bahasa Indonesia dan `Tools`/`Tool` pada UI/API Bahasa Inggris), `Incidents` / `Active Incidents` (dilarang *insiden terbuka*), serta istilah baku NOC/Linux (`Server Details`, `Listening Ports`, `Firewall Rules`, `Load Average`, `Latency`, `Uptime`, `MTTR`). Padanan wajib lihat [`AGENTS.md`](file:///home/bos/pantau-server/AGENTS.md).
- **Insiden 3-Tingkat vs Notice (`info`):** Sesuai keputusan di [`DEVELOPMENT.md` Bagian 7.5](file:///home/bos/pantau-server/DEVELOPMENT.md), **`info` bukan insiden** (hanya **Notice / Announcement**, tidak masuk `active_total`/MTTR). Insiden aktif hanya 3 tingkat: `warning` (kuning: peringatan awal / degradasi ringan / aksi operator / *Non-Production*), `average` (oranye: gangguan menengah harian, layanan terganggu, *Production Standard* bermasalah), `high` (merah: gangguan berat, *Production Core* offline, disk read-only, kernel panic, *security breach* terkonfirmasi). Severity ditentukan oleh **Dampak Teknis × Environment** (`Production Core`, `Production Standard`, `Non-Production`). *(Status implementasi kode mengikuti kesepakatan bertahap di Bagian 7.5.)*
- **Dokumentasi Clean Slate (`README.md` & `DEVELOPMENT.md`):** Dilarang menyebut atau membandingkan dengan `/home/bos/rj45` atau aplikasi lama. Setiap perubahan arsitektur atau konvensi baru wajib langsung dicatat di [`DEVELOPMENT.md`](file:///home/bos/pantau-server/DEVELOPMENT.md).

---

## 5. Aturan Keamanan, RBAC & Keandalan OTA
- **Proteksi Proxmox HA:** Host dengan `is_proxmox_ha = 1` dilarang dimatikan dari dalam via `Power OFF` (tombol non-aktif + ditolak backend).
- **Zero-Knowledge Master Admin & RBAC 3-Tier:** Akun `master-admin` disembunyikan mutlak dari Operator/Viewer (counter disembunyikan, tabel disaring, API membalas `404 Not Found`, Audit Trail disamarkan sebagai `System`). Operator tidak boleh mengubah izin operator lain atau menghapus dirinya sendiri/`master-admin`. Viewer murni *read-only* (*no self-edit*).
- **Keandalan Auto-OTA & Verifikasi Lapangan:** Tidak ada cooldown global yang memblokir OTA; perintah `update_agent` yang tersangkut di `executing` $>2$ menit wajib otomatis di-failkan; heartbeat `/api/report` otomatis menyelesaikan `update_agent` ke `success` saat versi baru melapor; jeda terminasi proses lama minimal 4 detik.
- **Self-Action Suppression (Zero False-Positive Incidents):** Aktivitas atau perubahan internal Pantau Server (OTA `update_agent`, `restart_agent`, self-heal wrapper/FIM, serta jendela restart service terotorisasi) **tidak boleh** membuka insiden aktif baru; hanya gangguan nyata di luar kendali sistem Pantau yang boleh memicu insiden aktif.
