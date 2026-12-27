"""Check that the content a kart or engine asks for can be found."""
import functools
import os
import re
import zipfile

KINDS = {"engine": "engines", "chassis": "chassis", "tyres": "tyres"}


def names_in(folder):
    """Lower-case folder and file names (without extension) below folder, including readable .pkz contents."""
    found = set()
    for base, folders, files in os.walk(folder):
        found.update(f.lower() for f in folders)
        for name in files:
            found.add(os.path.splitext(name)[0].lower())
            if name.lower().endswith(".pkz"):
                try:
                    with zipfile.ZipFile(os.path.join(base, name)) as archive:
                        for inner in archive.namelist():
                            found.update(os.path.splitext(p)[0].lower() for p in inner.split("/") if p)
                except (OSError, zipfile.BadZipFile):
                    pass  # packed or encrypted: its contents can't be listed
    return found


@functools.lru_cache(maxsize=8)
def index(folder):
    return names_in(folder) if folder and os.path.isdir(folder) else set()


def configs(mods_dir, path):
    """Yield (file name, text) for the mod's own .cfg files."""
    full = os.path.join(mods_dir, path)
    if os.path.isdir(full):
        for name in sorted(os.listdir(full)):
            if name.lower().endswith(".cfg"):
                with open(os.path.join(full, name), encoding="latin-1") as f:
                    yield name, f.read()
    elif path.lower().endswith(".pkz"):
        try:
            with zipfile.ZipFile(full) as archive:
                for name in archive.namelist():
                    if name.lower().endswith(".cfg"):
                        yield name.split("/")[-1], archive.read(name).decode("latin-1")
        except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
            return


def check(mods_dir, game_dir, path):
    """Return [(what, id, status)], where status is 'mods', 'game' or 'missing'."""
    results = []
    folder = os.path.join(mods_dir, path)
    for _, text in configs(mods_dir, path):
        text = re.sub(r";.*", "", text)
        if re.search(r"^\s*type\s*=\s*kart\b", text, re.I | re.M):
            for what, category in KINDS.items():
                match = re.search(r"\b" + what + r"\s*\{[^{}]*?\bid\s*=\s*([^\r\n{}]+)", text, re.I)
                if not match:
                    continue
                wanted = match.group(1).strip()
                if wanted.lower() in index(os.path.join(mods_dir, category)):
                    status = "mods"
                else:
                    status = "game" if wanted.lower() in index(game_dir) else "missing"
                results.append((what.title(), wanted, status))
        # Model and curve files that should sit in the mod's own folder
        if os.path.isdir(folder) and path.startswith("engines/"):
            present = {f.lower() for f in os.listdir(folder)}
            for wanted in re.findall(r"^\s*(?:curves|file)\s*=\s*([\w .-]+\.(?:engn|hrc|edf))\s*$", text, re.I | re.M):
                row = ("File", wanted, "mods" if wanted.lower() in present else "missing")
                if row not in results:
                    results.append(row)
    return results
