def _collect_user_history(user: str, max_lines: int) -> list:
    """Riwayat perintah user (bash/zsh/fish), paling baru di atas.

    Wrapper sudo hanya membaca file history di /home/<user> atau /root;
    format diurai di sini. Setiap entri: {"ts": str, "cmd": str}.
    """
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,32}", str(user)):
        return []
    try:
        ensure_pantau_history_updated()
    except Exception:
        pass
    cmd = [PANTAU_HISTORY_CMD, str(user)] if IS_ROOT else ["/usr/bin/sudo", "-n", PANTAU_HISTORY_CMD, str(user)]
    res = _run_cmd(cmd, timeout=15)
    if res is None or res.returncode != 0:
        return []

    entries = _parse_history_entries(res.stdout or "")
    result = []
    for ep, c in reversed(entries):
        ts_str = ""
        if ep:
            try:
                ts_str = datetime.fromtimestamp(ep).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                ts_str = ""
        result.append({"ts": ts_str, "cmd": c})
        if len(result) >= max_lines:
            break
    return result


def _tail_file(path: str, lines: int) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            chunk = min(size, max(65536, lines * 512))
            f.seek(size - chunk)
            data = f.read().decode("utf-8", errors="replace")
        out = data.splitlines()[-lines:]
        return "\n".join(out)
    except PermissionError as e:
        if not IS_ROOT and path.startswith("/var/log/") and os.path.isfile(PANTAU_FILE_CMD):
            try:
                res = subprocess.run(
                    ["/usr/bin/sudo", "-n", PANTAU_FILE_CMD],
                    input=json.dumps({"action": "tail", "params": {"path": path, "lines": lines}}),
                    capture_output=True, text=True, timeout=15,
                )
                if res.returncode == 0 and res.stdout:
                    data = json.loads(res.stdout)
                    if data.get("ok"):
                        return str(data.get("content") or "")
            except Exception:
                pass
        return f"[failed to read {path}: {e}]"
    except OSError as e:
        return f"[failed to read {path}: {e}]"


def poll_log_requests(cfg: dict):
    """Ambil permintaan log antrian dari Dashboard, eksekusi, kirim hasil."""
    code, data = http_json_request(cfg, "/api/logs/pending", "GET")
    if code != 200 or not data:
        return
    requests = data.get("requests", [])[:5]
    for req in requests:
        try:
            rid = int(req["id"])
        except (KeyError, TypeError, ValueError):
            continue
        unit = str(req.get("unit", ""))
        try:
            lines = int(req.get("lines", 200))
        except (TypeError, ValueError):
            lines = 200
        lines = max(10, min(lines, 2000))
        http_json_request(cfg, f"/api/logs/{rid}/status", "POST", {"status": "executing"})

        if not re.fullmatch(r"[A-Za-z0-9@_.:+-]{1,100}", unit):
            result = {"status": "failed", "result": "Invalid unit name"}
        elif unit in ("APT_UPDATE", "APT_UPGRADE", "APT_UPGRADE_INTERACT", "APT_DIST_UPGRADE", "APT_FIX", "PKG_UPGRADE", "PKG_CLEAN"):
            detail_val = str(req.get("detail", "") or "")
            threading.Thread(
                target=_run_apt_in_thread, args=(cfg, rid, unit, detail_val), daemon=True
            ).start()
            continue
        elif unit == "PKG_LIST":
            try:
                pkgs = collect_installed_packages()
                result = {"status": "success", "result": json.dumps(pkgs)}
            except Exception as e:
                result = {"status": "failed", "result": f"Failed to read package list: {e}"}
        elif unit == "SYSTEMD_LIST":
            try:
                units = collect_systemd_units()
                result = {"status": "success", "result": json.dumps(units)}
            except Exception as e:
                result = {"status": "failed", "result": f"Failed to read systemd units: {e}"}
        elif unit == "PKG_CLEAR_CACHE":
            try:
                pkg_name = str(req.get("detail", "") or "").strip()
                res_msg = clear_package_cache(pkg_name)
                result = {"status": "success", "result": res_msg}
            except Exception as e:
                result = {"status": "failed", "result": f"Failed to clear package cache: {e}"}
        elif unit == "PKG_LOGS":
            try:
                pkg_name = str(req.get("detail", "") or "").strip()
                log_out = get_package_logs(pkg_name, lines)
                result = {"status": "success", "result": log_out}
            except Exception as e:
                result = {"status": "failed", "result": f"Failed to read package logs: {e}"}
        elif unit == "SHELL":
            # Terminal Bawaan: shell root interaktif milik admin dashboard.
            threading.Thread(
                target=_run_shell_in_thread, args=(cfg, rid), daemon=True
            ).start()
            continue
        elif unit == "USER_ACTIVITY":
            try:
                username = str(req.get("detail", "") or "")
                logins = [
                    e for e in collect_user_logins(500, target_user=username)
                    if e.get("user") == username
                    or e.get("user", "").endswith(" " + username)
                ]
                text = json.dumps({"logins": logins}, ensure_ascii=False)
                while len(text) > 60000 and logins:
                    # Trim oldest entries safely so JSON remains 100% valid
                    step = max(1, len(logins) // 5)
                    logins = logins[:-step]
                    text = json.dumps({"logins": logins}, ensure_ascii=False)
                result = {"status": "success", "result": text}
                print(f"[LOG] User activity '{username}' -> {result['status']} "
                      f"({len(logins)} login/sudo entries)")
            except Exception as e:
                result = {"status": "failed", "result": f"[internal error: {e}]"}
        else:
            try:
                text = fetch_log_lines(unit, lines)
                result = {"status": "success", "result": text[:120000]}
            except Exception as e:
                result = {"status": "failed", "result": f"[internal error: {e}]"}
        print(f"[LOG] Log '{unit}' ({lines} lines) -> {result['status']}")
        http_json_request(cfg, f"/api/logs/{rid}/result", "POST", result)


def _log_worker_loop(cfg: dict) -> None:
    """Worker background untuk merespons dan mengeksekusi permintaan log & aktivitas pengguna seketika (1.0 dtk)."""
    while True:
        try:
            poll_log_requests(cfg)
        except Exception:
            pass
        time.sleep(1.0)


# File Manager operations (Berkas)
# ---------------------------------------------------------------------------
def run_file_op(action: str, params: dict) -> dict:
    """Jalankan operasi file melalui wrapper /usr/local/sbin/pantau-file (sudo root + guardrail)."""
    ensure_pantau_file_updated()
    payload = json.dumps({"action": action, "params": params}).encode("utf-8")
    if os.path.exists(PANTAU_FILE_CMD):
        try:
            cmd = [PANTAU_FILE_CMD] if IS_ROOT else ["/usr/bin/sudo", "-n", PANTAU_FILE_CMD]
            proc = subprocess.run(
                cmd,
                input=payload,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=45,
            )
            if proc.stdout:
                try:
                    return json.loads(proc.stdout.decode("utf-8", errors="replace"))
                except json.JSONDecodeError:
                    pass
            err = proc.stderr.decode("utf-8", errors="replace").strip()
            if err:
                return {"ok": False, "error": f"[pantau-file error] {err}"}
        except Exception as e:
            return {"ok": False, "error": f"pantau-file execution failed: {e}"}

    # Fallback jika wrapper sudo belum terpasang atau jalan native
    try:
        proc = subprocess.run(
            [sys.executable, PANTAU_FILE_CMD],
            input=payload,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=45,
        )
        if proc.stdout:
            return json.loads(proc.stdout.decode("utf-8", errors="replace"))
    except Exception as e:
        return {"ok": False, "error": f"pantau-file fallback failed: {e}"}
    return {"ok": False, "error": "pantau-file is not executable"}


def _is_remote_fm_blocked_path(p: str) -> bool:
    if not p:
        return False
    abs_p = os.path.abspath(p)
    real_p = os.path.realpath(abs_p)
    for cand in (abs_p, real_p):
        if cand == "/usr/local/sbin" or cand.startswith("/usr/local/sbin/pantau-"):
            return True
        if cand == "/etc/pantau" or cand.startswith("/etc/pantau/"):
            return True
    return False


def _file_worker_loop(cfg: dict) -> None:
    """Worker background untuk merespons permintaan file manager secara instan (long-poll)."""
    while True:
        try:
            code, data = http_json_request(cfg, "/api/agent/file-requests", method="GET", timeout=25)
            if code == 200 and data and isinstance(data.get("requests"), list):
                for req in data["requests"]:
                    req_id = req.get("id")
                    action = req.get("action")
                    params = req.get("params", {})
                    if not req_id or not action:
                        continue
                    paths_to_check = []
                    if isinstance(params, dict):
                        for k in ("path", "old_path", "new_path", "source_path", "destination"):
                            if params.get(k):
                                paths_to_check.append(str(params[k]))
                        if isinstance(params.get("sources"), list):
                            paths_to_check.extend(str(x) for x in params["sources"] if x)
                    if any(_is_remote_fm_blocked_path(p) for p in paths_to_check):
                        res = {"ok": False, "error": "Action denied: protected Pantau agent path."}
                    else:
                        res = run_file_op(action, params)
                    http_json_request(
                        cfg,
                        f"/api/agent/file-requests/{req_id}/result",
                        method="POST",
                        data=res,
                        timeout=20,
                    )
            elif code in (401, 403):
                # API key salah / server belum siap
                time.sleep(10.0)
            elif code == 0:
                time.sleep(2.0)
        except Exception:
            time.sleep(2.0)


# ---------------------------------------------------------------------------
# Realtime Terminal (PTY + WebSocket Stream Bridge)
# ---------------------------------------------------------------------------
def _set_terminal_winsize(fd: int, rows: int, cols: int) -> None:
    try:
        winsize = struct.pack("HHHH", int(rows), int(cols), 0, 0)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)
    except Exception:
        pass


# Pola escape sequence probe/query terminal dan respon internal xterm.js
DA_QUERY_PATTERN = re.compile(
    r"\x1b\[c|\x1b\[0c|\x1b\[>c|\x1b\[>0c|\x1b\[>q|\x1b\]1[01];\?(?:\x07|\x1b\\)"
)
DA_RESP_PATTERN = re.compile(
    r"\x1b\[[?>!][0-9;]*c|\x1b\[\??[0-9]+;[0-9]+R|\x1b\[[0-9]+n|\x1b\](?:10|11);[^\x07\x1b]*(?:\x07|\x1b\\)"
)


def _run_terminal_session(cfg: dict, session_id: str) -> None:
    """Jalankan proses shell interaktif di pseudo-terminal (PTY) realtime.

    Terkoneksi langsung ke sesi WebSocket browser via bridge dashboard Pantau.
    """
    ensure_pantau_operator_account()
    ensure_pantau_shell_updated()
    master_fd, slave_fd = pty.openpty()
    _set_terminal_winsize(master_fd, 24, 80)
    slave_name = ""
    try:
        slave_name = os.ttyname(slave_fd).replace("/dev/", "")
    except Exception:
        slave_name = ""

    if os.path.exists(PANTAU_SHELL_CMD):
        cmd = [PANTAU_SHELL_CMD] if IS_ROOT else ["/usr/bin/sudo", "-n", PANTAU_SHELL_CMD]
    else:
        cmd = ["/bin/bash", "-i"]

    def _preexec():
        os.setsid()
        try:
            fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)
        except Exception:
            pass

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            preexec_fn=_preexec,
            close_fds=True,
        )
    except Exception as e:
        try:
            os.close(slave_fd)
            os.close(master_fd)
        except Exception:
            pass
        http_json_request(
            cfg,
            f"/api/agent/terminal/{session_id}/stdout",
            method="POST",
            data={"chunk": f"\r\n[Failed to open terminal: {e}]\r\n"},
            timeout=5,
        )
        http_json_request(cfg, f"/api/agent/terminal/{session_id}/close", method="POST", timeout=5)
        return

    # Registrasi sesi Web Terminal aktif untuk pemantauan realtime
    start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _ACTIVE_WEB_TERMINALS[session_id] = {
        "tty": slave_name,
        "pid": proc.pid,
        "user": "operator",
        "time": start_ts,
    }

    # Tutup slave_fd di proses induk agar master_fd menerima EOF saat anak selesai
    try:
        os.close(slave_fd)
    except Exception:
        pass

    stop_event = threading.Event()

    bash_pgrp = proc.pid
    try:
        bash_pgrp = os.getpgid(proc.pid)
    except Exception:
        pass

    def check_terminal_busy() -> bool:
        # 1. POSIX PTY foreground group check (untuk bash langsung tanpa tmux)
        try:
            curr_pgrp = os.tcgetpgrp(master_fd)
            if curr_pgrp > 0 and curr_pgrp != bash_pgrp:
                return True
        except Exception:
            pass

        # 2. Kernel proc stat check untuk bash di bawah tmux / sudo wrapper
        try:
            for pid_str in os.listdir("/proc"):
                if not pid_str.isdigit():
                    continue
                try:
                    with open(f"/proc/{pid_str}/comm", "r") as cf:
                        if cf.read().strip() != "bash":
                            continue
                    with open(f"/proc/{pid_str}/cmdline", "rb") as cf:
                        cmd = cf.read().replace(b"\x00", b" ").decode("utf-8", errors="ignore")
                    if "--rcfile" in cmd and "pantau-shellrc" in cmd:
                        with open(f"/proc/{pid_str}/stat", "r") as sf:
                            c = sf.read()
                            idx = c.rfind(")")
                            if idx != -1:
                                fields = c[idx + 2:].split()
                                if len(fields) >= 6:
                                    pgrp = int(fields[2])
                                    tpgid = int(fields[5])
                                    if tpgid > 0 and pgrp != tpgid:
                                        return True
                except Exception:
                    continue
        except Exception:
            pass

        return False

    def pty_reader():
        pending_out = []
        last_busy_state = False
        last_busy_check = 0.0

        try:
            while not stop_event.is_set():
                now = time.time()
                r, _, _ = select.select([master_fd], [], [], 0.05)
                if not r:
                    if proc.poll() is not None:
                        break
                    # Cek berkala saat terminal idle untuk mendeteksi selesainya proses tanpa stdout baru
                    if now - last_busy_check >= 0.25:
                        last_busy_check = now
                        curr_busy = check_terminal_busy()
                        if curr_busy != last_busy_state:
                            last_busy_state = curr_busy
                            http_json_request(
                                cfg,
                                f"/api/agent/terminal/{session_id}/stdout",
                                method="POST",
                                data={"chunk": "", "busy": curr_busy},
                                timeout=5,
                            )
                    continue

                try:
                    data = os.read(master_fd, 4096)
                except OSError:
                    break
                if not data:
                    break

                chunks = [data]
                while True:
                    r, _, _ = select.select([master_fd], [], [], 0.005)
                    if not r:
                        break
                    try:
                        more = os.read(master_fd, 4096)
                        if not more:
                            break
                        chunks.append(more)
                    except OSError:
                        break

                chunk = b"".join(chunks).decode("utf-8", errors="replace")
                chunk = DA_QUERY_PATTERN.sub("", chunk)
                if not chunk and not pending_out:
                    continue
                if pending_out:
                    chunk = "".join(pending_out) + chunk
                    pending_out.clear()

                last_busy_check = time.time()
                curr_busy = check_terminal_busy()
                last_busy_state = curr_busy

                code, _ = http_json_request(
                    cfg,
                    f"/api/agent/terminal/{session_id}/stdout",
                    method="POST",
                    data={"chunk": chunk, "busy": curr_busy},
                    timeout=10,
                )
                if code == 410:
                    break
                elif code == 0:
                    pending_out.append(chunk)
                    if len(pending_out) > 50:
                        pending_out.pop(0)
                    time.sleep(0.5)
        except Exception:
            pass
        finally:
            stop_event.set()

    def stdin_poller():
        try:
            while not stop_event.is_set():
                if proc.poll() is not None:
                    break
                code, data = http_json_request(
                    cfg,
                    f"/api/agent/terminal/{session_id}/stdin",
                    method="GET",
                    timeout=20,
                )
                if code in (404, 410):
                    break
                if code != 200 or not data:
                    time.sleep(1.0)
                    continue

                mtype = data.get("type")
                if mtype == "input":
                    text = data.get("data", "")
                    if text:
                        cleaned = DA_RESP_PATTERN.sub("", text)
                        if cleaned:
                            os.write(master_fd, cleaned.encode("utf-8", errors="replace"))
                elif mtype == "resize":
                    cols = data.get("cols", 80)
                    rows = data.get("rows", 24)
                    _set_terminal_winsize(master_fd, rows, cols)
        except Exception:
            pass
        finally:
            stop_event.set()

    t_reader = threading.Thread(target=pty_reader, daemon=True)
    t_poller = threading.Thread(target=stdin_poller, daemon=True)
    t_reader.start()
    t_poller.start()

    stop_event.wait()

    # Bersihkan proses shell dan proses group (misal htop/vim)
    try:
        if proc.poll() is None:
            pgid = os.getpgid(proc.pid)
            os.killpg(pgid, signal.SIGTERM)
            try:
                proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                os.killpg(pgid, signal.SIGKILL)
                proc.wait(timeout=2.0)
        else:
            proc.wait(timeout=1.0)
    except Exception:
        pass

    try:
        os.close(master_fd)
    except Exception:
        pass

    # Beri tahu server bahwa sesi terminal selesai
    try:
        http_json_request(cfg, f"/api/agent/terminal/{session_id}/close", method="POST", timeout=5)
    except Exception:
        pass
    finally:
        _ACTIVE_WEB_TERMINALS.pop(session_id, None)


def _terminal_worker_loop(cfg: dict) -> None:
    """Worker background untuk mem-poll permintaan pembukaan sesi terminal realtime."""
    while True:
        try:
            code, data = http_json_request(cfg, "/api/agent/terminal-requests", method="GET", timeout=25)
            if code == 200 and data and data.get("session_id"):
                sess_id = data["session_id"]
                threading.Thread(
                    target=_run_terminal_session,
                    args=(cfg, sess_id),
                    daemon=True,
                ).start()
            elif code in (401, 403):
                time.sleep(10.0)
            elif code == 0:
                time.sleep(2.0)
        except Exception:
            time.sleep(2.0)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
prev_services: dict[int, str] = {}
last_apt: dict | None = None
_tick = 0
_last_pkg_signature: tuple | None = None


def _get_pkg_state_signature() -> tuple:
    """Mengambil signature timestamp status manajer paket untuk deteksi reaktif instan.
    Mendukung dpkg (Debian/Ubuntu), RPM / sqlite (RHEL/CentOS/Rocky), pacman (Arch).
    """
    m_pkg = 0.0
    m_lists = 0.0
    for p in ("/var/lib/dpkg/status", "/var/lib/rpm/rpmdb.sqlite", "/var/lib/rpm/Packages", "/var/lib/pacman/local"):
        try:
            if os.path.exists(p):
                m_pkg = max(m_pkg, os.path.getmtime(p))
        except Exception:
            pass
    for p in ("/var/lib/apt/lists", "/var/cache/dnf", "/var/cache/yum", "/var/lib/pacman/sync"):
        try:
            if os.path.exists(p):
                m_lists = max(m_lists, os.path.getmtime(p))
        except Exception:
            pass
    return (m_pkg, m_lists)


def main():
    print("=" * 60)
    print(f"  Pantau Agent v{AGENT_VERSION} (Production Package)")
    print("=" * 60)

    cfg = load_config()
    server_url = cfg.get("server_url", "")
    if (server_url.startswith("http://")
            and "127.0.0.1" not in server_url
            and "localhost" not in server_url):
        print(
            f"[SECURITY WARNING] server_url uses HTTP (not HTTPS): {server_url}. "
            "API key is transmitted unencrypted! Consider using HTTPS "
            "with a reverse proxy (Nginx + TLS) on the server."
        )

    print(f"[INFO] Server URL  : {cfg['server_url']}")
    print(f"[INFO] Interval    : {cfg['interval_seconds']}s")
    print(f"[INFO] Hostname    : {get_hostname()}")
    print(f"[INFO] IP Address  : {get_local_ip()}")
    print(f"[INFO] Mode        : {'root' if IS_ROOT else 'user pantau (sudo ss/wrapper)'}")
    ensure_pantau_apt_updated()
    ensure_pantau_user_updated()
    ensure_pantau_file_updated()
    ensure_pantau_history_updated()
    ensure_pantau_firewall_updated()
    ensure_pantau_operator_account()
    ensure_pantau_shell_updated()
    print()

    running = True

    def handle_signal(sig, frame):
        nonlocal running
        print(f"\n[INFO] Signal {sig} received, stopping agent...")
        running = False

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    # Jalankan worker file manager, terminal, command executor & log worker di background thread
    threading.Thread(target=_file_worker_loop, args=(cfg,), daemon=True).start()
    threading.Thread(target=_terminal_worker_loop, args=(cfg,), daemon=True).start()
    threading.Thread(target=_command_worker_loop, args=(cfg,), daemon=True).start()
    threading.Thread(target=_log_worker_loop, args=(cfg,), daemon=True).start()

    run_once(cfg)

    while running:
        time.sleep(cfg["interval_seconds"])
        if running:
            run_once(cfg)


def run_once(cfg: dict):
    """Run one telemetry cycle under a lock; errors are quarantined so the agent stays alive."""
    with _RUN_ONCE_LOCK:
        try:
            _run_once(cfg)
        except Exception:
            traceback.print_exc()
            print("[ERROR] Cycle failed; agent remains running.")


def _run_once(cfg: dict):
    global prev_services, last_apt, _tick, _last_pkg_signature
    _tick += 1

    # Eksekusi command yang mungkin pending sebelum pemindaian services
    try:
        poll_and_execute_commands(cfg)
    except Exception as e:
        print(f"[WARN] Polling command error: {e}")

    # 1. Deteksi services + snapshot kinerja
    services = detect_all_services()
    system = collect_system()

    current_ports = {s["port"]: s["service_name"] for s in services}
    new_ports = set(current_ports) - set(prev_services)
    removed_ports = set(prev_services) - set(current_ports)

    for p in new_ports:
        print(f"  [NEW] New service: {current_ports[p]} (port {p})")
    for p in removed_ports:
        print(f"  [GONE] Service removed: {prev_services[p]} (port {p})")

    services_changed = bool(new_ports or removed_ports)
    prev_services = current_ports

    total_conns = sum(s["active_connections"] for s in services)
    if _tick == 1 or services_changed:
        print(f"  {'Service':15s} {'Port':>6s} {'Status':6s} {'Conns':>5s} {'Resp(ms)':>9s}")
        for s in services:
            print(
                f"  {s['service_name']:15s} {s['port']:>6d} {s['status']:6s} "
                f"{s['active_connections']:>5d} {s['response_time_ms']:>9d}"
            )

    # Sesi pengguna, akun (SSH login/logout), dan unit layanan dilaporkan di setiap siklus
    accounts = collect_accounts()
    units = collect_units()

    # Deteksi reaktif perubahan paket di server klien (misal operator menjalankan apt di SSH)
    current_pkg_sig = _get_pkg_state_signature()
    pkg_changed = False
    if _last_pkg_signature is not None and _last_pkg_signature != current_pkg_sig:
        pkg_changed = True

    if last_apt is None or pkg_changed or (_tick % 6 == 2):
        last_apt = collect_apt()
        _last_pkg_signature = current_pkg_sig

    apt = last_apt

    if send_report(cfg, services, system, accounts, units, apt, pkg_changed):
        if _tick == 1 or services_changed:
            print(f"[OK] Report sent ({len(services)} services, {total_conns} conns, "
                  f"CPU {system['cpu']:.0f}%)")
    else:
        print("[FAIL] Failed to send report")

    # 2. Polling command dari Dashboard
    try:
        poll_and_execute_commands(cfg)
    except Exception as e:
        print(f"[WARN] Polling command error: {e}")


if __name__ == "__main__":
    if any(arg in sys.argv for arg in ("--test-runtime", "--check-syntax-only")):
        # Inisialisasi modul dan validasi interpreter Python berhasil.
        # Periksa integritas konstanta dan fungsi penting sebelum keluar 0 tanpa efek samping.
        if not (isinstance(AGENT_VERSION, str) and AGENT_VERSION):
            print("ERROR: AGENT_VERSION constant is undefined or empty", file=sys.stderr)
            sys.exit(1)
        if not callable(main):
            print("ERROR: main() function is undefined", file=sys.stderr)
            sys.exit(1)
        if not callable(_exec_update_agent):
            print("ERROR: _exec_update_agent() function is undefined", file=sys.stderr)
            sys.exit(1)
        print(f"Pantau Agent v{AGENT_VERSION} runtime pre-flight check OK")
        sys.exit(0)
    if any(arg in sys.argv for arg in ("-v", "--version")):
        print(f"AgentPantau v{AGENT_VERSION}")
        sys.exit(0)
    if any(arg in sys.argv for arg in ("-h", "--help")):
        print(f"Pantau Monitoring Agent v{AGENT_VERSION}")
        print("Usage: agent_pantau.py [OPTIONS]")
        print("Options:")
        print("  --test-runtime, --check-syntax-only  Verify syntax and module initialization without running main loop")
        print("  -v, --version                        Show agent version")
        print("  -h, --help                           Show this help message")
        sys.exit(0)
    main()