"""Gather what is known about Kart Racing Pro crashes, for one mod."""
import os
import re
import subprocess
import time


def windows_crashes():
    """Recent 'Application Error' records for kart.exe, newest first. None if unreadable."""
    query = "*[System[Provider[@Name='Application Error'] and (EventID=1000)]]"
    try:
        result = subprocess.run(["wevtutil", "qe", "Application", "/q:" + query, "/f:text", "/rd:true", "/c:100"],
                                capture_output=True, text=True, errors="replace", timeout=20,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    blocks = re.split(r"^Event\[\d+\]:?\s*$", result.stdout, flags=re.M)
    return [b.strip() for b in blocks if re.search(r"\bkart\.exe\b", b, re.I)]


def game_logs(user_dir):
    """Log files in the game's Documents folder (not inside mods), newest first."""
    found = []
    for folder, subfolders, files in os.walk(user_dir):
        subfolders[:] = [s for s in subfolders if s.lower() not in ("mods", "replays", "exports")]
        for name in files:
            if name.lower().endswith(".log") or (name.lower().startswith("log") and name.lower().endswith(".txt")):
                found.append(os.path.join(folder, name))
    return sorted(found, key=os.path.getmtime, reverse=True)


def empty_files(mods_dir, path):
    full = os.path.join(mods_dir, path)
    if os.path.isfile(full):
        return [path] if os.path.getsize(full) == 0 else []
    return [os.path.relpath(os.path.join(folder, f), mods_dir)
            for folder, _, files in os.walk(full) for f in files
            if os.path.getsize(os.path.join(folder, f)) == 0]


def report(mods_dir, path, label, game_dir="", item_root=None):
    lines = ["Crash report for " + label, ""]

    empty = empty_files(item_root or mods_dir, path)
    lines.append("MOD FILES: " + ("empty (possibly broken) files: " + ", ".join(empty[:5]) if empty
                                  else "no empty files found. This doesn't prove the mod works."))

    lines += ["", "WINDOWS CRASH RECORDS (these don't name the mod)"]
    crashes = windows_crashes()
    if crashes is None:
        lines.append("Couldn't read the Windows event log.")
    elif not crashes:
        lines.append("No recent kart.exe crash found.")
    else:
        lines.append("{0} found. The latest one:".format(len(crashes)))
        lines.append(crashes[0])

    lines += ["", "GAME LOG"]
    logs = game_logs(os.path.dirname(os.path.normpath(mods_dir)))
    if game_dir and os.path.isdir(game_dir):
        logs = sorted(logs + game_logs(game_dir), key=os.path.getmtime, reverse=True)
    if not logs:
        lines.append("No log file found in the Kart Racing Pro folder.")
    else:
        with open(logs[0], "rb") as f:
            f.seek(max(0, os.path.getsize(logs[0]) - 200000))
            text = f.read().decode("latin-1").splitlines()
        stamp = time.strftime("%d %b %Y %H:%M", time.localtime(os.path.getmtime(logs[0])))
        lines.append("{0} (last written {1})".format(logs[0], stamp))
        name = os.path.splitext(os.path.basename(path))[0].lower()
        mentions = [line for line in text if name in line.lower()]
        lines.append("Lines mentioning this mod:" if mentions else "Nothing mentions this mod. Last lines:")
        lines += (mentions or text)[-25:]
    return "\n".join(lines)
