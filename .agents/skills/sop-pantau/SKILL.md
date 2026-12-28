---
name: sop-pantau
description: SOP baku alur kerja dan eksekusi rilis produksi Pantau Server. Panduan otomatisasi SemVer 5 berkas via tools/sop_release.py, uji sintaksis/build (Python, Go agent, Vue SPA, quality gate), alur git/tag/GitHub Release, restart daemon systemd manual, serta kueri verifikasi lapangan 100% aset klien di MySQL.
---

# SOP Alur Kerja & Eksekusi Rilis Produksi Pantau Server

Berkas ini adalah panduan kerja prosedural (*actionable runbook*) bagi pengembang/AI untuk menguji, membangun, merilis, dan memvalidasi penyebaran versi baru Pantau Server secara atomik dan terstandarisasi.

---

## 1. Protokol Pengujian Sintaksis & Integritas Sebelum Rilis
Sebelum memicu skrip rilis, seluruh berkas yang dimodifikasi wajib diuji secara mandiri:

```bash
# 1. Uji sintaksis seluruh berkas Python backend
/home/bos/pantau-server/env/bin/python3 -m compileall -q /home/bos/pantau-server/server

# 2. Uji dan kompilasi static binary agen Go
cd /home/bos/pantau-server/agent-go && go test ./... && CGO_ENABLED=0 go build -ldflags="-s -w" -o pantau-agent ./cmd/pantau-agent

# 3. Uji quality gate & kompilasi frontend Vue 3
/home/bos/pantau-server/env/bin/python3 /home/bos/pantau-server/tools/quality_gate.py
npm run build --prefix /home/bos/pantau-server/frontend
```

---

## 2. Eksekusi Otomasi Rilis Satu Perintah (`tools/sop_release.py`)
Setiap kali menyelesaikan perbaikan bug atau penambahan fitur, **wajib menggunakan skrip otomatisasi satu perintah [`tools/sop_release.py`](file:///home/bos/pantau-server/tools/sop_release.py)** dengan aturan SemVer berurutan:
- **Perbaikan bug / penyempurnaan fitur yang sudah ada:** tanpa flag (`PATCH`: `X.Y.(Z+1)`), termasuk penambahan kapabilitas atau tab/endpoint turunan pada modul/fitur yang sudah ada (misalnya penyempurnaan modul AI Advisor).
- **Penambahan fitur/modul baru yang berdiri sendiri:** wajib `--minor` (`MINOR`: `X.(Y+1).0`).
- **Breaking change:** wajib `--major` (`MAJOR`: `(X+1).0.0`).
- **Larangan:** Dilarang melompati nomor versi dan dilarang menulis pembahasan internal SemVer pada judul/catatan GitHub Release (hanya tulis perubahan produk).

```bash
./tools/sop_release.py [versi_baru] \
  --commit-msg "jenis(lingkup): deskripsi bahasa baku (vX.Y.Z)" \
  --title "vX.Y.Z - Judul Baku Bahasa Indonesia" \
  --notes "Rincian rilis untuk GitHub Releases" \
  --changelog "Blok catatan teknis untuk dimasukkan ke DEVELOPMENT.md" \
  --extra-files <berkas_tambahan_yang_diubah>
```

### 5 Berkas SemVer yang Dinaikkan Sinkron Otomatis oleh Skrip:
1. `server/config.py` (`APP_VERSION`)
2. `frontend/package.json` (`"version"`)
3. `README.md` (badge `version-vX.Y.Z-blue.svg` dan teks versi bila ada)
4. `DEVELOPMENT.md` (blok changelog rilis baru di bawah `## Catatan Perubahan (Changelog)`)
5. `agent-go/internal/config/config.go` (`AgentVersion`)

---

## 3. Penyebaran Lokal & Restart Daemon (Langkah Manual)
`tools/sop_release.py` **tidak** me-restart layanan systemd secara otomatis. Setelah skrip rilis selesai, jalankan:
1. Pastikan biner `agent-go/pantau-agent` hasil build telah tersedia (skrip rilis sudah membangun `amd64`).
2. Me-restart layanan systemd lokal:
   ```bash
   sudo systemctl restart pantau-server.service
   ```
3. Memastikan status layanan aktif:
   ```bash
   sudo systemctl is-active pantau-server.service agent_pantau.service
   ```

---

## 4. Alur Git, Tag, & GitHub Release
Skrip rilis secara otomatis mempublikasikan rilis:
1. `git add <berkas>`
2. `git commit -m "jenis(lingkup): deskripsi baku (vX.Y.Z)"`
3. `git push origin main`
4. `git tag -a vX.Y.Z -m "Release vX.Y.Z: Judul Baku"`
5. `git push origin vX.Y.Z`
6. `gh release create vX.Y.Z --title "vX.Y.Z - Judul Baku" --notes "..."`

---

## 5. Verifikasi Lapangan Mutlak 100% Aset Klien di Basis Data (Wajib)
**Dilarang keras menyatakan tugas selesai hanya karena skrip build/rilis berhasil.** 

Pengembang/AI **WAJIB melakukan kueri verifikasi langsung ke basis data** untuk membuktikan bahwa 100% server klien aktif telah menerima perintah pembaruan OTA, me-restart agen, dan melaporkan versi baru ke server:

```bash
PYTHONPATH=/home/bos/pantau-server/server /home/bos/pantau-server/env/bin/python -c "
from sqlalchemy import create_engine, text
from config import settings

engine = create_engine(settings.database_url)
with engine.connect() as conn:
    res = conn.execute(text('''
        SELECT s.id, s.hostname, e.agent_version, s.last_seen 
        FROM servers s 
        LEFT JOIN server_extras e ON s.id=e.server_id 
        ORDER BY s.id
    '''))
    for r in res:
        print(f'Server {r[0]} ({r[1]}): ver={r[2]} | last_seen={r[3]}')
"
```

### Kriteria Kelulusan Verifikasi:
- 100% host klien aktif melaporkan versi SemVer baru yang sesuai.
- Kolom `last_seen` seluruh server klien aktif terbukti diperbarui dalam rentang waktu $\le 60$ detik terakhir.
- Tidak ada perintah pembaruan yang tersangkut (*stalled*) di status `executing`.
