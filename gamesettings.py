"""Read and change values in a Kart Racing Pro profile.ini without disturbing the rest of the file."""
import os
import shutil

# Settings in profile.ini, grouped like the game's tabs.
# (section, key, label, type, extra); "off" means the file stores 1 for disabled
def _rows(section, kind, *pairs):
    return [(section, key, label, kind, None) for key, label in pairs]


FIELDS = {
    "Input": _rows("input", "bool", ("speedsensitivity", "Steer speed sensitivity"))
    + [("input", "speedsensitivity_scale", "Sensitivity scale", "percent", 200)]
    + _rows("input", "bool", ("wheelrotation_enable", "Wheel rotation"))
    + [("input", "wheelrotation_angle", "Wheel angle", "int", None)],
    "Input 2": _rows("input", "bool", ("gearbox_preload", "Gearbox preload"), ("brakebias_direct", "Direct brake bias"),
                     ("radiatorcover_direct", "Direct radiator cover"), ("driver_tracking", "Driver tracking")),
    "Graphics": _rows("gfx", "int", ("x", "Resolution width"), ("y", "Resolution height"))
    + _rows("gfx", "bool", ("fullscreen", "Fullscreen"), ("vsync", "VSync"), ("3d_grass", "3D grass"))
    + [("gfx", "anisotropic", "Anisotropic filtering", "choice", ["Off", "2x", "4x", "8x", "16x"])]
    + _rows("gfx", "off", ("shadow_disable", "Dynamic shadows"), ("reflection_disable", "Reflections"),
            ("shaders_disable", "Shaders")),
    "Misc": [("sound", k, label, "percent", 100) for k, label in
             (("master_volume", "Master volume"), ("brakes_volume", "Brakes volume"),
              ("aero_volume", "Onboard aero volume"), ("remotekarts_volume", "Remote karts volume"),
              ("ui_volume", "User interface"), ("music_volume", "Music"))]
    + _rows("sound", "bool", ("pit_environment_sounds", "Pit environment sounds"))
    + [("misc", "units", "Units", "choice", ["Metric", "US", "UK"]),
       ("misc", "date", "Date format", "choice", ["MM/DD/YYYY", "DD/MM/YYYY", "YYYY/MM/DD"])]
    + _rows("misc", "bool", ("skip_intro", "Skip intro"), ("showfps", "Show FPS"),
            ("disable_driving_chat", "Disable chat"), ("2d_flags", "2D flags"), ("hide_names", "Hide names"))
    + _rows("autochat", "text", *[("autochat_{0:02d}".format(i), "Autochat {0}".format(i % 10)) for i in range(1, 11)]),
    "Simulation": [("view", "fov", "Field of view", "number", (30, 120)),
                   ("view", "pitch", "Pitch", "percent", 100), ("view", "tilt", "Tilt", "percent", 100)]
    + _rows("view", "bool", ("lean", "Lean"), ("free_look", "Free look"), ("corner_anticipation", "Corner anticipation"),
            ("full_heading", "Full heading"), ("hide_swheel", "Hide steering wheel"), ("hide_driver", "Hide driver"),
            ("show_HUD", "Show HUD"))
    + _rows("aids", "bool", ("autoshift", "Automatic shift"), ("shifthelp", "Shift help"),
            ("autoclutch", "Automatic clutch"), ("autoidle", "Automatic idle"), ("tractionhelp", "Traction help"),
            ("brakehelp", "Brake help"), ("bestline", "Show best line"), ("autotyreschange", "Automatic tyres change")),
}


def _controls(prefix, *pairs):
    return [(prefix + key, label) for key, label in pairs]


CONTROLS = {
    "Input": _controls("CTRL_", ("STEER", "Steer"), ("THROTTLE", "Throttle"), ("BRAKE", "Brake"),
                       ("FRONTBRAKES", "Front brakes"), ("CLUTCH", "Clutch")),
    "Input 2": _controls("CTRL_", ("SHIFTUP", "Shift up"), ("SHIFTDOWN", "Shift down"), ("STARTER", "Starter"),
                         ("BRAKEBIAS", "Brake bias"), ("RADIATORCOVER", "Radiator cover"),
                         ("RADIATORARMCOVER", "Radiator arm cover"), ("AIRCHOKE", "Air choke"), ("PUSH", "Push start"),
                         ("LOWSPEED", "Push kart"), ("TUCK", "Tuck"), ("WINGSLIDER", "Wing slider"),
                         ("CHANGEVIEW", "Change view"), ("LOOKBACK", "Look back"), ("LOOKLEFT", "Look left"),
                         ("LOOKRIGHT", "Look right"), ("VISORWIPE", "Visor wipe"), ("CHANGEDASH", "Dash"),
                         ("RAISEARM", "Raise arm"), ("COMPLAIN", "Complaint"), ("WINGESTURE", "Win gesture"),
                         ("ANGRYGESTURE", "Angry gesture"), ("THUMBSUP", "Thumbs up"), ("CHAT", "Chat")),
    "Input 3": _controls("RPLY_", ("LEFT", "Move left"), ("RIGHT", "Move right"), ("FORWARD", "Move forward"),
                         ("BACKWARD", "Move backward"), ("UP", "Move up"), ("DOWN", "Move down"),
                         ("ROTATELEFT", "Rotate left"), ("ROTATERIGHT", "Rotate right"), ("ROTATEUP", "Rotate up"),
                         ("ROTATEDOWN", "Rotate down"), ("ROLL", "Roll"), ("SPEEDUP", "Speed increase"),
                         ("SPEEDDOWN", "Speed decrease"), ("FOVOPEN", "FOV open"), ("FOVCLOSE", "FOV close"))
    + _controls("SYST_", ("ESCAPE", "UI back"), ("ENTER", "UI enter"), ("SPACE", "UI hide / show"),
                ("INSTANTREPLAY", "Instant replay")),
}
TABS = ("Input", "Input 2", "Input 3", "Graphics", "Misc", "Simulation")

# DirectInput keyboard codes
KEYS = {0: "Unassigned", 1: "Esc", 12: "-", 13: "=", 14: "Backspace", 15: "Tab", 26: "[", 27: "]", 28: "Enter",
        29: "LCtrl", 39: ";", 40: "'", 41: "`", 42: "LShift", 43: "\\", 51: ",", 52: ".", 53: "/", 54: "RShift",
        56: "LAlt", 57: "Space", 58: "CapsLock", 87: "F11", 88: "F12", 156: "Num Enter", 157: "RCtrl", 184: "RAlt",
        199: "Home", 200: "Up", 201: "PgUp", 203: "Left", 205: "Right", 207: "End", 208: "Down", 209: "PgDn",
        210: "Ins", 211: "Del"}
for start, letters in ((2, "1234567890"), (16, "QWERTYUIOP"), (30, "ASDFGHJKL"), (44, "ZXCVBNM")):
    KEYS.update({start + i: c for i, c in enumerate(letters)})
KEYS.update({59 + i: "F{0}".format(i + 1) for i in range(10)})
KEYS.update({code: "Num " + c for code, c in zip((82, 79, 80, 81, 75, 76, 77, 71, 72, 73), "0123456789")})


def profiles(user_dir):
    folder = os.path.join(user_dir, "profiles")
    if not os.path.isdir(folder):
        return []
    return sorted(n for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n, "profile.ini")))


def profile_path(user_dir, name):
    return os.path.join(user_dir, "profiles", name, "profile.ini")


def _lines(path):
    """Yield (line number, section, key, value) and the raw lines."""
    with open(path, encoding="latin-1", newline="") as f:
        lines = f.readlines()
    entries, section = [], None
    for number, line in enumerate(lines):
        text = line.strip()
        if text.startswith("[") and text.endswith("]"):
            section = text[1:-1]
        elif "=" in text:
            key, value = text.split("=", 1)
            entries.append((number, section, key.strip(), value.strip()))
    return lines, entries


def read(path):
    return {(section, key): value for _, section, key, value in _lines(path)[1]}


def save(path, changes):
    """changes maps (section, key) to a new string value. A backup is made first."""
    lines, entries = _lines(path)
    for number, section, key, _ in entries:
        if (section, key) in changes:
            ending = lines[number][len(lines[number].rstrip("\r\n")):]
            lines[number] = "{0}={1}{2}".format(key, changes[(section, key)], ending)
    with open(path + ".tmp", "w", encoding="latin-1", newline="") as f:
        f.writelines(lines)
    os.replace(path + ".tmp", path)


def backup(profile_ini):
    for path in (profile_ini, controls_path(profile_ini)):
        if os.path.isfile(path):
            shutil.copy2(path, path + ".krpmanager-backup")


def restore(profile_ini):
    restored = False
    for path in (profile_ini, controls_path(profile_ini)):
        if os.path.isfile(path + ".krpmanager-backup"):
            shutil.copy2(path + ".krpmanager-backup", path)
            restored = True
    return restored


def controls_path(profile_ini):
    return os.path.join(os.path.dirname(profile_ini), "controls.txt")


def read_controls(path):
    """Keyboard bindings only: {name: [key codes]}. Wheel and pad bindings are left alone."""
    found = {}
    if os.path.isfile(path):
        with open(path, encoding="latin-1") as f:
            for line in f:
                parts = line.split()
                if len(parts) > 2 and parts[1] == "KEY":
                    codes = []
                    for part in parts[2:]:
                        if not part.isdigit():
                            break
                        codes.append(int(part))
                    found[parts[0]] = codes
    return found


def save_controls(path, changes):
    with open(path, encoding="latin-1", newline="") as f:
        lines = f.readlines()
    for number, line in enumerate(lines):
        parts = line.split(" ")
        if parts[0] in changes and parts[1] == "KEY":
            codes = changes[parts[0]]
            parts[2:2 + len(codes)] = [str(code) for code in codes]
            lines[number] = " ".join(parts)
    with open(path + ".tmp", "w", encoding="latin-1", newline="") as f:
        f.writelines(lines)
    os.replace(path + ".tmp", path)
