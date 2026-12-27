"""Install, list and remove Kart Racing Pro mods from .zip/.pkz archives."""
import io
import json
import os
import re
import shutil
import zipfile

ROOTS = ("engines", "karts", "tyres", "tracks", "driver", "helmets", "chassis", "bodyworks", "seats", "templates")


def folder_for(kind):
    return "driver/helmets" if kind == "helmets" else kind
MANIFEST = os.path.join("Settings", "installed.json")


def load_manifest():
    try:
        with open(MANIFEST, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_manifest(data):
    os.makedirs("Settings", exist_ok=True)
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def detect(names, read):
    """Guess the mod type from its files. Returns (kind, folder inside the mod) or None."""
    for name in names:
        filename = name.lower().split("/")[-1]
        if filename.startswith("helmet") and filename.endswith((".edf", ".tga")):
            return "helmets", os.path.dirname(name)
    for name in names:
        if name.lower().endswith(".engn"):
            return "engines", os.path.dirname(name)
    for name in names:
        if name.lower().endswith(".cfg"):
            text = read(name).decode("latin-1").replace(" ", "").lower()
            if "type=kart" in text:
                return "karts", os.path.dirname(name)
    for name in names:
        if name.lower().endswith(".tyre"):
            return "tyres", os.path.dirname(name)
    for name in names:
        if name.lower().endswith((".trh", ".map", ".trp")):
            return "tracks", os.path.dirname(name)
    return None


def guess_by_name(name):
    """Last resort for encrypted .pkz files: helmet releases usually name the maker."""
    if re.search(r"helmet|(^|[_ -])(bell|arai|stilo|agv|shoei|schuberth)([_ -]|\.|$)", name, re.I):
        return "helmets"
    return None


def detect_pkz(source):
    try:
        with zipfile.ZipFile(source) as z:
            found = detect(z.namelist(), z.read)
            return found[0] if found else None
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError):
        return None  # encrypted or not readable


def plan(label, entries, fallback):
    """entries maps a path inside the mod to a function that opens it. Returns {path under Mods: opener}."""
    for name in entries:
        if any(p in ("", ".", "..") or ":" in p for p in name.split("/")):
            raise ValueError("Unsafe path: " + name)

    def read(name):
        with entries[name]() as f:
            return f.read()

    files = {}
    loose = []
    for name, opener in entries.items():
        parts = name.split("/")
        for i, part in enumerate(parts[:-1]):
            if part.lower() in ROOTS:
                files["/".join([folder_for(part.lower())] + parts[i + 1:])] = opener
                break
        else:
            if name.lower().endswith(".pkz"):
                loose.append(name)
    for name in loose:
        with entries[name]() as f:
            kind = detect_pkz(io.BytesIO(f.read())) or guess_by_name(name.split("/")[-1]) or fallback
        target = folder_for(kind) + "/" + name.split("/")[-1]
        if target in files:
            raise ValueError("Two files would both be saved as " + target + ". Nothing was changed.")
        files[target] = entries[name]
    if files:
        return files

    # A bare mod folder, without an engines/karts/tracks folder around it
    found = detect(list(entries), read)
    if not found and fallback == "tyres":  # only when the person has chosen it
        found = "tyres", next(iter(entries)).rsplit("/", 1)[0] if "/" in next(iter(entries)) else ""
    if not found:
        raise ValueError("Couldn't tell what kind of mod " + label + " is.")
    kind, base = found
    folder = base.split("/")[-1] if base else label
    prefix = base + "/" if base else ""
    for name, opener in entries.items():
        if name.startswith(prefix):
            files[folder_for(kind) + "/" + folder + "/" + name[len(prefix):]] = opener
    return files


def install(path, mods_dir, fallback="engines"):
    path = os.path.normpath(path)
    name = os.path.basename(path)
    label, extension = (name, "") if os.path.isdir(path) else os.path.splitext(name)
    manifest = load_manifest()
    if label in manifest:
        raise ValueError(label + " is already installed. Remove it first.")

    archive = None
    try:
        if os.path.isdir(path):
            entries = {}
            for folder, _, names in os.walk(path):
                for filename in names:
                    full = os.path.join(folder, filename)
                    inside = os.path.relpath(full, os.path.dirname(path)).replace(os.sep, "/")
                    entries[inside] = lambda full=full: open(full, "rb")
            files = plan(label, entries, fallback)
        elif extension.lower() == ".pkz":
            files = {folder_for(detect_pkz(path) or guess_by_name(name) or fallback) + "/" + name: lambda: open(path, "rb")}
        elif extension.lower() == ".zip":
            archive = zipfile.ZipFile(path)
            entries = {i.filename.replace("\\", "/"): lambda i=i: archive.open(i)
                       for i in archive.infolist() if not i.is_dir()}
            files = plan(label, entries, fallback)
        else:
            raise ValueError("Only .zip, .pkz and folders work. Extract .rar files first.")

        clashes = [rel for rel in files if os.path.exists(os.path.join(mods_dir, rel))
                   or os.path.exists(os.path.join(disabled_dir(mods_dir), rel))]
        if clashes:
            raise ValueError("These files already exist, so nothing was changed: " + ", ".join(clashes[:3]))
        written = []
        try:
            for rel, opener in files.items():
                target = os.path.join(mods_dir, rel)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                written.append(rel)
                with opener() as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        except Exception:
            delete(written, mods_dir)
            raise
    finally:
        if archive:
            archive.close()
    manifest[label] = written
    save_manifest(manifest)
    kinds = sorted({"helmets" if rel.startswith("driver/helmets/") else rel.split("/")[0] for rel in written})
    return "{0} into {1}".format(label, ", ".join(kinds))


STANDARD_FOLDERS = ("bodyworks", "chassis", "driver/helmets", "engines", "karts", "seats", "templates",
                    "tracks", "tyres")


def ensure_folders(mods_dir):
    """Create missing mod folders, but only inside an existing Kart Racing Pro folder."""
    if not os.path.isdir(os.path.dirname(os.path.normpath(mods_dir))):
        return
    for name in STANDARD_FOLDERS:
        try:
            os.makedirs(os.path.join(mods_dir, name), exist_ok=True)
        except OSError as error:
            print("Could not create", name, error)


def disabled_dir(mods_dir):
    """Deactivated mods wait next to Mods, where the game doesn't look."""
    return os.path.normpath(mods_dir) + "_disabled"


def set_active(mods_dir, path, active):
    """Move one mod (a folder or file, relative to Mods) out of the game, or back into it."""
    source_root, target_root = mods_dir, disabled_dir(mods_dir)
    if active:
        source_root, target_root = target_root, source_root
    source = os.path.join(source_root, path)
    target = os.path.join(target_root, path)
    if not os.path.exists(source):
        raise ValueError("Those files are no longer there. Click Rescan.")
    if os.path.exists(target):
        raise ValueError("Something is already at " + target + ", so nothing was moved.")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    os.rename(source, target)


def delete(files, mods_dir):
    for rel in files:
        target = os.path.join(mods_dir, rel)
        if os.path.isfile(target):
            os.remove(target)
        # Tidy empty folders, but keep Mods and its top-level folders
        parent = os.path.dirname(rel)
        while "/" in parent:
            try:
                os.rmdir(os.path.join(mods_dir, parent))
            except OSError:
                break
            parent = os.path.dirname(parent)


def remove(name, mods_dir):
    manifest = load_manifest()
    roots = (mods_dir, disabled_dir(mods_dir))
    if not any(os.path.isfile(os.path.join(root, f)) for root in roots for f in manifest.get(name, [])):
        raise ValueError("Its files aren't in this Mods folder. Check the folder on the Settings tab.")
    files = manifest.pop(name)
    for root in roots:
        delete(files, root)
    save_manifest(manifest)


def list_engines(mods_dir):
    folder = os.path.join(mods_dir, "engines")
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


def list_mods(mods_dir, kind):
    """Return [(name, path under Mods)] for one tab: tracks, engines, karts or skins."""
    top = os.path.join(mods_dir, "karts" if kind == "skins" else folder_for(kind))
    found = []
    for folder, subfolders, files in os.walk(top):
        subfolders.sort()
        rel = os.path.relpath(folder, mods_dir).replace(os.sep, "/")
        if kind == "skins":
            found += [(f[:-4] + "  (" + rel.split("/")[1] + ")", rel + "/" + f)
                      for f in sorted(files) if f.lower().endswith(".pnt") and "/" in rel]
            continue
        found += [(f[:-4], rel + "/" + f) for f in sorted(files) if f.lower().endswith(".pkz")]
        if folder == top:
            continue
        # Tracks can sit in category folders, so look for the folder holding the track files
        if kind != "tracks" or any(f.lower().endswith((".trh", ".map", ".trp")) for f in files):
            found.append((os.path.basename(folder), rel))
            subfolders.clear()
    return sorted(found, key=lambda item: item[0].lower())


def owner(path, manifest):
    """Name of the installed mod that a listed item belongs to, or None."""
    for name, files in manifest.items():
        if any(f == path or f.startswith(path + "/") for f in files):
            return name
    return None
