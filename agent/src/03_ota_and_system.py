def _exec_update_agent(cfg: dict, command: dict) -> dict:
    """Unduh dan pasang pembaruan agent_pantau.py secara otomatis dan aman (Enterprise OTA Update).

    Alur Keamanan & Kriptografi:
    1. Baca instruksi OTA (target URL & hash SHA-256 yang diharapkan dari dashboard).
    2. Unduh berkas biner/skrip agen baru ke memori/berkas sementara.
    3. Validasi kriptografi SHA-256: hitung hashlib.sha256(unduhan). Jika berbeda dari expected,
       TOLAK SEKETIKA (mencegah manipulasi/peretasan/berkas korup).
    4. Validasi sintaks Python dengan py_compile.compile. Jika sintaks korup, batalkan.
    5. Ganti berkas target (/opt/pantau/agent/agent_pantau.py) secara atomik (mode 0755).
    6. Jadwalkan restart otomatis (_exec_restart_agent) via systemd watchdog.
    """
    params = command.get("params") or {}
    expected_sha256 = str(params.get("sha256") or "").strip().lower()
    target_version = str(params.get("version") or "").strip()

    server_url = str(cfg.get("server_url", "")).rstrip("/")
    api_key = str(cfg.get("api_key", ""))
    unique_urls = [f"{server_url}/api/agent/latest-code"] if server_url else []
    parsed_srv = urllib.parse.urlparse(server_url) if server_url else None

    code_bytes = None
    fetch_err = []
    for url in unique_urls:
        try:
            parsed_url = urllib.parse.urlparse(url)
            if parsed_url.scheme not in ("http", "https"):
                fetch_err.append(f"{url}: unsupported URL scheme")
                continue
            ota_headers = {"User-Agent": f"AgentPantau/{AGENT_VERSION}"}
            if parsed_srv and parsed_url.scheme == parsed_srv.scheme and parsed_url.netloc == parsed_srv.netloc:
                ota_headers["X-Api-Key"] = api_key
            req = urllib.request.Request(url, headers=ota_headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                if resp.status == 200:
                    data = resp.read()
                    if len(data) > 10000 and b"AGENT_VERSION" in data:
                        code_bytes = data
                        print(f"[OTA] Downloaded agent binary from {url} ({len(data)} bytes)")
                        break
                    else:
                        fetch_err.append(f"{url}: invalid size or payload ({len(data)} bytes)")
                else:
                    fetch_err.append(f"{url}: HTTP {resp.status}")
        except Exception as e:
            fetch_err.append(f"{url}: {e}")

    if not code_bytes:
        return {
            "ok": False,
            "output": f"Failed to download latest agent file: {'; '.join(fetch_err)}"
        }

    # Verifikasi Kriptografis SHA-256 wajib dan mutlak
    if not expected_sha256 or len(expected_sha256) != 64 or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256.lower()):
        return {
            "ok": False,
            "output": "Update rejected: Target SHA-256 hash must be provided by dashboard (64 hex chars)."
        }

    actual_sha256 = hashlib.sha256(code_bytes).hexdigest().lower()
    if actual_sha256 != expected_sha256.lower():
        msg = (
            f"SHA-256 integrity check FAILED! Downloaded hash ({actual_sha256}) "
            f"does not match dashboard instruction ({expected_sha256}). "
            "Update aborted to prevent executing unverified code."
        )
        print(f"[SECURITY ALERT] {msg}")
        return {"ok": False, "output": msg}
    print(f"[OTA] SHA-256 integrity verified: {actual_sha256}")

    import tempfile
    tmp_fd, tmp_path = tempfile.mkstemp(prefix="pantau_ota_", suffix=".py")
    try:
        with os.fdopen(tmp_fd, "wb") as f:
            f.write(code_bytes)
            f.flush()
            os.fsync(f.fileno())

        # Validasi 1: Uji kompilasi sintaks Python in-memory
        try:
            compile(code_bytes, tmp_path, "exec")
        except Exception as se:
            return {
                "ok": False,
                "output": f"Update rejected: Python syntax validation failed: {se}"
            }

        # Validasi 2: Pre-flight isolated runtime execution check
        # Jalankan subproses terisolasi untuk memastikan modul dapat dimuat interpreter
        # tanpa NameError, ImportError, atau SyntaxError, dan keluar seketika dengan code 0.
        try:
            test_proc = subprocess.run(
                [sys.executable, tmp_path, "--test-runtime"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if test_proc.returncode != 0:
                err_detail = (test_proc.stderr or test_proc.stdout or f"exit code {test_proc.returncode}").strip()
                print(f"[OTA REJECTED] Pre-flight runtime check failed (exit {test_proc.returncode}): {err_detail}")
                return {
                    "ok": False,
                    "output": (
                        f"Update rejected: Pre-flight runtime check failed (exit code {test_proc.returncode}). "
                        f"Target file is safe and untouched. Detail: {err_detail[:400]}"
                    )
                }
            print(f"[OTA] Pre-flight runtime check passed: {test_proc.stdout.strip()}")
        except subprocess.TimeoutExpired:
            print("[OTA REJECTED] Pre-flight runtime check timeout (>15s)")
            return {
                "ok": False,
                "output": "Update rejected: Pre-flight runtime check timed out (>15s). Target file untouched."
            }
        except Exception as e:
            print(f"[OTA REJECTED] Pre-flight runtime check execution failed: {e}")
            return {
                "ok": False,
                "output": f"Update rejected: Pre-flight runtime check failed ({e}). Target file untouched."
            }

        try:
            code_str = code_bytes.decode("utf-8", errors="replace")
            ver_match = re.search(r'AGENT_VERSION\s*=\s*["\']([^"\']+)["\']', code_str)
            new_version = ver_match.group(1) if ver_match else (target_version or "new")
        except Exception:
            code_str = code_bytes.decode("utf-8", errors="replace")
            new_version = target_version or "new"

        target_path = "/opt/pantau/agent/agent_pantau.py"
        script_path = os.path.abspath(__file__)
        if not os.path.exists(target_path) and os.path.exists(script_path):
            target_path = script_path

        target_dir = os.path.dirname(target_path)
        backup_path = f"{target_path}.bak"

        # Atomic backup: preserve currently running agent to .bak before overwrite
        if os.path.exists(target_path):
            backup_ok = False
            backup_err = ""
            if IS_ROOT or (os.path.exists(target_dir) and os.access(target_dir, os.W_OK)):
                try:
                    tmp_bak = f"{backup_path}.tmp.{os.getpid()}"
                    with open(target_path, "rb") as rf, open(tmp_bak, "wb") as wf:
                        wf.write(rf.read())
                        wf.flush()
                        os.fsync(wf.fileno())
                    os.chmod(tmp_bak, 0o755)
                    os.replace(tmp_bak, backup_path)
                    backup_ok = True
                    print(f"[OTA] Active binary backup created at {backup_path}")
                except Exception as be:
                    backup_err = str(be)
                    print(f"[OTA] Direct backup failed: {be}")

            if not backup_ok:
                try:
                    with open(target_path, "r", encoding="utf-8", errors="replace") as cur_f:
                        cur_content = cur_f.read()
                    res_bak = run_file_op("write", {"path": backup_path, "content": cur_content})
                    if res_bak.get("ok"):
                        run_file_op("chmod", {"path": backup_path, "mode": "0755"})
                        backup_ok = True
                        print(f"[OTA] Active binary backup created via pantau-file at {backup_path}")
                    else:
                        backup_err = res_bak.get("error", "pantau-file error")
                        print(f"[OTA] Warning pantau-file backup: {backup_err}")
                except Exception as be:
                    backup_err = str(be)
                    print(f"[OTA] Backup creation warning: {be}")

            # Validasi kesehatan file cadangan yang baru saja dibuat
            if backup_ok and os.path.exists(backup_path):
                try:
                    chk_bak = subprocess.run(
                        [sys.executable, backup_path, "--test-runtime"],
                        capture_output=True,
                        text=True,
                        timeout=10,
                    )
                    if chk_bak.returncode != 0:
                        backup_ok = False
                        backup_err = f"Backup integrity check failed (exit code {chk_bak.returncode})"
                except Exception as che:
                    backup_ok = False
                    backup_err = f"Backup integrity check failed: {che}"

            if not backup_ok:
                return {
                    "ok": False,
                    "output": (
                        f"Update rejected: Failed to create backup of active file ({backup_err}). "
                        "Target file left untouched for anti-bricking protection."
                    )
                }

        written = False
        if IS_ROOT or (os.path.exists(target_dir) and os.access(target_dir, os.W_OK)):
            try:
                tmp_target = f"{target_path}.tmp.{os.getpid()}"
                with open(tmp_target, "wb") as wf:
                    wf.write(code_bytes)
                    wf.flush()
                    os.fsync(wf.fileno())
                os.chmod(tmp_target, 0o755)
                os.replace(tmp_target, target_path)
                written = True
            except OSError as e:
                print(f"[OTA] Direct write failed ({e}), falling back to pantau-file wrapper...")

        if not written:
            res_write = run_file_op("write", {"path": target_path, "content": code_str})
            if not res_write.get("ok"):
                return {
                    "ok": False,
                    "output": f"Failed to write agent file to {target_path}: {res_write.get('error', 'unknown error')}"
                }
            run_file_op("chmod", {"path": target_path, "mode": "0755"})
            written = True

        # Post-write verification and auto-rollback
        try:
            baks = sorted(
                [os.path.join(target_dir, fn) for fn in os.listdir(target_dir) if fn.startswith("agent_pantau.py.bak.")],
                key=lambda p: os.path.getmtime(p),
                reverse=True,
            )
            for old_bak in baks[3:]:
                try:
                    os.remove(old_bak)
                except Exception:
                    pass
        except Exception:
            pass
        post_check_ok = False
        post_err_detail = ""
        try:
            post_check = subprocess.run(
                [sys.executable, target_path, "--test-runtime"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if post_check.returncode == 0:
                post_check_ok = True
            else:
                post_err_detail = (post_check.stderr or post_check.stdout or f"exit code {post_check.returncode}").strip()
        except subprocess.TimeoutExpired:
            post_err_detail = "Post-write pre-flight runtime check timed out (>15s)"
        except Exception as pce:
            post_err_detail = f"Post-write check execution failed: {pce}"

        if not post_check_ok:
            print(f"[OTA ERROR] Post-write verification failed ({post_err_detail}). Starting auto-rollback...")
            rollback_done = False
            candidate_backups = [backup_path]
            if os.path.exists(target_dir):
                try:
                    ts_baks = sorted(glob.glob(f"{target_path}.bak.*"), reverse=True)
                    candidate_backups.extend(ts_baks)
                except Exception:
                    pass

            for cand_bak in candidate_backups:
                if not os.path.exists(cand_bak):
                    continue
                try:
                    chk = subprocess.run(
                        [sys.executable, cand_bak, "--test-runtime"],
                        capture_output=True,
                        text=True,
                        timeout=10,
                    )
                    if chk.returncode != 0:
                        continue
                except Exception:
                    continue

                if IS_ROOT or (os.path.exists(target_dir) and os.access(target_dir, os.W_OK)):
                    try:
                        tmp_rb = f"{target_path}.rollback.{os.getpid()}"
                        with open(cand_bak, "rb") as rf, open(tmp_rb, "wb") as wf:
                            wf.write(rf.read())
                            wf.flush()
                            os.fsync(wf.fileno())
                        os.chmod(tmp_rb, 0o755)
                        os.replace(tmp_rb, target_path)
                        rollback_done = True
                        print(f"[OTA] Rolled back target to healthy backup {cand_bak}")
                        break
                    except Exception as rbe:
                        print(f"[OTA] Direct rollback failed for {cand_bak}: {rbe}")

                if not rollback_done:
                    try:
                        with open(cand_bak, "r", encoding="utf-8", errors="replace") as bf:
                            bak_content = bf.read()
                        res_rb = run_file_op("write", {"path": target_path, "content": bak_content})
                        if res_rb.get("ok"):
                            run_file_op("chmod", {"path": target_path, "mode": "0755"})
                            rollback_done = True
                            print(f"[OTA] Rolled back via pantau-file to {cand_bak}")
                            break
                    except Exception as rbe:
                        print(f"[OTA] pantau-file rollback failed: {rbe}")

            return {
                "ok": False,
                "output": (
                    f"Update failed during target integrity verification ({post_err_detail[:200]}). "
                    f"{'Instant rollback to healthy backup succeeded.' if rollback_done else 'Emergency rollback failed.'}"
                )
            }

        # Sanitasi dan perbarui unit service systemd jika masih memakai direktif sandbox usang
        # atau belum memiliki ExecStartPre auto-recovery multi-layer.
        clean_service_unit = (
            "[Unit]\n"
            "Description=Pantau Monitoring Agent (agent_pantau)\n"
            "Wants=network-online.target\n"
            "After=network-online.target\n"
            "StartLimitIntervalSec=0\n\n"
            "[Service]\n"
            "Type=simple\n"
            "User=pantau\n"
            "Group=pantau\n"
            "ExecStartPre=+-/bin/sh -c 'if [ ! -f /opt/pantau/agent/agent_pantau.py ] || ! /usr/bin/python3 /opt/pantau/agent/agent_pantau.py --test-runtime >/dev/null 2>&1; then found_bak=\"\"; for b in /opt/pantau/agent/agent_pantau.py.bak $(ls -t /opt/pantau/agent/agent_pantau.py.bak.* 2>/dev/null); do if [ -f \"$b\" ] && /usr/bin/python3 \"$b\" --test-runtime >/dev/null 2>&1; then found_bak=\"$b\"; break; fi; done; if [ -n \"$found_bak\" ]; then logger -t agent_pantau \"Auto-rollback: file utama rusak/hilang, memulihkan dari cadangan $found_bak\"; cp -f \"$found_bak\" /opt/pantau/agent/agent_pantau.py && chmod 755 /opt/pantau/agent/agent_pantau.py; fi; fi'\n"
            "ExecStart=/opt/pantau/agent/agent_pantau.py\n"
            "Restart=always\n"
            "RestartSec=5\n"
            "Nice=5\n"
            "StandardOutput=journal\n"
            "StandardError=journal\n\n"
            "# CATATAN ARSITEKTUR KEAMANAN:\n"
            "# Isolasi mount namespace (PrivateTmp, ProtectSystem, ProtectKernel*, dll.) sengaja tidak digunakan.\n"
            "# Sesuai standar Linux & systemd, direktif tersebut secara otomatis memaksa kernel menyematkan flag\n"
            "# PR_SET_NO_NEW_PRIVS pada Linux Container (LXC/Proxmox CT unprivileged), yang akan memblokir eskalasi\n"
            "# sudo oleh biner wrapper. Keamanan agen sepenuhnya dijamin oleh isolasi user 'pantau' (tanpa shell login)\n"
            "# dan pembatasan ketat whitelist perintah pada /etc/sudoers.d/pantau-agent.\n\n"
            "[Install]\n"
            "WantedBy=multi-user.target\n"
        )
        svc_path = "/etc/systemd/system/agent_pantau.service"
        needs_reload = False
        ota_warnings = []
        try:
            if os.path.exists(svc_path):
                curr_svc = None
                try:
                    with open(svc_path, "r", encoding="utf-8", errors="replace") as sf:
                        curr_svc = sf.read()
                except Exception as rse:
                    ota_warnings.append(f"unit read skipped ({rse})")
                sandbox_keywords = (
                    "ProtectKernelModules", "PrivateTmp", "ProtectKernelTunables",
                    "ProtectControlGroups", "ProtectClock", "\nEOF"
                )
                if curr_svc is not None and (any(k in curr_svc for k in sandbox_keywords) or "found_bak" not in curr_svc):
                    print("[OTA] Outdated namespace isolation or missing ExecStartPre recovery, updating unit...")
                    if IS_ROOT:
                        with open(svc_path, "w", encoding="utf-8") as sf:
                            sf.write(clean_service_unit)
                        os.chmod(svc_path, 0o644)
                        needs_reload = True
                    else:
                        rw = run_file_op("write", {"path": svc_path, "content": clean_service_unit, "make_backup": False})
                        if rw.get("ok"):
                            run_file_op("chmod", {"path": svc_path, "mode": "0644"})
                            needs_reload = True
                _cleanup_systemd_bak()
        except Exception as e:
            ota_warnings.append(f"unit sanitize: {e}")
            print(f"[OTA] Warning sanitizing service unit: {e}")

        if needs_reload:
            try:
                if IS_ROOT:
                    subprocess.run(["systemctl", "daemon-reload"], timeout=10)
                elif os.path.exists(PANTAU_CRON_CMD):
                    subprocess.run(["/usr/bin/sudo", "-n", PANTAU_CRON_CMD, "run", "root", "systemctl daemon-reload"], timeout=10)
                elif os.path.exists(PANTAU_SHELL_CMD):
                    subprocess.run(["/usr/bin/sudo", "-n", PANTAU_SHELL_CMD], input="sudo systemctl daemon-reload\nexit\n", text=True, timeout=10)
                print("[OTA] systemctl daemon-reload executed.")
            except Exception as e:
                ota_warnings.append(f"daemon-reload: {e}")
                print(f"[OTA] Failed to reload systemd daemon: {e}")

        try:
            ensure_pantau_file_updated(force=True)
            ensure_pantau_user_updated(force=True)
            ensure_pantau_apt_updated()
            ensure_pantau_firewall_updated(force=True)
            ensure_pantau_operator_account()
            ensure_pantau_shell_updated(force=True)
        except Exception as we:
            ota_warnings.append(f"wrapper sync: {we}")
            print(f"[OTA] Warning updating local wrappers: {we}")

        # Auto-rebaseline /etc/systemd/system before restart so OTA does not trigger FIM alerts
        try:
            _rebaseline_fim_path("/etc/systemd/system")
            _fim_cache["at"] = 0.0
        except Exception as fe:
            ota_warnings.append(f"FIM rebaseline: {fe}")
            print(f"[OTA] Warning during FIM auto-rebaseline: {fe}")

        restart_res = _exec_restart_agent()
        if not restart_res or not restart_res.get("ok"):
            err_msg = (restart_res or {}).get("output", "Failed to schedule agent restart.")
            return {
                "ok": False,
                "output": f"OTA binary updated to v{new_version}, but restart failed: {err_msg}"
            }

        warn_suffix = f" Warnings: {'; '.join(ota_warnings)}" if ota_warnings else ""
        return {
            "ok": True,
            "output": f"OTA push succeeded to v{new_version} (SHA-256: {actual_sha256[:12]}… verified). Automatic restart scheduled.{warn_suffix}"
        }
    finally:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _exec_service_action(action: str, command: dict) -> dict:
    params = command.get("params") or {}
    if not isinstance(params, dict):
        params = {}
    process_name = command.get("process_name") or params.get("process_name") or ""
    service_name = (
        command.get("service_name")
        or params.get("service_name")
        or params.get("name")
        or params.get("unit")
        or ""
    )

    if action not in ALLOWED_SYSTEMCTL_ACTIONS:
        return {"ok": False, "output": f"Action not allowed: {action}"}

    candidates = []
    for name in (process_name, service_name):
        if name and VALID_PROCESS_NAME_RE.match(name) and name not in candidates:
            candidates.append(name)
        if name and "_" in name:
            hyphen_name = name.replace("_", "-")
            if VALID_PROCESS_NAME_RE.match(hyphen_name) and hyphen_name not in candidates:
                candidates.append(hyphen_name)

    if not candidates:
        return {"ok": False, "output": "Process/service name is empty or invalid"}

    last_res = None
    for cand in candidates:
        cmd = [PANTAU_RESTART, action, cand]
        label = f"{PANTAU_RESTART} {action} {cand}"
        if not IS_ROOT:
            cmd = ["/usr/bin/sudo", "-n", *cmd]
            label = f"sudo -n {label}"
        last_res = _run_native(cmd, label)
        if last_res.get("ok"):
            return last_res

    return last_res or {"ok": False, "output": f"Failed to execute {action} on {candidates}"}



def _run_native(cmd: list[str], label: str) -> dict:
    """Jalankan command dan kembalikan {'ok': bool, 'output': str}."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        ok = proc.returncode == 0
        stdout_clean = (proc.stdout or "").strip()
        stderr_clean = (proc.stderr or "").strip()
        if not ok and stderr_clean:
            output = f"{stderr_clean}\n{stdout_clean}".strip() if stdout_clean else stderr_clean
        else:
            output = stdout_clean or stderr_clean
        return {
            "ok": ok,
            "output": output or f"{label} rc={proc.returncode}",
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "output": f"Execution timeout: {label}"}
    except FileNotFoundError as e:
        return {"ok": False, "output": f"Command not available: {e}"}
    except Exception as e:
        return {"ok": False, "output": f"Failed to execute {label}: {e}"}


def report_command_result(cfg: dict, command_id: int, result: dict):
    """Lapor hasil eksekusi command ke Dashboard."""
    status = "success" if result["ok"] else "failed"
    payload = {"status": status, "result": result["output"][:2000]}
    if isinstance(result.get("firewall"), dict):
        payload["firewall"] = result["firewall"]
    http_json_request(
        cfg, f"/api/commands/{command_id}/result", "POST",
        payload,
    )


_CMD_LOCK = threading.Lock()
_RUN_ONCE_LOCK = threading.Lock()


def poll_and_execute_commands(cfg: dict) -> bool:
    """Check pending commands and execute sequentially under a lock."""
    with _CMD_LOCK:
        commands = check_pending_commands(cfg)
        executed = False
        for cmd in commands:
            result = execute_command(cfg, cmd)
            report_command_result(cfg, cmd["id"], result)
            executed = True
        return executed


def _command_worker_loop(cfg: dict) -> None:
    """Worker background untuk merespons dan mengeksekusi perintah kontrol layanan seketika (1.0 dtk)."""
    while True:
        try:
            had_cmd = poll_and_execute_commands(cfg)
            if had_cmd:
                try:
                    # Beri jeda sangat singkat (300ms) agar systemd merampungkan transisi status,
                    # lalu segera kirim laporan telemetri terbaru ke server tanpa menunggu interval siklus utama
                    time.sleep(0.3)
                    run_once(cfg)
                except Exception as e:
                    print(f"[WARN] Gagal kirim laporan instan pasca-command: {e}")
        except Exception:
            pass
        time.sleep(1.0)


# ---------------------------------------------------------------------------
# System info
# ---------------------------------------------------------------------------
def get_hostname() -> str:
    return socket.gethostname()


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _kernel_release() -> str:
    try:
        return os.uname().release
    except Exception:
        return ""


def _os_pretty() -> str:
    """Nama distribusi + versi (mis. 'Ubuntu 22.04.3 LTS'), dari /etc/os-release."""
    try:
        fields = {}
        with open("/etc/os-release", "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, _, v = line.partition("=")
                    fields[k] = v.strip().strip('"')
        pretty = fields.get("PRETTY_NAME")
        if pretty:
            return pretty
        name = fields.get("NAME", "")
        ver = fields.get("VERSION_ID", "") or fields.get("VERSION", "")
        return (name + " " + ver).strip()
    except OSError:
        return ""


# ---------------------------------------------------------------------------
# Performance hardware / jaringan / akun / unit layanan / log layanan
# ---------------------------------------------------------------------------
_prev_cpu: tuple[float, float] | None = None
_net_prev: dict[str, tuple[int, int]] = {}
_net_prev_t: float = 0.0
_disk_prev: dict[str, dict] = {}
_disk_prev_t: float = 0.0
DISK_TYPES = ("ext4", "ext3", "ext2", "xfs", "btrfs", "zfs", "vfat", "ntfs", "f2fs", "overlay")


def _cpu_percent() -> float:
    """Utilisasi CPU dari delta dua pembacaan /proc/stat."""
    global _prev_cpu

    def read_stat():
        try:
            with open("/proc/stat") as f:
                parts = f.readline().split()
        except OSError:
            return None
        if len(parts) < 5 or not parts[0].startswith("cpu"):
            return None
        nums = [int(x) for x in parts[1:]]
        idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
        return idle, sum(nums)

    now = time.monotonic()
    cur = read_stat()
    if cur is None:
        return 0.0
    if _prev_cpu is None:
        _prev_cpu = cur
        return 0.0
    idle_d = cur[0] - _prev_cpu[0]
    total_d = cur[1] - _prev_cpu[1]
    _prev_cpu = cur
    if total_d <= 0:
        return 0.0
    return max(0.0, min(100.0, (1.0 - idle_d / total_d) * 100.0))


def _read_meminfo() -> dict:
    mem = {}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                parts = line.split(":")
                if len(parts) == 2:
                    key = parts[0]
                    val = "".join(c for c in parts[1] if c.isdigit())
                    if val:
                        mem[key] = int(val) * 1024  # kB -> bytes
    except OSError:
        pass
    return mem


def _find_storage_bin(name: str) -> str | None:
    p = shutil.which(name)
    if p and os.path.isfile(p):
        return p
    for candidate in (f"/usr/sbin/{name}", f"/usr/bin/{name}", f"/sbin/{name}", f"/bin/{name}", f"/usr/local/sbin/{name}"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def collect_disk_smart_health(disk_name: str, disk_model: str = "", platform_type: str = "") -> dict:
    """Kumpulkan status kesehatan S.M.A.R.T. / NVMe, suhu, dan sisa umur drive."""
    res = {
        "is_virtual": False,
        "health": "healthy",
        "status_label": "PASSED",
        "temp_c": None,
        "wearout_pct": None,
        "wearout_remaining": None,
        "reallocated_sectors": None,
        "power_on_hours": None,
        "device_type": "disk",
        "serial": "",
        "firmware": "",
        "detail": "Normal",
    }

    # 1. Cek disk virtual (LXC rootfs, QEMU, VirtIO, VMWare, dsb.)
    name_clean = disk_name.lower().strip()
    model_clean = (disk_model or "").upper()
    is_virt = False

    if name_clean == "rootfs" or platform_type in ("lxc", "docker", "podman", "container"):
        is_virt = True
    elif any(vk in model_clean for vk in ("QEMU", "VBOX", "VMWARE", "VIRTIO", "XEN", "KVM", "BOCHS", "BHYVE", "CONTAINER", "VIRTUAL")):
        is_virt = True
    elif platform_type == "vm" and model_clean in ("HARDDISK", "DISK", "VIRTUAL DISK", ""):
        is_virt = True
    else:
        sys_path = f"/sys/block/{disk_name}"
        if os.path.islink(sys_path):
            try:
                target = os.readlink(sys_path)
                if "virtio" in target or "/virtual/" in target:
                    is_virt = True
            except Exception:
                pass

    if is_virt:
        res["is_virtual"] = True
        res["health"] = "healthy"
        res["status_label"] = "Virtual (Host)"
        res["device_type"] = "virtual"
        res["detail"] = "Virtual (Host Managed)"
        return res

    dev_path = f"/dev/{disk_name}" if not disk_name.startswith("/dev/") else disk_name
    raw_json = None

    # 2. Cek perangkat NVMe via nvme-cli
    nvme_bin = _find_storage_bin("nvme")
    if "nvme" in disk_name and nvme_bin:
        for cmd_prefix in ([["sudo", "-n", nvme_bin], [nvme_bin]] if os.geteuid() != 0 else [[nvme_bin]]):
            try:
                p = subprocess.run(
                    cmd_prefix + ["smart-log", dev_path, "-o", "json"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=3,
                )
                if p.returncode == 0 and p.stdout.strip().startswith("{"):
                    raw_nvme = json.loads(p.stdout)
                    res["device_type"] = "nvme"
                    crit_warn = raw_nvme.get("critical_warning", 0)
                    pct_used = raw_nvme.get("percent_used")
                    avail_sp = raw_nvme.get("avail_spare")
                    sp_thresh = raw_nvme.get("spare_thresh", 10)
                    media_errs = raw_nvme.get("media_errors", 0)
                    temp_k = raw_nvme.get("temperature")
                    if temp_k and temp_k > 200:
                        res["temp_c"] = temp_k - 273
                    poh = raw_nvme.get("power_on_hours")
                    if poh is not None:
                        res["power_on_hours"] = poh

                    if pct_used is not None:
                        res["wearout_pct"] = int(pct_used)
                        res["wearout_remaining"] = max(0, 100 - int(pct_used))

                    # Evaluasi kesehatan NVMe
                    if crit_warn != 0 or (media_errs and media_errs > 10):
                        res["health"] = "critical"
                        res["status_label"] = "CRITICAL"
                        res["detail"] = f"NVMe Critical Warning: {crit_warn}, Media Errors: {media_errs}"
                    elif (res["temp_c"] and res["temp_c"] >= 65) or (pct_used is not None and pct_used >= 90) or (avail_sp is not None and avail_sp <= sp_thresh):
                        res["health"] = "warning"
                        res["status_label"] = "WARNING"
                        if res["temp_c"] and res["temp_c"] >= 65:
                            res["detail"] = f"Suhu tinggi: {res['temp_c']}°C"
                        elif pct_used is not None and pct_used >= 90:
                            res["detail"] = f"Sisa umur tipis: {res['wearout_remaining']}%"
                        else:
                            res["detail"] = f"Spare blocks menipis: {avail_sp}%"
                    else:
                        res["health"] = "healthy"
                        res["status_label"] = "PASSED"
                        res["detail"] = "Normal (NVMe)"
                    return res
            except Exception:
                pass

    # 3. Query via smartctl (-i -H -A -j)
    smartctl_bin = _find_storage_bin("smartctl")
    if smartctl_bin:
        for cmd_prefix in ([["sudo", "-n", smartctl_bin], [smartctl_bin]] if os.geteuid() != 0 else [[smartctl_bin]]):
            try:
                p = subprocess.run(
                    cmd_prefix + ["-i", "-H", "-A", "-j", dev_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=4,
                )
                if p.stdout.strip().startswith("{"):
                    raw_json = json.loads(p.stdout)
                    break
            except Exception:
                pass

    if raw_json:
        # Cek apakah smartctl mengindikasikan drive lacks SMART capability
        smart_sup = raw_json.get("smart_support") or {}
        if smart_sup.get("available") is False:
            res["is_virtual"] = True
            res["health"] = "healthy"
            res["status_label"] = "Virtual (Host)"
            res["device_type"] = "virtual"
            res["detail"] = "Virtual (Host Managed)"
            return res

        res["serial"] = raw_json.get("serial_number") or ""
        res["firmware"] = raw_json.get("firmware_version") or raw_json.get("scsi_revision") or ""
        res["device_type"] = raw_json.get("device", {}).get("type") or raw_json.get("device_type") or "disk"

        # NVMe info via smartctl
        nvme_info = raw_json.get("nvme_smart_health_information_log")
        if nvme_info:
            res["device_type"] = "nvme"
            crit_warn = nvme_info.get("critical_warning", 0)
            pct_used = nvme_info.get("percentage_used")
            avail_sp = nvme_info.get("available_spare")
            sp_thresh = nvme_info.get("available_spare_threshold", 10)
            media_errs = nvme_info.get("media_errors", 0)
            temp = nvme_info.get("temperature")
            if temp and 0 < temp < 150:
                res["temp_c"] = temp
            if pct_used is not None:
                res["wearout_pct"] = int(pct_used)
                res["wearout_remaining"] = max(0, 100 - int(pct_used))

            if crit_warn != 0 or (media_errs and media_errs > 10):
                res["health"] = "critical"
                res["status_label"] = "CRITICAL"
                res["detail"] = f"NVMe Critical Warning: {crit_warn}, Media Errors: {media_errs}"
            elif (res["temp_c"] and res["temp_c"] >= 65) or (pct_used is not None and pct_used >= 90) or (avail_sp is not None and avail_sp <= sp_thresh):
                res["health"] = "warning"
                res["status_label"] = "WARNING"
                if res["temp_c"] and res["temp_c"] >= 65:
                    res["detail"] = f"Suhu tinggi: {res['temp_c']}°C"
                elif pct_used is not None and pct_used >= 90:
                    res["detail"] = f"Sisa umur tipis: {res['wearout_remaining']}%"
                else:
                    res["detail"] = f"Spare blocks menipis: {avail_sp}%"
            else:
                res["health"] = "healthy"
                res["status_label"] = "PASSED"
                res["detail"] = "Normal (NVMe)"
            return res

        # ATA / SCSI / SATA SMART info
        temp_data = raw_json.get("temperature") or {}
        cur_temp = temp_data.get("current")
        if cur_temp and 0 < cur_temp < 150:
            res["temp_c"] = cur_temp

        poh = raw_json.get("power_on_time", {}).get("hours")
        if poh is not None:
            res["power_on_hours"] = poh

        # Parse ATA Attributes Table
        ata_attrs = raw_json.get("ata_smart_attributes", {}).get("table", [])
        reallocated = 0
        pending = 0
        ssd_life_val = None

        for attr in ata_attrs:
            aid = attr.get("id")
            name_attr = attr.get("name", "").lower()
            raw_v = attr.get("raw", {}).get("value", 0)
            val = attr.get("value", 100)

            if aid == 5 or "reallocated" in name_attr:
                reallocated = raw_v
                res["reallocated_sectors"] = reallocated
            elif aid in (197, 198) or "pending" in name_attr or "uncorrectable" in name_attr:
                pending = max(pending, raw_v)
            elif aid in (194, 190) or "temp" in name_attr:
                if not res["temp_c"] and 0 < raw_v < 150:
                    res["temp_c"] = raw_v
            elif aid in (177, 231, 232, 233, 169, 202) or "life" in name_attr or "wear" in name_attr:
                if ssd_life_val is None:
                    ssd_life_val = val

        if ssd_life_val is not None:
            res["wearout_remaining"] = ssd_life_val
            res["wearout_pct"] = max(0, 100 - ssd_life_val)

        smart_status = raw_json.get("smart_status") or {}
        passed = smart_status.get("passed")

        if passed is False:
            res["health"] = "critical"
            res["status_label"] = "CRITICAL"
            res["detail"] = "S.M.A.R.T. Melaporkan Kerusakan Hardware"
        elif (res["temp_c"] and res["temp_c"] >= 65) or reallocated > 10 or pending > 0 or (res["wearout_remaining"] is not None and res["wearout_remaining"] <= 10):
            res["health"] = "warning"
            res["status_label"] = "WARNING"
            reasons = []
            if res["temp_c"] and res["temp_c"] >= 65:
                reasons.append(f"Suhu {res['temp_c']}°C")
            if reallocated > 10:
                reasons.append(f"{reallocated} Sektor Rusak")
            if pending > 0:
                reasons.append(f"{pending} Pending Sektor")
            if res["wearout_remaining"] is not None and res["wearout_remaining"] <= 10:
                reasons.append(f"Sisa Umur {res['wearout_remaining']}%")
            res["detail"] = ", ".join(reasons) or "Degraded"
        elif passed is True:
            res["health"] = "healthy"
            res["status_label"] = "PASSED"
            res["detail"] = "Normal"
        else:
            res["health"] = "healthy"
            res["status_label"] = "PASSED"
            res["detail"] = "Normal"
        return res

    # 4. Fallback jika smartctl tidak tersedia / gagal eksekusi
    # Cek sensor suhu via sysfs /sys/class/hwmon
    try:
        hwmon_path = f"/sys/block/{disk_name}/device/hwmon"
        if os.path.exists(hwmon_path):
            for hdir in os.listdir(hwmon_path):
                tfile = os.path.join(hwmon_path, hdir, "temp1_input")
                if os.path.exists(tfile):
                    with open(tfile, "r") as f:
                        mc = int(f.read().strip())
                        if mc > 0:
                            res["temp_c"] = round(mc / 1000)
                            break
    except Exception:
        pass

    res["health"] = "unknown"
    res["status_label"] = "N/A"
    res["detail"] = "SMART unavailable"
    return res


_hw_specs_cache = {"at": 0.0, "data": {}}

def collect_hardware_specs() -> dict:
    """Kumpulkan spesifikasi mendalam perangkat keras & platform sistem klien."""
    global _hw_specs_cache
    now = time.monotonic()
    if (now - _hw_specs_cache["at"]) < 45.0 and _hw_specs_cache["data"]:
        return _hw_specs_cache["data"]

    specs = {
        "cpu": {
            "model": "Unknown CPU",
            "cores": os.cpu_count() or 1,
            "arch": platform.machine() or "x86_64",
            "mhz": "",
            "cache": "",
        },
        "platform": {
            "virt": "Bare Metal / Physical",
            "vendor": "",
            "product": "",
            "bios_version": "",
            "bios_date": "",
        },
        "memory": {
            "ram_total": 0,
            "swap_total": 0,
        },
        "disks": [],
        "network": {
            "gateway": "",
            "dns": [],
            "interfaces": [],
        },
        "os": {
            "os_name": _os_pretty(),
            "kernel": _kernel_release(),
            "hostname": get_hostname(),
            "boot_time": "",
        }
    }

    # 1. CPU Detail dari /proc/cpuinfo
    try:
        if os.path.exists("/proc/cpuinfo"):
            with open("/proc/cpuinfo", "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if ":" in line:
                        k, v = [x.strip() for x in line.split(":", 1)]
                        if k in ("model name", "Hardware", "Processor") and specs["cpu"]["model"] == "Unknown CPU":
                            specs["cpu"]["model"] = v
                        elif k == "cpu MHz" and not specs["cpu"]["mhz"]:
                            specs["cpu"]["mhz"] = v
                        elif k == "cache size" and not specs["cpu"]["cache"]:
                            specs["cpu"]["cache"] = v
    except Exception:
        pass

    # 2. Total RAM & Swap dari meminfo
    mem = _read_meminfo()
    specs["memory"]["ram_total"] = mem.get("MemTotal", 0)
    specs["memory"]["swap_total"] = mem.get("SwapTotal", 0)

    # 3. Platform & DMI data
    dmi_map = {
        "vendor": "/sys/class/dmi/id/sys_vendor",
        "product": "/sys/class/dmi/id/product_name",
        "bios_version": "/sys/class/dmi/id/bios_version",
        "bios_date": "/sys/class/dmi/id/bios_date",
    }
    for k, p in dmi_map.items():
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8", errors="replace") as f:
                    specs["platform"][k] = f.read().strip()
        except Exception:
            pass

    # Deteksi Hypervisor / Virtualisasi / Kontainer secara komprehensif (Multi-Layer Heuristic)
    detected_virt = ""

    # 1. systemd-detect-virt (coba direct, lalu via sudo bila non-root)
    for cmd in (["systemd-detect-virt"], ["/usr/bin/sudo", "-n", "systemd-detect-virt"]):
        try:
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2,
            )
            if res.returncode == 0:
                out = res.stdout.strip()
                if out and out.lower() != "none":
                    detected_virt = out.upper()
                    break
        except Exception:
            pass

    # 2. File /run/systemd/container (dibuat systemd PID 1 jika booted dalam container)
    if not detected_virt:
        try:
            if os.path.exists("/run/systemd/container"):
                with open("/run/systemd/container", "r", encoding="utf-8", errors="replace") as f:
                    c = f.read().strip()
                    if c and c.lower() != "none":
                        detected_virt = c.upper()
        except Exception:
            pass

    # 3. Mount inspection (/proc/mounts & /proc/self/mountinfo) - Proxmox LXCFS
    if not detected_virt:
        for mpath in ("/proc/mounts", "/proc/self/mountinfo"):
            try:
                if os.path.exists(mpath):
                    with open(mpath, "r", encoding="utf-8", errors="replace") as f:
                        m_content = f.read()
                        if "lxcfs" in m_content or "fuse.lxcfs" in m_content:
                            detected_virt = "LXC"
                            break
            except Exception:
                pass

    # 4. cgroup inspection (/proc/1/cgroup & /proc/self/cgroup - world-readable)
    if not detected_virt:
        for cg_path in ("/proc/1/cgroup", "/proc/self/cgroup"):
            try:
                if os.path.exists(cg_path):
                    with open(cg_path, "r", encoding="utf-8", errors="replace") as f:
                        cg_content = f.read()
                        if any(k in cg_content for k in ("/lxc/", "/lxc.payload", "/lxc.monitor", "machine-lxc", "lxc/")):
                            detected_virt = "LXC"
                            break
                        elif "/docker/" in cg_content or "/docker.service" in cg_content:
                            detected_virt = "DOCKER"
                            break
                        elif "/containerd/" in cg_content:
                            detected_virt = "CONTAINER"
                            break
            except Exception:
                pass

    # 5. AppArmor profile inspection (/proc/self/attr/current)
    if not detected_virt:
        for aa_path in ("/proc/self/attr/current", "/proc/self/attr/apparmor/current"):
            try:
                if os.path.exists(aa_path):
                    with open(aa_path, "r", encoding="utf-8", errors="replace") as f:
                        aa_content = f.read().strip()
                        if "lxc" in aa_content:
                            detected_virt = "LXC"
                            break
                        elif "docker" in aa_content:
                            detected_virt = "DOCKER"
                            break
            except Exception:
                pass

    # 6. /proc/1/environ (bila user root atau world-readable)
    if not detected_virt:
        try:
            if os.path.exists("/proc/1/environ"):
                with open("/proc/1/environ", "rb") as f:
                    env_raw = f.read()
                    if b"container=lxc" in env_raw:
                        detected_virt = "LXC"
                    elif b"container=docker" in env_raw or os.path.exists("/.dockerenv"):
                        detected_virt = "DOCKER"
                    elif b"container=podman" in env_raw:
                        detected_virt = "PODMAN"
        except Exception:
            pass

    # 7. Device markers & flag files
    if not detected_virt:
        if os.path.exists("/dev/lxcfs") or os.path.exists("/dev/.lxc"):
            detected_virt = "LXC"
        elif os.path.exists("/.dockerenv"):
            detected_virt = "DOCKER"

    if detected_virt:
        specs["platform"]["virt"] = detected_virt

    # Klasifikasi Tipe Platform & Label
    virt_upper = specs["platform"]["virt"].upper()
    if virt_upper in ("LXC", "LXC-LIBVIRT", "DOCKER", "PODMAN", "CONTAINER", "WSL", "SYSTEMD-NSPAWN"):
        specs["platform"]["platform_type"] = "lxc"
        specs["platform"]["platform_label"] = "LXC Container" if virt_upper in ("LXC", "LXC-LIBVIRT") else f"Container ({virt_upper})"
    elif virt_upper in ("KVM", "QEMU", "VMWARE", "XEN", "VIRTUALBOX", "ORACLE", "HYPERV", "BOCHS", "BHYVE"):
        specs["platform"]["platform_type"] = "vm"
        specs["platform"]["platform_label"] = f"VM ({virt_upper})"
    elif virt_upper not in ("", "BARE METAL / PHYSICAL", "NONE", "UNKNOWN"):
        specs["platform"]["platform_type"] = "vm"
        specs["platform"]["platform_label"] = f"VM ({virt_upper})"
    else:
        specs["platform"]["virt"] = "Bare Metal / Physical"
        specs["platform"]["platform_type"] = "baremetal"
        specs["platform"]["platform_label"] = "Baremetal"

    # 4. Storage Block Devices
    # Pada kontainer LXC, block devices di host (mis. HPE DL380 sda 7.6T) tidak dimiliki oleh kontainer.
    # Laporkan kuota/alokasi partisi container (rootfs) via statvfs('/'), bukan disk fisik host.
    is_container_ct = specs["platform"].get("platform_type") == "lxc" or virt_upper in ("LXC", "LXC-LIBVIRT", "DOCKER", "PODMAN")
    if is_container_ct:
        try:
            st = os.statvfs("/")
            tot_bytes = st.f_frsize * st.f_blocks
            if tot_bytes > 0:
                gb = tot_bytes / (1024 ** 3)
                sz_str = f"{round(gb / 1024, 1)}T" if gb >= 1024 else f"{round(gb, 1)}G"
                specs["disks"].append({
                    "name": "rootfs",
                    "size": sz_str,
                    "type": "Virtual (LXC)",
                    "model": "Container Allocation",
                    "smart": collect_disk_smart_health("rootfs", "Container Allocation", "lxc"),
                })
        except Exception:
            pass
    else:
        try:
            res = subprocess.run(
                ["lsblk", "-d", "-n", "-o", "NAME,SIZE,TYPE,ROTA,TRAN,MODEL"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=3,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    parts = line.split()
                    if len(parts) >= 3 and parts[2] == "disk":
                        name = parts[0]
                        size = parts[1]
                        rota = parts[3] if len(parts) > 3 else "1"
                        dtype = "SSD" if rota == "0" else "HDD"
                        model = " ".join(parts[5:]) if len(parts) > 5 else ""
                        specs["disks"].append({
                            "name": name,
                            "size": size,
                            "type": dtype,
                            "model": model,
                            "smart": collect_disk_smart_health(name, model, specs["platform"].get("platform_type", "")),
                        })
        except Exception:
            pass

    # Fallback disk jika specs["disks"] masih kosong
    if not specs["disks"]:
        try:
            st = os.statvfs("/")
            tot_bytes = st.f_frsize * st.f_blocks
            if tot_bytes > 0:
                gb = tot_bytes / (1024 ** 3)
                sz_str = f"{round(gb / 1024, 1)}T" if gb >= 1024 else f"{round(gb, 1)}G"
                specs["disks"].append({
                    "name": "rootfs",
                    "size": sz_str,
                    "type": "Virtual (LXC)" if is_container_ct else "Disk",
                    "model": "Root Partition",
                    "smart": collect_disk_smart_health("rootfs", "Root Partition", specs["platform"].get("platform_type", "")),
                })
        except Exception:
            pass

    # 5. Network (Default Gateway, DNS, & Interfaces)
    try:
        if os.path.exists("/proc/net/route"):
            with open("/proc/net/route", "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    fields = line.strip().split()
                    if len(fields) >= 3 and fields[1] == "00000000":
                        specs["network"]["gateway"] = socket.inet_ntoa(struct.pack("<L", int(fields[2], 16)))
                        break
    except Exception:
        pass

    try:
        if os.path.exists("/etc/resolv.conf"):
            with open("/etc/resolv.conf", "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.startswith("nameserver"):
                        parts = line.split()
                        if len(parts) > 1 and parts[1] not in specs["network"]["dns"]:
                            specs["network"]["dns"].append(parts[1])
    except Exception:
        pass

    try:
        net_dir = "/sys/class/net"
        if os.path.exists(net_dir):
            for iface in sorted(os.listdir(net_dir)):
                if iface == "lo" or iface == "bonding_masters":
                    continue
                mac_path = os.path.join(net_dir, iface, "address")
                speed_path = os.path.join(net_dir, iface, "speed")
                mac = ""
                speed = ""
                try:
                    if os.path.exists(mac_path):
                        with open(mac_path, "r", encoding="utf-8", errors="replace") as f:
                            mac = f.read().strip()
                except Exception:
                    pass
                try:
                    if os.path.exists(speed_path):
                        with open(speed_path, "r", encoding="utf-8", errors="replace") as f:
                            sp = f.read().strip()
                            if sp and int(sp) > 0:
                                speed = f"{sp} Mbps"
                except Exception:
                    pass
                if not speed:
                    speed = "Auto / Virtual"
                specs["network"]["interfaces"].append({
                    "name": iface,
                    "mac": mac,
                    "speed": speed,
                })
    except Exception:
        pass

    # 6. Waktu Boot (Boot Time)
    try:
        if os.path.exists("/proc/uptime"):
            with open("/proc/uptime", "r", encoding="utf-8", errors="replace") as f:
                up_secs = float(f.read().split()[0])
                import datetime as _dt
                btime = _dt.datetime.now() - _dt.timedelta(seconds=up_secs)
                specs["os"]["boot_time"] = btime.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass

    _hw_specs_cache["at"] = now
    _hw_specs_cache["data"] = specs
    return specs


def collect_disks() -> list[dict]:
    global _disk_prev, _disk_prev_t
    out = []
    now = time.monotonic()
    dt = (now - _disk_prev_t) if _disk_prev_t else 0.0

    # 1. Baca disk I/O delta dari /proc/diskstats
    io_rates: dict[str, dict] = {}
    curr_io: dict[str, dict] = {}
    try:
        with open("/proc/diskstats") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 14:
                    dev = parts[2]
                    if dev.startswith(("loop", "ram", "sr")):
                        continue
                    reads = int(parts[3])
                    sec_read = int(parts[5])
                    writes = int(parts[7])
                    sec_write = int(parts[9])
                    io_active = int(parts[11])
                    io_ms = int(parts[12])

                    curr_io[dev] = {
                        "reads": reads, "sec_read": sec_read,
                        "writes": writes, "sec_write": sec_write,
                        "io_ms": io_ms,
                    }
                    r_kb_s = 0.0
                    w_kb_s = 0.0
                    r_iops = 0.0
                    w_iops = 0.0
                    util_pct = 0.0
                    if dev in _disk_prev and dt > 0:
                        prev = _disk_prev[dev]
                        r_kb_s = max(0.0, ((sec_read - prev["sec_read"]) * 512 / 1024.0) / dt)
                        w_kb_s = max(0.0, ((sec_write - prev["sec_write"]) * 512 / 1024.0) / dt)
                        r_iops = max(0.0, (reads - prev["reads"]) / dt)
                        w_iops = max(0.0, (writes - prev["writes"]) / dt)
                        util_pct = min(100.0, max(0.0, ((io_ms - prev["io_ms"]) / (dt * 1000.0)) * 100.0))

                    io_rates[dev] = {
                        "read_kb_s": round(r_kb_s, 1),
                        "write_kb_s": round(w_kb_s, 1),
                        "read_iops": round(r_iops, 1),
                        "write_iops": round(w_iops, 1),
                        "util_pct": round(util_pct, 1),
                    }
    except OSError:
        pass
    _disk_prev = curr_io
    _disk_prev_t = now

    # 2. Peta mount point ke device block
    mount_dev_map = {}
    try:
        with open("/proc/mounts") as f:
            lines = f.read().splitlines()
    except OSError:
        return out

    for line in lines:
        parts = line.split()
        if len(parts) >= 3:
            dev_path, mount_pt, fstype = parts[0], parts[1], parts[2]
            if fstype in DISK_TYPES and dev_path.startswith("/dev/"):
                try:
                    dev_name = os.path.basename(os.path.realpath(dev_path))
                    mount_dev_map[mount_pt] = dev_name
                except Exception:
                    pass

    for line in lines:
        parts = line.split()
        if len(parts) < 3:
            continue
        mount, fstype = parts[1], parts[2]
        opts = parts[3].split(",") if len(parts) >= 4 else []
        if fstype not in DISK_TYPES or len(out) >= 20:
            continue
        try:
            st = os.statvfs(mount)
        except OSError:
            continue
        is_ro = ("ro" in opts) or bool(getattr(st, "f_flag", 0) & getattr(os, "ST_RDONLY", 1))
        total = st.f_frsize * st.f_blocks
        used = total - st.f_frsize * st.f_bavail
        pct = round(used * 100.0 / total, 1) if total else 0.0

        # Cari device matching untuk I/O
        dev_name = mount_dev_map.get(mount)
        rates = io_rates.get(dev_name) if dev_name else None
        if not rates and dev_name:
            # Cek jika ada induk partisi (misal sda3 -> sda)
            for k, v in io_rates.items():
                if dev_name.startswith(k) or k.startswith(dev_name):
                    rates = v
                    break

        item = {
            "mount": mount, "type": fstype,
            "total": total, "used": used, "pct": pct,
            "is_ro": is_ro,
        }
        if rates:
            item["read_kb_s"] = rates["read_kb_s"]
            item["write_kb_s"] = rates["write_kb_s"]
            item["read_iops"] = rates["read_iops"]
            item["write_iops"] = rates["write_iops"]
            item["io_util"] = rates["util_pct"]

        out.append(item)
    return out


def collect_net() -> list[dict]:
    global _net_prev, _net_prev_t
    ifaces = []
    try:
        with open("/proc/net/dev") as f:
            lines = f.read().splitlines()[2:]
    except OSError:
        return ifaces

    # Collect IPv4 per interface from /proc/net/fib_trie
    _ip_map: dict[str, list[str]] = {}
    try:
        with open("/proc/net/fib_trie") as ft:
            cur_iface = None
            for ln in ft:
                ln = ln.strip()
                if ln.startswith("Ifa:"):
                    # Format: Ifa: <iface>
                    cur_iface = ln.split()[-1] if len(ln.split()) > 1 else None
                elif cur_iface and ln.startswith("LOCAL"):
                    ip = ln.split()[-1]
                    try:
                        import ipaddress as _ia
                        a = _ia.ip_address(ip)
                        if not (a.is_loopback or a.is_link_local or a.is_multicast or a.is_unspecified):
                            _ip_map.setdefault(cur_iface, [])
                            if ip not in _ip_map[cur_iface]:
                                _ip_map[cur_iface].append(ip)
                    except ValueError:
                        pass
    except Exception:
        pass

    now = time.monotonic()
    dt = (now - _net_prev_t) if _net_prev_t else 0.0
    for line in lines:
        parts = line.replace(":", " ", 1).split()
        if len(parts) < 10:
            continue
        name = parts[0]
        rx, tx = int(parts[1]), int(parts[9])
        rx_rate = tx_rate = 0
        prev = _net_prev.get(name)
        if prev is not None and dt > 0:
            rx_rate = max(0, (rx - prev[0])) / dt
            tx_rate = max(0, (tx - prev[1])) / dt
        is_up = 0
        try:
            with open(f"/sys/class/net/{name}/operstate") as f:
                is_up = 1 if f.read().strip() == "up" else 0
        except OSError:
            pass
        mac = ""
        try:
            with open(f"/sys/class/net/{name}/address") as f:
                mac = f.read().strip()
        except OSError:
            pass
        speed = ""
        try:
            with open(f"/sys/class/net/{name}/speed") as f:
                sp_val = f.read().strip()
                if sp_val.isdigit() and int(sp_val) > 0:
                    speed = f"{sp_val} Mbps"
        except OSError:
            pass
        if not speed:
            speed = "Auto / Virtual"
        ifaces.append({
            "iface": name, "rx": rx, "tx": tx,
            "rx_rate": int(rx_rate), "tx_rate": int(tx_rate), "is_up": is_up,
            "ip_addrs": _ip_map.get(name, [])[:4],
            "mac": mac,
            "speed": speed,
        })
        _net_prev[name] = (rx, tx)
    _net_prev_t = now
    return [i for i in ifaces if not i["iface"].startswith("lo")][:16]



def collect_top_processes(limit: int = 100) -> dict:
    """Kumpulkan snapshot proses teratas berdasarkan %CPU dan %MEM beserta status (state)."""
    top_cpu = []
    top_mem = []
    res_cpu = _run_cmd(["ps", "-eo", "pid,user,comm,state,%cpu,%mem", "--sort=-%cpu"], timeout=5)
    if res_cpu and res_cpu.returncode == 0:
        lines = res_cpu.stdout.strip().splitlines()
        for line in lines[1:limit + 1]:
            parts = line.split(None, 5)
            if len(parts) >= 6:
                try:
                    top_cpu.append({
                        "pid": int(parts[0]),
                        "user": parts[1],
                        "comm": parts[2],
                        "state": parts[3],
                        "cpu": float(parts[4]),
                        "mem": float(parts[5]),
                    })
                except (ValueError, IndexError):
                    pass

    res_mem = _run_cmd(["ps", "-eo", "pid,user,comm,state,%cpu,%mem", "--sort=-%mem"], timeout=5)
    if res_mem and res_mem.returncode == 0:
        lines = res_mem.stdout.strip().splitlines()
        for line in lines[1:limit + 1]:
            parts = line.split(None, 5)
            if len(parts) >= 6:
                try:
                    top_mem.append({
                        "pid": int(parts[0]),
                        "user": parts[1],
                        "comm": parts[2],
                        "state": parts[3],
                        "cpu": float(parts[4]),
                        "mem": float(parts[5]),
                    })
                except (ValueError, IndexError):
                    pass

    return {"cpu": top_cpu, "mem": top_mem}


