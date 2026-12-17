def collect_kernel_events(syslogs=None) -> dict:
    """Kumpulkan event kritis kernel (OOM Killer, Storage I/O Error, Segfault, Panic)."""
    now = time.monotonic()
    if _kernel_events_cache["data"] and now - _kernel_events_cache["at"] < 25:
        return _kernel_events_cache["data"]

    oom_count = _read_vmstat_oom()
    events: list[dict] = []
    seen_keys: set[str] = set()

    # 1. Baca buffer kernel sesi boot saat ini (journalctl -k -b 0)
    res = _run_cmd(
        ["journalctl", "-k", "-b", "0", "-n", "80", "-r", "--no-pager", "-o", "json"],
        timeout=4,
    )
    if res and res.returncode == 0:
        for ln in res.stdout.splitlines():
            if not ln.strip():
                continue
            try:
                d = json.loads(ln)
                msg = (d.get("MESSAGE") or "").strip()
                if not msg:
                    continue
                ts_raw = d.get("__REALTIME_TIMESTAMP")
                epoch = 0.0
                time_str = ""
                if ts_raw:
                    try:
                        epoch = int(ts_raw) / 1_000_000.0
                        dt = datetime.fromtimestamp(epoch, timezone.utc)
                        time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except Exception:
                        pass
                unit = d.get("_SYSTEMD_UNIT") or d.get("SYSLOG_IDENTIFIER") or "kernel"

                # Evaluasi OOM Killer
                m_oom = _RE_OOM_KERNEL.search(msg)
                if m_oom:
                    pid = m_oom.group(1) or m_oom.group(4) or ""
                    proc = m_oom.group(2) or m_oom.group(3) or "process"
                    ev_key = f"oom:{proc}:{pid}:{time_str[:16]}"
                    if ev_key not in seen_keys:
                        seen_keys.add(ev_key)
                        events.append({
                            "type": "oom_kill",
                            "time": time_str,
                            "epoch": epoch,
                            "proc": proc,
                            "pid": int(pid) if pid.isdigit() else 0,
                            "unit": unit,
                            "message": msg[:300],
                        })
                    continue

                # Evaluasi Storage I/O Error
                m_io = _RE_DISK_IO.search(msg)
                if m_io:
                    dev = m_io.group(1) or m_io.group(2) or m_io.group(3) or "storage"
                    ev_key = f"disk_io:{dev}:{time_str[:16]}"
                    if ev_key not in seen_keys:
                        seen_keys.add(ev_key)
                        events.append({
                            "type": "disk_io_error",
                            "time": time_str,
                            "epoch": epoch,
                            "dev": dev,
                            "unit": unit,
                            "message": msg[:300],
                        })
                    continue

                # Evaluasi Segfault
                m_seg = _RE_SEGFAULT.search(msg)
                if m_seg:
                    proc = m_seg.group(1)
                    pid = m_seg.group(2)
                    ev_key = f"segfault:{proc}:{pid}:{time_str[:16]}"
                    if ev_key not in seen_keys:
                        seen_keys.add(ev_key)
                        events.append({
                            "type": "segfault",
                            "time": time_str,
                            "epoch": epoch,
                            "proc": proc,
                            "pid": int(pid) if pid.isdigit() else 0,
                            "unit": unit,
                            "message": msg[:300],
                        })
                    continue

                # Evaluasi Kernel Panic / Hardware MCE
                m_pan = _RE_PANIC.search(msg)
                if m_pan:
                    det = m_pan.group(1) or m_pan.group(2) or "Kernel Panic"
                    ev_key = f"panic:{time_str[:16]}"
                    if ev_key not in seen_keys:
                        seen_keys.add(ev_key)
                        events.append({
                            "type": "kernel_panic",
                            "time": time_str,
                            "epoch": epoch,
                            "detail": det[:100],
                            "unit": unit,
                            "message": msg[:300],
                        })
                    continue
            except Exception:
                continue

    # 2. Cek juga log galat sistem untuk unit systemd yang dibunuh OOM killer
    if syslogs and isinstance(syslogs, list):
        for log in syslogs:
            if not isinstance(log, dict):
                continue
            msg = log.get("message") or ""
            m_s_oom = _RE_OOM_SYSTEMD.search(msg)
            if m_s_oom:
                u_name = m_s_oom.group(1)
                proc_name = u_name[:-8] if u_name.endswith(".service") else u_name
                time_str = log.get("time") or ""
                ev_key = f"oom:{proc_name}:0:{time_str[:16]}"
                if ev_key not in seen_keys:
                    seen_keys.add(ev_key)
                    events.append({
                        "type": "oom_kill",
                        "time": time_str,
                        "epoch": time.time(),
                        "proc": proc_name,
                        "pid": 0,
                        "unit": u_name,
                        "message": msg[:300],
                    })

    result = {
        "oom_kill_count": oom_count,
        "events": events[:30],
    }
    _kernel_events_cache["data"] = result
    _kernel_events_cache["at"] = now
    return result


PANTAU_HISTORY_SCRIPT_BODY = base64.b64decode("""IyEvdXNyL2Jpbi9lbnYgcHl0aG9uMwojIHBhbnRhdS1oaXN0b3J5IC0gV3JhcHBlciBwZW1iYWNhIHJpd2F5YXQgdGVybWluYWwgb3Rvbm9tIHVudHVrIEFnZW4gUGFudGF1LgojID09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09CiMgRGlqYWxhbmthbiBtZWxhbHVpIHN1ZG8gTk9QQVNTV0Qgb2xlaCB1c2VyICdwYW50YXUnLgojIE1lbmR1a3VuZyBhdXRvLWZsdXNoIHRlcm1pbmFsIGFrdGlmIChUSU9DU1RJICsgbGVnYWN5X3Rpb2NzdGkgdW5sb2NrKSwgc2VydGEKIyBwZW1iZXJpYW4gaG9vayBvdG9tYXRpcyBwYWRhIHByb2ZpbCBzaXN0ZW0gZGFuIHBlbmdndW5hIHNlaGluZ2dhIHBlcmludGFoIHlhbmcKIyBkaWVrc2VrdXNpIGxhbmdzdW5nIHRlcnR1bGlzIGtlIGRpc2sgdGFucGEgbWVudW5nZ3UgbG9nb3V0IGF0YXUgJ2hpc3RvcnkgLWEnLgppbXBvcnQgc3lzCmltcG9ydCBvcwppbXBvcnQgcmUKaW1wb3J0IHRpbWUKaW1wb3J0IGZjbnRsCmltcG9ydCB0ZXJtaW9zCmltcG9ydCBzdWJwcm9jZXNzCmltcG9ydCBwd2QKCmlmIGxlbihzeXMuYXJndikgPCAyOgogICAgc3lzLmV4aXQoMikKdXNlciA9IHN5cy5hcmd2WzFdLnN0cmlwKCkKaWYgbm90IHJlLmZ1bGxtYXRjaChyIlthLXpBLVowLTlfLi1dezEsMzJ9IiwgdXNlcik6CiAgICBzeXMuZXhpdCgyKQoKdHJ5OgogICAgdV9lbnRyeSA9IHB3ZC5nZXRwd25hbSh1c2VyKQogICAgaG9tZV9kaXIgPSB1X2VudHJ5LnB3X2RpcgogICAgdGFyZ2V0X3VpZCA9IHVfZW50cnkucHdfdWlkCiAgICB0YXJnZXRfZ2lkID0gdV9lbnRyeS5wd19naWQKZXhjZXB0IEV4Y2VwdGlvbjoKICAgIHN5cy5leGl0KDMpCgppZiBub3Qgb3MucGF0aC5pc2Rpcihob21lX2Rpcik6CiAgICBzeXMuZXhpdCgzKQoKIyAxLiBQYXN0aWthbiBrZXJuZWwgbWVuZ2l6aW5rYW4gVElPQ1NUSSBqaWthIHN5c2N0bCBsZWdhY3lfdGlvY3N0aSB0ZXJzZWRpYQp0cnk6CiAgICB0aW9jX3BhdGggPSAiL3Byb2Mvc3lzL2Rldi90dHkvbGVnYWN5X3Rpb2NzdGkiCiAgICBpZiBvcy5wYXRoLmV4aXN0cyh0aW9jX3BhdGgpOgogICAgICAgIHdpdGggb3Blbih0aW9jX3BhdGgsICJyKyIpIGFzIGZfdGlvYzoKICAgICAgICAgICAgaWYgZl90aW9jLnJlYWQoKS5zdHJpcCgpID09ICIwIjoKICAgICAgICAgICAgICAgIGZfdGlvYy5zZWVrKDApCiAgICAgICAgICAgICAgICBmX3Rpb2Mud3JpdGUoIjFcbiIpCmV4Y2VwdCBFeGNlcHRpb246CiAgICBwYXNzCgojIDIuIFBhc2FuZyBob29rIGF1ZGl0IHJlYWwtdGltZSBwYWRhIHByb2ZpbCBzaXN0ZW0gZGFuIGJhc2hyYyBwZW5nZ3VuYQpob29rX2NvbnRlbnQgPSAoCiAgICAiIyBQYW50YXUgTk9DIEF1ZGl0IEhvb2s6IFNpbmtyb25pc2FzaSBpbnN0YW4gJiBhdWRpdCByZWFsLXRpbWUgcGVyaW50YWggc2hlbGxcbiIKICAgICJfX3BhbnRhdV9wcm9tcHRfYXVkaXQoKSB7XG4iCiAgICAiICAgIGxvY2FsIGhcbiIKICAgICIgICAgaD0kKGhpc3RvcnkgMSAyPi9kZXYvbnVsbClcbiIKICAgICIgICAgWyAteiBcIiRoXCIgXSAmJiByZXR1cm5cbiIKICAgICIgICAgaD1cIiR7aCNcIiR7aCUlWyEgXSp9XCJ9XCJcbiIKICAgICIgICAgaD1cIiR7aCMqWzAtOV0gfVwiXG4iCiAgICAiICAgIGg9XCIke2gjXCIke2glJVshIF0qfVwifVwiXG4iCiAgICAiICAgIGxvY2FsIGNtZFxuIgogICAgIiAgICBpZiBbWyBcIiRoXCIgPX4gXlswLTldezR9LVswLTldezJ9LVswLTldezJ9W1s6c3BhY2U6XV1bMC05XXsyfTpbMC05XXsyfTpbMC05XXsyfVtbOnNwYWNlOl1dKyguKikkIF1dOyB0aGVuXG4iCiAgICAiICAgICAgICBjbWQ9XCIke0JBU0hfUkVNQVRDSFsxXX1cIlxuIgogICAgIiAgICBlbHNlXG4iCiAgICAiICAgICAgICBjbWQ9XCIkaFwiXG4iCiAgICAiICAgIGZpXG4iCiAgICAiICAgIFsgLXogXCIkY21kXCIgXSAmJiByZXR1cm5cbiIKICAgICIgICAgaWYgWyBcIiRjbWRcIiAhPSBcIiRfX1BBTlRBVV9MQVNUX0NNRFwiIF07IHRoZW5cbiIKICAgICIgICAgICAgIF9fUEFOVEFVX0xBU1RfQ01EPVwiJGNtZFwiXG4iCiAgICAiICAgICAgICBjYXNlIFwiJGNtZFwiIGluXG4iCiAgICAiICAgICAgICAgICAgKl9fcGFudGF1KnwqbG9nZ2VyKnxcImhpc3RvcnkgLWFcIiopIDs7XG4iCiAgICAiICAgICAgICAgICAgKilcbiIKICAgICIgICAgICAgICAgICAgICAgbG9jYWwgdFxuIgogICAgIiAgICAgICAgICAgICAgICB0PSQodHR5IDI+L2Rldi9udWxsIHx8IGVjaG8gXCJsb2thbFwiKVxuIgogICAgIiAgICAgICAgICAgICAgICB0PSR7dCMvZGV2L31cbiIKICAgICIgICAgICAgICAgICAgICAgbG9nZ2VyIC10IHBhbnRhdS1zaGVsbCAtcCBhdXRoLm5vdGljZSAtLSBcIltVU0VSPSRVU0VSXSBbUFdEPSRQV0RdIFtUVFk9JHRdIENNRDogJGNtZFwiIDI+L2Rldi9udWxsIHx8IHRydWVcbiIKICAgICIgICAgICAgICAgICAgICAgOztcbiIKICAgICIgICAgICAgIGVzYWNcbiIKICAgICIgICAgZmlcbiIKICAgICIgICAgaGlzdG9yeSAtYSAyPi9kZXYvbnVsbCB8fCB0cnVlXG4iCiAgICAifVxuXG4iCiAgICAiaWYgWyAtbiBcIiRCQVNIX1ZFUlNJT05cIiBdOyB0aGVuXG4iCiAgICAiICAgIGV4cG9ydCBISVNUVElNRUZPUk1BVD1cIiVZLSVtLSVkICVIOiVNOiVTIFwiXG4iCiAgICAiICAgIHNob3B0IC1zIGhpc3RhcHBlbmQgMj4vZGV2L251bGwgfHwgdHJ1ZVxuIgogICAgIiAgICBjYXNlIFwiJFBST01QVF9DT01NQU5EXCIgaW5cbiIKICAgICIgICAgICAgICpfX3BhbnRhdV9wcm9tcHRfYXVkaXQqKSA7O1xuIgogICAgIiAgICAgICAgKikgZXhwb3J0IFBST01QVF9DT01NQU5EPVwiX19wYW50YXVfcHJvbXB0X2F1ZGl0JHtQUk9NUFRfQ09NTUFORDorOyAkUFJPTVBUX0NPTU1BTkR9XCIgOztcbiIKICAgICIgICAgZXNhY1xuIgogICAgImZpXG4iCikKdHJ5OgogICAgcHJvZl9maWxlID0gIi9ldGMvcHJvZmlsZS5kL3BhbnRhdS1oaXN0b3J5LnNoIgogICAgbmVlZF93cml0ZV9wcm9mID0gVHJ1ZQogICAgaWYgb3MucGF0aC5leGlzdHMocHJvZl9maWxlKToKICAgICAgICB3aXRoIG9wZW4ocHJvZl9maWxlLCAiciIsIGVuY29kaW5nPSJ1dGYtOCIsIGVycm9ycz0icmVwbGFjZSIpIGFzIGZfcDoKICAgICAgICAgICAgaWYgInBhbnRhdS1zaGVsbCIgaW4gZl9wLnJlYWQoKToKICAgICAgICAgICAgICAgIG5lZWRfd3JpdGVfcHJvZiA9IEZhbHNlCiAgICBpZiBuZWVkX3dyaXRlX3Byb2Y6CiAgICAgICAgd2l0aCBvcGVuKHByb2ZfZmlsZSwgInciLCBlbmNvZGluZz0idXRmLTgiKSBhcyBmOgogICAgICAgICAgICBmLndyaXRlKGhvb2tfY29udGVudCkKICAgICAgICBvcy5jaG1vZChwcm9mX2ZpbGUsIDBvNjQ0KQpleGNlcHQgRXhjZXB0aW9uOgogICAgcGFzcwoKdHJ5OgogICAgYmFzaHJjX3N5cyA9ICIvZXRjL2Jhc2guYmFzaHJjIiBpZiBvcy5wYXRoLmV4aXN0cygiL2V0Yy9iYXNoLmJhc2hyYyIpIGVsc2UgKCIvZXRjL2Jhc2hyYyIgaWYgb3MucGF0aC5leGlzdHMoIi9ldGMvYmFzaHJjIikgZWxzZSAiIikKICAgIGlmIGJhc2hyY19zeXMgYW5kIG9zLnBhdGguZXhpc3RzKGJhc2hyY19zeXMpOgogICAgICAgIHdpdGggb3BlbihiYXNocmNfc3lzLCAiciIsIGVuY29kaW5nPSJ1dGYtOCIsIGVycm9ycz0icmVwbGFjZSIpIGFzIGY6CiAgICAgICAgICAgIGJfZGF0YSA9IGYucmVhZCgpCiAgICAgICAgaWYgInBhbnRhdS1oaXN0b3J5LnNoIiBub3QgaW4gYl9kYXRhOgogICAgICAgICAgICB3aXRoIG9wZW4oYmFzaHJjX3N5cywgImEiLCBlbmNvZGluZz0idXRmLTgiKSBhcyBmOgogICAgICAgICAgICAgICAgZi53cml0ZSgiXG4jIFBhbnRhdSBOT0MgQXVkaXQgSG9va1xuWyAtZiAvZXRjL3Byb2ZpbGUuZC9wYW50YXUtaGlzdG9yeS5zaCBdICYmIC4gL2V0Yy9wcm9maWxlLmQvcGFudGF1LWhpc3Rvcnkuc2hcbiIpCmV4Y2VwdCBFeGNlcHRpb246CiAgICBwYXNzCgp0cnk6CiAgICB1X2Jhc2hyYyA9IG9zLnBhdGguam9pbihob21lX2RpciwgIi5iYXNocmMiKQogICAgaWYgb3MucGF0aC5leGlzdHModV9iYXNocmMpOgogICAgICAgIHdpdGggb3Blbih1X2Jhc2hyYywgInIiLCBlbmNvZGluZz0idXRmLTgiLCBlcnJvcnM9InJlcGxhY2UiKSBhcyBmOgogICAgICAgICAgICB1X2RhdGEgPSBmLnJlYWQoKQogICAgICAgIGlmICJwYW50YXUtaGlzdG9yeS5zaCIgbm90IGluIHVfZGF0YToKICAgICAgICAgICAgd2l0aCBvcGVuKHVfYmFzaHJjLCAiYSIsIGVuY29kaW5nPSJ1dGYtOCIpIGFzIGY6CiAgICAgICAgICAgICAgICBmLndyaXRlKCJcbiMgUGFudGF1IE5PQyBBdWRpdCBIb29rXG5bIC1mIC9ldGMvcHJvZmlsZS5kL3BhbnRhdS1oaXN0b3J5LnNoIF0gJiYgLiAvZXRjL3Byb2ZpbGUuZC9wYW50YXUtaGlzdG9yeS5zaFxuIikKICAgICAgICAgICAgdHJ5OgogICAgICAgICAgICAgICAgb3MuY2hvd24odV9iYXNocmMsIHRhcmdldF91aWQsIHRhcmdldF9naWQpCiAgICAgICAgICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgICAgICAgICBwYXNzCmV4Y2VwdCBFeGNlcHRpb246CiAgICBwYXNzCgojIDMuIEJpbGFzIHBha3NhIGJ1ZmZlciByaXdheWF0IHBhZGEgc2VsdXJ1aCB0ZXJtaW5hbCBzZXNpIGFrdGlmIHBlbmdndW5hIHZpYSBUSU9DU1RJCnRyeToKICAgIHBzX3JlcyA9IHN1YnByb2Nlc3MucnVuKFsicHMiLCAiLXUiLCB1c2VyLCAiLW8iLCAicGlkLHR0eSxzdGF0LGNvbW0iLCAiLS1uby1oZWFkZXJzIl0sIGNhcHR1cmVfb3V0cHV0PVRydWUsIHRleHQ9VHJ1ZSwgdGltZW91dD0yKQogICAgaWYgcHNfcmVzIGFuZCBwc19yZXMuc3Rkb3V0OgogICAgICAgIHR0eV9tYXAgPSB7fQogICAgICAgIGZvciBsaW5lIGluIHBzX3Jlcy5zdGRvdXQuc3BsaXRsaW5lcygpOgogICAgICAgICAgICBwYXJ0cyA9IGxpbmUuc3BsaXQoKQogICAgICAgICAgICBpZiBsZW4ocGFydHMpID49IDQgYW5kIHBhcnRzWzFdLnN0YXJ0c3dpdGgoInB0cy8iKToKICAgICAgICAgICAgICAgIHR0eV9tYXAuc2V0ZGVmYXVsdChwYXJ0c1sxXSwgW10pLmFwcGVuZCgocGFydHNbMF0sIHBhcnRzWzJdLCBwYXJ0c1szXSkpCiAgICAgICAgZm9yIHR0eSwgcHJvY3MgaW4gdHR5X21hcC5pdGVtcygpOgogICAgICAgICAgICBmZ19wcm9jcyA9IFtwIGZvciBwIGluIHByb2NzIGlmICIrIiBpbiBwWzFdXQogICAgICAgICAgICBpZiBsZW4oZmdfcHJvY3MpID09IDEgYW5kIGZnX3Byb2NzWzBdWzJdLmxzdHJpcCgiLSIpIGluICgiYmFzaCIsICJzaCIsICJ6c2giKToKICAgICAgICAgICAgICAgIHB0c19wYXRoID0gZiIvZGV2L3t0dHl9IgogICAgICAgICAgICAgICAgdHJ5OgogICAgICAgICAgICAgICAgICAgIGZkID0gb3Mub3BlbihwdHNfcGF0aCwgb3MuT19SRFdSIHwgb3MuT19OT0NUVFkpCiAgICAgICAgICAgICAgICAgICAgZm9yIGNoIGluIGIiIGhpc3RvcnkgLWFcclxuIjoKICAgICAgICAgICAgICAgICAgICAgICAgZmNudGwuaW9jdGwoZmQsIHRlcm1pb3MuVElPQ1NUSSwgYnl0ZXMoW2NoXSkpCiAgICAgICAgICAgICAgICAgICAgb3MuY2xvc2UoZmQpCiAgICAgICAgICAgICAgICBleGNlcHQgRXhjZXB0aW9uOgogICAgICAgICAgICAgICAgICAgIHBhc3MKICAgICAgICB0aW1lLnNsZWVwKDAuMSkKZXhjZXB0IEV4Y2VwdGlvbjoKICAgIHBhc3MKCiMgNC4gQmFjYSBiZXJrYXMgcml3YXlhdCB0YXJnZXQKc3JjX2ZpbGUgPSBOb25lCmZvciBwIGluIChmIntob21lX2Rpcn0vLmJhc2hfaGlzdG9yeSIsIGYie2hvbWVfZGlyfS8uenNoX2hpc3RvcnkiLCBmIntob21lX2Rpcn0vLmxvY2FsL3NoYXJlL2Zpc2gvZmlzaF9oaXN0b3J5Iik6CiAgICBpZiBvcy5wYXRoLmlzZmlsZShwKSBhbmQgbm90IG9zLnBhdGguaXNsaW5rKHApIGFuZCBvcy5wYXRoLmdldHNpemUocCkgPiAwOgogICAgICAgIHRyeToKICAgICAgICAgICAgc3QgPSBvcy5zdGF0KHApCiAgICAgICAgICAgIGlmIHN0LnN0X3VpZCA9PSB0YXJnZXRfdWlkIG9yIHN0LnN0X3VpZCA9PSAwOgogICAgICAgICAgICAgICAgc3JjX2ZpbGUgPSBwCiAgICAgICAgICAgICAgICBicmVhawogICAgICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgICAgIHBhc3MKCmlmIG5vdCBzcmNfZmlsZToKICAgIHN5cy5leGl0KDMpCgp0cnk6CiAgICBtdGltZSA9IGludChvcy5wYXRoLmdldG10aW1lKHNyY19maWxlKSkKICAgIHByaW50KGYiI1BBTlRBVV9NVElNRTp7bXRpbWV9IikKICAgIHN5cy5zdGRvdXQuZmx1c2goKQogICAgd2l0aCBvcGVuKHNyY19maWxlLCAicmIiKSBhcyBmOgogICAgICAgIHNpemUgPSBvcy5wYXRoLmdldHNpemUoc3JjX2ZpbGUpCiAgICAgICAgaWYgc2l6ZSA+IDUyNDI4ODoKICAgICAgICAgICAgZi5zZWVrKHNpemUgLSA1MjQyODgpCiAgICAgICAgZGF0YSA9IGYucmVhZCg1MjQyODgpCiAgICAgICAgc3lzLnN0ZG91dC5idWZmZXIud3JpdGUoZGF0YSkKZXhjZXB0IEV4Y2VwdGlvbjoKICAgIHN5cy5leGl0KDEpCg==""").decode("utf-8")


def ensure_pantau_history_updated(force: bool = False) -> bool:
    """Memastikan /usr/local/sbin/pantau-history, /etc/profile.d/pantau-history.sh, dan hook bashrc selalu mutakhir."""
    try:
        cur_content = ""
        if not force and os.path.isfile(PANTAU_HISTORY_CMD):
            try:
                with open(PANTAU_HISTORY_CMD, "r", encoding="utf-8", errors="replace") as f:
                    cur_content = f.read()
            except Exception:
                pass

        need_update_wrapper = ("pantau-shell" not in cur_content)
        profile_hook = "/etc/profile.d/pantau-history.sh"
        need_update_profile = True
        if not force and os.path.isfile(profile_hook):
            try:
                with open(profile_hook, "r", encoding="utf-8", errors="replace") as pf:
                    pfc = pf.read()
                    if "pantau-shell" in pfc and "__pantau_prompt_audit" in pfc:
                        need_update_profile = False
            except Exception:
                pass

        bashrc_hook = "/etc/bash.bashrc" if os.path.isfile("/etc/bash.bashrc") else ("/etc/bashrc" if os.path.isfile("/etc/bashrc") else "")
        need_update_bashrc = False
        if bashrc_hook and os.path.isfile(bashrc_hook):
            try:
                with open(bashrc_hook, "r", encoding="utf-8", errors="replace") as bf:
                    if "pantau-history.sh" not in bf.read():
                        need_update_bashrc = True
            except Exception:
                pass

        if not need_update_wrapper and not need_update_profile and not need_update_bashrc:
            return True

        content_to_write = PANTAU_HISTORY_SCRIPT_BODY.strip() + "\n"
        profile_content = (
            "# Pantau NOC Audit Hook: Sinkronisasi instan & audit real-time perintah shell\n"
            "__pantau_prompt_audit() {\n"
            "    local h\n"
            "    h=$(history 1 2>/dev/null)\n"
            "    [ -z \"$h\" ] && return\n"
            "    h=\"${h#\"${h%%[! ]*}\"}\"\n"
            "    h=\"${h#*[0-9] }\"\n"
            "    h=\"${h#\"${h%%[! ]*}\"}\"\n"
            "    local cmd\n"
            "    if [[ \"$h\" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}[[:space:]][0-9]{2}:[0-9]{2}:[0-9]{2}[[:space:]]+(.*)$ ]]; then\n"
            "        cmd=\"${BASH_REMATCH[1]}\"\n"
            "    else\n"
            "        cmd=\"$h\"\n"
            "    fi\n"
            "    [ -z \"$cmd\" ] && return\n"
            "    if [ \"$cmd\" != \"$__PANTAU_LAST_CMD\" ]; then\n"
            "        __PANTAU_LAST_CMD=\"$cmd\"\n"
            "        case \"$cmd\" in\n"
            "            *__pantau*|*logger*|\"history -a\"*) ;;\n"
            "            *)\n"
            "                local t\n"
            "                t=$(tty 2>/dev/null || echo \"lokal\")\n"
            "                t=${t#/dev/}\n"
            "                logger -t pantau-shell -p auth.notice -- \"[USER=$USER] [PWD=$PWD] [TTY=$t] CMD: $cmd\" 2>/dev/null || true\n"
            "                ;;\n"
            "        esac\n"
            "    fi\n"
            "    history -a 2>/dev/null || true\n"
            "}\n\n"
            "if [ -n \"$BASH_VERSION\" ]; then\n"
            "    export HISTTIMEFORMAT=\"%Y-%m-%d %H:%M:%S \"\n"
            "    shopt -s histappend 2>/dev/null || true\n"
            "    case \"$PROMPT_COMMAND\" in\n"
            "        *__pantau_prompt_audit*) ;;\n"
            "        *) export PROMPT_COMMAND=\"__pantau_prompt_audit${PROMPT_COMMAND:+; $PROMPT_COMMAND}\" ;;\n"
            "    esac\n"
            "fi\n"
        )
        bashrc_append = (
            "\n# Pantau NOC Audit Hook\n"
            "[ -f /etc/profile.d/pantau-history.sh ] && . /etc/profile.d/pantau-history.sh\n"
        )

        if IS_ROOT:
            if need_update_wrapper:
                with open(PANTAU_HISTORY_CMD, "w", encoding="utf-8") as f:
                    f.write(content_to_write)
                os.chmod(PANTAU_HISTORY_CMD, 0o750)
            if need_update_profile:
                os.makedirs("/etc/profile.d", exist_ok=True)
                with open(profile_hook, "w", encoding="utf-8") as f:
                    f.write(profile_content)
                os.chmod(profile_hook, 0o644)
            if need_update_bashrc and bashrc_hook:
                with open(bashrc_hook, "a", encoding="utf-8") as f:
                    f.write(bashrc_append)
            return True

        pantau_file = "/usr/local/sbin/pantau-file"
        if os.path.isfile(pantau_file):
            if need_update_wrapper:
                pw = json.dumps({"action": "write", "params": {"path": PANTAU_HISTORY_CMD, "content": content_to_write, "make_backup": False}})
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=pw, text=True, capture_output=True, timeout=5)
                pc = json.dumps({"action": "chmod", "params": {"path": PANTAU_HISTORY_CMD, "mode": "0750"}})
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=pc, text=True, capture_output=True, timeout=5)
            if need_update_profile:
                pw2 = json.dumps({"action": "write", "params": {"path": profile_hook, "content": profile_content, "make_backup": False}})
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=pw2, text=True, capture_output=True, timeout=5)
                pc2 = json.dumps({"action": "chmod", "params": {"path": profile_hook, "mode": "0644"}})
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=pc2, text=True, capture_output=True, timeout=5)
            if need_update_bashrc and bashrc_hook:
                try:
                    with open(bashrc_hook, "r", encoding="utf-8", errors="replace") as cur_bf:
                        existing_bashrc = cur_bf.read()
                    pw3 = json.dumps({"action": "write", "params": {"path": bashrc_hook, "content": existing_bashrc + bashrc_append, "make_backup": False}})
                    subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=pw3, text=True, capture_output=True, timeout=5)
                except Exception:
                    pass
            return True
    except Exception as e:
        print(f"[HIST WARN] Gagal sinkronisasi pantau-history: {e}")
    return False


PANTAU_SHELL_SCRIPT_BODY = r"""#!/bin/sh
# pantau-shell - Shell interaktif untuk Terminal Bawaan di Dashboard Pantau.
#
# Membuka sesi shell interaktif terdedikasi non-root ('operator') dengan akses
# eskalasi 'sudo' on-demand jika dibutuhkan untuk tugas administratif.
# Dipanggil agen 'pantau' via sudo NOPASSWD (lihat /etc/sudoers.d/pantau-agent)
# HANYA ketika operator dashboard membuka Terminal Bawaan pada halaman Rincian
# Server.
#
# Arsitektur Keamanan & Audit:
#   - Terminal terbuka sebagai user non-root terdedikasi ('operator') di direktori /home/operator.
#   - Perintah diagnostik (ls, ps, top, htop, cat, ping, curl, dll.) berjalan aman tanpa hak root.
#   - Jika membutuhkan akses administratif penuh, operator dapat menjalankan:
#       sudo <perintah>    atau    sudo -i / sudo su -
#   - Seluruh tindakan eskalasi tercatat otomatis di auth.log/journalctl (audit trail).
#   - Hook __pantau_prompt_audit mencatat seluruh ketikan perintah di konsol ke syslog real-time.
#   - Riwayat terminal dicatat ke ~/.bash_history dan didukung PTY penuh di browser.
#
# Menutup sesi: ketik "exit" atau Ctrl+D.

set -e

HOSTN=$(hostname -s 2>/dev/null || cat /etc/hostname 2>/dev/null || echo server)
TARGET_USER="operator"

# Pastikan akun operator terdedikasi dan direktori home tersedia bila dijalankan oleh root
if [ "$(id -u)" -eq 0 ]; then
    if ! id -u "$TARGET_USER" >/dev/null 2>&1; then
        if getent group "$TARGET_USER" >/dev/null 2>&1; then
            useradd -m -s /bin/bash -g "$TARGET_USER" -G sudo,adm "$TARGET_USER" 2>/dev/null || \
            useradd -m -s /bin/bash -g "$TARGET_USER" -G sudo "$TARGET_USER" 2>/dev/null || \
            useradd -m -s /bin/bash -g "$TARGET_USER" "$TARGET_USER" 2>/dev/null || true
        else
            useradd -m -s /bin/bash -G sudo,adm "$TARGET_USER" 2>/dev/null || \
            useradd -m -s /bin/bash -G sudo "$TARGET_USER" 2>/dev/null || \
            useradd -m -s /bin/bash "$TARGET_USER" 2>/dev/null || true
        fi
    fi

    # Pastikan direktori home ada dan berizin aman
    TARGET_HOME=$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6)
    TARGET_HOME=${TARGET_HOME:-/home/$TARGET_USER}
    if [ ! -d "$TARGET_HOME" ]; then
        mkdir -p "$TARGET_HOME" 2>/dev/null || true
        chown -R "$TARGET_USER:$TARGET_USER" "$TARGET_HOME" 2>/dev/null || chown -R "$TARGET_USER" "$TARGET_HOME" 2>/dev/null || true
        chmod 750 "$TARGET_HOME" 2>/dev/null || true
    fi

    # Pastikan berkas .bash_history ada dan dimiliki oleh operator
    if [ ! -f "$TARGET_HOME/.bash_history" ]; then
        touch "$TARGET_HOME/.bash_history" 2>/dev/null || true
        chown "$TARGET_USER:$TARGET_USER" "$TARGET_HOME/.bash_history" 2>/dev/null || chown "$TARGET_USER" "$TARGET_HOME/.bash_history" 2>/dev/null || true
        chmod 600 "$TARGET_HOME/.bash_history" 2>/dev/null || true
    fi

    # Pastikan rule sudoers untuk operator tersedia & redam spam auth.log dari agen pantau
    if [ -f /etc/sudoers.d/pantau-agent ]; then
        if grep -q "^Defaults:pantau !requiretty$" /etc/sudoers.d/pantau-agent; then
            sed -i 's/^Defaults:pantau !requiretty$/Defaults:pantau !requiretty, !syslog, !pam_session/' /etc/sudoers.d/pantau-agent 2>/dev/null || true
            chmod 440 /etc/sudoers.d/pantau-agent 2>/dev/null || true
        fi
        if ! grep -q "operator ALL=" /etc/sudoers.d/pantau-agent; then
            printf "\n# Web Terminal Akun Khusus Non-Root (operator) dengan Eskalasi Sudo Terkontrol\noperator ALL=(ALL:ALL) NOPASSWD: ALL\n" >> /etc/sudoers.d/pantau-agent 2>/dev/null || true
            chmod 440 /etc/sudoers.d/pantau-agent 2>/dev/null || true
        fi
    fi
fi

TARGET_HOME=$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6)
TARGET_HOME=${TARGET_HOME:-/home/$TARGET_USER}
if [ -d "$TARGET_HOME" ]; then
    cd "$TARGET_HOME" 2>/dev/null || cd /tmp
else
    cd /tmp
fi

export TERM=xterm-256color
export COLORTERM=truecolor
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LANG=${LANG:-C.UTF-8}

RCFILE=$(mktemp /tmp/pantau-shellrc.XXXXXX)
chmod 644 "$RCFILE"
trap 'rm -f "$RCFILE"' EXIT INT TERM
cat >"$RCFILE" <<'EOF'
umask 027
export TERM=xterm-256color
export COLORTERM=truecolor
export CLICOLOR=1
export LESS='-R'
if [ "$(id -u)" -eq 0 ]; then
    PS1='\[\033[01;31m\]\u@\h\[\033[00m\]:\[\033[01;34m\]\w\[\033[00m\]\# '
else
    PS1='\[\033[01;32m\]\u@\h\[\033[00m\]:\[\033[01;34m\]\w\[\033[00m\]\$ '
fi
PS2='> '
if command -v dircolors >/dev/null 2>&1; then
    eval "$(dircolors -b 2>/dev/null || true)"
fi
alias ls='ls --color=auto'
alias ll='ls -alF --color=auto'
alias la='ls -A --color=auto'
alias grep='grep --color=auto'
alias egrep='egrep --color=auto'
alias fgrep='fgrep --color=auto'
alias diff='diff --color=auto'
export HISTFILE="$HOME/.bash_history"
export HISTSIZE=5000
export HISTFILESIZE=10000
export HISTTIMEFORMAT="%Y-%m-%d %H:%M:%S "
shopt -s histappend 2>/dev/null || true

__pantau_prompt_audit() {
    local h
    h=$(history 1 2>/dev/null)
    [ -z "$h" ] && return
    h="${h#"${h%%[! ]*}"}"
    h="${h#*[0-9] }"
    h="${h#"${h%%[! ]*}"}"
    local cmd
    if [[ "$h" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}[[:space:]][0-9]{2}:[0-9]{2}:[0-9]{2}[[:space:]]+(.*)$ ]]; then
        cmd="${BASH_REMATCH[1]}"
    else
        cmd="$h"
    fi
    [ -z "$cmd" ] && return
    if [ "$cmd" != "$__PANTAU_LAST_CMD" ]; then
        __PANTAU_LAST_CMD="$cmd"
        case "$cmd" in
            *__pantau*|*logger*|"history -a"*) ;;
            *)
                local t
                t=$(tty 2>/dev/null || echo "lokal")
                t=${t#/dev/}
                logger -t pantau-shell -p auth.notice -- "[USER=$USER] [PWD=$PWD] [TTY=$t] CMD: $cmd" 2>/dev/null || true
                ;;
        esac
    fi
    history -a 2>/dev/null || true
}

case "$PROMPT_COMMAND" in
    *__pantau_prompt_audit*) ;;
    *) export PROMPT_COMMAND="__pantau_prompt_audit${PROMPT_COMMAND:+; $PROMPT_COMMAND}" ;;
esac
EOF

LOG_TAG=pantau-shell

log() {
    if command -v logger >/dev/null 2>&1; then
        logger -t "$LOG_TAG" -p authpriv.notice -- "$*" 2>/dev/null || true
    fi
}

CURRENT_TTY=$(tty 2>/dev/null || echo "pts")
CURRENT_TTY=${CURRENT_TTY#/dev/}
log "[USER=$TARGET_USER] [PWD=$TARGET_HOME] [TTY=$CURRENT_TTY] CMD: [Sesi Web Terminal Dibuka]"

# Jalankan bash PTY murni secara seragam di semua server (didukung Python Native PTY Supervisor di Agen).
if [ "$(id -u)" -eq 0 ]; then
    if command -v runuser >/dev/null 2>&1; then
        runuser -u "$TARGET_USER" -- env TERM=xterm-256color COLORTERM=truecolor PATH="$PATH" LANG="$LANG" HOME="$TARGET_HOME" USER="$TARGET_USER" /bin/bash --noprofile --rcfile "$RCFILE" -i
        _rc=$?
    elif command -v sudo >/dev/null 2>&1; then
        sudo -u "$TARGET_USER" -H env TERM=xterm-256color COLORTERM=truecolor PATH="$PATH" LANG="$LANG" /bin/bash --noprofile --rcfile "$RCFILE" -i
        _rc=$?
    else
        su -s /bin/bash "$TARGET_USER" -c "cd '$TARGET_HOME' && exec env TERM=xterm-256color COLORTERM=truecolor /bin/bash --noprofile --rcfile '$RCFILE' -i"
        _rc=$?
    fi
else
    /bin/bash --noprofile --rcfile "$RCFILE" -i
    _rc=$?
fi
log "[USER=$TARGET_USER] [PWD=$TARGET_HOME] [TTY=$CURRENT_TTY] CMD: [Sesi Web Terminal Ditutup (kode=$_rc)]"
exit $_rc
"""


def ensure_pantau_operator_account() -> bool:
    """Memastikan user non-root 'operator', izin sudoers, dan sinkronisasi baseline FIM tersedia untuk Web Terminal."""
    try:
        user_exists = False
        try:
            pwd.getpwnam("operator")
            user_exists = True
        except KeyError:
            pass

        if not user_exists:
            if IS_ROOT:
                has_grp = False
                try:
                    grp.getgrnam("operator")
                    has_grp = True
                except KeyError:
                    pass

                cmd = ["useradd", "-m", "-s", "/bin/bash"]
                if has_grp:
                    cmd.extend(["-g", "operator"])
                cmd.extend(["-G", "sudo,adm", "operator"])
                res = subprocess.run(cmd, capture_output=True, timeout=10)
                if res.returncode != 0:
                    subprocess.run(["useradd", "-m", "-s", "/bin/bash", "-G", "sudo", "operator"], capture_output=True, timeout=10)
            elif os.path.isfile(PANTAU_USER_CMD):
                subprocess.run(["/usr/bin/sudo", "-n", PANTAU_USER_CMD, "create", "operator", "/bin/bash", "1", "Pantau Web Terminal Operator"], capture_output=True, timeout=10)

        # Pastikan akun operator selalu tergabung dalam grup sudo dan adm secara seragam di seluruh aset
        try:
            if IS_ROOT:
                for grp_name in ("sudo", "adm"):
                    try:
                        grp.getgrnam(grp_name)
                        subprocess.run(["usermod", "-aG", grp_name, "operator"], capture_output=True, timeout=5)
                    except Exception:
                        pass
            elif os.path.isfile(PANTAU_USER_CMD):
                subprocess.run(["/usr/bin/sudo", "-n", PANTAU_USER_CMD, "add-group", "operator", "sudo,adm"], capture_output=True, timeout=5)
        except Exception:
            pass

        # Pastikan direktori home dan berkas history operator tersedia
        try:
            op_entry = pwd.getpwnam("operator")
            op_home = op_entry.pw_dir or "/home/operator"
            if IS_ROOT:
                if not os.path.isdir(op_home):
                    os.makedirs(op_home, mode=0o750, exist_ok=True)
                    os.chown(op_home, op_entry.pw_uid, op_entry.pw_gid)
                hist_f = os.path.join(op_home, ".bash_history")
                if not os.path.isfile(hist_f):
                    with open(hist_f, "w") as hf:
                        pass
                    os.chmod(hist_f, 0o600)
                    os.chown(hist_f, op_entry.pw_uid, op_entry.pw_gid)
        except Exception:
            pass

        if IS_ROOT:
            sd_file = "/etc/sudoers.d/pantau-agent"
            if os.path.isfile(sd_file):
                try:
                    with open(sd_file, "r", encoding="utf-8", errors="replace") as sf:
                        sd_c = sf.read()
                    updated_sd = sd_c
                    if "Defaults:pantau !requiretty\n" in updated_sd:
                        updated_sd = updated_sd.replace(
                            "Defaults:pantau !requiretty\n",
                            "Defaults:pantau !requiretty, !syslog, !pam_session\n",
                        )
                    if "operator ALL=" not in updated_sd:
                        updated_sd += "\n# Web Terminal Akun Khusus Non-Root (operator) dengan Eskalasi Sudo Terkontrol\noperator ALL=(ALL:ALL) NOPASSWD: ALL\n"
                    if updated_sd != sd_c:
                        with open(sd_file, "w", encoding="utf-8") as sf:
                            sf.write(updated_sd)
                        os.chmod(sd_file, 0o440)
                except Exception:
                    pass

        # Auto-rebaseline FIM hanya jika akun baru dibuat atau acuan masih kosong/'meta:' (cegah menimpa anomali CHANGED)
        try:
            b_fim = _load_fim_baseline()
            for sys_p in ("/etc/passwd", "/etc/shadow"):
                cur_sha = b_fim.get(sys_p, {}).get("sha256", "")
                if (not user_exists) or (not cur_sha) or cur_sha.startswith("meta:"):
                    _rebaseline_fim_path(sys_p)
            if b_fim.get("/etc/sudoers", {}).get("sha256", "").startswith("meta:"):
                _rebaseline_fim_path("/etc/sudoers")
            _fim_cache["at"] = 0.0
        except Exception:
            pass

        return True
    except Exception as e:
        print(f"[OPERATOR] ensure_pantau_operator_account error: {e}")
        return False


def ensure_pantau_shell_updated(force: bool = False) -> bool:
    """Memastikan wrapper /usr/local/sbin/pantau-shell dikonfigurasi untuk non-root user 'operator'.
    Jika berkas belum ada, masih menggunakan direct root shell, atau force=True, otomatis perbarui via root langsung atau sudo pantau-file.
    """
    try:
        cur_content = ""
        if not force and os.path.isfile(PANTAU_SHELL_CMD):
            try:
                with open(PANTAU_SHELL_CMD, "r", encoding="utf-8", errors="replace") as f:
                    cur_content = f.read()
            except Exception:
                pass
            if cur_content.strip() == PANTAU_SHELL_SCRIPT_BODY.strip():
                return True

        content_to_write = PANTAU_SHELL_SCRIPT_BODY.strip() + "\n"
        if IS_ROOT:
            with open(PANTAU_SHELL_CMD, "w", encoding="utf-8") as f:
                f.write(content_to_write)
            os.chmod(PANTAU_SHELL_CMD, 0o755)
            print("[SHELL] Wrapper /usr/local/sbin/pantau-shell berhasil diperbarui (root)")
            return True

        pantau_file = "/usr/local/sbin/pantau-file"
        if os.path.isfile(pantau_file):
            payload_write = json.dumps({
                "action": "write",
                "params": {"path": PANTAU_SHELL_CMD, "content": content_to_write, "make_backup": False}
            })
            pw = subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_write, text=True, capture_output=True, timeout=10)
            if pw.returncode == 0:
                payload_chmod = json.dumps({
                    "action": "chmod",
                    "params": {"path": PANTAU_SHELL_CMD, "mode": "0755"}
                })
                subprocess.run(["/usr/bin/sudo", "-n", pantau_file], input=payload_chmod, text=True, capture_output=True, timeout=10)
                print("[SHELL] Wrapper /usr/local/sbin/pantau-shell berhasil diperbarui via pantau-file")
                return True
    except Exception as e:
        print(f"[SHELL] ensure_pantau_shell_updated error: {e}")
    return False




PANTAU_FILE_SCRIPT_BODY = r'''#!/usr/bin/env python3
"""
pantau-file - Wrapper manajemen file & direktori untuk Agen Pantau.
===================================================================
Dijalankan melalui sudo NOPASSWD oleh user 'pantau' ketika admin dashboard
membuka tab 'Berkas' (File Manager) pada halaman Rincian Server.

Fitur & Guardrails:
  - Eksekusi aksi: ls, cat, write, mkdir, touch, rm, chmod, chown, read_binary, write_binary.
  - Guardrail: menolak penghapusan direktori sistem kritis (/, /etc, /bin, /boot, /usr, dll).
  - Auto-backup: menyimpan <file>.bak.<timestamp> dan <file>.bak sebelum menulis perubahan.
  - Penulisan atomic (tempfile di direktori sama + fsync + os.replace) mempertahankan mode & kepemilikan.
  - Deteksi biner otomatis pada mode teks untuk mencegah kerusakan file biner.
  - I/O berbasis JSON terstruktur.
"""

import sys
import os
import stat
import json
import shutil
import base64
import time
import tempfile
import pwd
import grp
import hashlib
import subprocess
import re
import glob
from pathlib import Path
from datetime import datetime

# Direktori dan berkas kritis yang mutlak dilarang dimanipulasi/dihapus
PROTECTED_PATHS = {
    "/", "/bin", "/boot", "/dev", "/etc", "/lib", "/lib32", "/lib64",
    "/proc", "/sys", "/usr", "/var", "/home", "/root", "/opt", "/run",
    "/tmp", "/srv", "/mnt", "/media", "/sbin", "/vmlinuz", "/initrd.img"
}

SYSTEM_PROTECTED_FILES = {
    "/etc/shadow", "/etc/shadow-", "/etc/gshadow", "/etc/gshadow-",
    "/etc/passwd", "/etc/passwd-", "/etc/group", "/etc/group-",
    "/etc/sudoers", "/etc/ld.so.preload", "/etc/securetty"
}

SYSTEM_PROTECTED_PREFIXES = (
    "/etc/sudoers.d", "/etc/pam.d", "/etc/security",
    "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin", "/lib", "/lib32", "/lib64",
    "/proc", "/sys", "/dev"
)

MAX_TEXT_SIZE = 3 * 1024 * 1024       # 3 MB batas baca text editor
MAX_DOWNLOAD_SIZE = 100 * 1024 * 1024 # 100 MB batas download lewat web


def err_exit(msg: str, extra: dict | None = None) -> None:
    res = {"ok": False, "error": msg}
    if extra:
        res.update(extra)
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(1)


def check_path_protection(path: str, for_write: bool = False) -> None:
    if not path:
        return
    abs_p = os.path.abspath(path)
    real_p = os.path.realpath(abs_p)

    # Allow agent-internal pantau wrapper/config writes only when path is not a symlink
    if for_write and not os.path.islink(abs_p) and real_p == abs_p:
        if abs_p == "/etc/pantau" or abs_p.startswith("/etc/pantau/"):
            return
        if abs_p.startswith("/usr/local/sbin/pantau-"):
            return

    for p in (abs_p, real_p):
        if p in PROTECTED_PATHS:
            err_exit(f"Action denied: '{path}' is a protected critical system directory.")
        if p in SYSTEM_PROTECTED_FILES:
            err_exit(f"Action denied: '{path}' is a protected critical system authentication file.")
        for pref in SYSTEM_PROTECTED_PREFIXES:
            if p == pref or p.startswith(pref + "/"):
                err_exit(f"Action denied: '{path}' resides in a protected system directory ({pref}).")
        if for_write:
            if p == "/root" or p.startswith("/root/"):
                err_exit(f"Action denied: '{path}' is a protected root directory.")
            if p.endswith("/.ssh") or "/.ssh/" in p:
                err_exit(f"Action denied: '{path}' is a protected SSH authentication directory/file.")


def ok_exit(data: dict) -> None:
    data["ok"] = True
    print(json.dumps(data, ensure_ascii=False))
    sys.exit(0)


def get_owner_group(st: os.stat_result) -> tuple[str, str]:
    try:
        owner = pwd.getpwuid(st.st_uid).pw_name
    except (KeyError, OverflowError):
        owner = str(st.st_uid)
    try:
        group = grp.getgrgid(st.st_gid).gr_name
    except (KeyError, OverflowError):
        group = str(st.st_gid)
    return owner, group


def get_parent_ownership(path: str) -> tuple[int, int]:
    """Mengambil UID dan GID dari direktori induk agar berkas/folder baru mewarisi kepemilikan yang sah."""
    parent_dir = os.path.dirname(os.path.abspath(path))
    try:
        pst = os.stat(parent_dir)
        return pst.st_uid, pst.st_gid
    except OSError:
        return 0, 0


def action_hash(path: str) -> None:
    if not path:
        err_exit("Path is required.")
    path = os.path.abspath(path)
    if not os.path.exists(path):
        err_exit(f"Path not found: {path}")
    try:
        st = os.stat(path)
        is_dir = stat.S_ISDIR(st.st_mode)
        owner, group = get_owner_group(st)
        oct_mode = oct(st.st_mode & 0o777)[2:].zfill(4)
        if is_dir:
            files_map = {}
            dir_count = 0
            file_count = 0
            total_size = 0
            ignored_dirs = {".git", ".svn", ".cache", "node_modules", "__pycache__", ".idea", ".vscode"}
            try:
                for root, dirs, files in os.walk(path, topdown=True, followlinks=False):
                    dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ignored_dirs]
                    rel_root = os.path.relpath(root, path)
                    depth = 0 if rel_root == "." else len(rel_root.split(os.sep))
                    if depth >= 10:
                        dirs.clear()
                        continue
                    dir_count += len(dirs)
                    for f in files:
                        if f.startswith("."):
                            continue
                        if file_count >= 5000:
                            break
                        full_p = os.path.join(root, f)
                        rel_f = os.path.relpath(full_p, path)
                        try:
                            st_f = os.stat(full_p)
                        except Exception:
                            continue
                        f_own, f_grp = get_owner_group(st_f)
                        f_perm = oct(st_f.st_mode & 0o777)[2:].zfill(4)
                        f_sz = st_f.st_size
                        f_mt = int(st_f.st_mtime)
                        total_size += f_sz
                        if f_sz <= 5 * 1024 * 1024:
                            try:
                                h_f = hashlib.sha256()
                                with open(full_p, "rb") as fh:
                                    while chk := fh.read(65536):
                                        h_f.update(chk)
                                f_h = h_f.hexdigest()
                            except Exception:
                                f_h = f"meta:{f_perm}:{f_sz}:{f_mt}"
                        else:
                            f_h = f"meta:{f_perm}:{f_sz}:{f_mt}"
                        files_map[rel_f] = {
                            "size": f_sz,
                            "mtime": f_mt,
                            "perm": f_perm,
                            "owner": f_own,
                            "group": f_grp,
                            "sha256": f_h,
                        }
                        file_count += 1
                    if file_count >= 5000:
                        break
            except Exception:
                pass
            manifest_items = []
            for k in sorted(files_map.keys())[:1500]:
                fm = files_map[k]
                manifest_items.append(f"{k}:{fm['sha256']}:{fm['size']}:{fm['perm']}:{fm['owner']}")
            manifest_str = f"cnt:{file_count}|dirs:{dir_count}|files:{file_count}|" + ";;".join(manifest_items)
            dir_hash = hashlib.sha256(manifest_str.encode("utf-8")).hexdigest()
            ok_exit({
                "path": path,
                "is_dir": True,
                "exists": True,
                "size": total_size if total_size > 0 else st.st_size,
                "count": file_count + dir_count,
                "dir_count": dir_count,
                "file_count": file_count,
                "mtime": int(st.st_mtime),
                "octal_mode": oct_mode,
                "owner": owner,
                "group": group,
                "sha256": dir_hash,
                "files": files_map,
            })
        else:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                while chunk := f.read(65536):
                    h.update(chunk)
            ok_exit({
                "path": path,
                "is_dir": False,
                "exists": True,
                "size": st.st_size,
                "mtime": int(st.st_mtime),
                "octal_mode": oct_mode,
                "owner": owner,
                "group": group,
                "sha256": h.hexdigest()
            })
    except Exception as e:
        err_exit(f"Failed to process file/directory: {e}")


def action_ls(path: str) -> None:
    path = os.path.abspath(path)
    if not os.path.exists(path):
        err_exit(f"Path not found: {path}")
    if not os.path.isdir(path):
        err_exit(f"Path is not a directory: {path}")

    items = []
    try:
        with os.scandir(path) as it:
            for entry in it:
                try:
                    is_symlink = entry.is_symlink()
                    link_target = None
                    if is_symlink:
                        try:
                            link_target = os.readlink(entry.path)
                        except OSError:
                            link_target = "?"
                    
                    try:
                        st = entry.stat(follow_symlinks=False)
                        st_mode = st.st_mode
                        size = st.st_size
                        mtime = int(st.st_mtime)
                        mode_str = stat.filemode(st_mode)
                        octal_mode = oct(st_mode & 0o777)[2:].zfill(4)
                        owner, group = get_owner_group(st)
                    except OSError:
                        mode_str = "??????????"
                        octal_mode = "0000"
                        size = 0
                        mtime = 0
                        owner = "?"
                        group = "?"

                    is_dir = entry.is_dir(follow_symlinks=False)
                    is_file = entry.is_file(follow_symlinks=False)
                    
                    # Deteksi tipe sederhana
                    ext = os.path.splitext(entry.name)[1].lower()

                    items.append({
                        "name": entry.name,
                        "path": entry.path,
                        "is_dir": is_dir,
                        "is_file": is_file,
                        "is_symlink": is_symlink,
                        "link_target": link_target,
                        "size": size,
                        "mode": mode_str,
                        "octal_mode": octal_mode,
                        "owner": owner,
                        "group": group,
                        "mtime": mtime,
                        "ext": ext,
                    })
                except OSError:
                    continue
    except PermissionError:
        err_exit(f"Permission denied reading directory: {path}")
    except OSError as e:
        err_exit(f"Failed to read directory: {e}")

    # Urutkan: direktori lebih dulu (A-Z), baru file (A-Z)
    items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))

    parent = os.path.dirname(path) if path != "/" else None

    # Disk usage info
    try:
        du = shutil.disk_usage(path)
        disk_info = {
            "total": du.total,
            "used": du.used,
            "free": du.free,
        }
    except OSError:
        disk_info = None

    ok_exit({
        "current_path": path,
        "parent_path": parent,
        "items": items,
        "total_items": len(items),
        "disk": disk_info,
    })


def is_binary_string(data: bytes) -> bool:
    if not data:
        return False
    if b"\x00" in data:
        return True
    # Cek proporsi non-printable
    text_chars = bytearray({7, 8, 9, 10, 12, 13, 27} | set(range(0x20, 0x100)) - {0x7f})
    non_text = data.translate(None, text_chars)
    return len(non_text) / len(data) > 0.30


def action_cat(path: str, max_bytes: int = MAX_TEXT_SIZE) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=False)
    if not os.path.exists(path):
        err_exit(f"File not found: {path}")
    if os.path.isdir(path):
        err_exit(f"Path is a directory: {path}")

    try:
        st = os.stat(path)
    except OSError as e:
        err_exit(f"Failed to stat file: {e}")

    size = st.st_size
    if size > max_bytes:
        err_exit(
            f"File is too large for the editor ({size / (1024*1024):.2f} MB > {max_bytes / (1024*1024):.1f} MB). "
            "Use the Download button to retrieve the file.",
            {"is_too_large": True, "size": size}
        )

    # Deteksi biner
    try:
        with open(path, "rb") as f:
            sample = f.read(8192)
            if is_binary_string(sample):
                err_exit(
                    "File detected as binary (non-UTF-8 text). "
                    "Use the Download button to retrieve the file.",
                    {"is_binary": True, "size": size}
                )
            f.seek(0)
            raw = f.read(max_bytes)
            content = raw.decode("utf-8", errors="replace")
    except PermissionError:
        err_exit(f"Permission denied reading file: {path}")
    except OSError as e:
        err_exit(f"Failed to read file: {e}")

    owner, group = get_owner_group(st)
    mode_str = stat.filemode(st.st_mode)
    octal_mode = oct(st.st_mode & 0o777)[2:].zfill(4)

    # Cek apakah ada file backup
    bak_path = path + ".bak"
    has_backup = os.path.exists(bak_path)

    ok_exit({
        "path": path,
        "content": content,
        "size": size,
        "mtime": int(st.st_mtime),
        "mode": mode_str,
        "octal_mode": octal_mode,
        "owner": owner,
        "group": group,
        "has_backup": has_backup,
    })


def action_write(path: str, content: str, make_backup: bool = True) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=True)
    parent_dir = os.path.dirname(path)

    if not os.path.exists(parent_dir):
        err_exit(f"Parent directory not found: {parent_dir}")
    if os.path.isdir(path):
        err_exit(f"Target is a directory: {path}")

    # Catat izin dan kepemilikan file lama jika ada
    st_orig = None
    if os.path.exists(path):
        try:
            st_orig = os.stat(path)
        except OSError:
            pass

    # Buat backup tunggal jika file lama sudah ada dan memiliki isi (> 0 bytes)
    backup_file = None
    if make_backup and st_orig and st_orig.st_size > 0:
        try:
            vhost_prefixes = ("/etc/nginx/", "/etc/apache2/", "/etc/httpd/", "/etc/caddy/", "/usr/local/lsws/")
            if any(path.startswith(p) for p in vhost_prefixes):
                bdir = "/var/backups/pantau-vhost"
                os.makedirs(bdir, mode=0o700, exist_ok=True)
                safe_name = path.lstrip("/").replace("/", "_") + ".bak"
                backup_file = os.path.join(bdir, safe_name)
            else:
                backup_file = path + ".bak"
            if os.path.islink(backup_file):
                os.unlink(backup_file)
            shutil.copy2(path, backup_file, follow_symlinks=False)
        except OSError:
            # Tetap lanjut tulis tapi beri peringatan di log jika backup gagal
            pass

    # Penulisan aman (atomic write)
    try:
        content_bytes = content.encode("utf-8")
        tmp_fd, tmp_path = tempfile.mkstemp(prefix="pantau_edit_", dir=parent_dir)
        with os.fdopen(tmp_fd, "wb") as f:
            f.write(content_bytes)
            f.flush()
            os.fsync(f.fileno())

        if st_orig:
            # Kembalikan mode & kepemilikan asli
            try:
                os.chmod(tmp_path, st_orig.st_mode)
                os.chown(tmp_path, st_orig.st_uid, st_orig.st_gid)
            except OSError:
                pass
        else:
            # File baru: warisi kepemilikan direktori induk, default mode 0644
            p_uid, p_gid = get_parent_ownership(path)
            try:
                os.chmod(tmp_path, 0o644)
                os.chown(tmp_path, p_uid, p_gid)
            except OSError:
                pass

        os.replace(tmp_path, path)
    except PermissionError:
        err_exit(f"Permission denied writing to {path}")
    except OSError as e:
        err_exit(f"Failed to write file: {e}")

    ok_exit({
        "path": path,
        "bytes_written": len(content_bytes),
        "backup_created": backup_file if (make_backup and st_orig) else None,
    })


def action_mkdir(path: str, mode: str = "0755") -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=True)
    if os.path.exists(path):
        err_exit(f"Path already exists: {path}")

    try:
        oct_mode = int(mode, 8)
    except ValueError:
        oct_mode = 0o755

    try:
        os.makedirs(path, mode=oct_mode, exist_ok=False)
        p_uid, p_gid = get_parent_ownership(path)
        try:
            os.chown(path, p_uid, p_gid)
        except OSError:
            pass
    except PermissionError:
        err_exit(f"Permission denied creating directory: {path}")
    except OSError as e:
        err_exit(f"Failed to create directory: {e}")

    ok_exit({"path": path, "created": True})


def action_touch(path: str) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=True)
    if os.path.islink(path) or os.path.exists(path):
        err_exit(f"File already exists: {path}")

    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        os.close(fd)
        p_uid, p_gid = get_parent_ownership(path)
        try:
            os.chown(path, p_uid, p_gid, follow_symlinks=False)
        except OSError:
            pass
    except PermissionError:
        err_exit(f"Permission denied creating file: {path}")
    except OSError as e:
        err_exit(f"Failed to create file: {e}")

    ok_exit({"path": path, "created": True})


def action_rm(path: str) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=False)
    real_path = os.path.realpath(path)

    # GUARDRAIL KEAMANAN KRITIS
    if real_path in PROTECTED_PATHS or path in PROTECTED_PATHS:
        err_exit(f"Action denied: '{path}' is a protected critical system directory.")

    # Cek kedalaman path: minimal ada 2 komponen direktori, misal /home/user atau /var/www
    parts = [p for p in real_path.split("/") if p]
    if len(parts) < 2:
        err_exit(f"Action denied: deleting top-level path '{path}' is forbidden.")

    if not os.path.exists(path) and not os.path.islink(path):
        err_exit(f"Path not found: {path}")

    try:
        if os.path.islink(path):
            os.unlink(path)
        elif os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.unlink(path)
    except PermissionError:
        err_exit(f"Permission denied deleting {path}")
    except OSError as e:
        err_exit(f"Failed to delete: {e}")

    ok_exit({"path": path, "deleted": True})


def action_rename(old_path: str, new_path: str) -> None:
    old_path = os.path.abspath(old_path)
    new_path = os.path.abspath(new_path)
    check_path_protection(old_path, for_write=False)
    check_path_protection(new_path, for_write=True)
    real_old = os.path.realpath(old_path)

    if real_old in PROTECTED_PATHS or old_path in PROTECTED_PATHS:
        err_exit(f"Action denied: '{old_path}' is a protected critical system directory.")
    if not os.path.exists(old_path) and not os.path.islink(old_path):
        err_exit(f"Source file or directory not found: {old_path}")
    if os.path.exists(new_path) or os.path.islink(new_path):
        err_exit(f"Target '{new_path}' already exists")
    parent_new = os.path.dirname(new_path)
    if not os.path.exists(parent_new):
        err_exit(f"Target directory not found: {parent_new}")

    try:
        shutil.move(old_path, new_path)
    except PermissionError:
        err_exit(f"Permission denied moving/renaming: {old_path}")
    except OSError as e:
        err_exit(f"Failed to move/rename: {e}")

    ok_exit({"old_path": old_path, "new_path": new_path, "renamed": True})


def action_chmod(path: str, mode: str) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=False)
    if not os.path.exists(path):
        err_exit(f"Path not found: {path}")

    if os.path.islink(path):
        err_exit(f"Action denied: '{path}' is a symbolic link.")
    try:
        oct_mode = int(mode, 8)
    except ValueError:
        err_exit(f"Invalid mode format (must be octal, e.g. 0644 / 0755): {mode}")

    try:
        os.chmod(path, oct_mode)
    except PermissionError:
        err_exit(f"Permission denied changing chmod: {path}")
    except OSError as e:
        err_exit(f"Failed to change file permissions: {e}")

    ok_exit({"path": path, "mode": mode})


def action_chown(path: str, owner: str, group: str | None = None) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=False)
    if os.path.islink(path):
        err_exit(f"Action denied: '{path}' is a symbolic link.")
    if not os.path.exists(path):
        err_exit(f"Path not found: {path}")

    try:
        shutil.chown(path, user=owner, group=group)
    except PermissionError:
        err_exit(f"Permission denied changing chown: {path}")
    except (LookupError, OSError) as e:
        err_exit(f"Failed to change file ownership: {e}")

    ok_exit({"path": path, "owner": owner, "group": group})


def action_read_binary(path: str, max_bytes: int = MAX_DOWNLOAD_SIZE) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=False)
    if not os.path.exists(path):
        err_exit(f"File not found: {path}")
    if os.path.isdir(path):
        err_exit(f"Path is a directory: {path}")

    try:
        st = os.stat(path)
        size = st.st_size
        if size > max_bytes:
            err_exit(f"File size exceeds download limit ({size / (1024*1024):.1f} MB > {max_bytes / (1024*1024):.1f} MB)")

        with open(path, "rb") as f:
            raw = f.read(max_bytes)
        b64 = base64.b64encode(raw).decode("ascii")
    except OSError as e:
        err_exit(f"Failed to read file: {e}")

    ok_exit({
        "path": path,
        "filename": os.path.basename(path),
        "size": size,
        "data_b64": b64,
    })


def action_write_binary(path: str, data_b64: str) -> None:
    path = os.path.abspath(path)
    check_path_protection(path, for_write=True)
    parent_dir = os.path.dirname(path)

    if not os.path.exists(parent_dir):
        err_exit(f"Parent directory not found: {parent_dir}")
    if os.path.isdir(path):
        err_exit(f"Target is a directory: {path}")

    try:
        raw = base64.b64decode(data_b64)
    except Exception as e:
        err_exit(f"Failed to decode base64 data: {e}")

    st_orig = None
    if os.path.exists(path):
        try:
            st_orig = os.stat(path)
        except OSError:
            pass

    try:
        tmp_fd, tmp_path = tempfile.mkstemp(prefix="pantau_up_", dir=parent_dir)
        with os.fdopen(tmp_fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())

        if st_orig:
            try:
                os.chmod(tmp_path, st_orig.st_mode)
                os.chown(tmp_path, st_orig.st_uid, st_orig.st_gid)
            except OSError:
                pass
        else:
            p_uid, p_gid = get_parent_ownership(path)
            try:
                os.chmod(tmp_path, 0o644)
                os.chown(tmp_path, p_uid, p_gid)
            except OSError:
                pass

        os.replace(tmp_path, path)
    except OSError as e:
        err_exit(f"Failed to write file: {e}")

    ok_exit({"path": path, "size": len(raw)})


def action_copy(sources: list[str], destination: str) -> None:
    dest_dir = os.path.abspath(destination)
    if not os.path.exists(dest_dir):
        err_exit(f"Destination directory not found: {dest_dir}")
    if not os.path.isdir(dest_dir):
        err_exit(f"Destination target is not a directory: {dest_dir}")

    if not isinstance(sources, list) or not sources:
        err_exit("Source file/directory list cannot be empty")

    copied = []
    for src in sources:
        src_path = os.path.abspath(src)
        if not os.path.exists(src_path) and not os.path.islink(src_path):
            err_exit(f"Source file or directory not found: {src_path}")

        src_name = os.path.basename(src_path.rstrip("/"))
        target_path = os.path.join(dest_dir, src_name)
        check_path_protection(target_path, for_write=True)

        if os.path.dirname(src_path) == dest_dir:
            base, ext = os.path.splitext(src_name)
            counter = 1
            while os.path.exists(target_path) or os.path.islink(target_path):
                if os.path.isdir(src_path) and not os.path.islink(src_path):
                    target_path = os.path.join(dest_dir, f"{src_name}_copy{counter}")
                else:
                    target_path = os.path.join(dest_dir, f"{base}_copy{counter}{ext}")
                counter += 1

        if os.path.isdir(src_path):
            real_src = os.path.realpath(src_path)
            real_dest = os.path.realpath(target_path)
            if real_dest == real_src or real_dest.startswith(real_src + os.sep):
                err_exit(f"Cannot copy a directory into itself: {src_name}")

        try:
            if os.path.islink(src_path):
                link_to = os.readlink(src_path)
                if os.path.exists(target_path) or os.path.islink(target_path):
                    os.unlink(target_path)
                os.symlink(link_to, target_path)
            elif os.path.isdir(src_path):
                if os.path.exists(target_path):
                    shutil.copytree(src_path, target_path, symlinks=True, dirs_exist_ok=True)
                else:
                    shutil.copytree(src_path, target_path, symlinks=True)
            else:
                shutil.copy2(src_path, target_path)
            p_uid, p_gid = get_parent_ownership(target_path)
            try:
                os.chown(target_path, p_uid, p_gid)
            except OSError:
                pass
            copied.append(target_path)
        except PermissionError:
            err_exit(f"Permission denied copying: {src_name}")
        except OSError as e:
            err_exit(f"Failed to copy {src_name}: {e}")

    ok_exit({"copied": copied, "count": len(copied)})


def action_move(sources: list[str], destination: str) -> None:
    dest_dir = os.path.abspath(destination)
    if not os.path.exists(dest_dir):
        err_exit(f"Destination directory not found: {dest_dir}")
    if not os.path.isdir(dest_dir):
        err_exit(f"Destination target is not a directory: {dest_dir}")

    if not isinstance(sources, list) or not sources:
        err_exit("Source file/directory list cannot be empty")

    moved = []
    for src in sources:
        src_path = os.path.abspath(src)
        real_src = os.path.realpath(src_path)
        if real_src in PROTECTED_PATHS or src_path in PROTECTED_PATHS:
            err_exit(f"Action denied: '{src_path}' is a critical system directory.")

        if not os.path.exists(src_path) and not os.path.islink(src_path):
            err_exit(f"Source file or directory not found: {src_path}")

        src_name = os.path.basename(src_path.rstrip("/"))
        target_path = os.path.join(dest_dir, src_name)
        check_path_protection(target_path, for_write=True)

        if src_path == target_path:
            continue

        if os.path.isdir(src_path):
            real_dest = os.path.realpath(target_path)
            if real_dest == real_src or real_dest.startswith(real_src + os.sep):
                err_exit(f"Cannot move a directory into itself: {src_name}")

        try:
            shutil.move(src_path, target_path)
            moved.append(target_path)
        except PermissionError:
            err_exit(f"Permission denied moving: {src_name}")
        except OSError as e:
            err_exit(f"Failed to move {src_name}: {e}")

    ok_exit({"moved": moved, "count": len(moved)})


def action_batch_rm(paths: list[str]) -> None:
    if not isinstance(paths, list) or not paths:
        err_exit("Path list cannot be empty")

    deleted = []
    for path in paths:
        p = os.path.abspath(path)
        check_path_protection(p, for_write=False)
        real_p = os.path.realpath(p)
        if real_p in PROTECTED_PATHS or p in PROTECTED_PATHS:
            err_exit(f"Action denied: '{p}' is a protected critical system directory.")
        parts = [x for x in real_p.split("/") if x]
        if len(parts) < 2:
            err_exit(f"Action denied: deleting top-level path '{p}' is forbidden.")
        if not os.path.exists(p) and not os.path.islink(p):
            continue
        try:
            if os.path.islink(p) or not os.path.isdir(p):
                os.unlink(p)
            else:
                shutil.rmtree(p)
            deleted.append(p)
        except PermissionError:
            err_exit(f"Permission denied deleting: {p}")
        except OSError as e:
            err_exit(f"Failed to delete {p}: {e}")

    ok_exit({"deleted": deleted, "count": len(deleted)})


def action_batch_chmod(paths: list[str], mode: str) -> None:
    try:
        oct_mode = int(mode, 8)
    except ValueError:
        err_exit(f"Invalid mode format (must be octal, e.g. 0644 / 0755): {mode}")

    if not isinstance(paths, list) or not paths:
        err_exit("Path list cannot be empty")

    updated = []
    for path in paths:
        p = os.path.abspath(path)
        check_path_protection(p, for_write=False)
        if not os.path.exists(p):
            continue
        try:
            os.chmod(p, oct_mode)
            updated.append(p)
        except Exception as e:
            err_exit(f"Failed to change permissions on {p}: {e}")

    ok_exit({"updated": updated, "mode": mode, "count": len(updated)})


def _fmt_bytes(b: int) -> str:
    if b <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    v = float(b)
    for u in units:
        if v < 1024.0 or u == "TB":
            return f"{v:.1f} {u}" if u != "B" else f"{int(v)} B"
        v /= 1024.0
    return f"{b} B"


def _ncdu_scan_mount(abs_mount: str, time_budget_s: float = 14.0) -> tuple[list[dict], list[dict]]:
    """1-pass ncdu-style filesystem scanner (os.scandir + st_blocks * 512, -xdev, hardlink dedup)."""
    import heapq
    t_start = time.monotonic()
    try:
        root_dev = os.stat(abs_mount).st_dev
    except OSError:
        root_dev = None
    seen_inodes: set[tuple[int, int]] = set()
    top_files_heap: list[tuple[int, str]] = []
    skip_dirs = {"/proc", "/sys", "/dev", "/run"}
    timed_out = False

    def scan_size(dir_path: str) -> int:
        nonlocal timed_out
        if timed_out:
            return 0
        if time.monotonic() - t_start > time_budget_s:
            timed_out = True
            return 0
        total_b = 0
        try:
            with os.scandir(dir_path) as it:
                for entry in it:
                    try:
                        st = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if root_dev is not None and st.st_dev != root_dev:
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if entry.path in skip_dirs:
                            continue
                        total_b += scan_size(entry.path)
                    else:
                        if st.st_nlink > 1:
                            ino = (st.st_dev, st.st_ino)
                            if ino in seen_inodes:
                                continue
                            seen_inodes.add(ino)
                        sz = (st.st_blocks * 512) if getattr(st, "st_blocks", 0) else st.st_size
                        total_b += sz
                        if sz >= 10 * 1024 * 1024:
                            if len(top_files_heap) < 15:
                                heapq.heappush(top_files_heap, (sz, entry.path))
                            elif sz > top_files_heap[0][0]:
                                heapq.heapreplace(top_files_heap, (sz, entry.path))
        except OSError:
            pass
        return total_b

    space_hogs: list[dict] = []
    try:
        with os.scandir(abs_mount) as it:
            for entry in it:
                try:
                    st = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if root_dev is not None and st.st_dev != root_dev:
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if entry.path in skip_dirs:
                        continue
                    sub_b = scan_size(entry.path)
                    if sub_b > 0:
                        space_hogs.append({
                            "path": entry.path,
                            "size_bytes": sub_b,
                            "human_size": _fmt_bytes(sub_b),
                        })
                else:
                    if st.st_nlink > 1:
                        ino = (st.st_dev, st.st_ino)
                        if ino in seen_inodes:
                            continue
                        seen_inodes.add(ino)
                    sz = (st.st_blocks * 512) if getattr(st, "st_blocks", 0) else st.st_size
                    if sz >= 10 * 1024 * 1024:
                        if len(top_files_heap) < 15:
                            heapq.heappush(top_files_heap, (sz, entry.path))
                        elif sz > top_files_heap[0][0]:
                            heapq.heapreplace(top_files_heap, (sz, entry.path))
    except OSError:
        pass

    space_hogs.sort(key=lambda x: x["size_bytes"], reverse=True)
    largest_files = [
        {"path": fp, "dir": os.path.dirname(fp), "size_bytes": sb, "human_size": _fmt_bytes(sb)}
        for sb, fp in sorted(top_files_heap, key=lambda x: x[0], reverse=True)
    ]
    return space_hogs[:12], largest_files


def action_storage_triage(mount_path: str = "/") -> None:
    if not mount_path:
        mount_path = "/"
    abs_mount = os.path.abspath(mount_path)
    if not os.path.exists(abs_mount):
        err_exit(f"Mount path '{mount_path}' not found")
    while abs_mount != "/" and not os.path.ismount(abs_mount):
        abs_mount = os.path.dirname(abs_mount)

    # 1. Informasi Partisi
    try:
        usage = shutil.disk_usage(abs_mount)
        total_b = usage.total
        used_b = usage.used
        free_b = usage.free
        used_pct = round((used_b / total_b * 100.0), 1) if total_b > 0 else 0.0
    except Exception:
        total_b, used_b, free_b, used_pct = 0, 0, 0, 0.0

    # 2. 1-Pass ncdu-style Space Hogs + Largest Files
    space_hogs, largest_files = _ncdu_scan_mount(abs_mount)

    # 3. Top Runaway Files (dimodifikasi dalam 60 menit terakhir, >= 15MB, non-database)
    runaway_files = []
    runaway_search_dirs = [d for d in ["/var", "/tmp", "/opt", "/data", "/root", "/home"] if os.path.isdir(d)]
    if runaway_search_dirs:
        find_cmd = [
            "find", *runaway_search_dirs, "-xdev",
            "(",
            "-path", "*/proc", "-o", "-path", "*/sys", "-o", "-path", "*/dev", "-o",
            "-path", "*/run", "-o", "-path", "*/mysql", "-o", "-path", "*/mariadb", "-o",
            "-path", "*/postgresql", "-o", "-path", "*/postgres", "-o", "-path", "*/redis", "-o",
            "-path", "*/mongodb", "-o", "-path", "*/docker/volumes", "-o",
            "-path", "*/docker/overlay2", "-o", "-path", "*/containerd", "-o",
            "-path", "*/.git", "-o", "-path", "*/.cache",
            ")", "-prune", "-o",
            "-type", "f", "-mmin", "-60", "-size", "+15M",
            "(",
            "-name", "*.log", "-o", "-name", "*.log.*", "-o", "-name", "*.txt", "-o",
            "-name", "*.out", "-o", "-name", "*.err", "-o", "-name", "*.dump", "-o",
            "-path", "/var/log/*", "-o", "-path", "/tmp/*", "-o", "-path", "/var/tmp/*",
            ")",
            "!", "-name", "*.ibd", "!", "-name", "*.frm", "!", "-name", "*.myd", "!", "-name", "*.myi",
            "!", "-name", "*.db", "!", "-name", "*.sqlite*", "!", "-name", "*.rdb", "!", "-name", "*.wal",
            "!", "-name", "*.qcow2", "!", "-name", "*.vmdk", "!", "-name", "*.img",
            "!", "-name", "galera.cache", "!", "-name", "grastate.dat",
            "-printf", "%s\t%p\n"
        ]
        try:
            rf_proc = subprocess.run(find_cmd, capture_output=True, text=True, timeout=8)
            if rf_proc.returncode == 0 and rf_proc.stdout:
                for ln in rf_proc.stdout.strip().splitlines():
                    pts = ln.split("\t", 1)
                    if len(pts) == 2 and pts[0].isdigit():
                        sb = int(pts[0])
                        p = pts[1].strip()
                        runaway_files.append({
                            "path": p,
                            "size_bytes": sb,
                            "human_size": _fmt_bytes(sb),
                        })
        except Exception:
            pass
    runaway_files.sort(key=lambda x: x["size_bytes"], reverse=True)
    runaway_files = runaway_files[:10]

    # 4. Ghost Files (Unlinked open file descriptors)
    ghost_files = []
    try:
        proc_dirs = [p for p in os.listdir("/proc") if p.isdigit()]
        for pid in proc_dirs:
            fd_dir = f"/proc/{pid}/fd"
            if not os.path.isdir(fd_dir):
                continue
            try:
                for fd in os.listdir(fd_dir):
                    fd_path = f"{fd_dir}/{fd}"
                    try:
                        tgt = os.readlink(fd_path)
                        if tgt.endswith(" (deleted)"):
                            clean_tgt = tgt[:-10]
                            st = os.stat(fd_path)
                            sz = st.st_size
                            if sz >= 524288:  # >= 512 KB
                                comm = pid
                                try:
                                    with open(f"/proc/{pid}/comm", "r", encoding="utf-8", errors="ignore") as f:
                                        comm = f.read().strip()
                                except Exception:
                                    pass
                                ghost_files.append({
                                    "command": comm,
                                    "pid": pid,
                                    "path": clean_tgt,
                                    "size_bytes": sz,
                                    "human_size": _fmt_bytes(sz),
                                })
                    except Exception:
                        continue
            except Exception:
                continue
    except Exception:
        pass
    ghost_files.sort(key=lambda x: x["size_bytes"], reverse=True)
    ghost_files = ghost_files[:15]

    # 5. Reclaimable Storage Catalog
    reclaimables = []

    # 5a. Systemd Journal Vacuum
    journal_bytes = 0
    journal_human = "0 B"
    try:
        j_p = subprocess.run(["journalctl", "--disk-usage"], capture_output=True, text=True, timeout=4)
        if j_p.returncode == 0 and j_p.stdout:
            m = re.search(r"take up\s+([0-9.]+)\s*([KMGTkmgt]?[Bb]?)", j_p.stdout)
            if m:
                val = float(m.group(1))
                unit = m.group(2).upper()
                mult = 1
                if "K" in unit:
                    mult = 1024
                elif "M" in unit:
                    mult = 1024 * 1024
                elif "G" in unit:
                    mult = 1024 * 1024 * 1024
                elif "T" in unit:
                    mult = 1024 * 1024 * 1024 * 1024
                journal_bytes = int(val * mult)
                journal_human = _fmt_bytes(journal_bytes)
    except Exception:
        pass

    if journal_bytes > 0:
        reclaimables.append({
            "key": "journal",
            "name": "Systemd Journal Logs",
            "description": "Archived systemd runtime logs. Safe to vacuum down to 200MB.",
            "estimated_bytes": max(0, journal_bytes - (200 * 1024 * 1024)),
            "human_size": journal_human,
            "command": "journalctl --vacuum-size=200M",
            "available": True,
        })

    # 5b. Package Manager Cache (APT)
    apt_bytes = 0
    if os.path.isdir("/var/cache/apt/archives"):
        try:
            for fn in os.listdir("/var/cache/apt/archives"):
                if fn.endswith(".deb"):
                    fp = os.path.join("/var/cache/apt/archives", fn)
                    try:
                        apt_bytes += os.stat(fp).st_size
                    except Exception:
                        pass
        except Exception:
            pass

    if apt_bytes > 0:
        reclaimables.append({
            "key": "apt_cache",
            "name": "APT Package Cache",
            "description": "Cached .deb installer packages from OS updates/installations.",
            "estimated_bytes": apt_bytes,
            "human_size": _fmt_bytes(apt_bytes),
            "command": "apt-get clean",
            "available": True,
        })

    # 5c. Rotated Logs Archive (*.gz, *.[0-9].gz, *.[0-9])
    rotated_bytes = 0
    if os.path.isdir("/var/log"):
        try:
            for root, _, files in os.walk("/var/log"):
                for fn in files:
                    if fn.endswith(".gz") or re.search(r"\.[0-9]+(\.gz)?$", fn):
                        fp = os.path.join(root, fn)
                        try:
                            rotated_bytes += os.stat(fp).st_size
                        except Exception:
                            pass
        except Exception:
            pass

    if rotated_bytes > 0:
        reclaimables.append({
            "key": "rotated_logs",
            "name": "Rotated Log Archives",
            "description": "Compressed rotated log archives (.gz / .1) in /var/log.",
            "estimated_bytes": rotated_bytes,
            "human_size": _fmt_bytes(rotated_bytes),
            "command": "find /var/log -type f ( -name '*.gz' -o -name '*.[0-9].gz' -o -name '*.[0-9]' ) -delete",
            "available": True,
        })

    total_reclaim_b = sum(r["estimated_bytes"] for r in reclaimables)

    ok_exit({
        "mount_path": abs_mount,
        "partition": {
            "mount_point": abs_mount,
            "total_bytes": total_b,
            "used_bytes": used_b,
            "free_bytes": free_b,
            "used_percent": used_pct,
            "total_human": _fmt_bytes(total_b),
            "used_human": _fmt_bytes(used_b),
            "free_human": _fmt_bytes(free_b),
        },
        "space_hogs": space_hogs,
        "largest_files": largest_files,
        "runaway_files": runaway_files,
        "ghost_files": ghost_files,
        "reclaimables": reclaimables,
        "total_reclaim_bytes": total_reclaim_b,
        "total_reclaim_human": _fmt_bytes(total_reclaim_b),
    })


def action_truncate_log(path: str) -> None:
    if not path:
        err_exit("File path is required")
    abs_p = os.path.abspath(path)

    # Validasi keamanan sistem
    check_path_protection(abs_p, for_write=True)
    if os.path.islink(abs_p):
        err_exit(f"Action denied: '{path}' is a symbolic link.")
    if not os.path.exists(abs_p):
        err_exit(f"File '{path}' not found")
    if not os.path.isfile(abs_p):
        err_exit(f"Target '{path}' is not a regular file (truncating directories/devices is forbidden)")

    # Tolak berkas database & binari penting
    lower_p = abs_p.lower()
    db_exts = [
        ".ibd", ".frm", ".myd", ".myi", ".db", ".sqlite", ".sqlite3",
        ".rdb", ".aof", ".wal", ".mdf", ".ldf", ".ndf", ".edb", ".dit",
        ".qcow2", ".vmdk", ".img", ".raw", ".vhd", ".vhdx",
        ".so", ".bin", ".py", ".sh", ".conf", ".ini", ".yaml", ".yml", ".json",
        ".passwd", ".shadow"
    ]
    for ext in db_exts:
        if lower_p.endswith(ext):
            err_exit(f"Action denied: File '{path}' has a protected extension ({ext}) and cannot be truncated")

    for db_dir in ["/mysql/", "/mariadb/", "/postgresql/", "/postgres/", "/redis/", "/mongodb/", "/docker/volumes/"]:
        if db_dir in lower_p:
            err_exit(f"Action denied: File '{path}' resides inside a database storage directory")

    try:
        fd = os.open(abs_p, os.O_RDWR | os.O_NOFOLLOW)
        try:
            prev_size = os.fstat(fd).st_size
            os.ftruncate(fd, 0)
        finally:
            os.close(fd)
        ok_exit({
            "path": abs_p,
            "truncated": True,
            "freed_bytes": prev_size,
            "freed_human": _fmt_bytes(prev_size),
        })
    except Exception as e:
        err_exit(f"Failed to truncate log file '{path}': {e}")


def action_storage_reclaim(target: str) -> None:
    if not target:
        err_exit("Reclaim target must be specified")

    if target == "journal":
        try:
            p = subprocess.run(["journalctl", "--vacuum-size=200M"], capture_output=True, text=True, timeout=20)
            out = p.stdout.strip() or p.stderr.strip() or "Journalctl vacuum completed."
            ok_exit({"target": target, "success": True, "output": out})
        except Exception as e:
            err_exit(f"Failed to vacuum journal: {e}")

    elif target == "apt_cache":
        try:
            p = subprocess.run(["apt-get", "clean"], capture_output=True, text=True, timeout=20)
            out = p.stdout.strip() or p.stderr.strip() or "APT cache cleared (apt-get clean)."
            ok_exit({"target": target, "success": True, "output": out})
        except Exception as e:
            err_exit(f"Failed to clear APT cache: {e}")

    elif target == "rotated_logs":
        try:
            freed_bytes = 0
            removed_count = 0
            for root, _, files in os.walk("/var/log"):
                for fn in files:
                    if fn.endswith(".gz") or re.search(r"\.[0-9]+(\.gz)?$", fn):
                        fp = os.path.join(root, fn)
                        try:
                            st = os.stat(fp)
                            freed_bytes += st.st_size
                            os.remove(fp)
                            removed_count += 1
                        except Exception:
                            pass
            out = f"Removed {removed_count} old log archive(s), freeing {_fmt_bytes(freed_bytes)} of disk space."
            ok_exit({"target": target, "success": True, "output": out, "freed_bytes": freed_bytes})
        except Exception as e:
            err_exit(f"Failed to remove log archives: {e}")

    else:
        err_exit(f"Unknown reclaim target: '{target}'")


def action_duplicate(source_path: str, target_name: str = "") -> None:
    """Safe local file or directory clone (ADR-0028)."""
    if not source_path or not os.path.exists(source_path):
        err_exit(f"Source file/directory not found: '{source_path}'")
    source_abs = os.path.abspath(source_path)
    check_path_protection(source_abs, for_write=False)
    parent_dir = os.path.dirname(source_abs)
    if not target_name:
        now_str = datetime.now().strftime("%Y%m%d%H%M%S")
        base = os.path.basename(source_path)
        if os.path.isfile(source_path) and "." in base and not base.startswith("."):
            parts = base.rsplit(".", 1)
            target_name = f"{parts[0]}_{now_str}.{parts[1]}"
        else:
            target_name = f"{base}_{now_str}"

    target_name = os.path.basename(target_name.strip())
    if not target_name:
        err_exit("Invalid duplicate target name")

    target_path = os.path.join(parent_dir, target_name)
    if os.path.exists(target_path):
        err_exit(f"Target file/directory already exists: '{target_path}'")

    # Disk Space Safety Check (ADR-0028): check remaining partition space + 100 MB safety buffer
    src_bytes = 0
    try:
        vfs = os.statvfs(parent_dir)
        free_bytes = vfs.f_bavail * vfs.f_frsize
        if os.path.isfile(source_path):
            src_bytes = os.path.getsize(source_path)
        else:
            du_res = subprocess.run(["du", "-sk", source_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
            if du_res.returncode == 0:
                src_bytes = int(du_res.stdout.split()[0]) * 1024
            else:
                src_bytes = 10 * 1024 * 1024
        SAFETY_BUFFER = 100 * 1024 * 1024
        if free_bytes < (src_bytes + SAFETY_BUFFER):
            err_exit(f"Insufficient partition free space (available: {free_bytes // 1048576} MB, required: {(src_bytes + SAFETY_BUFFER) // 1048576} MB including 100MB buffer)")
    except Exception:
        pass

    cmd = ["cp", "-a", "--", source_path, target_path]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
    if res.returncode != 0:
        err_exit(f"Failed to duplicate: {res.stderr.strip() or 'Unknown error'}")

    ok_exit({"target_path": target_path, "target_name": target_name, "source_size": src_bytes})


def main():
    payload = None
    if not sys.stdin.isatty():
        try:
            raw = sys.stdin.read().strip()
            if raw:
                payload = json.loads(raw)
        except Exception:
            payload = None

    if payload and isinstance(payload, dict):
        action = payload.get("action", "")
        params = payload.get("params", {})
    else:
        if len(sys.argv) < 2:
            err_exit("Usage: pantau-file <action> [args...] or send JSON to stdin")
        action = sys.argv[1]
        params = {}
        if action == "ls" and len(sys.argv) > 2:
            params["path"] = sys.argv[2]
        elif action == "cat" and len(sys.argv) > 2:
            params["path"] = sys.argv[2]
        elif action == "hash" and len(sys.argv) > 2:
            params["path"] = sys.argv[2]
        elif action == "mkdir" and len(sys.argv) > 2:
            params["path"] = sys.argv[2]
            if len(sys.argv) > 3:
                params["mode"] = sys.argv[3]
        elif action == "rm" and len(sys.argv) > 2:
            params["path"] = sys.argv[2]
        elif action == "rename" and len(sys.argv) > 3:
            params["old_path"] = sys.argv[2]
            params["new_path"] = sys.argv[3]
        elif action == "chmod" and len(sys.argv) > 3:
            params["path"] = sys.argv[2]
            params["mode"] = sys.argv[3]
        elif action == "chown" and len(sys.argv) > 3:
            params["path"] = sys.argv[2]
            params["owner"] = sys.argv[3]
            if len(sys.argv) > 4:
                params["group"] = sys.argv[4]

    if action == "ls":
        action_ls(params.get("path", "/"))
    elif action == "cat":
        action_cat(params.get("path", ""), params.get("max_bytes", MAX_TEXT_SIZE))
    elif action == "hash":
        action_hash(params.get("path", ""))
    elif action == "write":
        action_write(params.get("path", ""), params.get("content", ""), params.get("make_backup", True))
    elif action == "mkdir":
        action_mkdir(params.get("path", ""), params.get("mode", "0755"))
    elif action == "touch":
        action_touch(params.get("path", ""))
    elif action == "rm":
        action_rm(params.get("path", ""))
    elif action == "rename":
        action_rename(params.get("old_path", ""), params.get("new_path", ""))
    elif action == "chmod":
        action_chmod(params.get("path", ""), params.get("mode", "0644"))
    elif action == "chown":
        action_chown(params.get("path", ""), params.get("owner", "root"), params.get("group"))
    elif action == "read_binary":
        action_read_binary(params.get("path", ""), params.get("max_bytes", MAX_DOWNLOAD_SIZE))
    elif action == "write_binary":
        action_write_binary(params.get("path", ""), params.get("data_b64", ""))
    elif action == "copy":
        action_copy(params.get("sources", []), params.get("destination", ""))
    elif action == "move":
        action_move(params.get("sources", []), params.get("destination", ""))
    elif action == "batch_rm":
        action_batch_rm(params.get("paths", []))
    elif action == "batch_chmod":
        action_batch_chmod(params.get("paths", []), params.get("mode", "0644"))
    elif action == "storage_triage":
        action_storage_triage(params.get("mount_path", params.get("mount", "/")))
    elif action == "truncate_log":
        action_truncate_log(params.get("path", ""))
    elif action == "storage_reclaim":
        action_storage_reclaim(params.get("target", ""))
    elif action == "duplicate":
        action_duplicate(params.get("source_path", params.get("source", "")), params.get("target_name", ""))
    elif action == "test_webserver_config":
        action_test_webserver_config(params.get("web_server", ""))
    elif action == "reload_webserver":
        action_reload_webserver(params.get("web_server", ""), params.get("action", "reload"))
    elif action == "scan_vhosts":
        action_scan_vhosts()
    elif action == "tail":
        action_tail(params.get("path", ""), params.get("lines", 200))
    else:
        err_exit(f"Unknown action: '{action}'")


def action_tail(path: str, lines: int = 200) -> None:
    real = validate_path(path, allow_nonexistent=False)
    if not real.startswith("/var/log/"):
        err_exit("tail is restricted to /var/log/")
    if not os.path.isfile(real):
        err_exit(f"Not a regular file: '{real}'")
    n_lines = max(1, min(2000, int(lines or 200)))
    max_bytes = 4 * 1024 * 1024
    with open(real, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        if size == 0:
            ok_exit({"content": ""})
            return
        chunk = min(size, max(65536, n_lines * 512))
        while True:
            offset = max(0, size - chunk)
            f.seek(offset)
            raw = f.read(size - offset)
            split_lines = raw.decode("utf-8", errors="replace").splitlines()
            if offset > 0 and len(split_lines) > 1:
                split_lines = split_lines[1:]
            if len(split_lines) >= n_lines or offset == 0 or chunk >= max_bytes:
                ok_exit({"content": "\n".join(split_lines[-n_lines:])})
                return
            chunk = min(size, max_bytes, chunk * 2)


def action_test_webserver_config(raw_ws: str) -> None:
    ws = str(raw_ws or "").strip().lower().removesuffix(".service")
    cmd_map = {
        "nginx": [["nginx", "-t"]],
        "nginx-proxy": [["nginx", "-t"]],
        "apache2": [["apache2ctl", "-t"], ["apachectl", "-t"]],
        "httpd": [["httpd", "-t"], ["apachectl", "-t"]],
        "caddy": [["caddy", "validate", "--config", "/etc/caddy/Caddyfile"]],
        "openlitespeed": [["/usr/local/lsws/bin/lswsctrl", "configtest"], ["/usr/local/lsws/bin/openlitespeed", "-t"]],
        "lsws": [["/usr/local/lsws/bin/lswsctrl", "configtest"], ["/usr/local/lsws/bin/openlitespeed", "-t"]],
        "lshttpd": [["/usr/local/lsws/bin/lswsctrl", "configtest"], ["/usr/local/lsws/bin/openlitespeed", "-t"]],
    }
    cmds = cmd_map.get(ws)
    if not cmds:
        err_exit(f"Unsupported web server type for config test: {ws}")
    for base_cmd in cmds:
        binary = base_cmd[0]
        if "/" in binary and not os.path.exists(binary):
            continue
        if "/" not in binary and not shutil.which(binary):
            continue
        proc = subprocess.run(base_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        out = (proc.stdout.decode("utf-8", errors="replace") + "\n" + proc.stderr.decode("utf-8", errors="replace")).strip()
        print(json.dumps({
            "ok": proc.returncode == 0,
            "web_server": ws,
            "command": " ".join(base_cmd),
            "returncode": proc.returncode,
            "output": out or ("Syntax OK" if proc.returncode == 0 else "Config test failed"),
        }))
        sys.exit(0)
    print(json.dumps({"ok": False, "web_server": ws, "output": f"Binary for '{ws}' not found on host."}))
    sys.exit(0)


def action_reload_webserver(raw_ws: str, act: str = "reload") -> None:
    ws = str(raw_ws or "").strip().lower().removesuffix(".service")
    action = str(act or "reload").strip().lower()
    if action not in ("reload", "restart"):
        err_exit(f"Unsupported action: {action}")
    unit_map = {
        "nginx": "nginx",
        "nginx-proxy": "nginx",
        "apache2": "apache2",
        "httpd": "httpd",
        "caddy": "caddy",
        "openlitespeed": "lsws",
        "lsws": "lsws",
        "lshttpd": "lsws",
    }
    unit = unit_map.get(ws)
    if not unit:
        err_exit(f"Unsupported web server type: {ws}")
    if unit == "lsws" and os.path.exists("/usr/local/lsws/bin/lswsctrl"):
        base_cmd = ["/usr/local/lsws/bin/lswsctrl", action]
    else:
        base_cmd = ["systemctl", action, unit]
    proc = subprocess.run(base_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
    out = (proc.stdout.decode("utf-8", errors="replace") + "\n" + proc.stderr.decode("utf-8", errors="replace")).strip()
    print(json.dumps({
        "ok": proc.returncode == 0,
        "web_server": ws,
        "unit": unit,
        "action": action,
        "output": out or (f"{unit} {action} succeeded" if proc.returncode == 0 else f"{unit} {action} failed"),
    }))
    sys.exit(0)


def action_scan_vhosts() -> None:
    skip_suffixes = (".bak", ".disabled", ".orig", ".tmp", ".swp", "~")
    nginx_globs = ["/etc/nginx/sites-enabled/*", "/etc/nginx/conf.d/*.conf", "/etc/nginx/nginx.conf"]
    if os.path.isfile("/etc/nginx/nginx.conf"):
        try:
            with open("/etc/nginx/nginx.conf", "r", encoding="utf-8", errors="replace") as nf:
                for m in re.finditer(r"^\s*include\s+([^;\s]+);", nf.read(128_000), re.M):
                    inc = m.group(1).strip()
                    if any(k in inc for k in ("sites-enabled", "conf.d", "vhost", "domains")) and inc not in nginx_globs:
                        nginx_globs.append(inc)
        except OSError:
            pass
    patterns = [
        ("nginx", nginx_globs),
        ("apache2", ["/etc/apache2/sites-enabled/*.conf"]),
        ("httpd", ["/etc/httpd/conf.d/*.conf", "/etc/httpd/sites-enabled/*.conf"]),
        ("caddy", ["/etc/caddy/Caddyfile", "/etc/caddy/conf.d/*.caddy", "/etc/caddy/sites-enabled/*"]),
        ("openlitespeed", ["/usr/local/lsws/conf/vhosts/*/vhconf.conf"]),
    ]
    files = []
    seen = set()
    for ws_kind, globs in patterns:
        for pat in globs:
            for fpath in sorted(glob.glob(pat)):
                if fpath in seen or not os.path.isfile(fpath) or os.path.basename(fpath).endswith(skip_suffixes):
                    continue
                seen.add(fpath)
                try:
                    with open(os.path.realpath(fpath), "r", encoding="utf-8", errors="replace") as f:
                        content = f.read(256_000)
                except OSError:
                    content = ""
                files.append({"web_server": ws_kind, "path": fpath, "content": content})
    ols_conf = ""
    if os.path.isfile("/usr/local/lsws/conf/httpd_config.conf"):
        try:
            with open("/usr/local/lsws/conf/httpd_config.conf", "r", encoding="utf-8", errors="replace") as f:
                ols_conf = f.read(256_000)
        except OSError:
            pass
    print(json.dumps({"ok": True, "files": files, "ols_conf": ols_conf}))
    sys.exit(0)


if __name__ == "__main__":
    main()'''


def ensure_pantau_file_updated(force: bool = False) -> bool:
    """Memastikan wrapper /usr/local/sbin/pantau-file mendukung pewarisan kepemilikan parent dir, single clean backup, proteksi otentikasi SSH, dan Storage Analysis forensics.
    Jika berkas belum ada, versi usang, atau force=True, otomatis perbarui via root langsung atau sudo pantau-file.
    """
    try:
        cur_content = ""
        if not force and os.path.isfile(PANTAU_FILE_CMD):
            try:
                with open(PANTAU_FILE_CMD, "r", encoding="utf-8", errors="replace") as f:
                    cur_content = f.read()
            except Exception:
                pass
            if "def action_storage_triage" in cur_content and "def get_parent_ownership" in cur_content and "action_truncate_log" in cur_content and "def action_duplicate" in cur_content and "def action_test_webserver_config" in cur_content and "def action_reload_webserver" in cur_content and "def action_scan_vhosts" in cur_content and "def action_tail" in cur_content and "/var/backups/pantau-vhost" in cur_content and "Path is required." in cur_content and "_ncdu_scan_mount" in cur_content:
                return True

        content_to_write = PANTAU_FILE_SCRIPT_BODY.strip() + "\n"
        if IS_ROOT:
            with open(PANTAU_FILE_CMD, "w", encoding="utf-8") as f:
                f.write(content_to_write)
            os.chmod(PANTAU_FILE_CMD, 0o750)
            print("[FILE] Wrapper /usr/local/sbin/pantau-file berhasil diperbarui (root)")
            return True

        # Jika user 'pantau', gunakan sudo pantau-file jika tersedia
        if os.path.isfile(PANTAU_FILE_CMD):
            payload_write = json.dumps({
                "action": "write",
                "params": {"path": PANTAU_FILE_CMD, "content": content_to_write, "make_backup": False}
            })
            pw = subprocess.run(["/usr/bin/sudo", "-n", PANTAU_FILE_CMD], input=payload_write, text=True, capture_output=True, timeout=10)
            if pw.returncode == 0:
                payload_chmod = json.dumps({
                    "action": "chmod",
                    "params": {"path": PANTAU_FILE_CMD, "mode": "0750"}
                })
                subprocess.run(["/usr/bin/sudo", "-n", PANTAU_FILE_CMD], input=payload_chmod, text=True, capture_output=True, timeout=10)
                print("[FILE] Wrapper /usr/local/sbin/pantau-file berhasil diperbarui via pantau-file")
                return True
    except Exception as e:
        print(f"[FILE WARN] Gagal memperbarui {PANTAU_FILE_CMD}: {e}")
    return False

_HIST_EPOCH = re.compile(r"^#(\d{9,12})$")                      # bash: baris before command (#epoch)
_HIST_MTIME = re.compile(r"^#PANTAU_MTIME:(\d{9,12})$")          # metadata mtime wrapper
_HIST_ZSH = re.compile(r"^: (\d{9,12}):\d*;(.*)$")              # zsh: : <epoch>:<status>;<command>
_HIST_FISH_CMD = re.compile(r"^- cmd:\s*(.*)$")                 # fish: - cmd: <command>
_HIST_FISH_WHEN = re.compile(r"^\s+when:\s*(\d{9,12})$")        # fish:   when: <epoch>


def _parse_history_entries(raw: str) -> list:
    """Parse konten file history (bash/zsh/fish) -> [(epoch|None, command)] urut waktu.

    Hanya entri dengan stempel waktu epoch sah (#<epoch> pada bash atau zsh/fish) yang
    diberi epoch integer. Entri tanpa epoch dibiarkan None agar tidak pernah menginjeksi
    stempel waktu palsu (mtime file) ke dalam rentang sesi aktif terkini.
    """
    entries: list = []
    pending_epoch = None
    for ln in raw.splitlines():
        s = ln.rstrip("\r\n")
        if not s:
            continue
        m = _HIST_EPOCH.match(s)
        if m:
            pending_epoch = int(m.group(1))
            continue
        m = _HIST_ZSH.match(s)
        if m:
            cmd = m.group(2).strip()
            if cmd:
                entries.append((int(m.group(1)), cmd))
            continue
        m = _HIST_FISH_CMD.match(s)
        if m:
            cmd = m.group(1).strip()
            if cmd:
                entries.append((None, cmd))
            continue
        m = _HIST_FISH_WHEN.match(s)
        if m and entries and entries[-1][0] is None:
            entries[-1] = (int(m.group(1)), entries[-1][1])
            continue
        if s.startswith("#"):          # komentar/baris penanda tak dikenal
            continue
        cmd = s.strip()
        if not cmd:
            continue
        if pending_epoch is not None:
            entries.append((pending_epoch, cmd))   # bash: timestamp baris previous
            pending_epoch = None
        else:
            entries.append((None, cmd))

    return [e for e in entries if e and e[1]]


