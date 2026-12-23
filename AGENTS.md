# AGENTS.md — Pantau Server Operating Brief

Panduan operasional dan referensi teknis bagi asisten AI pada basis kode **Pantau Server** (`/home/bos/pantau-server`).
- **Aturan permanen proyek** (larangan, batasan cakupan, ergonomi, keamanan, bahasa, dan penegakan wajib) ditetapkan di [`GEMINI.md`](file:///home/bos/pantau-server/GEMINI.md).
- **Ketentuan arsitektur lengkap & riwayat rilis** ditetapkan di [`DEVELOPMENT.md`](file:///home/bos/pantau-server/DEVELOPMENT.md).

---

## 1. Profil Sistem & Tata Letak Proyek

- **Backend:** Python 3.10+, FastAPI, SQLAlchemy, Pydantic, MySQL (`pantau_db`).
- **Frontend:** Vue 3.5 SPA, Vite 8, Tailwind CSS v4, Lucide Icons, xterm.js (`xterm-addon-fit`).
- **Klien Agen:** `agent-go/` (Go static binary `pantau-agent`, instalasi satu baris `/install`, OTA binary `/api/agent/binary`).
- **Otomasi Rilis:** `tools/sop_release.py` (SemVer sinkron, uji sintaksis/build, Git/GitHub Release).

```
server/                 # Backend FastAPI
  ├── config.py         # Pydantic Settings (DB_*, SERVER_*, APP_VERSION)
  ├── main.py           # Entry point FastAPI, mounting static & routers
  ├── models/           # SQLAlchemy ORM Models (server, problem, user, etc.)
  ├── schemas/          # Pydantic Schemas (validasi input & response envelope)
  ├── routers/          # HTTP & WebSocket endpoints (transport only)
  ├── services/         # Domain business logic (telemetry, incident triaging)
  └── seed_admin.py     # Inisialisasi akun operator
frontend/               # Frontend Vue 3 SPA
  ├── src/
  │    ├── App.vue      # Root container, Global Terminal Dock, Workspace Modal
  │    ├── components/  # Komponen modular (target lunak <250 baris per file)
  │    │     ├── dashboard/   # Dasbor pasif makro
  │    │     ├── assets/      # Tabel inventaris aset
  │    │     ├── workspace/   # Floating Workspace Modal & tab inspeksi host
  │    │     └── terminal/    # Global Multi-Tab xterm.js Dock
  │    └── i18n/        # Kamus antarmuka (English baku NOC)
agent-go/               # Klien telemetri Go static binary (cmd/pantau-agent + internal/*)
tools/                  # sop_release.py dan test suites
.agents/skills/         # Panduan per domain (sop-pantau, ponytail, moli-*, antislop-*, security-audit)
```

---

## 2. Perintah Sehari-hari

| Perintah | Lokasi | Tujuan |
|---|---|---|
| `cd agent-go && go test ./... && CGO_ENABLED=0 go build -o pantau-agent ./cmd/pantau-agent` | `agent-go/` | Uji & kompilasi static binary agen Go |
| `env/bin/python3 -m py_compile server/config.py server/main.py` | root | Uji sintaksis Python backend |
| `source env/bin/activate && uvicorn main:app --app-dir server --host 0.0.0.0 --port 8400` | root | Menjalankan backend daemon FastAPI |
| `npm run dev` | `frontend/` | Menjalankan Vite dev server frontend |
| `npm run build` | `frontend/` | Kompilasi Vue 3 SPA ke aset produksi |
| `tools/sop_release.py --patch --commit-msg "..." --title "..."` | root | Otomasi rilis SemVer & GitHub Release |

---

## 3. Referensi Teknis & Kamus Standar

### Tipologi 4-Tier Tombol
- **Tier 1 (Ikon SVG + Tooltip + `aria-label`):** Aksi universal (minimize, maximize/restore, close, clear screen, refresh, chevrons, download). Tidak ada tombol yang boleh hadir tanpa informasi fungsi (`title` dan `aria-label`).
- **Tier 2 (Ikon + Label):** Tab navigasi & kontrol domain (`Maintenance Mode`, `Performance`, `Services & Ports`).
- **Tier 3 (Ikon Saja + Tooltip):** Aksi baris tabel padat berukuran baku `26x26px` (`border-radius: 4px`, ikon SVG `13–14px`), atau dropdown `Actions ▾` (`height: 24px`, `min-width: 58px`, `z-index: 9999`).
- **Tier 4 (Ikon + Label + Tooltip Konsekuensi):** Aksi kritis sistemik (`Update OS`, `Upgrade OS`, `Reboot`, `Power OFF`).

### Kamus Padanan Baku (Terlarang $\rightarrow$ Wajib)
- `Tactical Workspace Controller` / `Investigate` $\rightarrow$ `Host Workspace` / `Server Details`
- `Active SSH Intercepts` / `Sever SSH Session` $\rightarrow$ `Active SSH Sessions` / `Terminate SSH Session`
- `Storage Triage` $\rightarrow$ `Storage Analysis`
- `HIGH INCIDENTS (CRITICAL)` $\rightarrow$ `CRITICAL INCIDENTS`
- `NO SERVERS CONNECTED` $\rightarrow$ `NO ASSETS CONNECTED`
- `Agent / Pkg` $\rightarrow$ `Agent / Packages` | `{count} Perms` $\rightarrow$ `{count} Permissions`
- `Mark Handled` / `HANDLED` $\rightarrow$ `Acknowledge` / `ACKNOWLEDGED`
- `fleet` / `armada` $\rightarrow$ `Assets` (dilarang total di UI, kode, dan dokumen)
- `Asset Host` / `Asset Details` $\rightarrow$ `Host` / `Server Details` (`Assets` khusus entitas inventaris/grup/otorisasi; `Host` khusus mesin/server target telemetri, kontrol, dan insiden)
- `Alat` (diskusi Indonesia) $\leftrightarrow$ `Tools` / `Tool` (UI/API Inggris) — fitur spesifik operator untuk pemantauan mendalam, investigasi host, akses jarak jauh, probing jaringan, dan analisis/mitigasi (bukan dasbor pasif, inventaris aset, audit trail, atau pengaturan RBAC)

---

## 4. Protokol Verifikasi Mandiri

1. **Verifikasi Sintaksis & Build Produksi:**
   Wajib lulus sebelum rilis:
   ```bash
   /home/bos/pantau-server/env/bin/python3 -m compileall -q /home/bos/pantau-server/server
   cd /home/bos/pantau-server/agent-go && go test ./... && CGO_ENABLED=0 go build -ldflags="-s -w" -o pantau-agent ./cmd/pantau-agent
   npm run build --prefix /home/bos/pantau-server/frontend
   ```
2. **Verifikasi Lapangan Rilis (`pantau_db`):**
   Wajib dijalankan setelah rilis agen untuk membuktikan 100% aset aktif telah melapor pada versi baru dalam $\le 60$ detik terakhir:
   ```bash
   PYTHONPATH=/home/bos/pantau-server/server /home/bos/pantau-server/env/bin/python -c "
   from sqlalchemy import create_engine, text
   from config import settings
   engine = create_engine(settings.database_url)
   with engine.connect() as conn:
       res = conn.execute(text('SELECT s.id, s.hostname, e.agent_version, s.last_seen FROM servers s LEFT JOIN server_extras e ON s.id=e.server_id ORDER BY s.id'))
       for r in res:
           print(f'Server {r[0]} ({r[1]}): ver={r[2]} | last_seen={r[3]}')
   "
   ```

---

## 5. Integrasi Skill Lokal

- **`antislop` (`.agents/skills/antislop*`):** Filter pembantu yang berjalan otomatis (`during`) untuk menolak artefak UI/copy/kode generik AI. Tunduk pada `GEMINI.md`.
- **`ponytail` (`.agents/skills/ponytail/`):** Menegakkan diff terkecil tanpa abstraksi spekulatif (*YAGNI*).
- **`security-audit` (`.agents/skills/security-audit/`):** Audit keamanan berbasis bukti (*Guidance Mode* secara default; zero-production probing pada IP publik aset; vonis 3 tingkat: `confirmed`, `needs_validation`, `rejected`).
- **`sop-pantau` (`.agents/skills/sop-pantau/`):** Runbook rilis produksi dan verifikasi lapangan.
