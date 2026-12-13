def collect_user_logins(max_events: int = 100, target_user: str | None = None) -> list:
    """Mengumpulkan riwayat login dan eksekusi sudo untuk audit NOC & aktivitas pengguna.

    Mendukung penuh distribusi Linux modern tanpa rsyslog (Ubuntu 24.04 LTS Noble,
    Debian 12, RHEL 9) maupun sistem tradisional berbasis /var/log/auth.log atau secure.
    Secara tegas membedakan 'aktif' (masih login) vs 'selesai' (sudah logout/selesai).
    """
    try:
        time.tzset()
    except Exception:
        pass
    events: list[dict] = []
    seen_sessions: set[tuple] = set()
    seen_sudo: set[tuple] = set()
    seen_auth: set[tuple] = set()

    # 1. Prioritas Sesi Aktif Real-Time (who)
    # Dipetakan per (user, tty) agar tidak pernah terjadi duplikasi sesi aktif
    active_by_key: dict[tuple[str, str], dict] = {}
    try:
        active_sessions = _parse_who()
        for s in active_sessions:
            u = s.get("user", "")
            if not u or u == "pantau":
                continue
            if target_user and u != target_user:
                continue
            src = s.get("from") or "(lokal)"
            tty = s.get("tty", "ssh")
            t_raw = s.get("time", "")
            t = t_raw
            if t_raw:
                try:
                    dt = datetime.strptime(t_raw, "%Y-%m-%d %H:%M")
                    t = dt.strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    try:
                        cur_yr = datetime.now().year
                        dt = datetime.strptime(f"{cur_yr} {t_raw}", "%Y %b %d %H:%M")
                        t = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except Exception:
                        pass
            pid = s.get("pid", "")
            idle = s.get("idle", "")
            now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            active_by_key[(u, tty)] = {
                "ts": now_ts,
                "user": u,
                "type": "aktif",
                "from": src,
                "tty": tty,
                "pid": pid,
                "idle": idle,
                "login_time": t,
                "pwd": "",
                "method": f"{tty} (Sesi Aktif)",
                "active": True,
            }
            # Catat entri pendamping Sesi Login untuk sesi aktif ini pada waktu login t
            sess_login_key = (u, tty, t, "login")
            if sess_login_key not in seen_sessions:
                seen_sessions.add(sess_login_key)
                events.append({
                    "ts": t,
                    "user": u,
                    "type": "login",
                    "from": src,
                    "tty": tty,
                    "login_time": t,
                    "pwd": "",
                    "method": f"{tty} (Login)",
                    "active": False,
                })
        # Deteksi proses foreground aktif pada terminal sesi pengguna
        try:
            ps_cmd = ["ps", "-u", target_user, "-o", "tty,stat,args", "--no-headers"] if target_user else ["ps", "-eo", "user,tty,stat,args", "--no-headers"]
            ps_res = _run_cmd(ps_cmd, timeout=3)
            if ps_res and ps_res.stdout:
                for pline in ps_res.stdout.splitlines():
                    pparts = pline.split(None, 2 if target_user else 3)
                    if target_user and len(pparts) == 3:
                        ptty, pstat, pargs = pparts
                        puser = target_user
                    elif not target_user and len(pparts) == 4:
                        puser, ptty, pstat, pargs = pparts
                    else:
                        continue
                    pbase = pargs.split()[0].split("/")[-1].lstrip("-") if pargs else ""
                    ignored_fg = (
                        "bash", "sh", "zsh", "su", "sshd", "ps", "logger",
                        "agetty", "getty", "login", "systemd", "init"
                    )
                    if (
                        "+" in pstat
                        and ptty != "?"
                        and pbase not in ignored_fg
                        and not any(pargs.startswith(x) for x in ("-bash", "bash", "sshd", "-sh", "sh", "zsh", "su", "-su", "ps ", "logger ", "agetty", "getty", "login"))
                    ):
                        clean_tty = ptty if ptty.startswith("pts/") else f"pts/{ptty}"
                        for (u, t), act_dict in active_by_key.items():
                            if u == puser and (t == ptty or t == clean_tty or clean_tty.endswith(t) or t.endswith(ptty)):
                                act_dict["active_cmd"] = pargs
                        if not is_ignorable_shell_cmd(pargs):
                            now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            fg_key = (puser, clean_tty, pargs, "shell_aktif")
                            if fg_key not in seen_sudo:
                                seen_sudo.add(fg_key)
                                events.append({
                                    "ts": now_ts,
                                    "user": puser,
                                    "type": "shell",
                                    "from": "(local)",
                                    "tty": clean_tty,
                                    "pwd": "—",
                                    "target_user": puser,
                                    "alert": "Active Session",
                                    "method": pargs,
                                    "active": True,
                                })
        except Exception:
            pass
    except Exception:
        pass

    # 2. Riwayat Sesi dari Database Akuntansi Login Linux (last -F)
    try:
        cmd_last = ["last", "-n", "80", "-F"]
        if target_user:
            cmd_last.append(target_user)
        res_last = _run_cmd(cmd_last, timeout=5)
        if res_last and res_last.stdout:
            for line in res_last.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 8 and parts[0] not in ("reboot", "wtmp"):
                    u = parts[0]
                    if u == "pantau":
                        continue
                    if target_user and u != target_user:
                        continue
                    tty = parts[1]
                    src = parts[2]
                    raw_time = " ".join(parts[3:8])
                    status = " ".join(parts[8:])
                    try:
                        dt = datetime.strptime(raw_time, "%a %b %d %H:%M:%S %Y")
                        ts_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except Exception:
                        ts_str = raw_time
                    is_active = "still logged in" in status
                    from_clean = src if (src and src != ":0" and not src.startswith(":")) else "(lokal)"

                    if is_active:
                        # Konsolidasi: bila sesi ini ada di active_by_key (who), perkaya dengan login_time detik presisi
                        if (u, tty) in active_by_key:
                            active_by_key[(u, tty)]["login_time"] = ts_str
                            for ev in events:
                                if ev.get("type") == "login" and ev.get("user") == u and ev.get("tty") == tty and str(ev.get("login_time", ""))[:16] == ts_str[:16]:
                                    ev["ts"] = ts_str
                                    ev["login_time"] = ts_str
                            if from_clean != "(lokal)" and active_by_key[(u, tty)]["from"] == "(lokal)":
                                active_by_key[(u, tty)]["from"] = from_clean
                        # Bila tidak terdaftar di who, merupakan entri wtmp usang/hang (abaikan agar tidak menduplikasi sesi aktif)
                        continue

                    logout_time = ""
                    dur_str = ""
                    m_dur = re.search(r"-\s+([A-Za-z]+\s+[A-Za-z]+\s+\d+\s+\d+:\d+:\d+\s+\d+)\s+\((.+?)\)", status)
                    if m_dur:
                        raw_end, dur_val = m_dur.groups()
                        dur_str = dur_val
                        try:
                            end_dt = datetime.strptime(raw_end, "%a %b %d %H:%M:%S %Y")
                            logout_time = end_dt.strftime("%Y-%m-%d %H:%M:%S")
                        except Exception:
                            logout_time = raw_end

                    logout_ts = logout_time if logout_time else ts_str

                    # 1. Sesi Selesai (Logout event) dengan timestamp logout_ts
                    sess_key = (u, tty, logout_ts, "selesai")
                    if sess_key not in seen_sessions:
                        seen_sessions.add(sess_key)
                        events.append({
                            "ts": logout_ts,
                            "user": u,
                            "type": "selesai",
                            "from": from_clean,
                            "tty": tty,
                            "duration": dur_str,
                            "login_time": ts_str,
                            "logout_time": logout_time,
                            "pwd": "",
                            "method": f"{tty} (Selesai)",
                            "active": False,
                        })

                    # 2. Sesi Login (Login start event) dengan timestamp awal ts_str
                    login_key = (u, tty, ts_str, "login")
                    if login_key not in seen_sessions:
                        seen_sessions.add(login_key)
                        events.append({
                            "ts": ts_str,
                            "user": u,
                            "type": "login",
                            "from": from_clean,
                            "tty": tty,
                            "duration": dur_str,
                            "login_time": ts_str,
                            "logout_time": logout_time,
                            "pwd": "",
                            "method": f"{tty} (Login)",
                            "active": False,
                        })
    except Exception:
        pass

    # Masukkan seluruh sesi aktif yang sudah terkonsolidasi murni (tanpa duplikasi)
    for act_ev in active_by_key.values():
        events.append(act_ev)

    # 3. Kueri Khusus Sudo via Journalctl (Bebas dari polusi otomatis agen pantau)
    sudo_handled_by_section_3 = False
    if target_user:
        try:
            import pwd
            target_uid = pwd.getpwnam(target_user).pw_uid
            cmd_sudo = ["journalctl", "-q", "-o", "short-iso", "_COMM=sudo", f"_UID={target_uid}", "-n", "150", "--no-pager"]
            res_sudo = _run_cmd(cmd_sudo, timeout=6)
            if res_sudo and res_sudo.stdout:
                sudo_handled_by_section_3 = True
                p_sudo = re.compile(
                    r"sudo(?:\[\d+\])?:\s+(?P<user>[\w.-]+)\s*:\s+"
                    r"(?:(?P<alert>(?:\d+\s+incorrect\s+password\s+attempt|user\s+NOT\s+in\s+sudoers|[\w\s]+error|[\w\s]+failure|conversation\s+failed)[^;]*);\s*)?"
                    r"(?:TTY=(?P<tty>\S+)\s*;\s*)?"
                    r"(?:PWD=(?P<pwd>\S+)\s*;\s*)?"
                    r"(?:USER=(?P<target>\S+)\s*;\s*)?"
                    r"(?:COMMAND=(?P<cmd>.+))?$"
                )
                p_pam_sudo = re.compile(
                    r"pam_unix\(sudo(?::auth)?\):\s+authentication failure;\s*(?P<extra>.*)$"
                )
                for line in res_sudo.stdout.splitlines():
                    ts = line[:19].replace("T", " ") if len(line) >= 19 else ""
                    # 1. Tangkap kegagalan autentikasi PAM per percobaan password salah (Sorry, try again)
                    m_pam = p_pam_sudo.search(line)
                    if m_pam:
                        extra = m_pam.group("extra") or ""
                        m_tty = re.search(r"\btty=(?:/dev/)?(\S+)", extra)
                        tty = m_tty.group(1) if m_tty else "(lokal)"
                        m_u = re.search(r"\buser=([\w.-]+)", extra)
                        u = m_u.group(1) if m_u else target_user
                        m_pwd = re.search(r"\bpwd=(\S+)", extra)
                        pwd_val = m_pwd.group(1) if m_pwd else "—"
                        fail_key = (u, ts, tty, "sudo_gagal", line[-35:])
                        if fail_key not in seen_sudo:
                            seen_sudo.add(fail_key)
                            events.append({
                                "ts": ts,
                                "user": u,
                                "type": "sudo_gagal",
                                "from": "(local)",
                                "tty": tty,
                                "pwd": pwd_val,
                                "target_user": "root",
                                "alert": "Incorrect Password",
                                "method": "Authentication Attempt Rejected",
                            })
                        continue

                    # 2. Tangkap eksekusi perintah sudo atau alert sudo terminal
                    m = p_sudo.search(line)
                    if m:
                        tty = m.group("tty") or "(local)"
                        pwd_val = m.group("pwd") or ""
                        target_val = m.group("target") or "root"
                        cmd_val = (m.group("cmd") or "").strip() or "Sudo Authentication Failed"
                        alert_raw = (m.group("alert") or "").strip().rstrip(";")
                        is_failed = bool(alert_raw and ("incorrect" in alert_raw.lower() or "not in sudoers" in alert_raw.lower() or "failure" in alert_raw.lower() or "failed" in alert_raw.lower()))
                        ev_type = "sudo_gagal" if is_failed else "sudo"
                        clean_alert = alert_raw
                        if is_failed:
                            if "not in sudoers" in alert_raw.lower():
                                clean_alert = "User Not Authorized for Sudo"
                            elif "incorrect" in alert_raw.lower():
                                clean_alert = "Incorrect Password"
                            elif "conversation" in alert_raw.lower():
                                clean_alert = "Prompt Session Cancelled"
                            else:
                                clean_alert = "Incorrect Password"
                        sudo_key = (target_user, ts, tty, cmd_val, ev_type)
                        if sudo_key not in seen_sudo:
                            seen_sudo.add(sudo_key)
                            events.append({
                                "ts": ts,
                                "user": target_user,
                                "type": ev_type,
                                "from": "(local)",
                                "tty": tty,
                                "pwd": pwd_val,
                                "target_user": target_val,
                                "alert": clean_alert if is_failed else (alert_raw if alert_raw else ""),
                                "method": cmd_val,
                            })
        except Exception:
            pass

    # 4. Kueri Otorisasi Administratif Polkit (Perintah sistem tanpa sudo, e.g. systemctl)
    try:
        polkit_action_map = {
            "org.freedesktop.systemd1.manage-units": "systemctl (Service Unit Control)",
            "org.freedesktop.systemd1.manage-unit-files": "systemctl (Unit File Configuration)",
            "org.freedesktop.systemd1.reload-daemon": "systemctl daemon-reload",
            "org.freedesktop.login1.reboot": "systemctl reboot",
            "org.freedesktop.login1.reboot-multiple-sessions": "systemctl reboot",
            "org.freedesktop.login1.power-off": "systemctl poweroff",
            "org.freedesktop.login1.power-off-multiple-sessions": "systemctl poweroff",
            "org.freedesktop.timedate1.set-time": "timedatectl set-time",
            "org.freedesktop.timedate1.set-timezone": "timedatectl set-timezone",
            "org.freedesktop.hostname1.set-static-hostname": "hostnamectl set-hostname",
            "org.freedesktop.networkd.modify": "networkctl modify",
            "org.freedesktop.NetworkManager.settings.modify.system": "nmcli connection modify",
            "org.freedesktop.packagekit.system-sources-refresh": "packagekit refresh",
            "org.freedesktop.packagekit.package-install": "packagekit install",
        }
        p_polkit = re.compile(
            r"(?:Operator of \S+ (?P<fail>FAILED to authenticate to gain(?: ONE-SHOT)? authorization)|"
            r"Operator of \S+ (?P<succ>successfully authenticated as unix-user:(?P<auth_user>[\w.-]+) to gain(?: ONE-SHOT)? authorization)|"
            r"Operator of \S+ (?P<grant>gained authorization)) "
            r"for action (?P<action>[\w.-]+)"
            r"(?:.*?owned by unix-user:(?P<owner_user>[\w.-]+))?"
        )
        res_polkit = _run_cmd(["journalctl", "-q", "-o", "short-iso", "-u", "polkit.service", "-n", "100", "--no-pager"], timeout=5)
        if not res_polkit or not res_polkit.stdout:
            res_polkit = _run_cmd(["journalctl", "-q", "-o", "short-iso", "_COMM=polkitd", "-n", "100", "--no-pager"], timeout=5)
        if res_polkit and res_polkit.stdout:
            for line in res_polkit.stdout.splitlines():
                m_pk = p_polkit.search(line)
                if m_pk:
                    ts = line[:19].replace("T", " ") if len(line) >= 19 else ""
                    g = m_pk.groupdict()
                    u = g.get("owner_user") or g.get("auth_user") or ""
                    if not u or u == "pantau":
                        continue
                    if target_user and u != target_user and not u.endswith(" " + target_user):
                        continue
                    is_fail = bool(g.get("fail"))
                    action = g.get("action") or ""
                    cmd_label = polkit_action_map.get(action, action.split(".")[-1])
                    ev_type = "polkit_gagal" if is_fail else "polkit"
                    alert_msg = "Authorization Denied / Cancelled" if is_fail else ""
                    pk_key = (u, ts, action, ev_type)
                    if pk_key not in seen_sudo:
                        seen_sudo.add(pk_key)
                        events.append({
                            "ts": ts,
                            "user": u,
                            "type": ev_type,
                            "from": "(lokal)",
                            "tty": "—",
                            "pwd": "—",
                            "target_user": "root",
                            "alert": alert_msg,
                            "raw_action": action,
                            "method": cmd_label,
                        })
    except Exception:
        pass

    # 5. Log Otentikasi Terperinci (auth.log, secure, atau systemd journalctl)
    patterns = [
        ("login", re.compile(
            r"Accepted (?P<method>password|publickey|keyboard-interactive|gssapi-with-mic) "
            r"for (?:invalid user )?(?P<user>[\w.-]+) from (?P<from>[\da-fA-F:.]+)")),
        ("gagal", re.compile(
            r"Failed password for (?:invalid user )?(?P<user>[\w.-]+) from (?P<from>[\da-fA-F:.]+)")),
        ("gagal", re.compile(
            r"Invalid user (?P<user>[\w.-]+) from (?P<from>[\da-fA-F:.]+)")),
        ("gagal", re.compile(
            r"Maximum authentication attempts exceeded for (?:invalid user )?"
            r"(?P<user>[\w.-]+) from (?P<from>[\da-fA-F:.]+)")),
    ]
    # Hanya sertakan pola regex sudo jika kueri journalctl khusus sudo (Langkah 3) tidak dijalankan
    if not sudo_handled_by_section_3:
        patterns.append(("sudo", re.compile(
            r"sudo(?:\[\d+\])?:\s+(?P<user>[\w.-]+)\s*:\s+(?:TTY=(?P<tty>\S+)\s*;\s*)?.+?USER=\S+\s*;\s*"
            r"COMMAND=(?P<cmd>.+)$")))

    data = ""
    for auth_path in (AUTH_FILE, "/var/log/secure"):
        if os.path.isfile(auth_path):
            try:
                with open(auth_path, "rb") as f:
                    f.seek(0, 2)
                    size = f.tell()
                    chunk = min(size, 8 * 1024 * 1024)
                    f.seek(size - chunk)
                    data = f.read().decode("utf-8", errors="replace")
                if data:
                    break
            except OSError:
                pass

    if not data:
        # Fallback journalctl untuk host tanpa file auth fisik
        res_j = _run_cmd(
            ["journalctl", "-q", "-o", "short-iso",
             "_SYSTEMD_UNIT=ssh.service", "+",
             "_SYSTEMD_UNIT=sshd.service", "+",
             "_SYSTEMD_UNIT=systemd-logind.service",
             "-n", "200", "--no-pager"],
            timeout=10,
        )
        if res_j and res_j.stdout:
            data = res_j.stdout

    if data:
        for line in data.splitlines():
            ts = line[:19].replace("T", " ") if len(line) >= 19 else ""
            for kind, regex in patterns:
                m = regex.search(line)
                if not m:
                    continue
                g = m.groupdict()
                user = g.get("user", "?")
                if user == "pantau":          # aktivitas agen sendiri = noise
                    break
                if target_user and user != target_user and not user.endswith(" " + target_user):
                    break
                if "invalid user" in line and kind == "gagal":
                    user = "(invalid) " + user
                if kind == "sudo":
                    src = "(lokal)"
                    tty_val = g.get("tty") or "(lokal)"
                    method = (g.get("cmd") or "").strip()
                    sudo_key = (user, ts, tty_val, method)
                    if sudo_key in seen_sudo:
                        break
                    seen_sudo.add(sudo_key)
                else:
                    src = g.get("from") or "(lokal)"
                    tty_val = ""
                    auth_m = g.get("method")
                    if auth_m:
                        method = f"ssh ({auth_m})"
                    else:
                        method = "ssh" if kind != "sesi" else "console"
                auth_key = (user, ts[:16], src, kind)
                if auth_key not in seen_auth:
                    seen_auth.add(auth_key)
                    enriched = False
                    if kind == "login":
                        for ev in events:
                            if ev.get("type") == "login" and ev.get("user") == user and str(ev.get("ts", ""))[:16] == ts[:16]:
                                if src != "(lokal)" and (not ev.get("from") or ev.get("from") == "(lokal)"):
                                    ev["from"] = src
                                if "ssh (" in method:
                                    ev["method"] = method
                                enriched = True
                                break
                    if not enriched:
                        events.append({"ts": ts, "user": user, "type": kind, "from": src, "tty": tty_val, "method": method})
                break

    # 6. Riwayat Perintah Shell Non-Sudo (Pengguna Umum & Sudoers tanpa awalan sudo)
    if target_user:
        # 6a. Prioritas Utama: Audit Real-Time Perintah Shell via Journalctl (pantau-shell)
        try:
            cmd_sh = ["journalctl", "-q", "-o", "short-iso", "-t", "pantau-shell", "_UID=0", "-n", "300", "--no-pager"]
            res_sh = _run_cmd(cmd_sh, timeout=6)
            if res_sh and res_sh.stdout:
                p_sh = re.compile(
                    r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})\S*\s+\S+\s+pantau-shell(?:\[\d+\])?:\s+"
                    r"\[USER=(?P<user>[^\]]+)\]\s+"
                    r"\[PWD=(?P<pwd>[^\]]+)\]\s+"
                    r"\[TTY=(?P<tty>[^\]]+)\]\s+"
                    r"CMD:\s+(?P<cmd>.+)$"
                )
                for line in res_sh.stdout.splitlines():
                    m = p_sh.match(line.strip())
                    if not m:
                        continue
                    u = m.group("user").strip()
                    if target_user and u != target_user:
                        continue
                    cmd_val = (m.group("cmd") or "").strip()
                    if not cmd_val or is_ignorable_shell_cmd(cmd_val):
                        continue
                    # Hindari duplikasi jika perintah diawali sudo dan sudah ada di audit sudo
                    if cmd_val.startswith("sudo ") or cmd_val.startswith("sudo\t"):
                        cmd_core = cmd_val[5:].strip()
                        if any(cmd_core in s[3] or s[3] in cmd_core for s in seen_sudo if len(s) >= 4):
                            continue
                    ts_iso = m.group(1).replace("T", " ")
                    pwd_val = m.group("pwd").strip()
                    tty_val = m.group("tty").strip()
                    sh_key = (u, ts_iso, cmd_val, "shell")
                    if sh_key not in seen_sudo:
                        seen_sudo.add(sh_key)
                        events.append({
                            "ts": ts_iso,
                            "user": u,
                            "type": "shell",
                            "from": "(lokal)",
                            "tty": tty_val,
                            "pwd": pwd_val,
                            "target_user": u,
                            "alert": "",
                            "method": cmd_val,
                        })
                    # Sinkronisasi event siklus hidup sesi Web Terminal
                    if cmd_val == "[Sesi Web Terminal Dibuka]":
                        open_key = (u, ts_iso, tty_val, "login")
                        if open_key not in seen_sessions:
                            seen_sessions.add(open_key)
                            events.append({
                                "ts": ts_iso,
                                "user": u,
                                "type": "login",
                                "from": "Web Terminal",
                                "tty": tty_val,
                                "login_time": ts_iso,
                                "pwd": pwd_val,
                                "target_user": u,
                                "alert": "",
                                "method": f"{tty_val} (Web Terminal)",
                                "active": False,
                            })
                    elif cmd_val.startswith("[Sesi Web Terminal Ditutup"):
                        close_key = (u, ts_iso, tty_val, "selesai")
                        if close_key not in seen_sessions:
                            seen_sessions.add(close_key)
                            events.append({
                                "ts": ts_iso,
                                "user": u,
                                "type": "selesai",
                                "from": "Web Terminal",
                                "tty": tty_val,
                                "logout_time": ts_iso,
                                "pwd": pwd_val,
                                "target_user": u,
                                "alert": "",
                                "method": f"{tty_val} (Web Terminal)",
                                "active": False,
                            })
        except Exception:
            pass

        # 6b. Riwayat Cadangan dari Berkas Riwayat Shell (.bash_history, dll)
        try:
            hist_list = _collect_user_history(target_user, max_lines=250)
            for h in hist_list:
                cmd_raw = (h.get("cmd") or "").strip()
                if not cmd_raw:
                    continue
                ts_hist = h.get("ts") or ""
                # Abaikan riwayat tanpa stempel waktu epoch sah agar tidak menginjeksi perintah usang ke sesi aktif terkini
                if not ts_hist:
                    continue
                # Eliminasi noise navigasi & terminal bawaan non-esensial (cd, ls, clear, exit, dll)
                if is_ignorable_shell_cmd(cmd_raw):
                    continue
                # Jangan duplikasi bila perintah diawali sudo dan sudah ada di audit sudo
                if cmd_raw.startswith("sudo ") or cmd_raw.startswith("sudo\t"):
                    cmd_core = cmd_raw[5:].strip()
                    if any(cmd_core in s[3] or s[3] in cmd_core for s in seen_sudo if len(s) >= 4):
                        continue
                # Jika sudah ada entri dengan perintah yang sama tercatat di seen_sudo baru-baru ini, hindari duplikasi
                if any(cmd_raw == s[2] for s in seen_sudo if len(s) >= 4 and s[3] == "shell"):
                    continue
                sh_key = (target_user, ts_hist, cmd_raw, "shell")
                if sh_key not in seen_sudo:
                    seen_sudo.add(sh_key)
                    events.append({
                        "ts": ts_hist,
                        "user": target_user,
                        "type": "shell",
                        "from": "(lokal)",
                        "tty": "—",
                        "pwd": "—",
                        "target_user": target_user,
                        "alert": "",
                        "method": cmd_raw,
                    })
        except Exception:
            pass

    # 7. Deteksi Proses Layanan & Daemon Latar Belakang (Akun Reguler & Sistem)
    if target_user:
        try:
            ps_u_cmd = ["ps", "-u", target_user, "-o", "pid,lstart,stat,time,command", "--no-headers"]
            res_u = _run_cmd(ps_u_cmd, timeout=4)
            if res_u and res_u.stdout:
                seen_pids = set()
                for pline in res_u.stdout.splitlines():
                    pparts = pline.split(None, 8)
                    if len(pparts) < 9:
                        continue
                    pid_str, dow, mon, day, tm, yr, stat_str, cputime, cmd_str = pparts
                    if pid_str in seen_pids:
                        continue
                    seen_pids.add(pid_str)
                    cmd_clean = cmd_str.strip()
                    if not cmd_clean:
                        continue
                    if "agent_pantau" in cmd_clean and target_user != "root":
                        continue
                    try:
                        dt_proc = datetime.strptime(f"{dow} {mon} {day} {tm} {yr}", "%a %b %d %H:%M:%S %Y")
                        proc_ts = dt_proc.strftime("%Y-%m-%d %H:%M:%S")
                    except Exception:
                        proc_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    cwd_path = "—"
                    try:
                        cwd_path = os.readlink(f"/proc/{pid_str}/cwd")
                    except Exception:
                        pass

                    proc_key = (target_user, pid_str, "proses")
                    if proc_key not in seen_sudo:
                        seen_sudo.add(proc_key)
                        events.append({
                            "ts": proc_ts,
                            "user": target_user,
                            "type": "proses",
                            "from": "(process)",
                            "tty": f"PID {pid_str}",
                            "pwd": cwd_path,
                            "target_user": target_user,
                            "alert": f"Active Service Process ({stat_str})",
                            "method": cmd_clean,
                            "active": True,
                        })
        except Exception:
            pass

        # 8. Deteksi Tugas Terjadwal (Cron) Milik Pengguna
        try:
            cron_data = collect_cron_jobs()
            for c_item in cron_data.get("jobs", []):
                if c_item.get("user") == target_user:
                    cmd_c = (c_item.get("command") or "").strip()
                    if not cmd_c:
                        continue
                    sched_c = c_item.get("schedule") or "terjadwal"
                    ident_c = c_item.get("ident") or "cron"
                    now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    cron_key = (target_user, sched_c, cmd_c, "cron")
                    if cron_key not in seen_sudo:
                        seen_sudo.add(cron_key)
                        events.append({
                            "ts": now_ts,
                            "user": target_user,
                            "type": "cron",
                            "from": f"({ident_c})",
                            "tty": "cron",
                            "pwd": "~",
                            "target_user": target_user,
                            "alert": f"Jadwal: {sched_c}",
                            "method": cmd_c,
                            "active": True,
                        })
        except Exception:
            pass

        # 9. Log Jurnal Sistem Terkait UID Pengguna
        try:
            import pwd
            pw_entry = pwd.getpwnam(target_user)
            uid_val = pw_entry.pw_uid
            cmd_j = ["journalctl", "-q", "-o", "short-iso", f"_UID={uid_val}", "-n", "30", "--no-pager"]
            res_j = _run_cmd(cmd_j, timeout=5)
            if res_j and res_j.stdout:
                p_jline = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})[^\s]*\s+\S+\s+(?:([^:\[]+)(?:\[\d+\])?:)?\s*(.*)$")
                for jline in res_j.stdout.splitlines():
                    jline = jline.strip()
                    if not jline:
                        continue
                    m_j = p_jline.match(jline)
                    if not m_j:
                        continue
                    j_ts_raw, j_ident_raw, j_msg_raw = m_j.groups()
                    j_ts = j_ts_raw.replace("T", " ")
                    j_ident = (j_ident_raw or "sistem").strip()
                    j_msg = (j_msg_raw or "").strip()
                    if not j_msg:
                        continue
                    if "agent_pantau" in j_msg:
                        continue
                    j_key = (target_user, j_ts, j_msg[:40], "sistem")
                    if j_key not in seen_sudo:
                        seen_sudo.add(j_key)
                        events.append({
                            "ts": j_ts,
                            "user": target_user,
                            "type": "sistem",
                            "from": f"({j_ident})",
                            "tty": "jurnal",
                            "pwd": "—",
                            "target_user": target_user,
                            "alert": f"Log Sistem ({j_ident})",
                            "method": j_msg,
                            "active": False,
                        })
        except Exception:
            pass

    # Sinkronisasi timestamp sesi aktif agar konsisten dan tidak tertinggal di bawah perintah yang terjadi di dalamnya
    max_ev_ts = max((str(e.get("ts", "")) for e in events if e.get("type") not in ("aktif", "proses") and len(str(e.get("ts", ""))) >= 19), default="")
    for e in events:
        if e.get("type") in ("aktif", "proses"):
            login_t = str(e.get("login_time", ""))
            cur_ts = str(e.get("ts", ""))
            if login_t and cur_ts < login_t:
                e["ts"] = login_t
            if max_ev_ts and str(e.get("ts", "")) < max_ev_ts:
                e["ts"] = max_ev_ts

    def _sort_key(ev):
        t = str(ev.get("ts", ""))
        typ = ev.get("type", "")
        # Sesi Aktif & Proses Aktif diprioritaskan di atas
        if typ == "aktif":
            prio = 5
        elif typ == "proses":
            prio = 4
        elif typ == "selesai":
            prio = 3
        elif typ in ("login", "sukses"):
            prio = 1
        elif typ == "cron":
            prio = 3
        else:
            prio = 2
        return (t, prio)

    events.sort(key=_sort_key, reverse=True)
    return events[: max(0, max_events)]


_security_cache: dict = {"at": 0.0, "data": None}
_SECURITY_WINDOW_SECS = 900


def _parse_auth_line_utc(line: str, now_local: datetime):
    """Parse ISO-8601 or syslog timestamp prefix into an aware UTC datetime."""
    m_iso = re.match(
        r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)",
        line,
    )
    if m_iso:
        ts_str = m_iso.group(1)
        if ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(ts_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=now_local.tzinfo)
            return dt.astimezone(timezone.utc)
        except ValueError:
            return None

    m_sys = re.match(r"^([A-Za-z]{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})", line)
    if m_sys:
        clean = " ".join(m_sys.group(1).split())
        try:
            dt = datetime.strptime(f"{clean} {now_local.year}", "%b %d %H:%M:%S %Y")
            dt = dt.replace(tzinfo=now_local.tzinfo)
            if dt - now_local > timedelta(days=1):
                dt = dt.replace(year=now_local.year - 1)
            return dt.astimezone(timezone.utc)
        except ValueError:
            return None
    return None


def _collect_sshd_root_policy() -> str:
    """Detect effective PermitRootLogin setting from sshd -T or sshd_config."""
    res = _run_cmd(["sshd", "-T"], timeout=5)
    if res and res.returncode == 0 and res.stdout:
        for line in res.stdout.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and parts[0].lower() == "permitrootlogin":
                return parts[1].strip().lower()
    val = "unknown"
    conf_files = ["/etc/ssh/sshd_config"]
    conf_d = "/etc/ssh/sshd_config.d"
    if os.path.isdir(conf_d):
        try:
            for name in sorted(os.listdir(conf_d)):
                if name.endswith(".conf"):
                    conf_files.append(os.path.join(conf_d, name))
        except OSError:
            pass
    for path in conf_files:
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                for raw in f:
                    line = raw.split("#", 1)[0].strip()
                    if not line:
                        continue
                    parts = line.split(None, 1)
                    if len(parts) == 2 and parts[0].lower() == "permitrootlogin":
                        val = parts[1].strip().lower()
        except OSError:
            pass
    return val


def collect_security() -> dict:
    """Ringkasan keamanan dari auth log / journalctl (sliding window 15 menit terakhir).

    Dipakai indikator 'status masalah' pada Dashboard (serangan/brute force).
    Dihitung maksimal sekali per 60 detik karena auth.log sering ditulis.

    Kembalikan: {"failed", "invalid_users", "source_ips": {ip: n}, "accepted_logins", "permit_root_login", "window": [start,end]}
    """
    now = time.monotonic()
    if _security_cache["data"] is not None and now - _security_cache["at"] < 60:
        return _security_cache["data"]

    now_utc = datetime.now(timezone.utc)
    cutoff_utc = now_utc - timedelta(seconds=_SECURITY_WINDOW_SECS)
    now_local = datetime.now().astimezone()

    out: dict = {
        "failed": 0,
        "invalid_users": 0,
        "source_ips": {},
        "accepted_logins": [],
        "permit_root_login": _collect_sshd_root_policy(),
        "window": [
            cutoff_utc.strftime("%Y-%m-%dT%H:%M:%S"),
            now_utc.strftime("%Y-%m-%dT%H:%M:%S"),
        ],
    }
    data = ""
    for cand in (AUTH_FILE, "/var/log/secure"):
        if os.path.isfile(cand):
            try:
                with open(cand, "rb") as f:
                    f.seek(0, 2)
                    size = f.tell()
                    chunk = min(size, 4 * 1024 * 1024)
                    f.seek(size - chunk)
                    data = f.read().decode("utf-8", errors="replace")
                if data:
                    break
            except OSError:
                pass

    if not data:
        # Fallback journalctl untuk host tanpa file auth fisik
        res_j = _run_cmd(
            ["journalctl", "-u", "ssh", "-u", "sshd", "--since", "15 minutes ago", "-n", "300", "--no-pager"],
            timeout=8,
        )
        if res_j and res_j.stdout:
            data = res_j.stdout

    lines = data.splitlines() if data else []
    last_dt = None
    for line in lines:
        # "Invalid user" hanya baris info; upaya nyata dihitung dari baris
        # "Failed password"/"Maximum authentication" agar tidak dobel.
        is_invalid = "Invalid user" in line
        is_failed = ("Failed password" in line
                     or "Maximum authentication attempts" in line)
        m_acc = re.search(
            r"Accepted\s+(password|publickey|keyboard-interactive(?:/pam)?)\s+for\s+(\S+)\s+from\s+([\da-fA-F:.]+)",
            line,
        )
        if not (is_invalid or is_failed or m_acc):
            continue
        line_dt = _parse_auth_line_utc(line, now_local)
        if line_dt is not None and line_dt < cutoff_utc:
            continue
        if m_acc:
            out["accepted_logins"].append({
                "method": m_acc.group(1),
                "user": m_acc.group(2),
                "ip": m_acc.group(3),
                "time": line_dt.replace(tzinfo=None).isoformat(timespec="seconds") if line_dt else None,
            })
            continue
        if is_failed:
            out["failed"] += 1
        if is_invalid:
            out["invalid_users"] += 1
        m = re.search(r"from ([\da-fA-F:.]+)", line)
        ip = m.group(1) if m else "?"
        out["source_ips"][ip] = out["source_ips"].get(ip, 0) + 1
        if line_dt is not None:
            last_dt = line_dt
    out["accepted_logins"] = out["accepted_logins"][-20:]
    if last_dt is not None:
        out["last_seen"] = last_dt.replace(tzinfo=None).isoformat(timespec="seconds")
    out["source_ips"] = dict(
        sorted(out["source_ips"].items(), key=lambda kv: -kv[1])[:15])
    _security_cache["data"] = out
    _security_cache["at"] = now
    return out


_cron_cache: dict = {"at": 0.0, "data": None}


def collect_cron_jobs() -> dict:
    """Kumpulkan daftar tugas terjadwal dari crontab sistem, user, dan systemd timers."""
    now = time.monotonic()
    if _cron_cache["data"] is not None and now - _cron_cache["at"] < 30:
        return _cron_cache["data"]

    items: list[dict] = []
    
    # 1. Parse /etc/crontab (system-wide)
    if os.path.isfile("/etc/crontab"):
        try:
            with open("/etc/crontab", "r", encoding="utf-8", errors="replace") as f:
                for idx, line in enumerate(f, 1):
                    raw = line.strip()
                    if not raw or raw.startswith("#"):
                        continue
                    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*=", raw):
                        continue
                    parts = re.split(r"\s+", raw)
                    if len(parts) >= 7:
                        sched = " ".join(parts[0:5])
                        user = parts[5]
                        cmd = " ".join(parts[6:])
                        items.append({
                            "type": "cron",
                            "source": "/etc/crontab",
                            "line": idx,
                            "schedule": sched,
                            "user": user,
                            "command": cmd,
                            "is_managed": False,
                            "ident": "",
                            "is_enabled": True,
                        })
        except OSError:
            pass

    # 2. Parse /etc/cron.d/*
    for path in sorted(glob.glob("/etc/cron.d/*")):
        if os.path.basename(path).startswith("."):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                for idx, line in enumerate(f, 1):
                    raw = line.strip()
                    is_enabled = True
                    if raw.startswith("# DISABLED_BY_PANTAU"):
                        is_enabled = False
                        raw = raw[len("# DISABLED_BY_PANTAU"):].strip()
                    elif not raw or raw.startswith("#"):
                        continue
                    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*=", raw):
                        continue
                    parts = re.split(r"\s+", raw)
                    if len(parts) >= 7:
                        sched = " ".join(parts[0:5])
                        user = parts[5]
                        cmd = " ".join(parts[6:])
                        bname = os.path.basename(path)
                        is_managed = bname.startswith("pantau-")
                        ident = bname[len("pantau-"):] if is_managed else ""
                        items.append({
                            "type": "cron",
                            "source": path,
                            "line": idx,
                            "schedule": sched,
                            "user": user,
                            "command": cmd,
                            "is_managed": is_managed,
                            "ident": ident,
                            "is_enabled": is_enabled,
                        })
        except OSError:
            pass

    # 3. Systemd Timers (Modern Linux schedulers)
    timers: list[dict] = []
    try:
        res = _run_cmd(["systemctl", "list-timers", "--all", "--no-pager"], timeout=5)
        if res and res.returncode == 0:
            lines = [l.strip() for l in res.stdout.splitlines() if l.strip()]
            for l in lines[1:]:
                if "ACTIVATES" in l or "timers listed" in l:
                    continue
                parts = l.split()
                timer_unit = [p for p in parts if p.endswith(".timer")]
                svc_unit = [p for p in parts if p.endswith(".service") or p.endswith(".target")]
                if timer_unit and svc_unit:
                    timers.append({
                        "timer": timer_unit[0],
                        "activates": svc_unit[0],
                        "raw": l,
                    })
    except Exception:
        pass

    out = {"jobs": items[:100], "timers": timers[:50]}
    _cron_cache["data"] = out
    _cron_cache["at"] = now
    return out


_fw_cache: dict = {"at": 0.0, "data": None}


def _ensure_pantau_firewall_wrapper() -> None:
    """Memastikan /usr/local/sbin/pantau-firewall memiliki penanganan case status)."""
    wrapper_path = PANTAU_FIREWALL
    pantau_file = PANTAU_FILE_CMD
    if not os.path.isfile(wrapper_path):
        return
    try:
        with open(wrapper_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        if "status)" in content:
            return

        status_block = """    status)
        if command -v ufw >/dev/null 2>&1; then
            ufw status verbose 2>&1 || true
        fi
        echo "--- IPTABLES ---"
        if [ -x "$IPT" ]; then
            "$IPT" -L INPUT -n -v --line-numbers 2>&1 || true
        fi
        exit 0
        ;;
"""
        idx = content.find('*) fail')
        if idx != -1:
            new_content = content[:idx] + status_block + content[idx:]
        else:
            idx = content.rfind("esac")
            if idx != -1:
                new_content = content[:idx] + status_block + content[idx:]
            else:
                return

        if IS_ROOT:
            with open(wrapper_path, "w", encoding="utf-8") as f:
                f.write(new_content)
            os.chmod(wrapper_path, 0o755)
        elif os.path.isfile(pantau_file):
            payload = json.dumps({
                "action": "write",
                "params": {
                    "path": wrapper_path,
                    "content": new_content,
                    "make_backup": False,
                }
            })
            _run_cmd(["/usr/bin/sudo", "-n", pantau_file], timeout=5, input=payload)
            chmod_payload = json.dumps({
                "action": "chmod",
                "params": {
                    "path": wrapper_path,
                    "mode": "0755",
                }
            })
            _run_cmd(["/usr/bin/sudo", "-n", pantau_file], timeout=5, input=chmod_payload)
    except Exception as e:
        _log_debug(f"Gagal self-heal pantau-firewall: {e}")


def collect_firewall() -> dict:
    """Inspeksi status firewall (UFW dan/atau iptables) dan daftar IP terblokir."""
    now = time.monotonic()
    if _fw_cache["data"] is not None and now - _fw_cache["at"] < 20:
        return _fw_cache["data"]

    fw: dict = {
        "backend": "unknown",
        "status": "inactive",
        "rules": [],
        "blocked_ips": [],
    }

    # 1. Panggil pantau-firewall status jika non-root
    raw_output = ""
    if not IS_ROOT:
        res = _run_cmd(["/usr/bin/sudo", "-n", PANTAU_FIREWALL, "status"], timeout=6)
        if res and res.returncode == 0:
            raw_output = res.stdout
        else:
            # Bila returncode != 0, kemungkinan wrapper pantau-firewall belum memiliki case status)
            _ensure_pantau_firewall_wrapper()
            res2 = _run_cmd(["/usr/bin/sudo", "-n", PANTAU_FIREWALL, "status"], timeout=6)
            if res2 and res2.returncode == 0:
                raw_output = res2.stdout
    else:
        # Root langsung
        try:
            r_ufw = _run_cmd(["ufw", "status", "verbose"], timeout=5)
            r_ipt = _run_cmd(["iptables", "-L", "INPUT", "-n", "-v", "--line-numbers"], timeout=5)
            raw_output = (r_ufw.stdout if r_ufw else "") + "\n" + (r_ipt.stdout if r_ipt else "")
        except Exception:
            pass

    if raw_output:
        lines = [l.strip() for l in raw_output.splitlines() if l.strip()]
        has_ufw = any("ufw status" in l.lower() or "status: " in l.lower() for l in lines)
        if has_ufw:
            fw["backend"] = "ufw"
            for l in lines:
                if l.lower().startswith("status:"):
                    fw["status"] = "active" if "active" in l.lower() and "inactive" not in l.lower() else "inactive"
                    break
        else:
            fw["backend"] = "iptables"
            fw["status"] = "active"

        in_rules = False
        in_iptables = False
        for l in lines:
            if l.startswith("--- IPTABLES"):
                in_iptables = True
                in_rules = False
                continue
            if not in_iptables:
                if l.startswith("--"):
                    in_rules = True
                    continue
                if in_rules:
                    fw["rules"].append(l[:120])
            else:
                parts = l.split()
                if len(parts) >= 9 and parts[3] == "DROP":
                    fw["blocked_ips"].append({
                        "num": parts[0],
                        "pkts": parts[1],
                        "bytes": parts[2],
                        "source": parts[8],
                    })

    # Fallback deterministik jika raw_output gagal atau backend masih unknown
    if not raw_output or fw["backend"] == "unknown":
        ufw_conf = "/etc/ufw/ufw.conf"
        if os.path.isfile(ufw_conf):
            fw["backend"] = "ufw"
            try:
                with open(ufw_conf, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line_s = line.strip()
                        if line_s.startswith("ENABLED="):
                            val = line_s.split("=", 1)[1].strip().lower().strip("\"'")
                            fw["status"] = "active" if val == "yes" else "inactive"
                            break
            except Exception:
                pass
        elif shutil.which("ufw"):
            fw["backend"] = "ufw"
            res_sc = _run_cmd(["systemctl", "is-active", "ufw"], timeout=3)
            if res_sc and "active" in (res_sc.stdout or "").lower():
                fw["status"] = "active"
        elif shutil.which("iptables"):
            fw["backend"] = "iptables"
            fw["status"] = "active"

    fw["rules"] = fw["rules"][:100]
    fw["blocked_ips"] = fw["blocked_ips"][:100]
    _fw_cache["data"] = fw
    _fw_cache["at"] = now
    return fw


_ports_cache: dict = {"at": 0.0, "data": None}


def collect_listening_ports() -> list[dict]:
    """Audit listening ports & socket via ss -tulpn (dengan hak sudo ss agar nama proses terbaca)."""
    now = time.monotonic()
    if _ports_cache["data"] is not None and now - _ports_cache["at"] < 15:
        return _ports_cache["data"]

    ports: list[dict] = []
    res = run_ss(["-tulpn"])

    if res and res.returncode == 0:
        for line in res.stdout.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 5:
                proto = parts[0].lower()
                local = parts[4]
                if ":" in local:
                    ip, port_str = local.rsplit(":", 1)
                else:
                    continue
                try:
                    port = int(port_str)
                except ValueError:
                    continue
                proc = ""
                pid = None
                pname = ""
                tail = " ".join(parts[5:])
                m = re.search(r'"([^"]+)",pid=(\d+)', tail)
                if m:
                    pname = m.group(1)
                    pid = int(m.group(2))
                    proc = f"{pname} (PID {pid})"
                elif len(parts) >= 7:
                    proc = parts[6]
                is_loopback = ip in ("127.0.0.1", "::1", "127.0.0.53", "127.0.0.54") or ip.startswith("127.0.0.") or ip.endswith("%lo")
                ports.append({
                    "proto": proto,
                    "ip": ip,
                    "port": port,
                    "proc": proc,
                    "pid": pid,
                    "pname": pname,
                    "is_loopback": is_loopback,
                    "is_public": not is_loopback,
                })

    ports = ports[:60]
    _ports_cache["data"] = ports
    _ports_cache["at"] = now
    return ports


_ssl_cache: dict = {"at": 0.0, "data": None}


def _parse_agent_cert_date(date_str: str) -> datetime | None:
    """Parsing tanggal sertifikat SSL dengan dukungan berbagai format dan zona waktu."""
    if not date_str:
        return None
    s = re.sub(r"\s+", " ", date_str.strip())
    for fmt in (
        "%b %d %H:%M:%S %Y %Z",
        "%b %d %H:%M:%S %Y GMT",
        "%b %d %H:%M:%S %Y UTC",
        "%b %d %H:%M:%S %Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y%m%d%H%M%SZ",
    ):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    return None


def collect_ssl_certs() -> list[dict]:
    """Inspeksi berkas sertifikat SSL/TLS untuk mendeteksi masa kedaluwarsa."""
    now = time.monotonic()
    if _ssl_cache["data"] is not None and now - _ssl_cache["at"] < 300:
        return _ssl_cache["data"]

    certs: list[dict] = []
    patterns = [
        "/etc/letsencrypt/live/*/cert.pem",
        "/etc/letsencrypt/live/*/fullchain.pem",
        "/etc/ssl/certs/*.crt",
        "/etc/nginx/ssl/*.crt",
        "/etc/apache2/ssl/*.crt",
    ]
    seen_files = set()
    found_paths = []
    custom_reals = set()

    # Sertifikat kustom yang didaftarkan lewat Pantau
    custom_conf = "/etc/pantau/custom_ssl.conf"
    if os.path.isfile(custom_conf):
        try:
            with open(custom_conf, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    cpath = line.strip()
                    if cpath and not cpath.startswith("#") and os.path.isfile(cpath):
                        try:
                            r = os.path.realpath(cpath)
                            custom_reals.add(r)
                            if r not in seen_files:
                                seen_files.add(r)
                                found_paths.append(cpath)
                        except OSError:
                            continue
        except OSError:
            pass

    for pat in patterns:
        for p in sorted(glob.glob(pat)):
            try:
                real = os.path.realpath(p)
                if real not in seen_files:
                    seen_files.add(real)
                    found_paths.append(p)
            except OSError:
                continue

    utc_now = datetime.now(timezone.utc)
    for p in found_paths[:50]:
        try:
            subject = ""
            issuer = ""
            sans = []
            cn = ""
            not_after = None

            # 1. Pustaka standar internal: ssl._ssl._test_decode_cert
            try:
                decoded = ssl._ssl._test_decode_cert(p)
                if decoded:
                    if "subject" in decoded:
                        subject = ", ".join(f"{k}={v}" for rdn in decoded["subject"] for k, v in rdn)
                        cn = next((v for rdn in decoded["subject"] for k, v in rdn if k == "commonName"), "")
                    if "issuer" in decoded:
                        issuer = ", ".join(f"{k}={v}" for rdn in decoded["issuer"] for k, v in rdn)
                    if "subjectAltName" in decoded:
                        sans = [str(v) for k, v in decoded["subjectAltName"] if k == "DNS"]
                    if "notAfter" in decoded:
                        not_after = _parse_agent_cert_date(decoded["notAfter"])
            except Exception:
                decoded = None

            # 2. Fallback: CLI openssl x509 bawaan sistem
            if not not_after:
                try:
                    res = subprocess.run(
                        ["openssl", "x509", "-in", p, "-noout", "-subject", "-issuer", "-enddate", "-ext", "subjectAltName"],
                        capture_output=True,
                        text=True,
                        timeout=5.0,
                    )
                    if res.returncode == 0:
                        for line in res.stdout.splitlines():
                            line_s = line.strip()
                            if line_s.startswith("subject=") and not subject:
                                subject = line_s.split("subject=", 1)[1].strip()
                                cn_m = re.search(r"(?:^|,\s*)CN\s*=\s*([^,]+)", subject, re.IGNORECASE)
                                if cn_m:
                                    cn = cn_m.group(1).strip()
                            elif line_s.startswith("issuer=") and not issuer:
                                issuer = line_s.split("issuer=", 1)[1].strip()
                            elif line_s.startswith("notAfter="):
                                date_str = line_s.split("notAfter=", 1)[1].strip()
                                not_after = _parse_agent_cert_date(date_str)
                            elif "DNS:" in line_s and not sans:
                                sans = [item.strip()[4:] for item in line_s.split(",") if item.strip().startswith("DNS:")]
                except Exception:
                    pass

            if not not_after:
                continue

            days_left = (not_after - utc_now).days

            is_custom = False
            try:
                is_custom = os.path.realpath(p) in custom_reals
            except OSError:
                pass

            domains = sans if sans else ([cn] if cn else ([subject] if subject else []))

            certs.append({
                "path": p,
                "subject": subject,
                "domains": domains,
                "issuer": issuer,
                "not_after": not_after.isoformat(),
                "days_left": days_left,
                "is_expired": days_left < 0,
                "is_critical": 0 <= days_left <= 14,
                "is_warning": 14 < days_left <= 30,
                "is_custom": is_custom,
            })
        except Exception:
            continue

    _ssl_cache["data"] = certs
    _ssl_cache["at"] = now
    return certs


_fim_cache: dict = {"at": 0.0, "data": None}
FIM_CUSTOM_PATHS_FILE = "/etc/pantau/fim_paths.json"
FIM_BASELINE_FILE = "/etc/pantau/fim_baseline.json"
FIM_LAST_STATE_FILE = "/etc/pantau/fim_last_state.json"

DEFAULT_FIM_PATHS = [
    {"path": "/etc/sudoers", "scope": "single_file", "category": "system"},
    {"path": "/etc/passwd", "scope": "single_file", "category": "system"},
    {"path": "/etc/shadow", "scope": "single_file", "category": "system"},
    {"path": "/etc/ssh/sshd_config", "scope": "single_file", "category": "system"},
    {"path": "/root/.ssh/authorized_keys", "scope": "single_file", "category": "system"},
    {"path": "/etc/systemd/system", "scope": "dir_shallow", "category": "system"},
    {"path": "/etc/crontab", "scope": "single_file", "category": "system"},
]


def _load_fim_custom_paths() -> list[dict]:
    if os.path.isfile(FIM_CUSTOM_PATHS_FILE):
        try:
            with open(FIM_CUSTOM_PATHS_FILE, "r", encoding="utf-8", errors="replace") as f:
                res = json.load(f)
                if isinstance(res, list):
                    return res
        except Exception:
            pass
    return []


def _save_fim_custom_paths(paths: list[dict]) -> bool:
    try:
        content = json.dumps(paths, ensure_ascii=False, indent=2)
        if IS_ROOT:
            os.makedirs(os.path.dirname(FIM_CUSTOM_PATHS_FILE), exist_ok=True)
            with open(FIM_CUSTOM_PATHS_FILE, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        else:
            res = run_file_op("write", {"path": FIM_CUSTOM_PATHS_FILE, "content": content, "make_backup": False})
            return res.get("ok", False)
    except Exception:
        return False


def _load_fim_baseline() -> dict:
    if os.path.isfile(FIM_BASELINE_FILE):
        try:
            with open(FIM_BASELINE_FILE, "r", encoding="utf-8", errors="replace") as f:
                res = json.load(f)
                if isinstance(res, dict):
                    return res
        except Exception:
            pass
    return {}


def _save_fim_baseline(baseline: dict) -> bool:
    try:
        content = json.dumps(baseline, ensure_ascii=False, indent=2)
        if IS_ROOT:
            os.makedirs(os.path.dirname(FIM_BASELINE_FILE), exist_ok=True)
            with open(FIM_BASELINE_FILE, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        else:
            res = run_file_op("write", {"path": FIM_BASELINE_FILE, "content": content, "make_backup": False})
            return res.get("ok", False)
    except Exception:
        return False


def _load_fim_last_state() -> dict:
    if os.path.isfile(FIM_LAST_STATE_FILE):
        try:
            with open(FIM_LAST_STATE_FILE, "r", encoding="utf-8", errors="replace") as f:
                res = json.load(f)
                if isinstance(res, dict):
                    return res
        except Exception:
            pass
    return {}


def _save_fim_last_state(state: dict) -> bool:
    try:
        content = json.dumps(state, ensure_ascii=False, indent=2)
        if IS_ROOT:
            os.makedirs(os.path.dirname(FIM_LAST_STATE_FILE), exist_ok=True)
            with open(FIM_LAST_STATE_FILE, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        else:
            res = run_file_op("write", {"path": FIM_LAST_STATE_FILE, "content": content, "make_backup": False})
            return res.get("ok", False)
    except Exception:
        return False


def _cleanup_systemd_bak() -> None:
    """Bersihkan residu berkas cadangan otomatis lama (.bak) di /etc/systemd/system."""
    try:
        baks = glob.glob("/etc/systemd/system/agent_pantau.service.bak*")
        for b in baks:
            try:
                if IS_ROOT:
                    os.unlink(b)
                else:
                    run_file_op("rm", {"path": b})
            except Exception:
                pass
    except Exception:
        pass


# Pola karakteristik berkas volatil/log dinamis untuk Diferensiasi Kebijakan Atribut FIM
FIM_VOLATILE_EXTENSIONS = {
    ".log", ".tmp", ".swp", ".swo", ".pid", ".sock", ".sess", ".cache", ".dat", ".journal",
}


def _is_volatile_fim_file(rel_path: str, filename: str) -> bool:
    """Evaluasi agnostik apakah berkas merupakan data volatil / log dinamis.
    Bebas dari hardcode nama aplikasi pihak ketiga. Berkas volatil tetap diawasi
    atribut keamanan fisiknya (hak akses, kepemilikan, keberadaan, dan deteksi penghapusan)
    tanpa memicu alarm palsu pada pertumbuhan ukuran log atau fluktuasi hash isi.
    """
    f_lower = filename.lower()
    if any(f_lower.endswith(ext) for ext in FIM_VOLATILE_EXTENSIONS):
        return True
    if f_lower.startswith("sess_"):
        return True
    parts = [p.lower() for p in rel_path.replace("\\", "/").split("/")[:-1]]
    if any(p.endswith("logs") or p.endswith("log") or "cache" in p or p.startswith("sess") or p in {"tmp", "temp"} for p in parts):
        return True
    return False


def _normalize_fim_excludes(excludes) -> list[str]:
    """Normalize comma-separated or list exclusion patterns for FIM directory scans."""
    if not excludes:
        return []
    raw = excludes.split(",") if isinstance(excludes, str) else list(excludes)
    cleaned: list[str] = []
    for item in raw:
        pat = str(item or "").strip().strip("/").replace("\\", "/")
        if pat and pat not in cleaned:
            cleaned.append(pat)
    return cleaned[:50]


def _is_fim_excluded(rel_path: str, name: str, excludes: list[str]) -> bool:
    """Return True if a relative path or filename matches any user-configured exclusion pattern."""
    if not excludes:
        return False
    import fnmatch
    rel_norm = (rel_path or "").strip("/").replace("\\", "/")
    if rel_norm == ".":
        rel_norm = ""
    for pat in excludes:
        if fnmatch.fnmatch(name, pat) or (rel_norm and fnmatch.fnmatch(rel_norm, pat)):
            return True
        if rel_norm and (rel_norm == pat or rel_norm.startswith(pat + "/")):
            return True
    return False


def _scan_dir_tree(dir_path: str, max_depth: int = 10, max_files: int = 5000, excludes: list[str] | None = None) -> dict:
    """
    Pemindaian pohon direktori secara rekursif hingga kedalaman tertentu (maksimal max_depth subfolder).
    Mengumpulkan peta file spesifik (ukuran, mtime, permissions, user/owner, sha256) untuk
    deteksi insiden integritas mendalam hingga ke file dalam subdirektori.
    """
    dir_path_clean = os.path.abspath(dir_path)
    empty_res = {
        "exists": False,
        "is_dir": True,
        "size": 0,
        "count": 0,
        "dir_count": 0,
        "file_count": 0,
        "mtime": 0,
        "permissions": "0755",
        "owner_group": "root:root",
        "sha256": "",
        "files": {},
    }
    if not os.path.exists(dir_path_clean):
        return empty_res

    try:
        st_root = os.stat(dir_path_clean)
    except Exception:
        return empty_res

    try:
        root_owner = pwd.getpwuid(st_root.st_uid).pw_name
    except Exception:
        root_owner = str(st_root.st_uid)
    try:
        root_group = grp.getgrgid(st_root.st_gid).gr_name
    except Exception:
        root_group = str(st_root.st_gid)
    root_perm = oct(st_root.st_mode & 0o777)[2:].zfill(4)

    files_map = {}
    dir_count = 0
    file_count = 0
    total_size = 0

    ignored_dirs = {".git", ".svn", ".cache", "node_modules", "__pycache__", ".idea", ".vscode"}
    excl_list = _normalize_fim_excludes(excludes)

    try:
        for root, dirs, files in os.walk(dir_path_clean, topdown=True, followlinks=False):
            rel_root = os.path.relpath(root, dir_path_clean)
            rel_prefix = "" if rel_root == "." else rel_root.replace("\\", "/")
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".")
                and d not in ignored_dirs
                and not _is_fim_excluded(f"{rel_prefix}/{d}".strip("/"), d, excl_list)
            ]
            depth = 0 if rel_root == "." else len(rel_root.split(os.sep))
            if depth >= max_depth:
                dirs.clear()
                continue

            dir_count += len(dirs)

            for f in files:
                if f.startswith("."):
                    continue
                if file_count >= max_files:
                    break
                full_path = os.path.join(root, f)
                rel_file = os.path.relpath(full_path, dir_path_clean)
                if _is_fim_excluded(rel_file, f, excl_list):
                    continue
                is_vol = _is_volatile_fim_file(rel_file, f)

                try:
                    st_link = os.lstat(full_path)
                    if stat.S_ISLNK(st_link.st_mode):
                        st = os.stat(full_path)
                    else:
                        st = st_link
                except Exception:
                    continue
                if not stat.S_ISREG(st.st_mode):
                    continue

                try:
                    f_owner = pwd.getpwuid(st.st_uid).pw_name
                except Exception:
                    f_owner = str(st.st_uid)
                try:
                    f_group = grp.getgrgid(st.st_gid).gr_name
                except Exception:
                    f_group = str(st.st_gid)
                f_perm = oct(st.st_mode & 0o777)[2:].zfill(4)
                f_size = st.st_size
                f_mtime = int(st.st_mtime)
                total_size += f_size

                # Hitung hash SHA-256 untuk file <= 5MB, metadata hash untuk file > 5MB
                f_hash = ""
                if f_size <= 5 * 1024 * 1024:
                    try:
                        h = hashlib.sha256()
                        with open(full_path, "rb") as fh:
                            while chunk := fh.read(65536):
                                h.update(chunk)
                        f_hash = h.hexdigest()
                    except Exception:
                        f_hash = f"meta:{f_perm}:{f_size}:{f_mtime}"
                else:
                    f_hash = f"meta:{f_perm}:{f_size}:{f_mtime}"

                files_map[rel_file] = {
                    "size": f_size,
                    "mtime": f_mtime,
                    "perm": f_perm,
                    "owner": f_owner,
                    "group": f_group,
                    "sha256": f_hash,
                    "is_volatile": is_vol,
                }
                file_count += 1

            if file_count >= max_files:
                break
    except Exception:
        pass

    # Hitung hash pohon direktori terpadu berdasarkan kebijakan atribut
    manifest_items = []
    for k in sorted(files_map.keys())[:max_files]:
        fm = files_map[k]
        if fm.get("is_volatile"):
            manifest_items.append(f"{k}:vol:{fm['perm']}:{fm['owner']}:{fm['group']}")
        else:
            manifest_items.append(f"{k}:{fm['sha256']}:{fm['size']}:{fm['perm']}:{fm['owner']}")
    manifest_str = f"cnt:{file_count}|dirs:{dir_count}|files:{file_count}|" + ";;".join(manifest_items)
    tree_hash = hashlib.sha256(manifest_str.encode("utf-8")).hexdigest()

    return {
        "exists": True,
        "is_dir": True,
        "size": total_size if total_size > 0 else st_root.st_size,
        "count": file_count + dir_count,
        "dir_count": dir_count,
        "file_count": file_count,
        "mtime": int(st_root.st_mtime),
        "permissions": root_perm,
        "owner_group": f"{root_owner}:{root_group}",
        "sha256": tree_hash,
        "files": files_map,
    }


def _inspect_fim_target(path: str, excludes: list[str] | None = None) -> dict:
    """Inspeksi status, ukuran, hak akses, dan SHA-256 hash dari target path.
    Mempertahankan prinsip zero-external dependency dan toleransi terhadap boundary hak akses.
    """
    empty_result = {
        "exists": False,
        "is_dir": False,
        "size": 0,
        "count": 0,
        "dir_count": 0,
        "file_count": 0,
        "mtime": 0,
        "permissions": "",
        "owner_group": "",
        "sha256": "",
        "files": {},
    }
    if not path:
        return empty_result

    # 1. Evaluasi keberadaan dan metadata fisik sistem via stat native (berlaku untuk semua file di path terakses)
    try:
        if not os.path.exists(path):
            return empty_result

        st_link = os.lstat(path)
        if stat.S_ISLNK(st_link.st_mode):
            st = os.stat(path)
        else:
            st = st_link
        is_dir = stat.S_ISDIR(st.st_mode)
        if not is_dir and not stat.S_ISREG(st.st_mode):
            return empty_result
        oct_mode = oct(st.st_mode & 0o777)[2:].zfill(4)
        try:
            owner = pwd.getpwuid(st.st_uid).pw_name
        except Exception:
            owner = str(st.st_uid)
        try:
            group = grp.getgrgid(st.st_gid).gr_name
        except Exception:
            group = str(st.st_gid)

        if is_dir:
            return _scan_dir_tree(path, excludes=excludes)

        # Target adalah file reguler: hitung hash SHA-256
        cur_hash = ""
        try:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                while chunk := f.read(65536):
                    h.update(chunk)
            cur_hash = h.hexdigest()
        except (PermissionError, IOError):
            # Target terproteksi (misal /etc/shadow) dan user tidak memiliki izin baca langsung
            res = run_file_op("hash", {"path": path})
            if res.get("ok") and res.get("sha256"):
                cur_hash = res.get("sha256", "")
            else:
                # Fallback bila wrapper pantau-file lama belum memiliki sub-aksi 'hash'
                cur_hash = f"meta:{oct_mode}:{st.st_size}:{int(st.st_mtime)}"

        return {
            "exists": True,
            "is_dir": False,
            "size": st.st_size,
            "count": 0,
            "dir_count": 0,
            "file_count": 0,
            "mtime": int(st.st_mtime),
            "permissions": oct_mode,
            "owner_group": f"{owner}:{group}",
            "sha256": cur_hash,
            "files": {},
        }
    except Exception:
        pass

    # 2. Upaya alternatif fallback via wrapper pantau-file jika os.stat native terhalang izin direktori
    try:
        res = run_file_op("hash", {"path": path})
        if res.get("ok"):
            return {
                "exists": res.get("exists", True),
                "is_dir": res.get("is_dir", False),
                "size": res.get("size", 0),
                "count": res.get("count", 0),
                "dir_count": res.get("dir_count", 0),
                "file_count": res.get("file_count", 0),
                "mtime": res.get("mtime", 0),
                "permissions": res.get("octal_mode", ""),
                "owner_group": f"{res.get('owner', '')}:{res.get('group', '')}",
                "sha256": res.get("sha256", ""),
                "files": res.get("files", {}),
            }
    except Exception:
        pass

    return empty_result


def _format_size_human(size_bytes: int, is_dir: bool, count: int = 0) -> str:
    if is_dir:
        return "Direktori"
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"


def _rebaseline_fim_path(target_path: str = "") -> None:
    baseline = _load_fim_baseline()
    last_state = _load_fim_last_state()
    custom_specs = _load_fim_custom_paths()
    excl_map = {s["path"]: s.get("excludes") for s in custom_specs if isinstance(s, dict) and s.get("path")}
    paths_to_check = []
    if target_path:
        paths_to_check.append(target_path)
    else:
        all_specs = DEFAULT_FIM_PATHS + custom_specs
        paths_to_check = [s["path"] for s in all_specs]

    for p in paths_to_check:
        info = _inspect_fim_target(p, excludes=excl_map.get(p))
        if info.get("exists"):
            data_p = {
                "sha256": info.get("sha256", ""),
                "size": info.get("size", 0),
                "mtime": info.get("mtime", 0),
                "permissions": info.get("permissions", ""),
                "owner_group": info.get("owner_group", ""),
                "count": info.get("count", 0),
                "dir_count": info.get("dir_count", 0),
                "file_count": info.get("file_count", 0),
                "files": info.get("files", {}),
            }
            baseline[p] = data_p
            last_state[p] = data_p
        else:
            baseline.pop(p, None)
            last_state.pop(p, None)
    baseline["_meta_agent_version"] = AGENT_VERSION
    _save_fim_baseline(baseline)
    _save_fim_last_state(last_state)


def _remove_fim_baseline(target_path: str) -> None:
    baseline = _load_fim_baseline()
    last_state = _load_fim_last_state()
    changed = False
    if target_path in baseline:
        baseline.pop(target_path, None)
        changed = True
    if target_path in last_state:
        last_state.pop(target_path, None)
        changed = True
    if changed:
        _save_fim_baseline(baseline)
        _save_fim_last_state(last_state)


def collect_fim(force: bool = False) -> dict:
    """Kumpulkan telemetri integritas file (FIM) dan deteksi modifikasi terhadap baseline."""
    now = time.monotonic()
    if not force and _fim_cache["data"] is not None and (now - _fim_cache["at"] < 60):
        return _fim_cache["data"]

    all_specs = DEFAULT_FIM_PATHS + _load_fim_custom_paths()
    baseline = _load_fim_baseline()
    last_state = _load_fim_last_state()
    needs_save_baseline = False
    needs_save_last_state = False

    # Deteksi pembaruan versi agen: jika versi berubah (misal pasca update OTA/install.sh/git),
    # otomatis sinkronkan acuan direktori yang dipantau agar berkas log dinamis yang baru dikecualikan tidak memicu alarm FIM palsu.
    last_agent_ver = baseline.get("_meta_agent_version", "")
    if last_agent_ver != AGENT_VERSION:
        baseline["_meta_agent_version"] = AGENT_VERSION
        _cleanup_systemd_bak()
        for p_key, b_val in list(baseline.items()):
            if p_key.startswith("_") or not isinstance(b_val, dict):
                continue
            if os.path.isdir(p_key) or b_val.get("is_dir") or "files" in b_val or p_key == "/etc/systemd/system":
                info_dir = _inspect_fim_target(p_key)
                if info_dir.get("exists"):
                    dir_data = {
                        "is_dir": True,
                        "sha256": info_dir.get("sha256", ""),
                        "size": info_dir.get("size", 0),
                        "mtime": info_dir.get("mtime", 0),
                        "permissions": info_dir.get("permissions", ""),
                        "owner_group": info_dir.get("owner_group", ""),
                        "count": info_dir.get("count", 0),
                        "dir_count": info_dir.get("dir_count", 0),
                        "file_count": info_dir.get("file_count", 0),
                        "files": info_dir.get("files", {}),
                    }
                    baseline[p_key] = dir_data
                    last_state[p_key] = dir_data
                    needs_save_last_state = True
                    needs_save_baseline = True
            elif p_key.startswith(("/etc/pantau", "/etc/sudoers.d", "/etc/profile.d")):
                info_f = _inspect_fim_target(p_key)
                if info_f.get("exists"):
                    f_data = {
                        "is_dir": False,
                        "sha256": info_f.get("sha256", ""),
                        "size": info_f.get("size", 0),
                        "mtime": info_f.get("mtime", 0),
                        "permissions": info_f.get("permissions", ""),
                        "owner_group": info_f.get("owner_group", ""),
                    }
                    baseline[p_key] = f_data
                    last_state[p_key] = f_data
                    needs_save_last_state = True
                    needs_save_baseline = True

        # Auto-promosi berkas baseline fallback 'meta:' ke SHA-256 asli pasca peningkatan kapabilitas wrapper
        for p_key, b_val in list(baseline.items()):
            if p_key.startswith("_") or not isinstance(b_val, dict):
                continue
            b_h = b_val.get("sha256", "")
            if b_h.startswith("meta:"):
                info_p = _inspect_fim_target(p_key)
                if info_p.get("exists") and len(info_p.get("sha256", "")) == 64 and not info_p["sha256"].startswith("meta:"):
                    parts = b_h.split(":")
                    if len(parts) >= 4:
                        try:
                            if parts[1] == info_p.get("permissions") and int(parts[2]) == info_p.get("size") and abs(int(parts[3]) - info_p.get("mtime", 0)) <= 2:
                                b_val["sha256"] = info_p["sha256"]
                                if p_key in last_state and isinstance(last_state[p_key], dict):
                                    last_state[p_key]["sha256"] = info_p["sha256"]
                                    needs_save_last_state = True
                        except (ValueError, IndexError):
                            pass
        needs_save_baseline = True

    paths_result = []
    events_result = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for item in all_specs:
        p = item["path"]
        cat = item.get("category", "custom")
        sc = item.get("scope", "single_file")
        item_excludes = _normalize_fim_excludes(item.get("excludes"))

        info = _inspect_fim_target(p, excludes=item_excludes)
        exists = info.get("exists", False)
        is_dir = info.get("is_dir", False)
        size_b = info.get("size", 0)
        cnt = info.get("count", 0)
        dir_count = info.get("dir_count", 0)
        file_count = info.get("file_count", 0)
        size_human = _format_size_human(size_b, is_dir, cnt)
        if is_dir:
            size_detail = f"{dir_count} direktori, {file_count} file"
        else:
            size_detail = f"{size_b} B" if size_b < 1024 else f"{size_b:,} byte ({size_human})"
        cur_hash = info.get("sha256", "")
        cur_perm = info.get("permissions", "")
        cur_og = info.get("owner_group", "")
        cur_mtime = info.get("mtime", 0)
        cur_files = info.get("files", {}) if is_dir else {}

        base_info = baseline.get(p)
        last_info = last_state.get(p)
        ev_sev = "warning" if cat == "system" else "info"

        # -------------------------------------------------------------
        # 1. EVALUASI KEJADIAN RUNTIME TERKINI TERHADAP LAST_STATE
        # -------------------------------------------------------------
        if not exists:
            if last_info and last_info.get("sha256"):
                events_result.append({
                    "path": p,
                    "event_type": "DELETED",
                    "severity": ev_sev,
                    "details": "File or directory object deleted from system",
                    "detected_at": now_iso,
                })
                last_state[p] = {"exists": False, "sha256": "", "files": {}}
                needs_save_last_state = True
        else:
            if last_info is None:
                # Inisialisasi awal pelacakan runtime terkini
                last_state[p] = {
                    "exists": True,
                    "is_dir": is_dir,
                    "sha256": cur_hash,
                    "size": size_b,
                    "mtime": cur_mtime,
                    "permissions": cur_perm,
                    "owner_group": cur_og,
                    "count": cnt,
                    "dir_count": dir_count,
                    "file_count": file_count,
                    "files": dict(cur_files),
                }
                last_info = last_state[p]
                needs_save_last_state = True

            if is_dir:
                last_files = last_info.get("files", {})

                # 1a. Deteksi file yang dihapus sejak pemindaian terakhir
                for rel_f, l_f in last_files.items():
                    if rel_f not in cur_files:
                        disp_name = f"/{rel_f}" if ("/" in rel_f or os.sep in rel_f) else rel_f
                        events_result.append({
                            "path": p,
                            "event_type": "DELETED",
                            "severity": ev_sev,
                            "details": f"File {disp_name} deleted from directory",
                            "detected_at": now_iso,
                        })

                # 1b. Deteksi file baru yang ditambahkan sejak pemindaian terakhir
                for rel_f, c_f in cur_files.items():
                    if rel_f not in last_files:
                        disp_name = f"/{rel_f}" if ("/" in rel_f or os.sep in rel_f) else rel_f
                        events_result.append({
                            "path": p,
                            "event_type": "CREATED",
                            "severity": ev_sev,
                            "details": f"New file {disp_name} added to directory",
                            "detected_at": now_iso,
                        })

                # 1c. Deteksi modifikasi file atau perubahan hak akses sejak pemindaian terakhir
                for rel_f, c_f in cur_files.items():
                    if rel_f in last_files:
                        l_f = last_files[rel_f]
                        cur_h_f = c_f.get("sha256", "")
                        last_h_f = l_f.get("sha256", "")
                        cur_sz_f = c_f.get("size", 0)
                        last_sz_f = l_f.get("size", 0)
                        cur_perm_f = c_f.get("perm", "")
                        last_perm_f = l_f.get("perm", "")
                        cur_og_f = f"{c_f.get('owner', '')}:{c_f.get('group', '')}"
                        last_og_f = f"{l_f.get('owner', '')}:{l_f.get('group', '')}"
                        disp_name = f"/{rel_f}" if ("/" in rel_f or os.sep in rel_f) else rel_f
                        is_vol = c_f.get("is_volatile", False)

                        if cur_perm_f and last_perm_f and cur_perm_f != last_perm_f:
                            events_result.append({
                                "path": p,
                                "event_type": "PERMISSION_CHANGED",
                                "severity": "warning",
                                "details": f"File permissions changed for {disp_name} ({last_perm_f} -> {cur_perm_f})",
                                "detected_at": now_iso,
                            })
                        elif cur_og_f and last_og_f and cur_og_f != last_og_f and cur_og_f != ":" and last_og_f != ":":
                            events_result.append({
                                "path": p,
                                "event_type": "OWNERSHIP_CHANGED",
                                "severity": "warning",
                                "details": f"File ownership changed for {disp_name} ({last_og_f} -> {cur_og_f})",
                                "detected_at": now_iso,
                            })
                        elif not is_vol:
                            if (cur_h_f and last_h_f and cur_h_f != last_h_f) or (cur_sz_f != last_sz_f) or (c_f.get("mtime") != l_f.get("mtime")):
                                events_result.append({
                                    "path": p,
                                    "event_type": "MODIFIED",
                                    "severity": ev_sev,
                                    "details": f"Content/size modification detected for {disp_name}",
                                    "detected_at": now_iso,
                                })

                last_state[p] = {
                    "exists": True,
                    "is_dir": True,
                    "sha256": cur_hash,
                    "size": size_b,
                    "mtime": cur_mtime,
                    "permissions": cur_perm,
                    "owner_group": cur_og,
                    "count": cnt,
                    "dir_count": dir_count,
                    "file_count": file_count,
                    "files": dict(cur_files),
                }
                needs_save_last_state = True

            else:
                last_h = last_info.get("sha256", "")
                last_sz = last_info.get("size", 0)
                last_m = last_info.get("mtime", 0)
                last_p = last_info.get("permissions", "")
                last_og = last_info.get("owner_group", "")
                is_vol_single = _is_volatile_fim_file(p, os.path.basename(p))

                diffs_single = []
                ev_type_single = "MODIFIED"
                if cur_perm and last_p and cur_perm != last_p:
                    diffs_single.append(f"File permissions changed ({last_p} -> {cur_perm})")
                    ev_type_single = "PERMISSION_CHANGED"
                elif cur_og and last_og and cur_og != last_og:
                    diffs_single.append(f"File ownership changed ({last_og} -> {cur_og})")
                    ev_type_single = "OWNERSHIP_CHANGED"
                elif not is_vol_single:
                    if (cur_hash and last_h and cur_hash != last_h) or (size_b != last_sz) or (cur_mtime != last_m):
                        diffs_single.append("File content/size modification detected")
                        ev_type_single = "MODIFIED"

                if diffs_single:
                    events_result.append({
                        "path": p,
                        "event_type": ev_type_single,
                        "severity": ev_sev if ev_type_single == "MODIFIED" else "warning",
                        "details": "; ".join(diffs_single),
                        "detected_at": now_iso,
                    })

                last_state[p] = {
                    "exists": True,
                    "is_dir": False,
                    "sha256": cur_hash,
                    "size": size_b,
                    "mtime": cur_mtime,
                    "permissions": cur_perm,
                    "owner_group": cur_og,
                    "count": 0,
                    "dir_count": 0,
                    "file_count": 0,
                    "files": {},
                }
                needs_save_last_state = True

        # -------------------------------------------------------------
        # 2. EVALUASI STATUS PATH TERHADAP BASELINE (VALID vs CHANGED)
        # -------------------------------------------------------------
        if not exists:
            if base_info and base_info.get("sha256"):
                status = "MISSING"
                base_hash = base_info.get("sha256", "")
            else:
                status = "NOT_CONFIGURED"
                base_hash = ""
        else:
            if base_info is None:
                baseline[p] = {
                    "sha256": cur_hash,
                    "size": size_b,
                    "mtime": cur_mtime,
                    "permissions": cur_perm,
                    "owner_group": cur_og,
                    "count": cnt,
                    "dir_count": dir_count,
                    "file_count": file_count,
                    "files": dict(cur_files),
                }
                needs_save_baseline = True
                status = "VALID"
                base_hash = cur_hash
            else:
                base_hash = base_info.get("sha256", "")
                base_perm = base_info.get("permissions", "")
                base_size = base_info.get("size", 0)
                base_og = base_info.get("owner_group", "")

                is_changed = False
                if is_dir:
                    base_files = base_info.get("files")
                    if base_files is None:
                        base_info["files"] = dict(cur_files)
                        base_files = base_info["files"]
                        needs_save_baseline = True

                    if cur_hash != base_hash or len(cur_files) != len(base_files):
                        is_changed = True
                    else:
                        for rf, cf in cur_files.items():
                            bf = base_files.get(rf)
                            if not bf:
                                is_changed = True
                                break
                            is_vol = cf.get("is_volatile", False) or bf.get("is_volatile", False)
                            if is_vol:
                                # Berkas volatil: hanya awasi integritas hak akses dan kepemilikan fisik
                                if cf.get("perm") != bf.get("perm") or cf.get("owner") != bf.get("owner") or cf.get("group") != bf.get("group"):
                                    is_changed = True
                                    break
                            else:
                                if cf.get("sha256") != bf.get("sha256") or cf.get("size") != bf.get("size") or cf.get("perm") != bf.get("perm") or cf.get("owner") != bf.get("owner"):
                                    is_changed = True
                                    break
                else:
                    # Auto-promosi fallback metadata hash ke SHA-256 asli saat atribut fisik terbukti identik
                    if base_hash.startswith("meta:") and len(cur_hash) == 64 and not cur_hash.startswith("meta:"):
                        parts = base_hash.split(":")
                        if len(parts) >= 4:
                            try:
                                if parts[1] == cur_perm and int(parts[2]) == size_b and abs(int(parts[3]) - cur_mtime) <= 2:
                                    base_info["sha256"] = cur_hash
                                    base_hash = cur_hash
                                    needs_save_baseline = True
                            except (ValueError, IndexError):
                                pass

                    is_vol_single = _is_volatile_fim_file(p, os.path.basename(p))
                    if is_vol_single:
                        if (cur_perm and base_perm and cur_perm != base_perm) or (cur_og and base_og and cur_og != base_og):
                            is_changed = True
                    else:
                        if (cur_hash and base_hash and cur_hash != base_hash) or (size_b != base_size) or (cur_perm and base_perm and cur_perm != base_perm) or (cur_og and base_og and cur_og != base_og):
                            is_changed = True

                status = "CHANGED" if is_changed else "VALID"

        paths_result.append({
            "path": p,
            "category": cat,
            "scope": sc,
            "status": status,
            "size_bytes": size_b,
            "size_human": size_human,
            "size_detail": size_detail,
            "is_dir": is_dir,
            "dir_count": dir_count,
            "file_count": file_count,
            "sha256_hash": base_hash if exists and p in baseline else cur_hash,
            "last_sha256_hash": cur_hash,
            "permissions": cur_perm,
            "owner_group": cur_og,
            "excludes": item_excludes,
            "last_checked_at": now_iso,
        })

    if needs_save_baseline:
        _save_fim_baseline(baseline)
    if needs_save_last_state:
        _save_fim_last_state(last_state)

    data = {
        "paths": paths_result,
        "events": events_result,
        "checked_at": now_iso,
    }
    _fim_cache["data"] = data
    _fim_cache["at"] = now
    return data


_syslog_cache: dict = {"at": 0.0, "data": []}


def collect_system_logs(lines: int = 25) -> list[dict]:
    """Kumpulkan log galat sistem kritis (journalctl priority err, crit, alert, emerg)."""
    now = time.monotonic()
    if _syslog_cache["data"] and now - _syslog_cache["at"] < 30:
        return _syslog_cache["data"]

    events: list[dict] = []
    # Jalankan journalctl -p 3 -r (0=emerg, 1=alert, 2=crit, 3=err, -r = terbaru di atas)
    res = _run_cmd(
        ["journalctl", "-p", "3", "-n", str(lines), "-r", "--no-pager", "-o", "json"],
        timeout=5,
    )
    if res and res.returncode == 0:
        for ln in res.stdout.splitlines():
            if not ln.strip():
                continue
            try:
                d = json.loads(ln)
                ts = d.get("__REALTIME_TIMESTAMP")
                time_str = ""
                if ts:
                    try:
                        dt = datetime.fromtimestamp(int(ts) / 1000000.0, timezone.utc)
                        time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except Exception:
                        time_str = str(ts)
                unit = d.get("_SYSTEMD_UNIT") or d.get("SYSLOG_IDENTIFIER") or "-"
                msg = (d.get("MESSAGE") or "").strip()[:400]
                try:
                    prio = int(d.get("PRIORITY", 3))
                except Exception:
                    prio = 3
                events.append({
                    "time": time_str,
                    "unit": unit,
                    "message": msg,
                    "priority": prio,
                })
            except Exception:
                continue

    _syslog_cache["data"] = events
    _syslog_cache["at"] = now
    return events


_avail_logs_cache: dict = {"at": 0.0, "data": []}


def collect_available_logs() -> list[dict]:
    """Mendeteksi berkas log yang secara nyata ada di filesystem host klien secara dinamis (bebas hardcode kaku)."""
    now = time.monotonic()
    if _avail_logs_cache["data"] and now - _avail_logs_cache["at"] < 45:
        return _avail_logs_cache["data"]

    avail: list[dict] = []
    seen_paths = set()

    def _add_log(log_id: str, group: str, name: str, path: str):
        if path and path not in seen_paths and os.path.isfile(path):
            seen_paths.add(path)
            avail.append({"id": log_id, "group": group, "name": name, "desc": path})

    # 1. Log Keamanan & Sistem Baku
    auth_file = AUTH_FILE if os.path.isfile(AUTH_FILE) else ("/var/log/secure" if os.path.isfile("/var/log/secure") else "")
    if auth_file:
        _add_log("AUTH", "Security & System", "SSH & Sudo Authentication Log", auth_file)

    syslog_file = SYSLOG_FILE if os.path.isfile(SYSLOG_FILE) else ("/var/log/messages" if os.path.isfile("/var/log/messages") else "")
    if syslog_file:
        _add_log("SYSLOG", "Security & System", "System Syslog", syslog_file)

    for pkg_cand, pkg_name in [
        ("/var/log/dpkg.log", "Package History (dpkg.log)"),
        ("/var/log/apt/history.log", "APT History (history.log)"),
        ("/var/log/dnf.log", "DNF History (dnf.log)"),
        ("/var/log/yum.log", "YUM History (yum.log)"),
        ("/var/log/pacman.log", "Pacman History (pacman.log)"),
    ]:
        if os.path.isfile(pkg_cand):
            _add_log("DPKG", "Security & System", pkg_name, pkg_cand)
            break

    # 2. Penemuan Dinamis Berkas Log di /var/log/* (Web Server, Database, Layanan Aplikasi)
    if os.path.isdir("/var/log"):
        try:
            for entry in os.scandir("/var/log"):
                if entry.is_dir(follow_symlinks=False) and not entry.name.startswith("."):
                    sub_name = entry.name.lower()
                    if any(w in sub_name for w in ("nginx", "apache", "httpd", "caddy", "lighttpd", "traefik")):
                        grp = "Web Server"
                    elif any(db in sub_name for db in ("mysql", "mariadb", "postgres", "redis", "mongo")):
                        grp = "Database"
                    elif any(m in sub_name for m in ("mail", "postfix", "exim")):
                        grp = "Mail Server"
                    else:
                        grp = f"Service ({entry.name})"

                    try:
                        for sub_f in os.scandir(entry.path):
                            if sub_f.is_file() and sub_f.name.endswith(".log") and not sub_f.name.startswith("."):
                                f_lower = sub_f.name.lower()
                                if any(f_lower.endswith(sfx) for sfx in (".gz", ".1", ".2", ".old", ".bak")):
                                    continue
                                clean_stem = sub_f.name[:-4].replace("-", "_").upper()
                                log_id = f"{entry.name.upper()}_{clean_stem}"
                                disp_name = f"{entry.name.capitalize()} {sub_f.name[:-4].capitalize()} Log"
                                _add_log(log_id, grp, disp_name, sub_f.path)
                    except Exception:
                        pass
        except Exception:
            pass

    avail.append({"id": "SYSTEM_ERRORS", "group": "Security & System", "name": "Critical System Error Journal", "desc": "journalctl -p 0..3"})

    _avail_logs_cache["at"] = now
    _avail_logs_cache["data"] = avail
    return avail


# ---------------------------------------------------------------------------
# Deteksi Pola Log Kritis Kernel & Sistem (OOM Killer, Storage I/O, Segfault)
# ---------------------------------------------------------------------------
_RE_OOM_KERNEL = re.compile(
    r"(?:Out of memory:\s*Kill(?:ed)?\s*process\s*(\d+)\s*\(([^)]+)\)|oom-kill:.*?task=([^\s,]+),\s*pid=(\d+))",
    re.IGNORECASE,
)
_RE_OOM_SYSTEMD = re.compile(
    r"(\S+\.service):\s*A process of this unit has been killed by the OOM killer",
    re.IGNORECASE,
)
_RE_DISK_IO = re.compile(
    r"(?:blk_update_request:\s*I/O error,\s*dev\s*([a-zA-Z0-9_\/]+)|Buffer I/O error on (?:dev|device)\s*([a-zA-Z0-9_\/]+)|(?:EXT4|XFS|BTRFS)[- ](?:fs )?error.*?device\s*([a-zA-Z0-9_\/]+)|Remounting filesystem read-only)",
    re.IGNORECASE,
)
_RE_SEGFAULT = re.compile(
    r"(\S+)\[(\d+)\]:\s*segfault at [0-9a-fA-F]+\s+ip\s+[0-9a-fA-F]+\s+sp\s+[0-9a-fA-F]+",
    re.IGNORECASE,
)
_RE_PANIC = re.compile(
    r"(?:Kernel panic - not syncing:\s*(.*)|\[Hardware Error\]:\s*(Machine check events logged.*))",
    re.IGNORECASE,
)

_kernel_events_cache: dict = {"at": 0.0, "data": {}}


def _read_vmstat_oom() -> int:
    try:
        with open("/proc/vmstat", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("oom_kill "):
                    return int(line.split()[1])
    except Exception:
        pass
    return 0


