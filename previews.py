"""Find or store the picture shown for a mod."""
import hashlib
import io
import os
import zipfile

from PIL import Image

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".bmp", ".tga")
NAMES = ("preview", "thumbnail", "thumb", "garage", "screenshot", "picture", "pic")
FOLDER = os.path.join("Settings", "previews")


def custom_file(path):
    return os.path.join(FOLDER, hashlib.sha1(path.lower().encode("utf-8")).hexdigest() + ".png")


def set_custom(path, source):
    image = Image.open(source).convert("RGBA")
    image.thumbnail((1280, 720))
    os.makedirs(FOLDER, exist_ok=True)
    image.save(custom_file(path))


def clear_custom(path):
    if os.path.isfile(custom_file(path)):
        os.remove(custom_file(path))


def best(names, mod_name):
    """Pick the file that looks most like a preview, or None. Textures are ignored."""
    wanted = NAMES + (mod_name.lower(),)
    found = []
    for name in names:
        stem, extension = os.path.splitext(name.replace("\\", "/").split("/")[-1].lower())
        if extension in IMAGE_TYPES and stem in wanted:
            found.append((wanted.index(stem), name))
    return min(found)[1] if found else None


def load(mods_dir, path):
    """Return an RGBA image for the item at path (relative to Mods), or None."""
    full = os.path.join(mods_dir, path)
    mod_name = os.path.basename(path)
    if mod_name.lower().endswith((".pkz", ".pnt")):
        mod_name = mod_name[:-4]
    try:
        if os.path.isfile(custom_file(path)):
            return Image.open(custom_file(path)).convert("RGBA")
        if os.path.isdir(full):
            names = [os.path.relpath(os.path.join(folder, f), full)
                     for folder, _, files in os.walk(full) for f in files]
            name = best(names, mod_name)
            return Image.open(os.path.join(full, name)).convert("RGBA") if name else None
        # A picture saved next to a .pkz or .pnt under the same name
        for extension in IMAGE_TYPES:
            beside = os.path.splitext(full)[0] + extension
            if os.path.isfile(beside):
                return Image.open(beside).convert("RGBA")
        if path.lower().endswith(".pkz"):
            with zipfile.ZipFile(full) as archive:
                name = best(archive.namelist(), mod_name)
                if name:
                    return Image.open(io.BytesIO(archive.read(name))).convert("RGBA")
    except Exception as error:  # a damaged or encrypted file just means no preview
        print("No preview for", path, error)
    return None
