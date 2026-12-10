def http_json_request(cfg: dict, path: str, method: str = "GET", data: dict | None = None, timeout: int = 10):
    """HTTP JSON request dengan API key. Return (status_code, response_dict)."""
    url = cfg["server_url"].rstrip("/") + path
    body = json.dumps(data).encode("utf-8") if data is not None else None

    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("User-Agent", f"AgentPantau/{AGENT_VERSION}")
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Api-Key", cfg["api_key"])

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = resp.status
            try:
                resp_data = json.loads(resp.read().decode() or "{}")
            except Exception:
                resp_data = {}
            return code, resp_data
    except urllib.error.HTTPError as e:
        try:
            resp_data = json.loads(e.read().decode("utf-8", errors="replace") or "{}")
        except Exception:
            resp_data = {}
        return e.code, resp_data
    except (urllib.error.URLError, OSError, http.client.HTTPException):
        return 0, {}
    except Exception:
        return 0, {}


def send_report(cfg: dict, services: list, system: dict,
                accounts: list | None = None, units: list | None = None,
                apt: dict | None = None, packages_changed: bool = False) -> bool:
    if len(services) > 100:
        services = services[:100]
    payload = {
        "hostname": get_hostname(),
        "ip_address": get_local_ip(),
        "services": services,
        "system": system,
        "kernel": _kernel_release(),
        "os_label": _os_pretty(),
        "arch": platform.machine(),
        "agent_version": AGENT_VERSION,
    }
    if accounts is not None:
        payload["accounts"] = accounts
    if units is not None:
        payload["units"] = units
    if apt is not None:
        payload["apt"] = apt
    if packages_changed:
        payload["packages_changed"] = True
    payload["security"] = collect_security()
    payload["failed_excerpts"] = collect_failed_units_excerpts()
    payload["cron_jobs"] = collect_cron_jobs()
    payload["firewall"] = collect_firewall()
    payload["listening_ports"] = collect_listening_ports()
    payload["ssl_certs"] = collect_ssl_certs()
    payload["fim"] = collect_fim()
    payload["system_logs"] = collect_system_logs()
    payload["available_logs"] = collect_available_logs()
    payload["kernel_events"] = collect_kernel_events(syslogs=payload["system_logs"])
    payload["hardware_specs"] = collect_hardware_specs()
    payload["groups"] = collect_groups()

    for attempt in range(1, 4):
        code, _ = http_json_request(cfg, "/api/report", "POST", payload)
        if code == 200:
            return True
        if attempt == 3:
            print(f"[ERROR] Failed to send report (HTTP {code})")
            break
        time.sleep(2 * attempt + random.uniform(0, 1.5))
    return False


# Command execution (restart/start/stop)
def check_pending_commands(cfg: dict) -> list[dict]:
    """Polling antrian command dari Dashboard."""
    code, data = http_json_request(cfg, "/api/commands", "GET")
    if code == 200 and data:
        return data.get("commands", [])
    return []


def execute_command(cfg: dict, command: dict) -> dict:
    """
    Eksekusi command di server.
    - restart/start/stop : service via systemctl (root) / wrapper pantau-restart.
    - block_ip           : blokir IP sumber serangan via iptables (wrapper pantau-firewall).
    - restart_agent      : restart agen sendiri secara tertunda (respon terkirim dulu).
    - reboot_host/poweroff_host : reboot / poweroff OS via wrapper pantau-host.
                                 Eksekusi TERTUNDA ~4 dtk agar ack hasil sempat terkirim.
    """
    action = command.get("action", "restart")
    cmd_id = command.get("id")
    print(f"[CMD] Executing '{action}' (id={cmd_id})")

    # Tandai executing
    http_json_request(cfg, f"/api/commands/{cmd_id}/status", "POST", {"status": "executing"})

    if action == "block_ip":
        result = _exec_block_ip(command)
    elif action == "unblock_ip":
        result = _exec_unblock_ip(command)
    elif action in ("firewall_enable", "firewall_disable", "firewall_reload", "ufw_enable", "ufw_disable", "ufw_reload"):
        mapped_fw = action.replace("ufw_", "firewall_")
        result = _exec_firewall_toggle(mapped_fw)
    elif action == "firewall_port_rule":
        result = _exec_firewall_port_rule(command)
    elif action == "kill_process":
        result = _exec_kill_process(command)
    elif action in (
        "user_create", "user_lock", "user_unlock", "user_delete",
        "create_user", "lock_user", "unlock_user", "delete_user",
        "session_terminate", "terminate_session",
    ):
        u_map = {
            "create_user": "user_create",
            "lock_user": "user_lock",
            "unlock_user": "user_unlock",
            "delete_user": "user_delete",
        }
        result = _exec_user_action(u_map.get(action, action), command)
    elif action in ("cron_add", "cron_toggle", "cron_delete", "cron_run_now"):
        result = _exec_cron_action(action, command)
    elif action in ("ssl_path_add", "ssl_path_remove"):
        result = _exec_ssl_action(action, command)
    elif action in ("fim_path_add", "fim_path_update", "fim_path_remove", "fim_scan", "fim_rebaseline"):
        result = _exec_fim_action(action, command)
    elif action == "restart_agent":
        result = _exec_restart_agent()
    elif action == "cleanup_disk_safe":
        result = _exec_cleanup_disk_safe(command)
    elif action == "update_agent":
        result = _exec_update_agent(cfg, command)
    elif action in ("reboot_host", "poweroff_host"):
        result = _exec_host_control(action)
    elif action in (
        "restart", "start", "stop", "reload", "enable", "disable",
        "restart_service", "start_service", "stop_service",
        "reload_service", "enable_service", "disable_service",
    ):
        mapped_action = action.removesuffix("_service")
        result = _exec_service_action(mapped_action, command)
    else:
        result = {
            "ok": False,
            "output": f"Unknown action for this agent ('{action}') "
                      "— outdated agent detected. Update agent or re-run install.sh.",
        }

    print(f"[CMD] Hasil: {result['output']}")
    return result


def _validate_ipv4(ip: str) -> bool:
    """IPv4 yang valid dan aman diblokir (bukan loopback/link-local/multicast/unspecified)."""
    try:
        addr = ipaddress.IPv4Address(ip.strip())
    except ValueError:
        return False
    return not (addr.is_loopback or addr.is_link_local
                or addr.is_multicast or addr.is_unspecified or addr.is_reserved)


PANTAU_FIREWALL_SCRIPT_BODY = r"""#!/usr/bin/env bash
#
# pantau-firewall - Mitigasi terbatas (blokir IP) untuk Agen Pantau.
#
set -u

ACTION="${1:-}"
shift 2>/dev/null || true

fail() { echo "$*" >&2; exit 1; }

MAX_IP="${MAX_IP:-10}"
IPT="/usr/sbin/iptables"

case "$ACTION" in
    block|unblock) ;;
    enable)
        DASHBOARD_PORT="$(python3 -c 'import json,urllib.parse;u=json.load(open("/etc/pantau/config.json")).get("server_url","");print(urllib.parse.urlparse(u).port or 8400)' 2>/dev/null || echo 8400)"
        if command -v ufw >/dev/null 2>&1; then
            ufw allow 22/tcp >/dev/null 2>&1 || true
            ufw allow ssh >/dev/null 2>&1 || true
            ufw allow "${DASHBOARD_PORT}/tcp" >/dev/null 2>&1 || true
            ufw allow 80/tcp >/dev/null 2>&1 || true
            ufw allow 443/tcp >/dev/null 2>&1 || true
            out="$(ufw --force enable 2>&1)" || fail "UFW enable failed: $out"
            echo "OK: UFW firewall enabled (SSH, Dashboard ${DASHBOARD_PORT}, and Web ports allowed)"
            exit 0
        fi
        fail "ufw is not installed on this system"
        ;;
    disable)
        if command -v ufw >/dev/null 2>&1; then
            out="$(ufw disable 2>&1)" || fail "UFW disable failed: $out"
            echo "OK: UFW firewall disabled"
            exit 0
        fi
        fail "ufw is not installed on this system"
        ;;
    reload)
        if command -v ufw >/dev/null 2>&1; then
            out="$(ufw reload 2>&1)" || fail "UFW reload failed: $out"
            echo "OK: UFW firewall reloaded"
            exit 0
        fi
        fail "ufw is not installed on this system"
        ;;
    deny-port)
        PORT_SPEC="${1:-}"
        [ -n "$PORT_SPEC" ] || fail "Port specification is required (e.g. 8080/tcp or 3000)"
        PORT_NUM="${PORT_SPEC%%/*}"
        PROTO="${PORT_SPEC##*/}"
        [ "$PROTO" = "$PORT_NUM" ] && PROTO="tcp"

        case "$PROTO" in
            tcp|udp) ;;
            *) fail "Invalid protocol: '$PROTO' (must be tcp or udp)" ;;
        esac

        DASHBOARD_PORT="$(python3 -c 'import json,urllib.parse;u=json.load(open("/etc/pantau/config.json")).get("server_url","");print(urllib.parse.urlparse(u).port or 8400)' 2>/dev/null || echo 8400)"
        if [ "$PORT_NUM" = "22" ] || [ "$PORT_NUM" = "$DASHBOARD_PORT" ]; then
            fail "Port $PORT_NUM (SSH / Pantau Dashboard) is protected and cannot be blocked!"
        fi
        if ! [[ "$PORT_NUM" =~ ^[0-9]+$ ]] || [ "$PORT_NUM" -lt 1 ] || [ "$PORT_NUM" -gt 65535 ]; then
            fail "Invalid port number: '$PORT_NUM'"
        fi

        if command -v ufw >/dev/null 2>&1; then
            out="$(ufw deny "$PORT_NUM/$PROTO" 2>&1)" || fail "UFW deny failed: $out"
            echo "OK: Port $PORT_NUM/$PROTO blocked on UFW"
            exit 0
        elif [ -x "$IPT" ]; then
            "$IPT" -I INPUT 1 -p "$PROTO" --dport "$PORT_NUM" -j DROP || fail "iptables drop port failed"
            echo "OK: Port $PORT_NUM/$PROTO blocked on iptables"
            exit 0
        fi
        fail "No active firewall (ufw / iptables) found on system"
        ;;
    allow-port)
        PORT_SPEC="${1:-}"
        [ -n "$PORT_SPEC" ] || fail "Port specification is required (e.g. 8080/tcp)"
        PORT_NUM="${PORT_SPEC%%/*}"
        PROTO="${PORT_SPEC##*/}"
        [ "$PROTO" = "$PORT_NUM" ] && PROTO="tcp"

        if ! [[ "$PORT_NUM" =~ ^[0-9]+$ ]] || [ "$PORT_NUM" -lt 1 ] || [ "$PORT_NUM" -gt 65535 ]; then
            fail "Invalid port number: '$PORT_NUM'"
        fi
        case "$PROTO" in
            tcp|udp) ;;
            *) fail "Invalid protocol: '$PROTO' (must be tcp or udp)" ;;
        esac

        if command -v ufw >/dev/null 2>&1; then
            out="$(ufw delete deny "$PORT_NUM/$PROTO" 2>&1)" || ufw allow "$PORT_NUM/$PROTO" 2>&1 || true
            echo "OK: Block rule for port $PORT_NUM/$PROTO removed on UFW"
            exit 0
        elif [ -x "$IPT" ]; then
            "$IPT" -D INPUT -p "$PROTO" --dport "$PORT_NUM" -j DROP 2>/dev/null || true
            echo "OK: Block rule for port $PORT_NUM/$PROTO removed on iptables"
            exit 0
        fi
        fail "No active firewall (ufw / iptables) found on system"
        ;;
    status)
        if command -v ufw >/dev/null 2>&1; then
            ufw status verbose 2>&1 || true
        fi
        echo "--- IPTABLES ---"
        if [ -x "$IPT" ]; then
            "$IPT" -L INPUT -n -v --line-numbers 2>&1 || true
        fi
        exit 0
        ;;
    *) fail "Unknown action: '${ACTION:-}' (must be 'block', 'unblock', 'enable', 'disable', 'reload', 'deny-port', 'allow-port', or 'status')" ;;
esac

[ -x "$IPT" ] || fail "iptables is not installed"

[ "$#" -ge 1 ] || fail "No IP address provided"
[ "$#" -le "$MAX_IP" ] || fail "Too many IP addresses (max $MAX_IP)"

IPC=0
for ip in "$@"; do
    case "$ip" in
        *[!0-9.]*) fail "Invalid IP address: '$ip'" ;;
    esac
    IFS=. read -r o1 o2 o3 o4 rest <<EOF
$ip
EOF
    for o in "$o1" "$o2" "$o3" "$o4"; do
        [ -n "$o" ] || fail "Invalid IP address: '$ip'"
        [ "$o" -ge 0 ] && [ "$o" -le 255 ] 2>/dev/null || fail "Invalid IP address: '$ip'"
    done
    [ -z "$rest" ] || fail "Invalid IP address: '$ip'"

    [ "$o1" -ge 1 ] && [ "$o1" -le 223 ] || fail "Invalid IP or outside unicast range: '$ip'"
    [ "$o1" -eq 127 ] && fail "Loopback IP (127.0.0.0/8) cannot be blocked: '$ip'"
    [ "$o1" -eq 169 ] && [ "$o2" -eq 254 ] && fail "Link-local IP (169.254.0.0/16) cannot be blocked: '$ip'"
    if [ "$ACTION" = "block" ]; then
        if command -v ufw >/dev/null 2>&1; then
            ufw insert 1 deny from "$ip" to any >/dev/null 2>&1 || true
        fi
        out="$("$IPT" -I INPUT 1 -s "$ip" -j DROP 2>&1)" || fail "iptables failed for $ip: $out"
        echo "OK: INPUT DROP for $ip"
    else
        if command -v ufw >/dev/null 2>&1; then
            ufw delete deny from "$ip" to any >/dev/null 2>&1 || true
        fi
        out="$("$IPT" -D INPUT -s "$ip" -j DROP 2>&1)" || fail "iptables delete failed for $ip (rule may not exist): $out"
        echo "OK: Removed INPUT DROP rule for $ip"
    fi
    IPC=$((IPC + 1))
done

if [ "$ACTION" = "block" ]; then
    echo "Total $IPC IP(s) blocked. NOTE: rules are volatile (lost on reboot); use iptables-persistent for persistence."
else
    echo "Total $IPC IP dilepas blokirnya."
fi
exit 0
"""


def ensure_pantau_firewall_updated(force: bool = False) -> bool:
    """Memastikan wrapper /usr/local/sbin/pantau-firewall mendukung aksi 'status' dan fitur terbaru.
    Jika berkas belum ada, versi usang, atau force=True, otomatis perbarui via root langsung atau sudo pantau-file.
    """
    try:
        cur_content = ""
        if not force and os.path.isfile(PANTAU_FIREWALL):
            try:
                with open(PANTAU_FIREWALL, "r", encoding="utf-8", errors="replace") as f:
                    cur_content = f.read()
            except Exception:
                pass
            if "status)" in cur_content and "RFC1918" not in cur_content:
                return True

        content_to_write = PANTAU_FIREWALL_SCRIPT_BODY.strip() + "\n"
        if IS_ROOT:
            with open(PANTAU_FIREWALL, "w", encoding="utf-8") as f:
                f.write(content_to_write)
            os.chmod(PANTAU_FIREWALL, 0o755)
            print("[FIREWALL] Wrapper /usr/local/sbin/pantau-firewall updated successfully (root)")
            return True

        # Jika user 'pantau', gunakan sudo pantau-file jika tersedia
        pantau_file = "/usr/local/sbin/pantau-file"
        if os.path.isfile(pantau_file):
            payload_write = json.dumps({
                "action": "write",
                "params": {"path": PANTAU_FIREWALL, "content": content_to_write, "make_backup": False}
            })
            pw = subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_write, text=True, capture_output=True, timeout=10)
            if pw.returncode == 0:
                payload_chmod = json.dumps({
                    "action": "chmod",
                    "params": {"path": PANTAU_FIREWALL, "mode": "0755"}
                })
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_chmod, text=True, capture_output=True, timeout=10)
                print("[FIREWALL] Wrapper /usr/local/sbin/pantau-firewall updated successfully via pantau-file")
                return True
    except Exception as e:
        print(f"[FIREWALL] Warning ensuring pantau-firewall: {e}")
    return False


def _exec_block_ip(command: dict) -> dict:
    """Blokir IP sumber serangan / pengganggu: iptables -I INPUT 1 -s <ip> -j DROP."""
    ensure_pantau_firewall_updated()
    params = command.get("params") or {}
    raw_ips = params.get("ips")
    if not raw_ips and params.get("ip"):
        raw_ips = [params.get("ip")]
    ips = [str(i).strip() for i in (raw_ips or []) if str(i).strip()][:10]
    if not ips:
        return {"ok": False, "output": "No IP addresses provided to block."}
    outs: list = []
    ok_all = True
    any_success = False
    my_ip = get_local_ip()
    for ip in ips:
        if not _validate_ipv4(ip):
            outs.append(f"{ip}: Invalid or forbidden IP format (loopback/link-local/multicast)")
            ok_all = False
            continue
        if ip == my_ip:
            outs.append(f"{ip}: Rejected (cannot block the server's own IP address)")
            ok_all = False
            continue
        if IS_ROOT:
            res = _run_native(["iptables", "-I", "INPUT", "1", "-s", ip, "-j", "DROP"],
                              f"iptables -I INPUT 1 -s {ip} -j DROP")
            if shutil.which("ufw"):
                _run_cmd(["ufw", "insert", "1", "deny", "from", ip, "to", "any"], timeout=5)
        else:
            res = _run_native(["/usr/bin/sudo", "-n", PANTAU_FIREWALL, "block", ip],
                              f"sudo -n {PANTAU_FIREWALL} block {ip}")
        if not res["ok"]:
            ok_all = False
        else:
            any_success = True
        outs.append(f"{ip}: {res['output']}")
    note = " | rules applied (volatile iptables / persistent if ufw or iptables-persistent is active)" if any_success else ""
    _fw_cache["at"] = 0.0
    _fw_cache["data"] = None
    fw_snapshot = collect_firewall()
    return {"ok": ok_all, "output": ("; ".join(outs) + note)[:2000], "firewall": fw_snapshot}


def _exec_unblock_ip(command: dict) -> dict:
    """Lepas blokir IP: iptables -D INPUT -s <ip> -j DROP."""
    ensure_pantau_firewall_updated()
    params = command.get("params") or {}
    raw_ips = params.get("ips")
    if not raw_ips and params.get("ip"):
        raw_ips = [params.get("ip")]
    ips = [str(i).strip() for i in (raw_ips or []) if str(i).strip()][:10]
    if not ips:
        return {"ok": False, "output": "No IP addresses provided to unblock."}
    outs: list = []
    ok_all = True
    for ip in ips:
        if not _validate_ipv4(ip):
            outs.append(f"{ip}: Invalid IP format")
            ok_all = False
            continue
        if IS_ROOT:
            res = _run_native(["iptables", "-D", "INPUT", "-s", ip, "-j", "DROP"],
                              f"iptables -D INPUT -s {ip} -j DROP")
            if shutil.which("ufw"):
                _run_cmd(["ufw", "delete", "deny", "from", ip, "to", "any"], timeout=5)
        else:
            res = _run_native(["/usr/bin/sudo", "-n", PANTAU_FIREWALL, "unblock", ip],
                              f"sudo -n {PANTAU_FIREWALL} unblock {ip}")
        if not res["ok"]:
            ok_all = False
        outs.append(f"{ip}: {res['output']}")
    _fw_cache["at"] = 0.0
    _fw_cache["data"] = None
    fw_snapshot = collect_firewall()
    return {"ok": ok_all, "output": ("; ".join(outs))[:2000], "firewall": fw_snapshot}


def _exec_firewall_toggle(action: str) -> dict:
    """Aktifkan, nonaktifkan, atau reload firewall UFW via wrapper pantau-firewall."""
    ensure_pantau_firewall_updated()
    sub_map = {
        "firewall_enable": "enable",
        "firewall_disable": "disable",
        "firewall_reload": "reload",
    }
    sub = sub_map.get(action)
    if not sub:
        return {"ok": False, "output": f"Invalid firewall action: {action}"}
    if IS_ROOT:
        res = _run_native([PANTAU_FIREWALL, sub], f"{PANTAU_FIREWALL} {sub}")
    else:
        res = _run_native(["/usr/bin/sudo", "-n", PANTAU_FIREWALL, sub],
                          f"sudo -n {PANTAU_FIREWALL} {sub}")
    # Bersihkan cache firewall agar deteksi status langsung diperbarui pada siklus berikutnya
    _fw_cache["at"] = 0.0
    _fw_cache["data"] = None
    fw_snapshot = collect_firewall()
    return {"ok": res["ok"], "output": res["output"][:2000], "firewall": fw_snapshot}


def _exec_kill_process(command: dict) -> dict:
    """Hentikan proses tertentu via wrapper pantau-restart kill <pid> <signal>."""
    params = command.get("params") or {}
    pid = str(params.get("pid", "")).strip()
    signal_name = str(params.get("signal", "TERM")).strip().upper()
    if signal_name.startswith("SIG"):
        signal_name = signal_name[3:]
    if signal_name not in ("TERM", "15", "KILL", "9", "STOP", "19", "CONT", "18"):
        signal_name = "TERM"

    if not pid.isdigit() or int(pid) <= 1:
        return {"ok": False, "output": f"Invalid or protected PID: {pid}"}

    # Proteksi tambahan sisi Python: jangan izinkan bunuh PID agen sendiri
    if int(pid) == os.getpid():
        return {"ok": False, "output": "Cannot terminate the monitor agent's own process!"}

    cmd = [PANTAU_RESTART, "kill", pid, signal_name]
    label = f"{PANTAU_RESTART} kill {pid} {signal_name}"
    if not IS_ROOT:
        cmd = ["/usr/bin/sudo", "-n", *cmd]
        label = f"sudo -n {label}"

    res = _run_native(cmd, label)
    # Bersihkan cache proses agar pemindaian berikutnya langsung memuat daftar segar
    _top_procs_cache["at"] = 0.0
    return {"ok": res.get("ok", False), "output": res.get("output", "Failed to send signal to process")[:2000]}


PANTAU_USER_SCRIPT_BODY = r"""#!/usr/bin/env bash
#
# pantau-user - Wrapper terbatas pengelolaan akun pengguna sistem Linux
# untuk Agen Pantau.
#
# Jalur sudo NOPASSWD berguardrail ketat.
#
set -euo pipefail

fail() { echo "ERROR: $*" >&2; exit 1; }

ACTION="${1:-}"
shift 2>/dev/null || true

# Daftar akun terproteksi yang tidak boleh disentuh
is_protected_user() {
    local u="$1"
    case "$u" in
        root|pantau|daemon|bin|sys|sync|games|man|lp|mail|news|uucp|proxy|www-data|backup|list|irc|gnats|nobody|systemd*|_apt|messagebus|sshd)
            return 0
            ;;
    esac
    # Cek UID jika user ada (seluruh akun sistem UID < 1000 termasuk UID 0 dilindungi)
    if id -u "$u" >/dev/null 2>&1; then
        local uid
        uid="$(id -u "$u")"
        if [ "$uid" -lt 1000 ]; then
            return 0
        fi
    fi
    return 1
}

validate_username() {
    local u="$1"
    if [[ ! "$u" =~ ^[a-z_][a-z0-9_-]{1,31}$ ]]; then
        fail "Invalid username: '$u' (must start with lowercase letter or underscore, max 32 chars)"
    fi
}

case "$ACTION" in
    create)
        USERNAME="${1:-}"
        SHELL_PATH="${2:-/bin/bash}"
        IS_SUDO="${3:-0}"
        COMMENT="${4:-Created via Pantau Server}"
        PASSWORD="${5:-}"

        [ -n "$USERNAME" ] || fail "Username is required"
        validate_username "$USERNAME"

        if id "$USERNAME" >/dev/null 2>&1; then
            fail "User '$USERNAME' already exists on the system"
        fi

        # Validasi shell
        if [ ! -x "$SHELL_PATH" ] && [ "$SHELL_PATH" != "/usr/sbin/nologin" ] && [ "$SHELL_PATH" != "/bin/false" ]; then
            SHELL_PATH="/bin/bash"
        fi

        # Sanitasi komentar GECOS: hapus colon dan newline agar tidak merusak format /etc/passwd
        COMMENT="${COMMENT//:/ }"
        COMMENT="${COMMENT//$'\n'/ }"
        COMMENT="${COMMENT//$'\r'/ }"

        if getent group "$USERNAME" >/dev/null 2>&1; then
            useradd -m -s "$SHELL_PATH" -g "$USERNAME" -c "$COMMENT" "$USERNAME" 2>/dev/null || useradd -m -s "$SHELL_PATH" -c "$COMMENT" "$USERNAME" || fail "Failed to create user '$USERNAME'"
        else
            useradd -m -s "$SHELL_PATH" -c "$COMMENT" "$USERNAME" || fail "Failed to create user '$USERNAME'"
        fi

        if [ -n "$PASSWORD" ]; then
            if [[ "$PASSWORD" == *$'\n'* ]] || [[ "$PASSWORD" == *$'\r'* ]]; then
                fail "Newline characters in password are not allowed"
            fi
            echo "${USERNAME}:${PASSWORD}" | chpasswd 2>/dev/null || fail "Failed to set initial password for user '$USERNAME'"
        else
            # Best practice POSIX/Linux untuk akun SSH key / tanpa password lokal:
            # Gunakan token unroutable '*' agar akun tidak terkunci disabled ('!') dan dapat di-unlock kapan saja
            usermod -p '*' "$USERNAME" 2>/dev/null || true
        fi

        if [ "$IS_SUDO" = "1" ] || [ "$IS_SUDO" = "true" ]; then
            usermod -aG sudo,adm "$USERNAME" 2>/dev/null || usermod -aG sudo "$USERNAME" 2>/dev/null || usermod -aG wheel "$USERNAME" 2>/dev/null || true
        fi

        echo "OK: User '$USERNAME' created (Shell: $SHELL_PATH, Sudo: $IS_SUDO)"
        ;;

    add-group)
        USERNAME="${1:-}"
        NEW_GROUPS="${2:-}"
        [ -n "$USERNAME" ] || fail "Username is required"
        [ -n "$NEW_GROUPS" ] || fail "Target group is required"
        validate_username "$USERNAME"
        IFS=',' read -ra ADDM_GRPS <<< "$NEW_GROUPS"
        for g in "${ADDM_GRPS[@]}"; do
            g="$(echo "$g" | tr -d ' ')"
            case "$g" in
                sudo|adm|wheel)
                    if getent group "$g" >/dev/null 2>&1; then
                        usermod -aG "$g" "$USERNAME" 2>/dev/null || true
                    fi
                    ;;
                *)
                    fail "Group '$g' is not allowed for automatic escalation"
                    ;;
            esac
        done
        echo "OK: Group(s) '$NEW_GROUPS' added to '$USERNAME'"
        ;;

    lock)
        USERNAME="${1:-}"
        [ -n "$USERNAME" ] || fail "Username is required"
        validate_username "$USERNAME"

        if is_protected_user "$USERNAME"; then
            fail "User '$USERNAME' is a protected system account and cannot be locked!"
        fi

        passwd -l "$USERNAME" >/dev/null 2>&1 || usermod -L "$USERNAME" >/dev/null 2>&1 || fail "Failed to lock account '$USERNAME'"
        echo "OK: Account '$USERNAME' locked"
        ;;

    unlock)
        USERNAME="${1:-}"
        [ -n "$USERNAME" ] || fail "Username is required"
        validate_username "$USERNAME"

        if is_protected_user "$USERNAME"; then
            fail "User '$USERNAME' is a protected system account!"
        fi

        # Deteksi status password di /etc/shadow
        shadow_pwd="$(grep "^${USERNAME}:" /etc/shadow 2>/dev/null | cut -d: -f2 || true)"
        if [ "$shadow_pwd" = "!" ] || [ "$shadow_pwd" = "!*" ] || [ "$shadow_pwd" = "!!" ] || [ -z "$shadow_pwd" ]; then
            usermod -p '*' "$USERNAME" 2>/dev/null || fail "Failed to unlock account '$USERNAME'"
            echo "OK: Account '$USERNAME' unlocked"
        else
            if passwd -u "$USERNAME" >/dev/null 2>&1 || usermod -U "$USERNAME" >/dev/null 2>&1; then
                echo "OK: Account '$USERNAME' unlocked"
            else
                usermod -p '*' "$USERNAME" 2>/dev/null || fail "Failed to unlock account '$USERNAME'"
                echo "OK: Account '$USERNAME' unlocked"
            fi
        fi
        ;;

    delete)
        USERNAME="${1:-}"
        REMOVE_HOME="${2:-0}"
        [ -n "$USERNAME" ] || fail "Username is required"
        validate_username "$USERNAME"

        if is_protected_user "$USERNAME"; then
            fail "User '$USERNAME' is a protected system account and cannot be deleted!"
        fi

        # Hentikan proses yang masih dijalankan user sebelum dihapus
        pkill -u "$USERNAME" 2>/dev/null || true
        sleep 0.5

        if [ "$REMOVE_HOME" = "1" ] || [ "$REMOVE_HOME" = "true" ]; then
            userdel -r "$USERNAME" 2>/dev/null || userdel "$USERNAME" || fail "Failed to delete user '$USERNAME'"
        else
            userdel "$USERNAME" || fail "Failed to delete user '$USERNAME'"
        fi

        echo "OK: User '$USERNAME' deleted"
        ;;

    list-locked)
        passwd -Sa 2>/dev/null | awk '$2=="L" || $2=="LK" {print $1}' || true
        ;;

    terminate-session)
        TTY="${1:-}"
        [ -n "$TTY" ] || fail "TTY parameter is required (e.g. pts/0, pts/1, tty1)"
        TTY="${TTY#/dev/}"
        if [[ ! "$TTY" =~ ^(pts/[0-9]+|tty[0-9]+)$ ]]; then
            fail "Invalid TTY format: '$TTY' (only pts/N or ttyN allowed)"
        fi

        # 1. Hentikan seluruh proses yang terikat dengan terminal tersebut
        pkill -9 -t "$TTY" 2>/dev/null || true
        # 2. Paksa putus descriptor device jika masih menempel
        if [ -e "/dev/$TTY" ]; then
            fuser -k -9 "/dev/$TTY" 2>/dev/null || true
        fi
        echo "OK: Terminal session '$TTY' terminated"
        ;;

    *)
        fail "Unknown action: '$ACTION' (must be create, add-group, lock, unlock, delete, list-locked, or terminate-session)"
        ;;
esac
"""


def ensure_pantau_user_updated(force: bool = False) -> bool:
    """Memastikan wrapper /usr/local/sbin/pantau-user mendukung fitur terbaru (misal: terminate-session, add-group).
    Jika berkas belum ada, versi usang, atau force=True, otomatis perbarui via root langsung atau sudo pantau-file.
    """
    try:
        cur_content = ""
        if not force and os.path.isfile(PANTAU_USER_CMD):
            try:
                with open(PANTAU_USER_CMD, "r", encoding="utf-8", errors="replace") as f:
                    cur_content = f.read()
            except Exception:
                pass
            if "terminate-session" in cur_content and "add-group" in cur_content:
                return True

        content_to_write = PANTAU_USER_SCRIPT_BODY.strip() + "\n"
        if IS_ROOT:
            with open(PANTAU_USER_CMD, "w", encoding="utf-8") as f:
                f.write(content_to_write)
            os.chmod(PANTAU_USER_CMD, 0o750)
            print("[USER] Wrapper /usr/local/sbin/pantau-user updated successfully (root)")
            return True

        # Jika user 'pantau', gunakan sudo pantau-file jika tersedia
        pantau_file = "/usr/local/sbin/pantau-file"
        if os.path.isfile(pantau_file):
            payload_write = json.dumps({
                "action": "write",
                "params": {"path": PANTAU_USER_CMD, "content": content_to_write, "make_backup": False}
            })
            pw = subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_write, text=True, capture_output=True, timeout=10)
            try:
                out_data = json.loads(pw.stdout or "{}")
            except Exception:
                out_data = {}
            if pw.returncode == 0 and out_data.get("ok"):
                payload_chmod = json.dumps({
                    "action": "chmod",
                    "params": {"path": PANTAU_USER_CMD, "mode": "0750"}
                })
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_chmod, text=True, capture_output=True, timeout=10)
                print("[USER] Wrapper /usr/local/sbin/pantau-user updated successfully via pantau-file")
                return True
    except Exception as e:
        print(f"[USER WARN] Failed to update {PANTAU_USER_CMD}: {e}")
    return False


def _exec_user_action(action: str, command: dict) -> dict:
    """Kelola akun pengguna sistem & pemutusan sesi terminal via wrapper pantau-user."""
    ensure_pantau_user_updated()
    params = command.get("params") or {}
    if action in ("session_terminate", "terminate_session"):
        tty = str(params.get("tty", "")).strip().lstrip("/dev/")
        if not tty:
            return {"ok": False, "output": "TTY parameter (e.g. pts/0) is required."}
        if not re.match(r"^(pts/\d+|tty\d+)$", tty):
            return {"ok": False, "output": f"Invalid TTY format '{tty}' (only pts/N or ttyN allowed)."}
        cmd = [PANTAU_USER_CMD, "terminate-session", tty]
        label = f"{PANTAU_USER_CMD} terminate-session {tty}"
        if not IS_ROOT:
            cmd = ["/usr/bin/sudo", "-n", *cmd]
            label = f"sudo -n {label}"
        res = _run_native(cmd, label)
        # Jika wrapper lama di disk menolak aksi karena belum terbarui, paksa pembaruan mandiri lalu coba lagi sekali
        if not res.get("ok") and ("Unknown action" in res.get("output", "")):
            print("[USER] Outdated pantau-user wrapper detected, forcing self-update and retrying...")
            if ensure_pantau_user_updated(force=True):
                res = _run_native(cmd, label)
        return {"ok": res.get("ok", False), "output": res.get("output", "")[:2000]}

    username = str(params.get("username", "")).strip().lower()
    if not username:
        return {"ok": False, "output": "Username is required."}

    cmd = [PANTAU_USER_CMD]
    if action == "user_create":
        shell = str(params.get("shell", "/bin/bash")).strip()
        is_sudo = "1" if params.get("is_sudo") in (1, True, "1", "true") else "0"
        comment = str(params.get("comment", "Created via Pantau Server")).strip()
        password = str(params.get("password", "")).strip()
        cmd.extend(["create", username, shell, is_sudo, comment, password])
    elif action == "user_lock":
        cmd.extend(["lock", username])
    elif action == "user_unlock":
        cmd.extend(["unlock", username])
    elif action == "user_delete":
        remove_home = "1" if params.get("remove_home") in (1, True, "1", "true") else "0"
        cmd.extend(["delete", username, remove_home])
    else:
        return {"ok": False, "output": f"Invalid user action: {action}"}

    display_cmd = list(cmd)
    if action == "user_create" and len(display_cmd) >= 7 and display_cmd[6]:
        display_cmd[6] = "******"
    label = " ".join(display_cmd)
    if not IS_ROOT:
        cmd = ["/usr/bin/sudo", "-n", *cmd]
        label = f"sudo -n {label}"

    res = _run_native(cmd, label)
    return {"ok": res.get("ok", False), "output": res.get("output", "")[:2000]}


def _exec_cron_action(action: str, command: dict) -> dict:
    """Kelola tugas terjadwal (cron) via wrapper pantau-cron."""
    params = command.get("params") or {}
    cmd = [PANTAU_CRON_CMD]

    if action == "cron_add":
        ident = str(params.get("ident", "")).strip()
        minute = str(params.get("minute", "*")).strip()
        hour = str(params.get("hour", "*")).strip()
        dom = str(params.get("dom", "*")).strip()
        month = str(params.get("month", "*")).strip()
        dow = str(params.get("dow", "*")).strip()
        target_user = str(params.get("user", "root")).strip()
        cron_cmd = str(params.get("command", "")).strip()
        if not ident or not cron_cmd:
            return {"ok": False, "output": "Task identifier and cron command are required."}
        cmd.extend(["add", ident, minute, hour, dom, month, dow, target_user, cron_cmd])
    elif action == "cron_toggle":
        ident = str(params.get("ident", "")).strip()
        mode = str(params.get("mode", "enable")).strip().lower()
        if not ident:
            return {"ok": False, "output": "Cron task identifier is required."}
        cmd.extend(["toggle", ident, mode])
    elif action == "cron_delete":
        ident = str(params.get("ident", "")).strip()
        if not ident:
            return {"ok": False, "output": "Cron task identifier is required."}
        cmd.extend(["delete", ident])
    elif action == "cron_run_now":
        target_user = str(params.get("user", "root")).strip()
        cron_cmd = str(params.get("command", "")).strip()
        if not cron_cmd:
            return {"ok": False, "output": "Cron command is required."}
        cmd.extend(["run", target_user, cron_cmd])
    else:
        return {"ok": False, "output": f"Invalid cron action: {action}"}

    label = " ".join(cmd)
    if not IS_ROOT:
        cmd = ["/usr/bin/sudo", "-n", *cmd]
        label = f"sudo -n {label}"

    res = _run_native(cmd, label)
    _cron_cache["at"] = 0.0
    return {"ok": res.get("ok", False), "output": res.get("output", "")[:2000]}


def _exec_firewall_port_rule(command: dict) -> dict:
    """Atur aturan buka/tutup port firewall via wrapper pantau-firewall."""
    params = command.get("params") or {}
    port_spec = str(params.get("port", "")).strip()
    rule_type = str(params.get("rule", "deny")).strip().lower()
    if not port_spec:
        return {"ok": False, "output": "Port specification is required."}

    sub = "deny-port" if rule_type in ("deny", "block", "deny-port") else "allow-port"
    cmd = [PANTAU_FIREWALL, sub, port_spec]
    label = f"{PANTAU_FIREWALL} {sub} {port_spec}"
    if not IS_ROOT:
        cmd = ["/usr/bin/sudo", "-n", *cmd]
        label = f"sudo -n {label}"

    res = _run_native(cmd, label)
    _fw_cache["at"] = 0.0
    _fw_cache["data"] = None
    fw_snapshot = collect_firewall()
    return {"ok": res.get("ok", False), "output": res.get("output", "")[:2000], "firewall": fw_snapshot}


def _exec_ssl_action(action: str, command: dict) -> dict:
    """Kelola path berkas sertifikat SSL kustom via wrapper pantau-ssl."""
    params = command.get("params") or {}
    cert_path = str(params.get("path", "")).strip()
    if not cert_path:
        return {"ok": False, "output": "SSL certificate file path is required."}

    sub = "add-path" if action == "ssl_path_add" else "remove-path"
    cmd = [PANTAU_SSL_CMD, sub, cert_path]
    label = f"{PANTAU_SSL_CMD} {sub} {cert_path}"
    if not IS_ROOT:
        cmd = ["/usr/bin/sudo", "-n", *cmd]
        label = f"sudo -n {label}"

    res = _run_native(cmd, label)
    _ssl_cache["at"] = 0.0
    return {"ok": res.get("ok", False), "output": res.get("output", "")[:2000]}


def _exec_fim_action(action: str, command: dict) -> dict:
    """Eksekusi kontrol File Integrity Monitoring (FIM)."""
    params = command.get("params") or {}
    target_path = str(params.get("path", "")).strip()

    if action == "fim_path_add":
        if not target_path:
            return {"ok": False, "output": "File/directory path is required."}
        scope = str(params.get("scope", "single_file"))
        excludes = _normalize_fim_excludes(params.get("excludes"))
        custom_paths = _load_fim_custom_paths()
        existing_item = next((p for p in custom_paths if p["path"] == target_path), None)
        if not existing_item:
            custom_paths.append({"path": target_path, "scope": scope, "category": "custom", "excludes": excludes})
            _save_fim_custom_paths(custom_paths)
        elif excludes != _normalize_fim_excludes(existing_item.get("excludes")):
            existing_item["excludes"] = excludes
            _save_fim_custom_paths(custom_paths)
            _rebaseline_fim_path(target_path)
        _fim_cache["at"] = 0.0
        collect_fim(force=True)
        return {"ok": True, "output": f"Path '{target_path}' added to FIM monitoring."}

    elif action == "fim_path_update":
        if not target_path:
            return {"ok": False, "output": "File/directory path is required."}
        excludes = _normalize_fim_excludes(params.get("excludes"))
        custom_paths = _load_fim_custom_paths()
        existing_item = next((p for p in custom_paths if p["path"] == target_path), None)
        if not existing_item:
            return {"ok": False, "output": f"Custom path '{target_path}' not found."}
        existing_item["excludes"] = excludes
        _save_fim_custom_paths(custom_paths)
        _fim_cache["at"] = 0.0
        _rebaseline_fim_path(target_path)
        collect_fim(force=True)
        return {"ok": True, "output": f"Exclusions updated and baseline refreshed for '{target_path}'."}

    elif action == "fim_path_remove":
        if not target_path:
            return {"ok": False, "output": "File/directory path is required."}
        custom_paths = _load_fim_custom_paths()
        new_paths = [p for p in custom_paths if p["path"] != target_path]
        _save_fim_custom_paths(new_paths)
        _remove_fim_baseline(target_path)
        _fim_cache["at"] = 0.0
        collect_fim(force=True)
        return {"ok": True, "output": f"Path '{target_path}' removed from FIM monitoring."}

    elif action == "fim_scan":
        _fim_cache["at"] = 0.0
        data = collect_fim(force=True)
        return {"ok": True, "output": f"Integrity scan completed. {len(data.get('paths', []))} path(s) checked."}

    elif action == "fim_rebaseline":
        _fim_cache["at"] = 0.0
        _rebaseline_fim_path(target_path)
        collect_fim(force=True)
        target_disp = target_path if target_path else "all paths"
        return {"ok": True, "output": f"Baseline updated for {target_disp}."}

    return {"ok": False, "output": f"Unknown FIM action: {action}"}


def _exec_host_control(action: str) -> dict:
    """Reboot/poweroff OS — ditunda ~4 dtk agar respon ack sempat terkirim ke Dashboard.

    SEBELUM menjadwalkan, lakukan preflight 'check' via wrapper pantau-host:
    - kalau wrapper/sudoers belum terpasang, sudo -n gagal -> lapor kegagalan NYATA
      (jangan asal "akan dimatikan") supaya admin tahu harus update agen.
    - kalau systemd tidak terpasang (container/WSL), lapor jelas.
    Baru proses nyata dijadwalkan (pola sama seperti restart_agent) via wrapper.
    """
    sub_action = "reboot" if action == "reboot_host" else "poweroff"

    def _run_wrapper(*args: str) -> tuple[bool, str]:
        if IS_ROOT:
            p = subprocess.run([PANTAU_HOST_CMD, *args],
                               capture_output=True, text=True, timeout=30)
        else:
            p = subprocess.run(["/usr/bin/sudo", "-n", PANTAU_HOST_CMD, *args],
                               capture_output=True, text=True, timeout=30)
        out = (p.stdout or "").strip() or p.stderr.strip() or ""
        return p.returncode == 0, out[:1200]

    # Preflight check (tanpa efek samping)
    ok_check, msg_check = _run_wrapper("check")
    if not ok_check:
        return {"ok": False,
                "output": f"Command {sub_action} CANCELLED: pantau-host wrapper is not "
                          f"installed/authorized on this server. {msg_check} "
                          "-- re-run package install.sh (agent v3.6+)."}
    if "systemd TIDAK berjalan" in msg_check or "TIDAK berjalan" in msg_check:
        # Deteksi false positive dari wrapper pantau-host versi lama pada sistem dengan status degraded.
        # Jika /run/systemd/system ada, systemd aktif dan siap menerima reboot/poweroff (termasuk pada Proxmox LXC).
        if os.path.isdir("/run/systemd/system"):
            try:
                new_host_script = (
                    "#!/usr/bin/env bash\n"
                    "set -u\n"
                    'ACTION="${1:-}"\n'
                    'LOG="/var/log/pantau-host.log"\n'
                    "fail() { echo \"$*\" >&2; echo \"FAIL $(date -Is) [${ACTION}] $*\" >> \"$LOG\" 2>/dev/null; exit 1; }\n"
                    'case "$ACTION" in\n'
                    '    reboot)   CMD="/usr/bin/systemctl -i reboot || /usr/bin/systemctl --force reboot || /sbin/reboot -f || /sbin/shutdown -r now || /sbin/init 6" ;;\n'
                    '    poweroff) CMD="/usr/bin/systemctl -i poweroff || /usr/bin/systemctl --force poweroff || /sbin/poweroff -f || /sbin/shutdown -h now || /sbin/init 0" ;;\n'
                    '    check)    CMD="" ;;\n'
                    '    *)        fail "Unknown action: \'${ACTION}\'" ;;\n'
                    "esac\n"
                    "[ -x /usr/bin/systemctl ] || fail \"/usr/bin/systemctl not found\"\n"
                    'mkdir -p "$(dirname "$LOG")" 2>/dev/null || true\n'
                    'if [ -z "$CMD" ]; then\n'
                    '    echo "INFO $(date -Is) [check] invoked by: ${SUDO_USER:-<direct>}" >> "$LOG" 2>/dev/null\n'
                    "    if [ -d /run/systemd/system ]; then\n"
                    "        state=\"$(/usr/bin/systemctl is-system-running 2>/dev/null || echo 'active')\"\n"
                    "        echo \"systemd OK ($state) — ready for reboot|poweroff.\"\n"
                    "        exit 0\n"
                    "    fi\n"
                    "    echo \"systemd is NOT running as init (e.g. container/WSL) — reboot/poweroff will not shut down this host.\"\n"
                    "    exit 0\n"
                    "fi\n"
                    'echo "INFO $(date -Is) [${ACTION}] executing: $CMD" >> "$LOG" 2>/dev/null\n'
                    '/bin/sh -c "$CMD"\n'
                    "rc=$?\n"
                    '[ $rc -ne 0 ] && fail "failed (rc=$rc): $CMD"\n'
                    'echo "OK: $ACTION executed."\n'
                )
                run_file_op("write", {"path": PANTAU_HOST_CMD, "content": new_host_script})
                run_file_op("chmod", {"path": PANTAU_HOST_CMD, "mode": "0755"})
            except Exception:
                pass
        else:
            return {"ok": False,
                    "output": f"Command {sub_action} CANCELLED: {msg_check}"}

    label = f"{PANTAU_HOST_CMD} {sub_action}"
    if not IS_ROOT:
        label = f"/usr/bin/sudo -n {label}"
    try:
        # PENTING: tanpa redirect shell ('>> log') di sini — redirect dijalankan
        # SELAKU user pantau (sebelum sudo) dan gagal karena log milik root,
        # sehingga poweroff tak pernah dieksekusi. Wrapper yang menulis log
        # (lewat sudo, sebagai root) setelah memvalidasi argumen.
        subprocess.Popen(
            ["/bin/sh", "-c", f"sleep 4; {label}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True,
        )
        verb = "reboot" if sub_action == "reboot" else "power off"
        return {"ok": True,
                "output": f"Command accepted: server will {verb} in ~4 seconds. "
                          "Dashboard connection to this host will be interrupted."}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "output": f"Failed to schedule {sub_action}: {e}"}


def _exec_restart_agent() -> dict:
    """Jadwalkan restart agen ~4 dtk setelah respon terkirim (proses lama ia yang kill diri sendiri).

    Tanpa sudo: systemd unit agent_pantau memakai Restart=always, jadi agen
    cukup TERMINATE dirinya sendiri secara tertunda; systemd yang menghidupkan ulang.
    """
    try:
        subprocess.Popen(
            ["/bin/sh", "-c", f"sleep 4; kill -TERM {os.getpid()}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True,
        )
        return {"ok": True, "output": "Agent restart (agent_pantau) scheduled automatically (systemd will restart it)."}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "output": f"Failed to schedule agent restart: {e}"}


def _exec_cleanup_disk_safe(command: dict) -> dict:
    """Safely reclaim disk space from systemd journal, package caches, and stale /tmp files."""
    raw_params = command.get("params")
    if isinstance(raw_params, str):
        try:
            params = json.loads(raw_params)
        except Exception:
            params = {}
    elif isinstance(raw_params, dict):
        params = raw_params
    else:
        params = {}

    mount = str(params.get("mount") or "/").strip() or "/"
    if not os.path.exists(mount):
        mount = "/"

    def _free_bytes(path: str) -> int:
        try:
            st = os.statvfs(path)
            return int(st.f_bavail * st.f_frsize)
        except Exception:
            return 0

    before = _free_bytes(mount)
    steps: list[str] = []

    if shutil.which("journalctl"):
        try:
            subprocess.run(["journalctl", "--vacuum-size=200M"], capture_output=True, text=True, timeout=30)
            steps.append("journal_vacuum")
        except Exception:
            pass

    if shutil.which("apt-get"):
        try:
            subprocess.run(["apt-get", "clean"], capture_output=True, text=True, timeout=30)
            steps.append("apt_clean")
        except Exception:
            pass
    elif shutil.which("dnf"):
        try:
            subprocess.run(["dnf", "clean", "all"], capture_output=True, text=True, timeout=30)
            steps.append("dnf_clean")
        except Exception:
            pass

    if os.path.isdir("/tmp") and shutil.which("find"):
        try:
            subprocess.run(
                ["find", "/tmp", "-xdev", "-type", "f", "-atime", "+7", "-delete"],
                capture_output=True, text=True, timeout=30,
            )
            steps.append("tmp_prune")
        except Exception:
            pass

    after = _free_bytes(mount)
    freed_mb = max(0.0, (after - before) / (1024 * 1024))
    return {
        "ok": True,
        "output": f"Safe disk cleanup completed on {mount}: freed {freed_mb:.1f} MB (steps={','.join(steps) or 'none'}).",
    }


