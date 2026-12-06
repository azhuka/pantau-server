def collect_system() -> dict:
    mem = _read_meminfo()
    mem_total = mem.get("MemTotal", 0)
    mem_avail = mem.get("MemAvailable", mem_total)
    mem_used = mem_total - mem_avail
    swap_total = mem.get("SwapTotal", 0)
    swap_used = swap_total - mem.get("SwapFree", swap_total)

    loads = [0.0, 0.0, 0.0]
    uptime = None
    try:
        with open("/proc/loadavg") as f:
            parts = f.read().split()
        for i, v in enumerate(parts[:3]):
            try:
                loads[i] = float(v)
            except ValueError:
                pass
    except OSError:
        pass
    try:
        with open("/proc/uptime") as f:
            uptime = int(float(f.read().split()[0]))
    except (OSError, ValueError, IndexError):
        pass

    procs = 0
    try:
        procs = sum(1 for e in os.listdir("/proc") if e.isdigit())
    except OSError:
        pass

    return {
        "cpu": _cpu_percent(),
        "load1": loads[0], "load5": loads[1], "load15": loads[2],
        "mem_total": mem_total, "mem_used": mem_used, "mem_avail": mem_avail,
        "swap_total": swap_total, "swap_used": swap_used,
        "procs": procs, "uptime": uptime,
        "disks": collect_disks(),
        "net": collect_net(),
        "top_procs": collect_top_processes(100),
    }


def _parse_lastlog() -> dict[str, str]:
    result = {}
    res = _run_cmd(["lastlog"], timeout=10)
    if res is None:
        return result
    for line in res.stdout.splitlines()[1:]:
        parts = line.split(None, 1)
        if parts:
            result[parts[0]] = parts[1] if len(parts) > 1 else ""
    return result


_who_re = re.compile(r"^(\S+)\s+(\S+)\s+(.+?)(?:\s+(\.|\d+:\d+|old))?\s*(?:(\d+))?\s*(?:\((.*?)\))?$")
_ACTIVE_WEB_TERMINALS: dict[str, dict] = {}
_LAST_SEEN_USER_LOGIN: dict[str, str] = {}


def _parse_who() -> list[dict]:
    sessions = []
    res = _run_cmd(["who", "-u"], timeout=5)
    if res is None:
        res = _run_cmd(["who"], timeout=5)
    if res is not None:
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            m = _who_re.match(line)
            if m:
                u, tty, t, idle, pid, src = m.groups()
                sessions.append({
                    "user": u,
                    "tty": tty,
                    "time": re.sub(r"\s+", " ", t).strip(),
                    "idle": idle or "",
                    "pid": pid or "",
                    "from": (src or "").strip(),
                })

    # Pindai sesi interaktif PTY aktif (Web Terminal, tmux, konsol lokal)
    # yang tidak tercatat dalam basis data login formal utmp
    try:
        seen_ttys = {s.get("tty") for s in sessions if s.get("tty")}

        # 1. Sesi Web Terminal yang sedang dijalankan agen secara realtime
        for sess_info in list(_ACTIVE_WEB_TERMINALS.values()):
            tty_name = sess_info.get("tty", "").replace("/dev/", "")
            if tty_name and tty_name not in seen_ttys:
                seen_ttys.add(tty_name)
                sessions.append({
                    "user": sess_info.get("user", "operator"),
                    "tty": tty_name,
                    "time": sess_info.get("time", ""),
                    "idle": ".",
                    "pid": str(sess_info.get("pid", "")),
                    "from": "Web Terminal",
                })

        # 2. Pindai seluruh proses PTY di sistem
        ps_res = _run_cmd(["ps", "-eo", "user,tty,pid,stat,comm,lstart,args", "--no-headers"], timeout=4)
        if ps_res and ps_res.stdout:
            pts_candidates: dict[str, list[dict]] = {}
            for pline in ps_res.stdout.splitlines():
                parts = pline.split()
                if len(parts) >= 10:
                    p_user, p_tty, p_pid, p_stat, p_comm = parts[:5]
                    if not p_tty.startswith("pts/") or p_tty in seen_ttys or p_user == "pantau":
                        continue
                    p_args = " ".join(parts[10:])
                    is_shell_proc = p_comm in ("bash", "sh", "zsh", "fish") or p_comm.startswith("tmux")
                    if not is_shell_proc:
                        continue
                    raw_lstart = " ".join(parts[5:10])
                    t_str = ""
                    try:
                        dt = datetime.strptime(raw_lstart, "%a %b %d %H:%M:%S %Y")
                        t_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except Exception:
                        t_str = raw_lstart

                    src_desc = "Web Terminal" if ("pantau-shell" in p_args or p_user == "operator") else "(lokal)"
                    pts_candidates.setdefault(p_tty, []).append({
                        "user": p_user,
                        "tty": p_tty,
                        "time": t_str,
                        "idle": ".",
                        "pid": p_pid,
                        "from": src_desc,
                        "args": p_args,
                        "is_operator": (p_user == "operator"),
                        "is_root": (p_user == "root"),
                    })

            for p_tty, c_list in pts_candidates.items():
                if p_tty in seen_ttys:
                    continue
                # Urutkan prioritas:
                # 0: operator (Web Terminal)
                # 1: user reguler non-root
                # 2: root langsung
                # 3: wrapper root (misal: pantau-shell atau sudo wrapper)
                c_list.sort(key=lambda x: (
                    0 if x["is_operator"]
                    else (1 if not x["is_root"]
                    else (3 if "pantau-shell" in x["args"] else 2))
                ))
                chosen = c_list[0]
                seen_ttys.add(p_tty)
                sessions.append({
                    "user": chosen["user"],
                    "tty": chosen["tty"],
                    "time": chosen["time"],
                    "idle": chosen["idle"],
                    "pid": chosen["pid"],
                    "from": chosen["from"],
                })
    except Exception:
        pass

    return sessions


def _get_locked_users() -> set[str]:
    try:
        cmd = [PANTAU_USER_CMD, "list-locked"] if IS_ROOT else ["/usr/bin/sudo", "-n", PANTAU_USER_CMD, "list-locked"]
        res = _run_cmd(cmd, timeout=3)
        if res and res.returncode == 0:
            return set(res.stdout.split())
    except Exception:
        pass
    return set()


def collect_groups() -> list[dict]:
    """Mengumpulkan inventaris seluruh grup sistem Linux (/etc/group)."""
    groups_list = []
    try:
        gr_entries = list(grp.getgrall())
    except Exception:
        gr_entries = []

    primary_group_mems: dict[int, set[str]] = {}
    try:
        for pw in pwd.getpwall():
            primary_group_mems.setdefault(pw.pw_gid, set()).add(pw.pw_name)
    except Exception:
        pass

    privileged_names = frozenset({
        "root", "sudo", "wheel", "admin", "docker", "adm", "shadow", "disk", "lxd", "kvm"
    })

    for gr in gr_entries:
        p_name = gr.gr_name
        gid = gr.gr_gid
        is_priv = p_name in privileged_names
        is_sys = (gid < 1000 and gid != 0)

        all_members = set(gr.gr_mem)
        if gid in primary_group_mems:
            all_members.update(primary_group_mems[gid])
        sorted_mems = sorted(list(all_members))

        groups_list.append({
            "group": p_name,
            "gid": gid,
            "is_system": is_sys,
            "is_privileged": is_priv,
            "members": sorted_mems[:50],
            "member_count": len(sorted_mems),
        })

    def _group_sort_key(g):
        priv_rank = 0 if g["is_privileged"] else 1
        type_rank = 0 if not g["is_system"] else 1
        return (priv_rank, type_rank, g["gid"])

    groups_list.sort(key=_group_sort_key)
    return groups_list[:250]


def collect_accounts() -> list[dict]:
    """Mengumpulkan inventaris seluruh akun pengguna Linux (/etc/passwd, lastlog, who)."""
    lastlog = _parse_lastlog()
    who = _parse_who()
    locked_set = _get_locked_users()
    sessions_by_user: dict[str, list[dict]] = {}
    for s in who:
        if s.get("user") == "pantau":
            continue
        sessions_by_user.setdefault(s["user"], []).append(s)

    gid_to_name: dict[int, str] = {}
    user_to_supp_groups: dict[str, list[str]] = {}
    try:
        for gr in grp.getgrall():
            gid_to_name[gr.gr_gid] = gr.gr_name
            for m in gr.gr_mem:
                user_to_supp_groups.setdefault(m, []).append(gr.gr_name)
    except Exception:
        pass

    protected_set = frozenset({
        "root", "pantau", "daemon", "bin", "sys", "sync", "games", "man", "lp", "mail",
        "news", "uucp", "proxy", "www-data", "backup", "list", "irc", "gnats", "nobody",
        "_apt", "messagebus", "sshd"
    })
    privileged_groups = frozenset({"sudo", "wheel", "root", "admin"})

    accounts = []
    try:
        entries = list(pwd.getpwall())
    except Exception:
        entries = []

    # Petakan proses aktif riil sistem per pengguna secara dinamis (/proc & ps)
    procs_by_user: dict[str, list[dict]] = {}
    try:
        ps_res = _run_cmd(["ps", "-eo", "user:32,pid,stat,%cpu,%mem,comm,args", "--no-headers"], timeout=4)
        if ps_res and ps_res.stdout:
            for pline in ps_res.stdout.splitlines():
                parts = pline.split(None, 6)
                if len(parts) >= 6:
                    p_u = parts[0]
                    if p_u == "pantau":
                        continue
                    try:
                        p_pid = int(parts[1])
                        p_stat = parts[2]
                        p_cpu = float(parts[3])
                        p_mem = float(parts[4])
                        p_comm = parts[5]
                        p_args = parts[6] if len(parts) > 6 else p_comm
                        procs_by_user.setdefault(p_u, []).append({
                            "pid": p_pid,
                            "stat": p_stat,
                            "cpu": p_cpu,
                            "mem": p_mem,
                            "comm": p_comm,
                            "args": p_args.strip(),
                        })
                    except (ValueError, IndexError):
                        continue
    except Exception:
        pass

    for pw in entries:
        sessions = sessions_by_user.get(pw.pw_name, [])
        primary_grp_name = gid_to_name.get(pw.pw_gid, str(pw.pw_gid))
        supp_groups = sorted(user_to_supp_groups.get(pw.pw_name, []))

        is_system = (pw.pw_uid < 1000 and pw.pw_uid != 0)
        is_sudo = (pw.pw_uid == 0) or (primary_grp_name in privileged_groups) or bool(set(supp_groups) & privileged_groups)
        is_protected = is_system or (pw.pw_name in protected_set)
        is_locked = pw.pw_name in locked_set

        user_procs = procs_by_user.get(pw.pw_name, [])
        procs_count = len(user_procs)
        primary_proc = ""
        if user_procs:
            sorted_p = sorted(user_procs, key=lambda p: (p["cpu"], p["mem"]), reverse=True)
            primary_proc = sorted_p[0]["comm"]

        last_login_val = lastlog.get(pw.pw_name, "")
        if not last_login_val or "Never logged in" in last_login_val:
            if sessions:
                s_first = sessions[0]
                s_time = s_first.get("time", "")
                s_from = s_first.get("from") or "Web Terminal"
                if s_time:
                    last_login_val = f"{s_time} ({s_from})"
                    _LAST_SEEN_USER_LOGIN[pw.pw_name] = last_login_val
            elif pw.pw_name in _LAST_SEEN_USER_LOGIN:
                last_login_val = _LAST_SEEN_USER_LOGIN[pw.pw_name]
            elif pw.pw_name == "operator" or pw.pw_uid >= 1000:
                op_home = pw.pw_dir or f"/home/{pw.pw_name}"
                hist_file = os.path.join(op_home, ".bash_history")
                try:
                    if os.path.isfile(hist_file) and os.path.getsize(hist_file) > 0:
                        mtime = os.path.getmtime(hist_file)
                        dt_str = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                        last_login_val = f"{dt_str} (Web Terminal)"
                        _LAST_SEEN_USER_LOGIN[pw.pw_name] = last_login_val
                except Exception:
                    pass
            elif is_system and procs_count > 0:
                last_login_val = f"{procs_count} proses aktif ({primary_proc})"
        elif last_login_val and "Never logged in" not in last_login_val:
            _LAST_SEEN_USER_LOGIN[pw.pw_name] = last_login_val

        accounts.append({
            "user": pw.pw_name,
            "uid": pw.pw_uid,
            "gid": pw.pw_gid,
            "group": primary_grp_name,
            "groups": supp_groups[:20],
            "home": pw.pw_dir or "",
            "shell": pw.pw_shell or "",
            "last_login": last_login_val,
            "sessions": sessions[:5],
            "procs_count": procs_count,
            "primary_proc": primary_proc,
            "procs": [
                {
                    "pid": p["pid"],
                    "comm": p["comm"],
                    "stat": p["stat"],
                    "cpu": p["cpu"],
                    "mem": p["mem"],
                    "args": p["args"][:120],
                }
                for p in user_procs[:5]
            ],
            "is_system": is_system,
            "is_sudo": is_sudo,
            "is_protected": is_protected,
            "is_locked": is_locked,
        })

    def _acc_sort_key(a):
        active_rank = 0 if a["user"] in sessions_by_user else 1
        type_rank = 0 if not a["is_system"] else 1
        proc_rank = 0 if a.get("procs_count", 0) > 0 else 1
        return (active_rank, type_rank, proc_rank, a["uid"])

    accounts.sort(key=_acc_sort_key)

    seen_users = {a["user"] for a in accounts}
    for u, u_sessions in sessions_by_user.items():
        if u not in seen_users:
            accounts.append({
                "user": u,
                "uid": 9999,
                "gid": 9999,
                "group": "nogroup",
                "groups": [],
                "home": "",
                "shell": "/bin/sh",
                "last_login": "",
                "sessions": u_sessions[:5],
                "is_system": False,
                "is_sudo": False,
                "is_protected": False,
                "is_locked": False,
            })
    return accounts[:250]


def collect_failed_units_excerpts() -> dict[str, str]:
    """Kumpulkan cuplikan log kegagalan layanan (Root Cause Excerpt) dari journalctl untuk unit yang failed."""
    excerpts = {}
    try:
        res = _run_cmd(
            ["systemctl", "--failed", "--type=service", "--no-pager", "--no-legend", "--plain"],
            timeout=5,
        )
        if res and res.returncode == 0 and res.stdout:
            lines = res.stdout.strip().splitlines()
            for ln in lines:
                parts = ln.split()
                if not parts:
                    continue
                unit = parts[0]
                if unit.startswith("●"):
                    parts = parts[1:]
                    if not parts:
                        continue
                    unit = parts[0]
                if not unit.endswith(".service"):
                    continue
                unit_name = unit[:-8]
                if len(excerpts) >= 5:
                    break
                j_res = _run_cmd(
                    ["journalctl", "-u", unit, "-n", "12", "--no-pager", "--output=cat"],
                    timeout=3,
                )
                if j_res and j_res.stdout and j_res.stdout.strip():
                    excerpts[unit_name] = j_res.stdout.strip()[:2000]
                else:
                    st_res = _run_cmd(
                        ["systemctl", "status", unit, "-n", "8", "--no-pager"],
                        timeout=3,
                    )
                    if st_res and st_res.stdout:
                        excerpts[unit_name] = st_res.stdout.strip()[:2000]
    except Exception as e:
        _log_debug(f"Gagal collect_failed_units_excerpts: {e}")
    return excerpts


def collect_units() -> list[str]:
    res = _run_cmd(
        ["systemctl", "list-units", "--type=service", "--state=running",
         "--no-pager", "--no-legend"],
        timeout=10,
    )
    units = []
    if res is None:
        return units
    for line in res.stdout.splitlines():
        parts = line.split()
        if parts and parts[0].endswith(".service"):
            units.append(parts[0][:-8])
    return sorted(set(units))


def collect_systemd_units(limit: int = 2000) -> list[dict]:
    """Mengumpulkan inventaris seluruh unit service systemd (runtime state + boot enablement + telemetri PID & RAM)."""
    boot_map = {}
    p_files = _run_cmd(
        ["/usr/bin/systemctl", "list-unit-files", "--type=service", "--no-pager", "--no-legend"],
        timeout=10,
    )
    if p_files and p_files.stdout:
        for line in p_files.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                u_name = parts[0].strip()
                boot_state = parts[1].strip().lower()
                boot_map[u_name] = boot_state
                base = u_name[:-8] if u_name.endswith(".service") else u_name
                boot_map[base] = boot_state

    p_units = _run_cmd(
        ["/usr/bin/systemctl", "list-units", "--type=service", "--all", "--no-pager", "--no-legend"],
        timeout=15,
    )
    units = []
    seen = set()
    running_names = []

    if p_units and p_units.stdout:
        for line in p_units.stdout.splitlines()[:limit]:
            line = line.strip().lstrip("●").strip()
            if not line:
                continue
            parts = line.split(None, 4)
            if len(parts) >= 4:
                u_name = parts[0].strip()
                load = parts[1].strip().lower()
                active = parts[2].strip().lower()
                sub = parts[3].strip().lower()
                desc = parts[4].strip() if len(parts) > 4 else ""

                if active == "active" and sub == "running":
                    status = "running"
                    running_names.append(u_name)
                elif active == "active" and sub == "exited":
                    status = "exited"
                elif active == "failed" or sub == "failed":
                    status = "failed"
                elif active == "inactive":
                    status = "inactive"
                else:
                    status = active or "unknown"

                boot = (
                    boot_map.get(u_name)
                    or boot_map.get(u_name[:-8] if u_name.endswith(".service") else u_name)
                    or "unknown"
                )

                units.append({
                    "name": u_name,
                    "load": load,
                    "active": active,
                    "sub": sub,
                    "status": status,
                    "boot": boot,
                    "description": desc,
                    "pid": None,
                    "memory": None,
                    "tasks": None,
                })
                seen.add(u_name)

    # Unit yang ada di disk tapi belum dimuat di runtime
    for u_name, boot_state in boot_map.items():
        if not u_name.endswith(".service"):
            continue
        if u_name not in seen and "@" not in u_name and len(units) < limit:
            units.append({
                "name": u_name,
                "load": "unloaded",
                "active": "inactive",
                "sub": "dead",
                "status": "inactive",
                "boot": boot_state,
                "description": "",
                "pid": None,
                "memory": None,
                "tasks": None,
            })
            seen.add(u_name)

    # Kumpulkan telemetri PID, RAM, & Thread untuk unit yang aktif running
    if running_names:
        p_show = _run_cmd(
            ["/usr/bin/systemctl", "show", "-p", "Id,MainPID,MemoryCurrent,TasksCurrent", *running_names[:200]],
            timeout=10,
        )
        if p_show and p_show.stdout:
            props = {}
            for block in p_show.stdout.strip().split("\n\n"):
                cur = {}
                for line in block.splitlines():
                    if "=" in line:
                        k, v = line.split("=", 1)
                        cur[k.strip()] = v.strip()
                uid = cur.get("Id")
                if uid:
                    props[uid] = cur

            for u in units:
                pr = props.get(u["name"])
                if pr:
                    pid = pr.get("MainPID")
                    if pid and pid.isdigit() and int(pid) > 0:
                        u["pid"] = int(pid)
                    mem = pr.get("MemoryCurrent")
                    if mem and mem.isdigit() and int(mem) < 18446744073709551615:
                        u["memory"] = int(mem)
                    tasks = pr.get("TasksCurrent")
                    if tasks and tasks.isdigit() and int(tasks) > 0:
                        u["tasks"] = int(tasks)

    return units


def _last_apt_update_iso() -> str | None:
    """Perkiraan kapan pembaruan metadata paket terakhir berjalan (apt, dnf/yum, pacman).
    Bukan kebutuhan root; hanya membaca waktu modifikasi berkas metadata cache.
    """
    latest = 0.0
    for base in (
        "/var/lib/apt/lists", "/var/cache/apt",
        "/var/cache/dnf", "/var/cache/yum", "/var/lib/dnf",
        "/var/lib/pacman/sync"
    ):
        try:
            names = os.listdir(base)
        except OSError:
            continue
        for name in names:
            try:
                m = os.path.getmtime(os.path.join(base, name))
            except OSError:
                continue
            if m > latest:
                latest = m
    if not latest:
        return None
    return datetime.fromtimestamp(latest).isoformat(timespec="seconds")


def collect_apt() -> dict | None:
    """Jumlah paket OS yang bisa di-upgrade (Debian/Ubuntu via apt, RHEL/CentOS/Rocky via dnf/yum, Arch via checkupdates).

    Mengembalikan {"upgradable": N, "packages": [...], "last_update": "<ISO>"},
    atau None bila tidak ada manajer paket yang didukung.
    """
    apt = {
        "upgradable": 0,
        "packages": [],
        "last_update": _last_apt_update_iso(),
    }

    # 1. Debian / Ubuntu via apt / apt-get
    bin_apt = "/usr/bin/apt" if os.path.exists("/usr/bin/apt") else (shutil.which("apt") or ("/usr/bin/apt-get" if os.path.exists("/usr/bin/apt-get") else shutil.which("apt-get")))
    if bin_apt:
        res = _run_cmd([bin_apt, "list", "--upgradable", "-qq"], timeout=20)
        if res and res.stdout:
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line or "/" not in line or line.lower().startswith("listing"):
                    continue
                if "upgradable" in line.lower() or "upgradeable" in line.lower():
                    parts = line.split()
                    name = parts[0].split("/")[0] if parts else ""
                    if name:
                        apt["upgradable"] += 1
                        apt["packages"].append({
                            "name": name,
                            "version": parts[1] if len(parts) > 1 else "",
                        })
        return apt

    # 2. RHEL / Rocky / Alma / CentOS / Fedora via dnf / yum
    bin_rpm_pm = None
    for pm in ("dnf", "yum"):
        p = f"/usr/bin/{pm}" if os.path.exists(f"/usr/bin/{pm}") else shutil.which(pm)
        if p and os.path.isfile(p):
            bin_rpm_pm = p
            break
    if bin_rpm_pm:
        res = _run_cmd([bin_rpm_pm, "check-update", "-q"], timeout=25)
        if res and res.returncode in (0, 100) and res.stdout:
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line or line.startswith("Last metadata") or line.startswith("Obsoleting") or "Security:" in line:
                    continue
                parts = line.split()
                if len(parts) >= 2 and "." in parts[0]:
                    name = parts[0].split(".")[0]
                    ver = parts[1]
                    apt["upgradable"] += 1
                    apt["packages"].append({
                        "name": name,
                        "version": ver,
                    })
        return apt

    # 3. Arch Linux via checkupdates
    bin_arch_chk = "/usr/bin/checkupdates" if os.path.exists("/usr/bin/checkupdates") else shutil.which("checkupdates")
    if bin_arch_chk:
        res = _run_cmd([bin_arch_chk], timeout=20)
        if res and res.stdout:
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split()
                if parts:
                    name = parts[0]
                    ver = parts[3] if len(parts) >= 4 and parts[2] == "->" else (parts[1] if len(parts) > 1 else "")
                    apt["upgradable"] += 1
                    apt["packages"].append({
                        "name": name,
                        "version": ver,
                    })
        return apt

    return None


PANTAU_APT_SCRIPT_BODY = """#!/bin/sh
# pantau-apt — Cangkang sempit utk tombol Update/Upgrade paket OS.
# Mendukung Debian/Ubuntu (apt-get), RHEL/Rocky/Alma/CentOS/Fedora (dnf/yum), dan Arch (pacman).
# Dipanggil agen 'pantau' via sudo NOPASSWD (lihat /etc/sudoers.d/pantau-agent).
set -e

# Deteksi manajer paket sistem
if command -v apt-get >/dev/null 2>&1; then
    PKG_MGR="apt"
elif command -v dnf >/dev/null 2>&1; then
    PKG_MGR="dnf"
elif command -v yum >/dev/null 2>&1; then
    PKG_MGR="yum"
elif command -v pacman >/dev/null 2>&1; then
    PKG_MGR="pacman"
else
    echo "pantau-apt: no supported package manager (apt-get, dnf, yum, pacman) found on this system." >&2
    exit 1
fi

if [ "$PKG_MGR" = "apt" ]; then
    DPKG_KEEP_LOCAL="-o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold"
    DPKG_COMMON="-o Dpkg::Use-Pty=0 -o Dpkg::Lock::Timeout=600 -o APT::Get::Always-Include-Phased-Updates=true"

    if [ -e /var/lib/dpkg/lock-frontend ] && fuser /var/lib/dpkg/lock-frontend >/dev/null 2>&1; then
        echo "pantau-apt: another apt/dpkg process is currently running (holding /var/lib/dpkg/lock-frontend)." >&2
        echo "            Wait for that process to finish and retry. No changes were made." >&2
        exit 3
    fi

    # Pastikan needrestart tidak me-restart agent_pantau.service di tengah upgrade
    if [ -d /etc/needrestart/conf.d ] && [ ! -f /etc/needrestart/conf.d/99pantau-override.conf ]; then
        printf '$nrconf{override_rc}{qr(^agent_pantau)} = 0;\n$nrconf{override_rc}{qr(^pantau)} = 0;\n' > /etc/needrestart/conf.d/99pantau-override.conf 2>/dev/null || true
    fi

    case "${1:-}" in
        update)
            export DEBIAN_FRONTEND=noninteractive
            export NEEDRESTART_MODE=l
            export APT_LISTCHANGES_FRONTEND=none
            exec /usr/bin/script -qfec "/usr/bin/apt-get update --allow-releaseinfo-change -o Dpkg::Lock::Timeout=600" /dev/null
            ;;
        upgrade)
            export DEBIAN_FRONTEND=noninteractive
            export NEEDRESTART_MODE=a
            export APT_LISTCHANGES_FRONTEND=none
            exec /usr/bin/script -qfec "/usr/bin/apt-get --with-new-pkgs -y -o Dpkg::Lock::Timeout=600 $DPKG_KEEP_LOCAL $DPKG_COMMON upgrade" /dev/null
            ;;
        upgrade-interact)
            unset DEBIAN_FRONTEND DEBCONF_NONINTERACTIVE_SEEN
            export NEEDRESTART_MODE=a
            export APT_LISTCHANGES_FRONTEND=none
            exec /usr/bin/script -qfec "/usr/bin/apt-get --with-new-pkgs -y -o Dpkg::Lock::Timeout=600 -o Dpkg::Use-Pty=1 -o APT::Get::Always-Include-Phased-Updates=true upgrade" /dev/null
            ;;
        dist-upgrade)
            unset DEBIAN_FRONTEND DEBCONF_NONINTERACTIVE_SEEN
            export NEEDRESTART_MODE=a
            export APT_LISTCHANGES_FRONTEND=none
            exec /usr/bin/script -qfec "/usr/bin/apt-get -y -o Dpkg::Lock::Timeout=600 -o Dpkg::Use-Pty=1 -o APT::Get::Always-Include-Phased-Updates=true dist-upgrade" /dev/null
            ;;
        fix)
            unset DEBIAN_FRONTEND DEBCONF_NONINTERACTIVE_SEEN
            export NEEDRESTART_MODE=a
            export APT_LISTCHANGES_FRONTEND=none
            /usr/bin/script -qfec "/usr/bin/dpkg --configure -a" /dev/null || true
            exec /usr/bin/script -qfec "/usr/bin/apt-get -y -f -o Dpkg::Lock::Timeout=600 -o Dpkg::Use-Pty=1 -o APT::Get::Always-Include-Phased-Updates=true install" /dev/null
            ;;
        clean)
            exec /usr/bin/apt-get clean
            ;;
        upgrade-pkg)
            pkg="${2:-}"
            if [ -z "$pkg" ]; then
                echo "pantau-apt: target package name is required" >&2
                exit 2
            fi
            case "$pkg" in
                *[!a-z0-9+.-]* | "" | -* | .* | +* )
                    echo "pantau-apt: invalid package name: '$pkg'" >&2
                    exit 2
                    ;;
            esac
            export DEBIAN_FRONTEND=noninteractive
            export NEEDRESTART_MODE=a
            export APT_LISTCHANGES_FRONTEND=none
            exec /usr/bin/script -qfec "/usr/bin/apt-get --only-upgrade -y -o Dpkg::Lock::Timeout=600 $DPKG_KEEP_LOCAL $DPKG_COMMON install '$pkg'" /dev/null
            ;;
        *)
            echo "pantau-apt: unknown argument: '${1:-}'" >&2
            echo "            (allowed: update | upgrade | upgrade-interact | dist-upgrade | fix | clean | upgrade-pkg)" >&2
            exit 2
            ;;
    esac

elif [ "$PKG_MGR" = "dnf" ] || [ "$PKG_MGR" = "yum" ]; then
    PM="$(command -v dnf 2>/dev/null || command -v yum)"
    case "${1:-}" in
        update)
            exec /usr/bin/script -qfec "$PM check-update || true" /dev/null
            ;;
        upgrade)
            exec /usr/bin/script -qfec "$PM -y upgrade" /dev/null
            ;;
        upgrade-interact|dist-upgrade)
            exec /usr/bin/script -qfec "$PM upgrade" /dev/null
            ;;
        fix)
            exec /usr/bin/script -qfec "$PM check; $PM -y distro-sync || true" /dev/null
            ;;
        clean)
            exec $PM clean all
            ;;
        upgrade-pkg)
            pkg="${2:-}"
            if [ -z "$pkg" ]; then
                echo "pantau-apt: target package name is required" >&2
                exit 2
            fi
            case "$pkg" in
                *[!a-zA-Z0-9+._-]* | "" | -* )
                    echo "pantau-apt: invalid package name: '$pkg'" >&2
                    exit 2
                    ;;
            esac
            exec /usr/bin/script -qfec "$PM -y upgrade '$pkg'" /dev/null
            ;;
        *)
            echo "pantau-apt: unknown argument: '${1:-}'" >&2
            exit 2
            ;;
    esac

elif [ "$PKG_MGR" = "pacman" ]; then
    if [ -e /var/lib/pacman/db.lck ]; then
        echo "pantau-apt: lock file /var/lib/pacman/db.lck is active." >&2
        exit 3
    fi
    case "${1:-}" in
        update)
            exec /usr/bin/script -qfec "/usr/bin/pacman -Sy" /dev/null
            ;;
        upgrade)
            exec /usr/bin/script -qfec "/usr/bin/pacman -Syu --noconfirm" /dev/null
            ;;
        upgrade-interact|dist-upgrade)
            exec /usr/bin/script -qfec "/usr/bin/pacman -Syu" /dev/null
            ;;
        fix)
            exec /usr/bin/script -qfec "/usr/bin/pacman -D --check || true" /dev/null
            ;;
        clean)
            exec /usr/bin/pacman -Sc --noconfirm
            ;;
        upgrade-pkg)
            pkg="${2:-}"
            if [ -z "$pkg" ]; then
                echo "pantau-apt: target package name is required" >&2
                exit 2
            fi
            case "$pkg" in
                *[!a-zA-Z0-9+._-]* | "" | -* )
                    echo "pantau-apt: invalid package name: '$pkg'" >&2
                    exit 2
                    ;;
            esac
            exec /usr/bin/script -qfec "/usr/bin/pacman -S --noconfirm '$pkg'" /dev/null
            ;;
        *)
            echo "pantau-apt: unknown argument: '${1:-}'" >&2
            exit 2
            ;;
    esac
fi
"""


def ensure_pantau_apt_updated() -> bool:
    """Memastikan wrapper /usr/local/sbin/pantau-apt mendukung upgrade-pkg, clean, dan Always-Include-Phased-Updates.
    Jika masih versi lama, otomatis perbarui via root langsung atau sudo pantau-file.
    """
    try:
        # Konfigurasi APT tingkat sistem agar semua operasi apt mengikutsertakan Phased Updates
        apt_conf_dir = "/etc/apt/apt.conf.d"
        apt_conf_file = os.path.join(apt_conf_dir, "99pantau-phased-updates")
        if os.path.isdir(apt_conf_dir) and not os.path.isfile(apt_conf_file):
            phased_content = 'APT::Get::Always-Include-Phased-Updates "true";\n'
            if IS_ROOT:
                try:
                    with open(apt_conf_file, "w", encoding="utf-8") as f:
                        f.write(phased_content)
                except Exception:
                    pass
            else:
                pantau_file = "/usr/local/sbin/pantau-file"
                if os.path.isfile(pantau_file):
                    try:
                        payload = json.dumps({
                            "action": "write",
                            "params": {"path": apt_conf_file, "content": phased_content, "make_backup": False}
                        })
                        subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload, text=True, capture_output=True, timeout=5)
                    except Exception:
                        pass

        # Konfigurasi needrestart override agar agent_pantau tidak di-restart otomatis oleh APT
        nr_conf_dir = "/etc/needrestart/conf.d"
        nr_conf_file = os.path.join(nr_conf_dir, "99pantau-override.conf")
        if os.path.isdir(nr_conf_dir) and not os.path.isfile(nr_conf_file):
            nr_content = (
                "# Pantau Agent: Jangan restart agent_pantau saat needrestart dijalankan otomatis oleh APT\n"
                "# Mencegah pemutusan proses upgrade aktif oleh SIGTERM (rc=-15).\n"
                "$nrconf{override_rc}{qr(^agent_pantau)} = 0;\n"
                "$nrconf{override_rc}{qr(^pantau)} = 0;\n"
            )
            if IS_ROOT:
                try:
                    with open(nr_conf_file, "w", encoding="utf-8") as f:
                        f.write(nr_content)
                except Exception:
                    pass
            else:
                pantau_file = "/usr/local/sbin/pantau-file"
                if os.path.isfile(pantau_file):
                    try:
                        payload = json.dumps({
                            "action": "write",
                            "params": {"path": nr_conf_file, "content": nr_content, "make_backup": False}
                        })
                        subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload, text=True, capture_output=True, timeout=5)
                    except Exception:
                        pass

        cur_content = ""
        if os.path.isfile(PANTAU_APT_CMD):
            try:
                with open(PANTAU_APT_CMD, "r", encoding="utf-8", errors="replace") as f:
                    cur_content = f.read()
            except Exception:
                pass
        if cur_content.strip() == PANTAU_APT_SCRIPT_BODY.strip():
            return True

        if IS_ROOT:
            with open(PANTAU_APT_CMD, "w", encoding="utf-8") as f:
                f.write(PANTAU_APT_SCRIPT_BODY)
            os.chmod(PANTAU_APT_CMD, 0o755)
            print("[APT] Wrapper /usr/local/sbin/pantau-apt berhasil diperbarui (root)")
            return True

        # Jika user 'pantau', gunakan sudo pantau-file jika tersedia
        pantau_file = "/usr/local/sbin/pantau-file"
        if os.path.isfile(pantau_file):
            payload_write = json.dumps({
                "action": "write",
                "params": {"path": PANTAU_APT_CMD, "content": PANTAU_APT_SCRIPT_BODY, "make_backup": False}
            })
            pw = subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_write, text=True, capture_output=True, timeout=10)
            try:
                out_data = json.loads(pw.stdout or "{}")
            except Exception:
                out_data = {}
            if pw.returncode == 0 and out_data.get("ok"):
                payload_chmod = json.dumps({
                    "action": "chmod",
                    "params": {"path": PANTAU_APT_CMD, "mode": "0755"}
                })
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_chmod, text=True, capture_output=True, timeout=10)
                print("[APT] Wrapper /usr/local/sbin/pantau-apt berhasil diperbarui via pantau-file")
                return True
    except Exception as e:
        print(f"[APT WARN] Gagal memperbarui {PANTAU_APT_CMD}: {e}")
    return False


def _apt_cmd(kind: str, detail: str = ""):
    """Command apt (lewat wrapper sempit) + timeout per jenis aksi."""
    ensure_pantau_apt_updated()
    prefix = [] if IS_ROOT else ["/usr/bin/sudo", "-n"]
    if kind == "APT_UPDATE":
        return prefix + [PANTAU_APT_CMD, "update"], 300
    if kind == "APT_UPGRADE":
        return prefix + [PANTAU_APT_CMD, "upgrade"], 900
    if kind == "APT_UPGRADE_INTERACT":
        # Interaktif menunggu admin mengetik; timeout lebih longgar, dan HANYA
        # diakhiri bila proses benar-benar tidak bergerak (mis. admin lupa).
        return prefix + [PANTAU_APT_CMD, "upgrade-interact"], 3600
    if kind == "APT_DIST_UPGRADE":
        return prefix + [PANTAU_APT_CMD, "dist-upgrade"], 3600
    if kind == "APT_FIX":
        # Reparasi dpkg & pemulihan paket rusak
        return prefix + [PANTAU_APT_CMD, "fix"], 1800
    if kind == "PKG_UPGRADE":
        pkg = (detail or "").strip()
        if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", pkg):
            raise ValueError(f"nama package tidak valid untuk upgrade: '{pkg}'")
        return prefix + [PANTAU_APT_CMD, "upgrade-pkg", pkg], 600
    if kind == "PKG_CLEAN":
        return prefix + [PANTAU_APT_CMD, "clean"], 120
    raise ValueError(f"unit apt tidak dikenal: {kind}")


def collect_installed_packages(limit: int = 5000) -> list[dict]:
    """Mengumpulkan inventaris seluruh paket OS yang terpasang via dpkg-query,
    rpm, atau pacman, beserta klasifikasi paket pengguna vs sistem dan
    status layanan runtime systemd.
    """
    pkgs = []

    # Deteksi binary manajer paket
    bin_dpkg = "/usr/bin/dpkg-query" if os.path.exists("/usr/bin/dpkg-query") else shutil.which("dpkg-query")
    bin_rpm = "/usr/bin/rpm" if os.path.exists("/usr/bin/rpm") else shutil.which("rpm")
    bin_pacman = "/usr/bin/pacman" if os.path.exists("/usr/bin/pacman") else shutil.which("pacman")

    if not bin_dpkg and not bin_rpm and not bin_pacman:
        return pkgs

    # 1. Ambil status layanan systemd terkini (berlaku universal di semua distro Linux dengan systemd)
    svc_map = {}
    bin_systemctl = "/usr/bin/systemctl" if os.path.exists("/usr/bin/systemctl") else (shutil.which("systemctl") or "systemctl")
    res_svc = _run_cmd([
        bin_systemctl, "list-units", "--type=service", "--all", "--no-pager", "--no-legend"
    ], timeout=8)
    if res_svc and res_svc.stdout:
        for line in res_svc.stdout.splitlines():
            parts = line.split(None, 4)
            if len(parts) >= 4:
                unit = parts[0].strip()
                active = parts[2].strip()
                sub = parts[3].strip()
                base_name = unit.replace(".service", "")
                if active == "active" and sub == "running":
                    st = "running"
                elif active == "active" and sub == "exited":
                    st = "exited (active)"
                elif active == "failed" or sub == "failed":
                    st = "failed"
                elif active == "inactive":
                    st = "inactive"
                else:
                    st = "inactive"
                svc_map[base_name] = st

    # Alias / pemetaan umum nama paket ke nama unit systemd
    alias_map = {
        "openssh-server": "sshd" if (not bin_dpkg and bin_rpm) else "ssh",
        "mariadb-server": "mariadb",
        "mysql-server": "mysqld" if (not bin_dpkg and bin_rpm) else "mysql",
        "httpd": "httpd",
        "apache2": "apache2",
        "nginx": "nginx",
        "cron": "crond" if (not bin_dpkg and bin_rpm) else "cron",
        "crontabs": "crond",
        "systemd": "systemd-journald",
        "firewalld": "firewalld",
        "ufw": "ufw",
        "named": "named",
        "bind": "named",
        "bind9": "named",
        "docker": "docker",
        "docker-ce": "docker",
        "docker.io": "docker",
        "redis": "redis",
        "redis-server": "redis",
    }

    # Kasus 1: DPKG (Debian / Ubuntu / Proxmox)
    if bin_dpkg:
        manual_set = set()
        bin_apt_mark = "/usr/bin/apt-mark" if os.path.exists("/usr/bin/apt-mark") else shutil.which("apt-mark")
        if bin_apt_mark:
            res_manual = _run_cmd([bin_apt_mark, "showmanual"], timeout=8)
            if res_manual and res_manual.stdout:
                for line in res_manual.stdout.splitlines():
                    line = line.strip()
                    if line:
                        manual_set.add(line)
                        if ":" in line:
                            manual_set.add(line.split(":")[0])

        res = _run_cmd([
            bin_dpkg, "-W", "-f",
            "${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\t${Priority}\t${Section}\t${binary:Summary}\n"
        ], timeout=15)
        if not res or not res.stdout or "\t" not in res.stdout:
            res = _run_cmd([
                bin_dpkg, "-W",
                "-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\t${Priority}\t${Section}\t${binary:Summary}\n"
            ], timeout=15)

        if res and res.stdout:
            for line in res.stdout.splitlines()[:limit]:
                parts = line.split("\t")
                if len(parts) >= 2:
                    name = parts[0].strip()
                    ver = parts[1].strip()
                    arch = parts[2].strip() if len(parts) > 2 else ""
                    size_kb = 0
                    if len(parts) > 3:
                        try:
                            size_kb = int(parts[3].strip())
                        except ValueError:
                            size_kb = 0
                    prio = parts[4].strip().lower() if len(parts) > 4 else ""
                    summary = parts[6].strip() if len(parts) > 6 else ""

                    base_name = name.split(":")[0]
                    is_user = False
                    if (name in manual_set or base_name in manual_set) and prio not in ("required", "important"):
                        is_user = True

                    unit_candidate = alias_map.get(base_name) or alias_map.get(name) or base_name
                    status = svc_map.get(unit_candidate)
                    if not status:
                        stripped = base_name.replace("-server", "").replace("server-", "")
                        status = svc_map.get(stripped)
                    if not status:
                        status = "installed"

                    pkgs.append({
                        "name": name,
                        "version": ver,
                        "arch": arch,
                        "size_kb": size_kb,
                        "summary": summary,
                        "is_user": is_user,
                        "status": status,
                    })
        return pkgs

    # Kasus 2: RPM (RHEL / CentOS / Rocky / AlmaLinux / Fedora / openSUSE)
    if bin_rpm:
        manual_set = set()
        bin_dnf = "/usr/bin/dnf" if os.path.exists("/usr/bin/dnf") else shutil.which("dnf")
        if bin_dnf:
            res_user = _run_cmd([bin_dnf, "history", "userinstalled"], timeout=8)
            if res_user and res_user.stdout:
                for line in res_user.stdout.splitlines():
                    line = line.strip()
                    if line and not line.startswith("Packages") and not line.startswith("Updating"):
                        token = line.split()[0]
                        manual_set.add(token)
                        manual_set.add(token.rsplit("-", 2)[0])

        res = _run_cmd([
            bin_rpm, "-qa", "--queryformat",
            "%{NAME}\t%{VERSION}-%{RELEASE}\t%{ARCH}\t%{SIZE}\t%{SUMMARY}\n"
        ], timeout=15)
        if res and res.stdout:
            for line in res.stdout.splitlines()[:limit]:
                parts = line.split("\t")
                if len(parts) >= 2:
                    name = parts[0].strip()
                    ver = parts[1].strip()
                    arch = parts[2].strip() if len(parts) > 2 else ""
                    size_kb = 0
                    if len(parts) > 3:
                        try:
                            size_kb = int(parts[3].strip()) // 1024
                        except ValueError:
                            size_kb = 0
                    summary = parts[4].strip() if len(parts) > 4 else ""

                    is_user = name in manual_set or any(m == name for m in manual_set)

                    unit_candidate = alias_map.get(name) or name
                    status = svc_map.get(unit_candidate)
                    if not status:
                        stripped = name.replace("-server", "").replace("server-", "")
                        status = svc_map.get(stripped)
                    if not status:
                        status = "installed"

                    pkgs.append({
                        "name": name,
                        "version": ver,
                        "arch": arch,
                        "size_kb": size_kb,
                        "summary": summary,
                        "is_user": is_user,
                        "status": status,
                    })
        return pkgs

    # Kasus 3: Pacman (Arch Linux / Manjaro)
    if bin_pacman:
        manual_set = set()
        res_exp = _run_cmd([bin_pacman, "-Qe"], timeout=8)
        if res_exp and res_exp.stdout:
            for line in res_exp.stdout.splitlines():
                if line.strip():
                    manual_set.add(line.split()[0].strip())

        res = _run_cmd([bin_pacman, "-Q"], timeout=15)
        if res and res.stdout:
            for line in res.stdout.splitlines()[:limit]:
                parts = line.split(None, 2)
                if len(parts) >= 2:
                    name = parts[0].strip()
                    ver = parts[1].strip()
                    is_user = name in manual_set
                    unit_candidate = alias_map.get(name) or name
                    status = svc_map.get(unit_candidate) or "installed"
                    pkgs.append({
                        "name": name,
                        "version": ver,
                        "arch": platform.machine() or "x86_64",
                        "size_kb": 0,
                        "summary": "",
                        "is_user": is_user,
                        "status": status,
                    })
        return pkgs

    return pkgs


def clear_package_cache(pkg: str = "") -> str:
    """Membersihkan cache berkas paket unduhan untuk paket tertentu atau seluruh cache paket."""
    cleaned = 0
    bytes_freed = 0
    pkg = (pkg or "").strip()
    if pkg and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9+._-]+", pkg):
        for cache_dir in ("/var/cache/apt/archives", "/var/cache/dnf", "/var/cache/yum"):
            if os.path.isdir(cache_dir):
                for root, _, fnames in os.walk(cache_dir):
                    for fname in fnames:
                        if fname.startswith(f"{pkg}_") or fname.startswith(f"{pkg}-"):
                            fpath = os.path.join(root, fname)
                            try:
                                sz = os.path.getsize(fpath)
                                os.unlink(fpath)
                                cleaned += 1
                                bytes_freed += sz
                            except OSError:
                                pass
        mb_freed = bytes_freed / (1024 * 1024)
        return f"Cache for package '{pkg}' cleared: {cleaned} file(s) ({mb_freed:.2f} MB)."
    prefix = [] if IS_ROOT else ["/usr/bin/sudo", "-n"]
    res = _run_cmd(prefix + [PANTAU_APT_CMD, "clean"], timeout=30)
    if res and res.returncode == 0:
        return "All OS package caches cleared successfully."
    err = (res.stderr or res.stdout or "").strip() if res else "Command timed out or binary missing"
    return f"Failed to clear OS package caches: {err}"


def get_package_logs(pkg: str, lines: int = 100) -> str:
    """Read package activity history from dpkg.log, dnf.log, yum.log, or pacman.log."""
    pkg = (pkg or "").strip()
    if not pkg or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9+._-]+", pkg):
        return "Invalid package name."
    matched_lines = []
    log_candidates = (
        "/var/log/dpkg.log.1", "/var/log/dpkg.log",
        "/var/log/dnf.rpm.log", "/var/log/dnf.log", "/var/log/yum.log",
        "/var/log/pacman.log"
    )
    for path in log_candidates:
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if f" {pkg}:" in line or f" {pkg} " in line or f": {pkg}-" in line:
                        matched_lines.append(line.strip())
        except OSError as e:
            matched_lines.append(f"[Failed to read {path}: {e}]")
    if not matched_lines:
        return f"No log activity history found for package '{pkg}' in system log files."
    return "\n".join(matched_lines[-lines:])


def _apt_sudo_denied_hint(err: str) -> str:
    """Help message when wrapper/sudoers is unavailable on client host."""
    low_err = (err or "").lower()
    if "no new privileges" in low_err:
        return (
            "[apt cannot run] The agent systemd configuration on this host/container "
            "has 'NoNewPrivileges' or namespace isolation (PrivateTmp/Protect*) enabled, "
            "blocking sudo escalation.\n"
            "Fix (as root on this host):\n"
            "  sudo sed -i 's/^PrivateTmp=yes/PrivateTmp=no/' /etc/systemd/system/agent_pantau.service\n"
            "  sudo sed -i 's/^ProtectKernelTunables=yes/ProtectKernelTunables=no/' /etc/systemd/system/agent_pantau.service\n"
            "  sudo sed -i 's/^ProtectControlGroups=yes/ProtectControlGroups=no/' /etc/systemd/system/agent_pantau.service\n"
            "  sudo sed -i 's/^ProtectClock=yes/ProtectClock=no/' /etc/systemd/system/agent_pantau.service\n"
            "  echo 'NoNewPrivileges=no' | sudo tee -a /etc/systemd/system/agent_pantau.service\n"
            "  sudo systemctl daemon-reload && sudo systemctl restart agent_pantau.service\n"
            "Technical details:\n" + (err or "")
        )
    return (
        "[apt cannot run] sudo permission for agent 'pantau' on wrapper "
        "pantau-apt is not configured on this host.\n"
        "Fix (as root on this host):\n"
        "  cd <pantau-package-dir>/package && sudo bash install.sh\n"
        "(re-installs sudoers + pantau-apt wrapper; safe/idempotent.)\n"
        "Technical details:\n" + (err or "")
    )


_ANSI_RE = re.compile(r"\x1b(?:\[[0-9;?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\)|.)")
_SGR_RE = re.compile(r"\x1b\[([0-9;]*)m")
_TERM_KEEP_RE = re.compile(r"\x1b\[(?:[0-9;]*m|2J|3J|H|1;1H|[0-2]?K|[0-9]*P|[0-9]*[A-D])")


def _keep_sgr(text: str) -> str:
    """Buang semua escape sequence KECUALI SGR & clear screen, sisakan \\r \\b \\t \\n \\x0c.

    Untuk stream apt & shell: dashboard merender ulang kodenya sendiri supaya output
    di kotak terminal terlihat sama seperti di SSH (warna + gerak kursor + clear screen).
    """
    if not text:
        return ""

    def _repl(m: re.Match) -> str:
        return m.group(0) if _TERM_KEEP_RE.fullmatch(m.group(0)) else ""

    cleaned = _ANSI_RE.sub(_repl, text).replace("\x00", "")
    kept: list[str] = []

    def _stash(m: re.Match) -> str:
        kept.append(m.group(0))
        return f"\ue000{len(kept) - 1}\ue001"

    cleaned = _TERM_KEEP_RE.sub(_stash, cleaned)
    cleaned = "".join(c for c in cleaned
                      if c >= " " or c in "\n\r\b\t\x0c\ue000\ue001")
    for idx, code in enumerate(kept):
        cleaned = cleaned.replace(f"\ue000{idx}\ue001", code)
    return cleaned

# Pola prompt interaktif yang masih mungkin muncul walau wrapper sudah
# non-interaktif (mis. skrip post-install milik vendor). Offset [ ... ] adalah
# jawaban default yang dipakai, jadi kita TIDAK menebak: kalau polanya tak
# dikenal, proses dibiarkan dan admin diberi petunjuk cara memperbaikinya.
_APT_PROMPT_RULES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"What would you like to do about it \?"), "N\n"),
    (re.compile(r"^\s*(?:Y or I)\s*:\s*install the package maintainer's version", re.M), "N\n"),
    (re.compile(r"\[default=N\]", re.I), "N\n"),
    (re.compile(r"Press \[Enter\] to continue", re.I), "\n"),
    (re.compile(r"Do you want to continue\? \[Y/n\]", re.I), "y\n"),
]
# Diam tanpa output > detik ini = anggap sedang menunggu input.
_APT_PROMPT_IDLE_SECS = 45.0


def _apt_prompt_answer(tail: str) -> tuple[str | None, str]:
    """Deteksi prompt interaktif pada output terakhir.

    Kembalikan (jawaban, penjelasan) bila polanya dikenali; (None, "") bila
    tidak ada prompt atau polanya tak dikenal (biarkan, jangan menebak).
    """
    if not tail:
        return None, ""
    # Hanya baris terakhir yang relevan: prompt selalu di ujung output.
    last = tail.rstrip().splitlines()[-1] if tail.rstrip() else ""
    if not last.strip():
        return None, ""
    for pat, answer in _APT_PROMPT_RULES:
        if pat.search(last):
            return answer, ("prompt dpkg interaktif terdeteksi "
                            f"(jawaban otomatis: {answer.strip() or 'Enter'})")
    return None, ""


def _looks_like_prompt(tail: str) -> bool:
    """Heuristik: baris terakhir mirip prompt yang belum terjawab."""
    if not tail:
        return False
    last = tail.rstrip().splitlines()[-1] if tail.rstrip() else ""
    return last.rstrip().endswith(("?", "??", "):", "]:"))


def _stdin_writer_thread(cfg: dict, rid: int, proc) -> None:
    """Terus ambil jawaban admin dari dashboard lalu tulis ke stdin proses.

    Berhenti saat proses selesai. Semua error ditelan supaya tidak mematikan
    proses apt; admin cukup mengetik ulang bila gagal terkirim.
    """
    while True:
        time.sleep(0.4)
        if proc.poll() is not None:
            return
        try:
            code, data = http_json_request(cfg, f"/api/logs/{rid}/input", "GET", timeout=8)
        except Exception:  # noqa: BLE001 — loop diagnostik, jangan matikan apa pun
            continue
        if code != 200:
            continue
        text = data.get("data")
        if not text:
            continue
        try:
            proc.stdin.write(text.encode("utf-8", errors="replace"))
            proc.stdin.flush()
            # Tidak ada baris tambahan di output: pty sudah menggema karakter
            # yang diketik, persis seperti di terminal. Hanya log agen.
            print(f"[APT] jawaban terkirim ke proses: {text.strip()!r}")
        except (OSError, ValueError):
            return  # proses sudah mati / pipe tertutup


def _clean_output_chunk(text: str) -> str:
    """Bersihkan chunk output mentah: buang kode ANSI & NUL saja (KEEP \r)."""
    if not text:
        return ""
    return _ANSI_RE.sub("", text).replace("\x1b", "").replace("\x00", "")


def _sgr_on(prev: str, params: str) -> str:
    """Gaya aktif setelah kode SGR baru (kode kosong / 0 = reset)."""
    return "" if params in ("", "0") else params


def _render_cells(cells: list[tuple[str, str]], upto: int, strip_trailing: bool = True) -> str:
    """Rakit baris dari sel (gaya, karakter) sambil menyisipkan kode SGR.

    SGR diteruskan ke dashboard agar kotak terminal di browser bisa mewarnai
    teks persis seperti di SSH — jadi hasilnya tetap "seperti terminal".
    """
    parts: list[str] = []
    run: str | None = None
    for idx in range(upto):
        style, ch = cells[idx]
        if style != run:
            if run is not None:            # hanya reset bila memang ada gaya
                parts.append("\x1b[0m")
            if style:
                parts.append("\x1b[%sm" % style)
            run = style
        parts.append(ch)
    if run:
        parts.append("\x1b[0m")
    res = "".join(parts)
    return res.rstrip("\t ") if strip_trailing else res


def termify(raw: str) -> str:
    """Emulasi layar terminal utk output yang memakai \\r, \\b, erase line, dan clear screen.

    Di terminal SSH, `\\r` memindahkan kursor ke awal baris, `\\b` memundurkan
    kursor, `\\x1b[K` menghapus ke kanan, dan `\\x1b[2J` membersihkan layar.
    Fungsi ini mereplikasi sel kursor dan buffer layar sehingga hasil yang
    tampil di dashboard persis sama dengan layar SSH yang sesungguhnya.
    """
    if "Session terminated" in raw:
        raw = re.sub(r"\n?Session terminated, killing shell\.\.\..*$", "", raw, flags=re.MULTILINE)
    out: list[str] = []
    cells: list[tuple[str, str]] = []
    style = ""
    p = 0
    i, n = 0, len(raw)
    while i < n:
        c = raw[i]
        if c == "\x1b":
            # 1. Warna / SGR
            m = _SGR_RE.match(raw, i)
            if m:
                style = _sgr_on(style, m.group(1))
                i = m.end()
                continue
            # 2. Clear Screen: \x1b[2J, \x1b[3J, \x1b[H\x1b[2J
            m_clear = re.match(r"\x1b\[(?:2J|3J|H\x1b\[2J)", raw[i:])
            if m_clear:
                out = []
                cells = []
                p = 0
                i += m_clear.end()
                continue
            # 3. Cursor Home: \x1b[H, \x1b[1;1H
            m_h = re.match(r"\x1b\[(?:H|1;1H)", raw[i:])
            if m_h:
                p = 0
                i += m_h.end()
                continue
            # 4. Erase in Line: \x1b[K, \x1b[0K, \x1b[1K, \x1b[2K
            m_k = re.match(r"\x1b\[([0-2]?)K", raw[i:])
            if m_k:
                k_mode = m_k.group(1) or "0"
                if k_mode in ("0", ""):
                    cells = cells[:p]
                elif k_mode == "2":
                    cells = []
                    p = 0
                elif k_mode == "1":
                    for idx in range(min(p, len(cells))):
                        cells[idx] = (style, " ")
                i += m_k.end()
                continue
            # 5. Delete Character: \x1b[P, \x1b[1P, dll
            m_p = re.match(r"\x1b\[(\d*)P", raw[i:])
            if m_p:
                cnt = int(m_p.group(1)) if m_p.group(1) else 1
                del cells[p:p+cnt]
                i += m_p.end()
                continue
            # 6. Cursor Movement: \x1b[C (forward), \x1b[D (backward)
            m_cd = re.match(r"\x1b\[(\d*)([CD])", raw[i:])
            if m_cd:
                cnt = int(m_cd.group(1)) if m_cd.group(1) else 1
                if m_cd.group(2) == "C":
                    p = min(p + cnt, len(cells))
                else:
                    p = max(p - cnt, 0)
                i += m_cd.end()
                continue
            i += 1  # escape lain: abaikan
            continue
        if c == "\x0c":  # Form Feed / Ctrl+L
            out = []
            cells = []
            p = 0
            i += 1
            continue
        if c == "\r":
            p = 0
            i += 1
            continue
        if c == "\n":
            out.append(_render_cells(cells, len(cells), strip_trailing=True) + "\n")
            cells = []
            p = 0
            i += 1
            continue
        if c == "\b":
            p = max(p - 1, 0)
            i += 1
            continue
        if c == "\t":
            while True:
                if p >= len(cells):
                    cells.append((style, " "))
                else:
                    cells[p] = (style, " ")
                p += 1
                if p % 8 == 0:
                    break
            i += 1
            continue
        if ord(c) < 32:
            i += 1
            continue
        if p >= len(cells):
            while len(cells) < p:
                cells.append((style, " "))
            cells.append((style, c))
        else:
            cells[p] = (style, c)
        p += 1
        i += 1
    return "".join(out) + _render_cells(cells, len(cells), strip_trailing=False)


def _tail_parts(parts: list[str], budget: int) -> str:
    """Gabungkan potongan paling akhir sampai mendekati `budget` karakter."""
    out: list[str] = []
    total = 0
    for p in reversed(parts):
        out.append(p)
        total += len(p)
        if total >= budget:
            break
    out.reverse()
    return "".join(out)


_APT_RUN_LOCK = threading.Lock()
_APT_RUNNING = False


def _run_apt_in_thread(cfg: dict, rid: int, kind: str, detail: str = ""):
    """Rekan thread utk _run_apt_inner dengan jaminan TIDAK tumpang-tindih dua apt."""
    global _APT_RUNNING
    with _APT_RUN_LOCK:
        if _APT_RUNNING:
            print(f"[APT] {kind} (rid={rid}) DITOLAK: proses apt lain sedang berjalan")
            http_json_request(cfg, f"/api/logs/{rid}/result", "POST",
                              {"status": "failed",
                               "result": "Cancelled: another apt process is still running on this server."})
            return
        _APT_RUNNING = True
    try:
        _run_apt_inner(cfg, rid, kind, detail)
    finally:
        with _APT_RUN_LOCK:
            _APT_RUNNING = False


def _run_apt_inner(cfg: dict, rid: int, kind: str, detail: str = ""):
    """Jalankan apt update/upgrade DENGAN STREAMING live ke Dashboard.

    Proses dijalankan lewat wrapper pantau-apt -> script (pty), jadi outputnya
    PERSIS seperti terminal SSH (termasuk frame progress \r). Output dibaca
    dalam potongan biner, dibersihkan, lalu dikirim ke /progress tiap ~1,2
    detik agar admin melihat proses berjalan. Hasil final TIDAK dipotong
    (kuota APT_AGENT_OUTPUT_MAX = 4MB, praktis selengkap SSH).
    """
    try:
        cmd, timeout = _apt_cmd(kind, detail)
    except ValueError as e:
        print(f"[APT] {kind} (rid={rid}) -> invalid: {e}")
        http_json_request(cfg, f"/api/logs/{rid}/result", "POST",
                          {"status": "failed", "result": str(e)[:200]})
        return

    output_parts: list[str] = []
    raw_len = 0
    truncated = False
    last_post = 0.0
    started = time.monotonic()
    last_activity = started
    prompt_answers = 0
    hint_shown = False
    failed = False
    errmsg = ""
    interactive = (kind in ("APT_UPGRADE_INTERACT", "APT_DIST_UPGRADE", "APT_FIX"))

    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                stdin=subprocess.PIPE, start_new_session=True)
    except OSError as e:
        proc = None
        failed, errmsg = True, f"[failed to run apt: {e}]"

    if proc is not None and interactive:
        # Mode interaktif: admin yang menjawab, agen TIDAK menebak. Thread ini
        # hanya menyalin jawaban dari Dashboard ke stdin proses.
        input_thread = threading.Thread(
            target=_stdin_writer_thread, args=(cfg, rid, proc),
            name=f"apt-input-{rid}", daemon=True)
        input_thread.start()

    if proc is not None:
        while True:
            now = time.monotonic()
            if now - started > timeout:
                try:
                    # Bunuh SELURUH grup proses apt/dpkg (bukan hanya sh), biar
                    # tidak ada anak proses yang tertinggal/orphan.
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except (OSError, ProcessLookupError, PermissionError):
                    pass
                failed, errmsg = True, f"timeout {int(timeout)} dtk, proses apt dihentikan paksa"
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
                break
            try:
                rdy = select.select([proc.stdout], [], [], 1.0)[0]
            except (OSError, ValueError):
                break
            if rdy:
                raw = proc.stdout.read1(4096)
                if raw:
                    # Stream apt: biarkan \r + warna SGR lewat agar dashboard
                    # bisa merender terminal sungguhan (bukan teks polos).
                    text = _keep_sgr(raw.decode("utf-8", errors="replace"))
                    if text:
                        output_parts.append(text)
                        raw_len += len(text)
                        last_activity = time.monotonic()
                elif proc.poll() is not None:
                    break
            # --- Jaring pengaman: proses diam lama = mungkin menunggu jawaban ---
            if raw_len and (now - last_activity) >= _APT_PROMPT_IDLE_SECS:
                tail = termify(_tail_parts(output_parts, 2000))
                answer, why = _apt_prompt_answer(tail)
                note = ""
                if interactive:
                    # JANGAN menjawab dan jangan juga menulis apa pun: seperti
                    # di terminal, proses diam sampai admin mengetik baris
                    # berikutnya (kursor berkedip di UI yang menandakan).
                    pass
                elif answer and prompt_answers < 3:
                    try:
                        proc.stdin.write(answer.encode())
                        proc.stdin.flush()
                        prompt_answers += 1
                        note = f"\n[pantau] {why}\n"
                    except (OSError, ValueError):
                        note = ""
                elif not answer and not hint_shown and _looks_like_prompt(tail):
                    hint_shown = True
                    note = ("\n[pantau] Process paused waiting for input on an unrecognized prompt "
                            "and cannot proceed automatically.\n"
                            "         Resolve manually on this server:  sudo dpkg --configure -a\n"
                            "         then retry OS Update from the Dashboard.\n")
                if note:
                    output_parts.append(note)
                    raw_len += len(note)
                    last_activity = time.monotonic()
            if raw_len and (time.monotonic() - last_post >= 1.2):
                tail = termify(_tail_parts(output_parts, APT_PROGRESS_TAIL_CHARS))
                if tail:
                    http_json_request(cfg, f"/api/logs/{rid}/progress", "POST",
                                      {"chunk": tail, "replace": True})
                    last_post = time.monotonic()
            if raw_len > APT_AGENT_OUTPUT_MAX:
                excess = raw_len - APT_AGENT_OUTPUT_MAX
                while excess > 0 and output_parts:
                    part = output_parts[0]
                    if len(part) <= excess:
                        excess -= len(part)
                        output_parts.pop(0)
                    else:
                        output_parts[0] = part[excess:]
                        excess = 0
                raw_len = APT_AGENT_OUTPUT_MAX
                truncated = True
        if proc.returncode is None:
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                pass

    full = termify("".join(output_parts))
    if truncated and full:
        note = "[note: initial output truncated by agent due to size limit]\n\n"
        full = note + full.strip("\n") + "\n"
    elif full:
        full = full.strip("\n")

    live = full
    if truncated or raw_len > APT_PROGRESS_TAIL_CHARS:
        live = termify(_tail_parts(output_parts, APT_PROGRESS_TAIL_CHARS))
    if live:
        http_json_request(cfg, f"/api/logs/{rid}/progress", "POST",
                          {"chunk": live, "replace": True})

    # Hasil terminal (persis SSH): frame progress sudah "menimpa" via termify.

    global last_apt, _last_pkg_signature
    try:
        apt = collect_apt()
        last_apt = apt
        _last_pkg_signature = _get_pkg_state_signature()
    except Exception:
        apt = None

    partial = termify(_tail_parts(output_parts, 40000)).strip("\n")
    low_full = (full or "").lower()
    has_fetch_err = False
    fetch_err_reason = ""
    if kind == "APT_UPDATE":
        if "w: some index files failed to download" in low_full or "w: failed to fetch" in low_full or "failed to fetch" in low_full:
            has_fetch_err = True
            if "temporary failure resolving" in low_full or "could not resolve" in low_full or "no servers could be reached" in low_full:
                fetch_err_reason = "Failed to download repository index: DNS resolution error."
            elif "connection refused" in low_full or "could not connect" in low_full:
                fetch_err_reason = "Failed to download repository index: network connection refused / interrupted."
            else:
                fetch_err_reason = "Some or all repository index files failed to download (check repository URL/network)."

    if failed:
        result_ok = False
        err_desc = errmsg or "apt process execution failed"
        msg = json.dumps({
            "type": kind,
            "output": (full or partial)[-APT_AGENT_OUTPUT_MAX:],
            "apt": apt,
            "error": err_desc,
            "rc": 1,
        })
    elif proc is not None and proc.returncode != 0:
        # Jika apt update selesai membaca daftar paket meski ada repositori yang gagal diunduh (rc=100)
        if kind == "APT_UPDATE" and ("reading package lists" in low_full or has_fetch_err):
            result_ok = True
            msg = json.dumps({
                "type": kind,
                "output": full[-APT_AGENT_OUTPUT_MAX:],
                "apt": apt,
                "has_fetch_err": True,
                "fetch_err_reason": fetch_err_reason or "Some repository index files failed to download.",
                "warning": fetch_err_reason or "Some repository index files failed to download.",
                "rc": proc.returncode,
            })
        elif proc is not None and proc.returncode in (-15, 143) and ("restarting services" in low_full or "scanning processes" in low_full or (apt and apt.get("upgradable") == 0)):
            # Deteksi cerdas: paket telah selesai diinstal dan dikonfigurasi penuh,
            # namun needrestart/systemd me-restart service di akhir proses (SIGTERM)
            result_ok = True
            msg = json.dumps({
                "type": kind,
                "output": full[-APT_AGENT_OUTPUT_MAX:],
                "apt": apt,
                "warning": "Package update completed successfully. System services were refreshed by OS.",
                "rc": 0,
            })
        else:
            result_ok = False
            if "no new privileges" in low_full or "permission denied" in low_full or "a password is required" in low_full or proc.returncode in (126, 127):
                err_desc = _apt_sudo_denied_hint(full or f"rc={proc.returncode}")
            else:
                err_desc = f"apt process exited with failure code (rc={proc.returncode})"
            msg = json.dumps({
                "type": kind,
                "output": full[-APT_AGENT_OUTPUT_MAX:],
                "apt": apt,
                "error": err_desc,
                "rc": proc.returncode,
            })
    else:
        result_ok = True
        msg = json.dumps({
            "type": kind,
            "output": full[-APT_AGENT_OUTPUT_MAX:],
            "apt": apt,
            "has_fetch_err": has_fetch_err,
            "fetch_err_reason": fetch_err_reason,
            "warning": fetch_err_reason if has_fetch_err else None,
            "rc": proc.returncode if proc else 0,
        })

    result = {"status": "success" if result_ok else "failed", "result": msg}
    print(f"[APT] {kind} (rid={rid}) -> {result['status']} (result {len(msg)} byte)")
    http_json_request(cfg, f"/api/logs/{rid}/result", "POST", result)


# ---------------------------------------------------------------------------
# Terminal Bawaan: shell root interaktif (unit "SHELL")
# ---------------------------------------------------------------------------
_SHELL_LOCK = threading.Lock()
_SHELL_RIDS: set[int] = set()


def _shell_sudo_denied_hint(err: str) -> str:
    """Petunjuk bila wrapper pantau-shell belum terpasang/berhak di host klien."""
    low_err = (err or "").lower()
    if "no new privileges" in low_err:
        return (
            "[terminal tidak dapat dibuka] Konfigurasi systemd agen pada host/container ini "
            "mengaktifkan flag 'NoNewPrivileges' atau isolasi namespace, sehingga kernel menolak eskalasi sudo.\n"
            "Perbaiki (sebagai root di host ini):\n"
            "  sudo sed -i 's/^PrivateTmp=yes/PrivateTmp=no/' /etc/systemd/system/agent_pantau.service\n"
            "  sudo sed -i 's/^ProtectKernelTunables=yes/ProtectKernelTunables=no/' /etc/systemd/system/agent_pantau.service\n"
            "  sudo sed -i 's/^ProtectControlGroups=yes/ProtectControlGroups=no/' /etc/systemd/system/agent_pantau.service\n"
            "  sudo sed -i 's/^ProtectClock=yes/ProtectClock=no/' /etc/systemd/system/agent_pantau.service\n"
            "  echo 'NoNewPrivileges=no' | sudo tee -a /etc/systemd/system/agent_pantau.service\n"
            "  sudo systemctl daemon-reload && sudo systemctl restart agent_pantau.service\n"
            "Rincian teknis:\n" + (err or "")
        )
    return (
        "[terminal unavailable] sudo privilege for agent 'pantau' wrapper "
        "pantau-shell is not configured on this host.\n"
        "Fix (as root on this host):\n"
        "  cd <pantau-package-dir>/package && sudo bash install.sh\n"
        "(re-installs sudoers + pantau-shell wrapper; safe/idempotent.)\n"
        "Technical details:\n" + (err or "")
    )


def _stdin_writer_thread_polled(cfg: dict, rid: int, proc, poll_secs: float) -> None:
    """Terus ambil ketikan admin dari dashboard lalu tulis ke stdin proses.

    Berhenti saat proses selesai. Semua error ditelan supaya tidak mematikan
    shell; admin cukup mengetik ulang bila gagal terkirim.
    """
    while True:
        time.sleep(poll_secs)
        if proc.poll() is not None:
            return
        try:
            code, data = http_json_request(cfg, f"/api/logs/{rid}/input", "GET", timeout=10)
        except Exception:  # noqa: BLE001 - loop diagnostik, jangan matikan apa pun
            continue
        if code != 200 or not data.get("data"):
            continue
        text = data["data"]
        try:
            #bash di pty sudah menggema karakter yang diketik, jadi kita TIDAK
            # menulis baris tambahan ke output - persis seperti terminal SSH.
            proc.stdin.write(text.encode("utf-8", errors="replace"))
            proc.stdin.flush()
        except (OSError, ValueError):
            return


def _run_shell_inner(cfg: dict, rid: int) -> None:
    """Jalankan shell interaktif non-root (operator) dengan streaming live ke Dashboard.

    Berbeda dari alur apt, ini bukan proses sekali jalan: shell hidup sampai
    admin mengetik "exit", dashboard menutup jendelanya, atau timeout 8 jam.
    Semua ketikan admin diteruskan apa adanya ke stdin shell lewat pty.
    """
    ensure_pantau_operator_account()
    ensure_pantau_shell_updated()
    cmd = [PANTAU_SHELL_CMD] if IS_ROOT else ["/usr/bin/sudo", "-n", PANTAU_SHELL_CMD]
    output_parts: list[str] = []
    raw_len = 0
    truncated = False
    last_post = 0.0
    started = time.monotonic()
    last_activity = started
    closed = False

    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                stdin=subprocess.PIPE, start_new_session=True)
    except OSError as e:
        http_json_request(cfg, f"/api/logs/{rid}/result", "POST",
                          {"status": "failed",
                           "result": f"[failed to open shell: {e}]"})
        return

    # Admin yang mengetik; agen tidak pernah menyuntik perintah ke shell.
    threading.Thread(target=_stdin_writer_thread_polled,
                     args=(cfg, rid, proc, SHELL_IDLE_POLL_SECS),
                     name=f"shell-input-{rid}", daemon=True).start()

    try:
        while True:
            now = time.monotonic()
            if now - started > SHELL_TIMEOUT_SECS:
                closed = True
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                except (OSError, ProcessLookupError, PermissionError):
                    pass
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    except (OSError, ProcessLookupError, PermissionError):
                        pass
                break
            try:
                rdy = select.select([proc.stdout], [], [], 1.0)[0]
            except (OSError, ValueError):
                break
            if rdy:
                raw = proc.stdout.read1(8192)
                if raw:
                    # KEEP \r + warna SGR: pty shell menghasilkan keduanya, dan
                    # dashboard harus bisa merender terminal sungguhan.
                    text = _keep_sgr(raw.decode("utf-8", errors="replace"))
                    if text:
                        if "\x0c" in text or "\x1b[2J" in text or "\x1b[3J" in text:
                            output_parts = [text]
                            raw_len = len(text)
                        else:
                            output_parts.append(text)
                            raw_len += len(text)
                        last_activity = time.monotonic()
                elif proc.poll() is not None:
                    break
            # Kirim output segera setelah berubah supaya ketikan admin terasa
            # responsif (shell interaktif, bukan laporan berkala).
            if raw_len and (now - last_post) >= SHELL_POST_MIN_SECS:
                live = termify(_tail_parts(output_parts, SHELL_PROGRESS_TAIL_CHARS))
                if live:
                    http_json_request(cfg, f"/api/logs/{rid}/progress", "POST",
                                      {"chunk": live, "replace": True})
                    last_post = now
            if raw_len > SHELL_OUTPUT_MAX:
                excess = raw_len - SHELL_OUTPUT_MAX
                while excess > 0 and output_parts:
                    part = output_parts[0]
                    if len(part) <= excess:
                        excess -= len(part)
                        output_parts.pop(0)
                    else:
                        output_parts[0] = part[excess:]
                        excess = 0
                raw_len = SHELL_OUTPUT_MAX
                truncated = True
        if proc.returncode is None:
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                pass
    finally:
        with _SHELL_LOCK:
            _SHELL_RIDS.discard(rid)

    full = termify("".join(output_parts))
    if truncated and full:
        full = ("[note: initial output truncated by agent due to size limit]\n\n"
                + full.strip("\n") + "\n")
    elif full:
        full = full.strip("\n")

    live = termify(_tail_parts(output_parts, SHELL_PROGRESS_TAIL_CHARS))
    if live:
        http_json_request(cfg, f"/api/logs/{rid}/progress", "POST",
                          {"chunk": live, "replace": True})

    is_ok = True
    if closed:
        msg = (full + "\n\n[note: shell session closed automatically after "
                      "exceeding 8-hour limit]").strip("\n")
    elif proc.returncode not in (0, None):
        is_ok = False
        msg = _shell_sudo_denied_hint(full or f"shell exited rc={proc.returncode}")
    else:
        msg = full or "[shell closed with no output]"

    print(f"[SHELL] rid={rid} selesai rc={proc.returncode} ({len(msg)} byte)")
    http_json_request(cfg, f"/api/logs/{rid}/result", "POST",
                      {"status": "success" if is_ok else "failed", "result": msg})


def _run_shell_in_thread(cfg: dict, rid: int) -> None:
    """Pemicu thread shell; menolak dua sesi shell pada satu server."""
    with _SHELL_LOCK:
        if _SHELL_RIDS:
            http_json_request(cfg, f"/api/logs/{rid}/result", "POST",
                              {"status": "failed",
                               "result": "Another shell session is still open on this server."})
            return
        _SHELL_RIDS.add(rid)
    try:
        _run_shell_inner(cfg, rid)
    finally:
        with _SHELL_LOCK:
            _SHELL_RIDS.discard(rid)


def fetch_log_lines(unit: str, lines: int) -> str:
    """Ambil baris log layanan secara dinamis dan agnostik."""
    if not unit:
        return "[Log target not specified]"

    # 1. Jika unit adalah path berkas fisik absolut langsung
    if unit.startswith("/") and os.path.isfile(unit):
        return _tail_file(unit, lines)

    u_upper = unit.upper()

    # 2. Log Keamanan & Sistem Universal
    if u_upper == "AUTH":
        cand = AUTH_FILE if os.path.isfile(AUTH_FILE) else ("/var/log/secure" if os.path.isfile("/var/log/secure") else "")
        if cand:
            return _tail_file(cand, lines)
        res = _run_cmd(
            ["journalctl", "-u", "ssh", "-u", "sshd", "-u", "sudo", "-u", "systemd-logind",
             "-n", str(lines), "--no-pager", "-o", "short-iso"],
            timeout=30,
        )
        return (res.stdout.rstrip() if res else "") or "[Authentication log not found]"

    if u_upper == "SYSLOG":
        if os.path.isfile(SYSLOG_FILE):
            return _tail_file(SYSLOG_FILE, lines)
        res = _run_cmd(["journalctl", "-n", str(lines), "--no-pager", "-o", "short-iso"], timeout=30)
        return (res.stdout.rstrip() if res else "") or f"[File {SYSLOG_FILE} not found]"

    if u_upper in ("DPKG", "PKG_LOGS", "DPKG_LOG"):
        for cand in ("/var/log/dpkg.log", "/var/log/apt/history.log", "/var/log/dnf.log", "/var/log/yum.log", "/var/log/pacman.log"):
            if os.path.isfile(cand):
                return _tail_file(cand, lines)
        return "[System package history log file not found on this host]"

    if u_upper in ("SYSTEM_ERRORS", "JOURNAL_ERRORS"):
        res = _run_cmd(["journalctl", "-p", "3", "-n", str(lines), "-r", "--no-pager", "-o", "short-iso"], timeout=20)
        return (res.stdout.rstrip() if res else "") or "[No critical system error entries found]"

    # 3. Pencarian Berkas Log dari Katalog Penemuan Dinamis
    for log_item in collect_available_logs():
        if log_item["id"].upper() == u_upper:
            log_path = log_item.get("desc", "")
            if log_path and os.path.isfile(log_path):
                return _tail_file(log_path, lines)

    # 4. Fallback Agnostik: Runtime Systemd Unit Journal
    unit_clean = unit[:-8] if unit.endswith(".service") else unit
    res = _run_cmd(
        ["journalctl", "-u", unit_clean, "-u", f"{unit_clean}.service", "-n", str(lines), "--no-pager", "-o", "short-iso"],
        timeout=30,
    )
    out = (res.stdout.rstrip() if res else "")
    if out and out.strip() != "-- No entries --":
        return out

    # 4a. Fallback Proses Journalctl (_COMM) jika unit systemd menggunakan nama proses berbeda
    res_comm = _run_cmd(
        ["journalctl", f"_COMM={unit_clean}", "-n", str(lines), "--no-pager", "-o", "short-iso"],
        timeout=30,
    )
    out_comm = (res_comm.stdout.rstrip() if res_comm else "")
    if out_comm and out_comm.strip() != "-- No entries --":
        return out_comm

    # 4b. Fallback Variasi Nama Unit / Alias Layanan Umum
    variants = []
    if unit_clean.endswith("d") and len(unit_clean) > 2:
        variants.append(unit_clean[:-1])
    else:
        variants.append(unit_clean + "d")
    if unit_clean.lower() in ("mysql", "mysqld"):
        variants.extend(["mariadb", "mariadbd"])
    elif unit_clean.lower() in ("mariadb", "mariadbd"):
        variants.extend(["mysql", "mysqld"])
    elif unit_clean.lower() in ("apache", "apache2"):
        variants.extend(["httpd", "apache2"])
    elif unit_clean.lower() == "httpd":
        variants.extend(["apache2", "apache"])

    for v in variants:
        res_v = _run_cmd(
            ["journalctl", "-u", v, "-u", f"{v}.service", "-n", str(lines), "--no-pager", "-o", "short-iso"],
            timeout=20,
        )
        out_v = (res_v.stdout.rstrip() if res_v else "")
        if out_v and out_v.strip() != "-- No entries --":
            return out_v

    # 4c. Fallback Berkas Log di /var/log jika ada kecocokan nama direktori atau file
    if os.path.isdir("/var/log"):
        for cand_dir in (f"/var/log/{unit_clean}", "/var/log"):
            if os.path.isdir(cand_dir):
                for fname in (f"{unit_clean}.log", "error.log", "access.log"):
                    cand_path = os.path.join(cand_dir, fname)
                    if os.path.isfile(cand_path):
                        return _tail_file(cand_path, lines)

    if out:
        return out
    msg = (res.stderr or "").strip() if res else ""
    return msg or f"[Logs for {unit} not found on this host]"


IGNORED_SHELL_BASE_COMMANDS = {
    "cd",
    "ls", "ll", "la", "l", "dir", "vdir",
    "pwd",
    "clear", "cls", "reset",
    "exit", "xit", "logout",
    "history",
    "true", "false",
}


def is_ignorable_shell_cmd(cmd: str) -> bool:
    """Menentukan apakah baris perintah shell adalah perintah navigasi/noise non-esensial."""
    if not cmd:
        return True
    s = cmd.strip()
    if not s:
        return True
    if ">" in s:
        return False
    sub_cmds = re.split(r"&&|\|\||[;|]", s)
    for sub in sub_cmds:
        sub = sub.strip()
        if not sub:
            continue
        tokens = sub.split()
        idx = 0
        while idx < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=.*", tokens[idx]):
            idx += 1
        if idx >= len(tokens):
            continue
        token = tokens[idx].strip().lstrip("\\")
        base = os.path.basename(token)
        if base not in IGNORED_SHELL_BASE_COMMANDS:
            return False
    return True


