import configparser
import os
import threading
from array import array
from time import sleep
from webbrowser import open_new as connect_to_webpage

import dearpygui.dearpygui as dpg
import win32con
import win32gui
from webcolors import hex_to_rgb
from win32com.shell import shell, shellcon

import dependencies
import diagnostics
import dragdrop
import gamesettings
import modmanager
import previews
import updates


KINDS = ("tracks", "engines", "karts", "tyres", "skins", "helmets")
PAGES = ("content", "game", "settings", "about")
SETTINGS_FILE = os.path.join("Settings", "settings.ini")
ABOUT_TEXT = ("A mod manager for Kart Racing Pro.\n\n"
              "Forked from KRPManager by pl4sma2389, Slip Angle Modding and Development.\n"
              "Licensed under the GNU AGPL v3. See LICENSE.txt.\n\n"
              "Built with Python, Dear PyGui, webcolors and pywin32.\n"
              "Fonts: Roboto Mono and Serpentine Sans.")

state = {"kind": "engines", "page": "content", "selected": None, "texture": None}


# ---------- Settings ----------
def default_mods_folder():
    documents = shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, None, 0)
    return os.path.join(documents, "PiBoSo", "Kart Racing Pro", "Mods")


config = configparser.ConfigParser(interpolation=None)
config.read(SETTINGS_FILE)
for section in ("DIRECTORIES", "COLORS"):
    if not config.has_section(section):
        config.add_section(section)


def save_settings():
    os.makedirs("Settings", exist_ok=True)
    with open(SETTINGS_FILE, "w") as configfile:
        config.write(configfile)


if not config.get("DIRECTORIES", "PIBOSO_KRP_MODS_DIRECTORY", fallback=""):
    config.set("DIRECTORIES", "PIBOSO_KRP_MODS_DIRECTORY", default_mods_folder())
    save_settings()


def mods_dir():
    return config.get("DIRECTORIES", "PIBOSO_KRP_MODS_DIRECTORY")


def game_dir():
    return config.get("DIRECTORIES", "KRP_GAME_DIRECTORY",
                      fallback="D:\\SteamLibrary\\steamapps\\common\\Kart Racing Pro")


def set_game_folder(path):
    path = path.strip().strip('"')
    if not os.path.isdir(path):
        popup("That folder doesn't exist:\n" + path)
        return
    config.set("DIRECTORIES", "KRP_GAME_DIRECTORY", path)
    save_settings()
    dependencies.index.cache_clear()
    refresh_list()
    popup("Game folder saved.")


ACCENT = hex_to_rgb(config.get("COLORS", "ACCENT_COLOR", fallback="#cf1717"))


# ---------- Messages ----------
def popup(message, confirm_label=None, on_confirm=None):
    with dpg.window(label="KRPManager", modal=True, width=560, autosize=True, pos=[180, 180],
                    on_close=lambda sender: dpg.delete_item(sender)) as window:
        dpg.add_text(message, wrap=540)
        dpg.add_spacer(height=12)
        with dpg.group(horizontal=True):
            if confirm_label:
                def confirmed():
                    dpg.delete_item(window)
                    on_confirm()
                dpg.add_button(label=confirm_label, callback=lambda: confirmed())
            dpg.add_button(label="Cancel" if confirm_label else "OK", callback=lambda: dpg.delete_item(window))


def game_is_running():
    return bool(win32gui.FindWindow(None, "Kart Racing Pro"))


# ---------- Game launch ----------
def launch_krp():
    if game_is_running():
        popup("Kart Racing Pro is already running.")
        return
    connect_to_webpage("steam://rungameid/415600")
    popup("Starting Kart Racing Pro. If nothing happens, check Steam.")

    def watch():
        for _ in range(600):  # give the game a minute to appear
            if game_is_running():
                break
            sleep(0.1)
        else:
            return
        own = win32gui.FindWindow(None, "KRPManager")
        win32gui.ShowWindow(own, win32con.SW_MINIMIZE)
        while game_is_running():
            sleep(2)
        win32gui.ShowWindow(own, win32con.SW_RESTORE)

    threading.Thread(target=watch, daemon=True).start()


# ---------- Content browser ----------
def item_root(item):
    return mods_dir() if item[2] else modmanager.disabled_dir(mods_dir())


def all_items(kind):
    """(name, path, active) for installed and deactivated mods."""
    items = [(label, path, True) for label, path in modmanager.list_mods(mods_dir(), kind)]
    items += [(label, path, False) for label, path in
              modmanager.list_mods(modmanager.disabled_dir(mods_dir()), kind)]
    return sorted(items, key=lambda item: item[0].lower())


def toggle_active(sender, app_data, item):
    if game_is_running():
        popup("Close Kart Racing Pro first.")
        return
    label, path, active = item
    try:
        modmanager.set_active(mods_dir(), path, not active)
    except (OSError, ValueError) as error:
        popup("Could not move it: {0}".format(error))
    else:
        state["selected"] = (label, path, not active)
    dependencies.index.cache_clear()
    refresh_list()


def read_info(root, path):
    """Details from the mod's own .ini file, if it has one."""
    full = os.path.join(root, path)
    if not os.path.isdir(full):
        return {}
    for filename in sorted(os.listdir(full)):
        if filename.lower().endswith(".ini"):
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(os.path.join(full, filename), encoding="latin-1")
            except configparser.Error:
                continue
            for section in parser.sections():
                if section.lower() == "info":
                    return dict(parser[section])
    return {}


def show_preview(root, path):
    if state["texture"]:
        dpg.delete_item(state["texture"])
        state["texture"] = None
    image = previews.load(root, path)
    if image:
        image.thumbnail((640, 270))
        pixels = array("f", (value / 255 for value in image.tobytes()))
        state["texture"] = dpg.add_static_texture(image.width, image.height, pixels, parent="textures")
        dpg.add_image(state["texture"], parent="details")
    else:
        dpg.add_text("No preview picture. Click Set picture, or drop an image on the window.",
                     parent="details", wrap=0, color=(150, 154, 160))


def set_picture(source):
    if not state["selected"]:
        popup("Select a mod first.")
        return
    try:
        previews.set_custom(state["selected"][1], source)
    except Exception as error:
        popup("Could not use that picture: {0}".format(error))
    show_details()


def clear_picture():
    previews.clear_custom(state["selected"][1])
    show_details()


def crash_report(sender, app_data, item):
    label, path = item[0], item[1]
    try:
        text = diagnostics.report(mods_dir(), path, label, game_dir(), item_root(item))
    except Exception as error:
        text = "Could not build the report: {0}".format(error)
    with dpg.window(label="Crash report", modal=True, width=860, height=520, pos=[120, 80],
                    on_close=lambda sender: dpg.delete_item(sender)):
        dpg.add_button(label="Copy to clipboard", callback=lambda: dpg.set_clipboard_text(text))
        dpg.add_input_text(default_value=text, multiline=True, readonly=True, width=-1, height=-1)


STATUS = {"mods": ("Found in Mods", (110, 200, 120)),
          "game": ("Found in game folder", (110, 200, 120)),
          "missing": ("Not found", (235, 170, 60))}


def show_requirements(path):
    results = dependencies.check(mods_dir(), game_dir(), path)
    if not results:
        return
    dpg.add_spacer(height=8, parent="details")
    dpg.add_text("Requirements", parent="details")
    for what, name, status in results:
        caption, colour = STATUS[status]
        dpg.add_text("{0}: {1}  -  {2}".format(what, name, caption), parent="details", color=colour, wrap=0)
    if any(status == "missing" for _, _, status in results):
        dpg.add_text("'Not found' can also mean it's built into the game in a packed file.",
                     parent="details", color=(150, 154, 160), wrap=0)


def missing_warnings():
    """Missing requirements across everything installed through the app."""
    items = [path for kind in ("karts", "engines") for _, path in modmanager.list_mods(mods_dir(), kind)]
    missing = {"{0} {1}".format(what.lower(), name)
               for path in items for what, name, status in dependencies.check(mods_dir(), game_dir(), path)
               if status == "missing"}
    return sorted(missing)


def show_details():
    dpg.delete_item("details", children_only=True)
    item = state["selected"]
    if not item:
        dpg.add_text("Nothing selected", parent="details", color=(150, 154, 160))
        dpg.add_text("Pick something from the list, or drag a mod onto this window to install it.",
                     parent="details", wrap=0)
        return
    label, path, active = item
    info = read_info(item_root(item), path)
    owner = modmanager.owner(path, modmanager.load_manifest())
    title = dpg.add_text(info.get("name", label), parent="details", wrap=0)
    dpg.bind_item_font(title, title_font)
    dpg.add_separator(parent="details")
    dpg.add_spacer(height=8, parent="details")
    with dpg.group(horizontal=True, parent="details"):
        dpg.add_button(label="Deactivate" if active else "Activate", user_data=item, callback=toggle_active)
        dpg.add_button(label="Show in folder", user_data=item, callback=show_in_folder)
        dpg.add_button(label="Crash report", user_data=item, callback=crash_report)
        if owner:
            dpg.add_button(label="Remove mod", user_data=owner, callback=ask_remove)
    dpg.add_spacer(height=8, parent="details")
    if active:
        show_requirements(path)
    else:
        dpg.add_text("Deactivated: the game can't see this until you activate it.", parent="details",
                     color=(235, 170, 60), wrap=0)
    dpg.add_spacer(height=8, parent="details")
    show_preview(item_root(item), path)
    with dpg.group(horizontal=True, parent="details"):
        dpg.add_button(label="Set picture", callback=lambda: dpg.show_item("picture_dialog"))
        if os.path.isfile(previews.custom_file(path)):
            dpg.add_button(label="Clear picture", callback=lambda: clear_picture())
    dpg.add_spacer(height=8, parent="details")
    rows = [("Type", state["kind"][:-1].title())]
    for key, caption in (("engine", "Engine"), ("max_power", "Max power"), ("gears", "Gears"),
                         ("weight", "Weight"), ("length", "Length"), ("author", "Author")):
        if info.get(key):
            rows.append((caption, info[key]))
    rows.append(("Installed by", "KRPManager, from " + owner if owner else "Added by hand"))
    with dpg.table(parent="details", header_row=False, policy=dpg.mvTable_SizingFixedFit):
        dpg.add_table_column()
        dpg.add_table_column()
        for caption, value in rows:
            with dpg.table_row():
                dpg.add_text(caption + "   ", color=(150, 154, 160))
                dpg.add_text(value)
    dpg.add_spacer(height=8, parent="details")
    dpg.add_text(os.path.basename(item_root(item)) + "\\" + path.replace("/", "\\"), parent="details", wrap=0, color=(150, 154, 160))
    dpg.add_spacer(height=12, parent="details")

def select(sender, app_data, item):
    state["selected"] = item
    refresh_list()


def refresh_list():
    dpg.delete_item("item_list", children_only=True)
    items = all_items(state["kind"])
    paths = [item[1] for item in items]
    if not state["selected"] or state["selected"][1] not in paths:
        state["selected"] = items[0] if items else None
    else:
        state["selected"] = items[paths.index(state["selected"][1])]
    search = dpg.get_value("search").lower()
    shown = [item for item in items if search in item[0].lower()]
    for item in shown:
        label, path, active = item
        dpg.add_selectable(label=label if active else label + "  (off)", parent="item_list", height=30,
                           user_data=item, callback=select, default_value=path == state["selected"][1])
    if not shown:
        dpg.add_text("No matches." if items else "No {0} installed yet.".format(state["kind"]),
                     parent="item_list", wrap=0)
    for kind in KINDS:
        dpg.configure_item("tab_" + kind,
                           label="{0}  {1}".format(kind.title(), len(all_items(kind))))
    show_details()


def show_kind(sender, app_data, kind):
    state["kind"] = kind
    state["selected"] = None
    dpg.set_value("search", "")
    for other in KINDS:
        dpg.bind_item_theme("tab_" + other, active_theme if other == kind else 0)
    refresh_list()


# ---------- Game settings ----------
def user_dir():
    return os.path.dirname(os.path.normpath(mods_dir()))


def build_game_settings():
    names = gamesettings.profiles(user_dir())
    dpg.delete_item("page_game", children_only=True)
    if not names:
        dpg.add_text("No KRP profile found in:\n" + user_dir(), parent="page_game", wrap=0)
        return
    if state.get("profile") not in names:
        state["profile"] = names[0]
    path = gamesettings.profile_path(user_dir(), state["profile"])
    values = gamesettings.read(path)
    with dpg.group(horizontal=True, parent="page_game"):
        dpg.add_text("Profile")
        dpg.add_combo(names, default_value=state["profile"], width=260, callback=change_profile)
        dpg.add_button(label="Save changes", callback=lambda: save_game_settings())
        dpg.add_button(label="Undo last save", callback=lambda: restore_game_settings())
    fields, keys = {}, {}
    bindings = gamesettings.read_controls(gamesettings.controls_path(path))
    names_to_codes = {name: code for code, name in gamesettings.KEYS.items()}
    with dpg.tab_bar(parent="page_game"):
        for tab in gamesettings.TABS:
            with dpg.tab(label=tab):
                for control, label in gamesettings.CONTROLS.get(tab, []):
                    if control not in bindings:
                        continue
                    codes = bindings[control]
                    with dpg.group(horizontal=True):
                        widgets = []
                        for code in codes:
                            current = gamesettings.KEYS.get(code, "Key {0}".format(code))
                            widgets.append(dpg.add_combo(list(names_to_codes), default_value=current, width=150))
                        dpg.add_text(label)
                    keys[control] = (widgets, codes)
                for section, key, label, kind, extra in gamesettings.FIELDS.get(tab, []):
                    if (section, key) not in values:
                        continue
                    raw = values[(section, key)]
                    try:
                        if kind in ("bool", "off"):
                            widget = dpg.add_checkbox(label=label, default_value=(raw == "1") != (kind == "off"))
                        elif kind == "int":
                            widget = dpg.add_input_int(label=label, default_value=int(raw), width=200)
                        elif kind == "percent":
                            widget = dpg.add_slider_int(label=label, default_value=round(float(raw) * 100),
                                                        min_value=0, max_value=extra, format="%d%%", width=300)
                        elif kind == "number":
                            widget = dpg.add_slider_int(label=label, default_value=round(float(raw)),
                                                        min_value=extra[0], max_value=extra[1], width=300)
                        elif kind == "choice":
                            widget = dpg.add_combo(extra, label=label, default_value=extra[int(raw)], width=200)
                        else:
                            widget = dpg.add_input_text(label=label, default_value=raw, width=300)
                    except (ValueError, IndexError):
                        continue
                    fields[(section, key)] = (widget, kind, extra, dpg.get_value(widget))
    state["fields"] = fields
    state["keys"] = keys


def change_profile(sender, name):
    state["profile"] = name
    build_game_settings()


def save_game_settings():
    if game_is_running():
        popup("Close Kart Racing Pro first, or it will overwrite your changes.")
        return
    changes = {}
    for field, (widget, kind, extra, before) in state["fields"].items():
        value = dpg.get_value(widget)
        if value == before:
            continue
        if kind in ("bool", "off"):
            changes[field] = "1" if value != (kind == "off") else "0"
        elif kind == "percent":
            changes[field] = "{0:.6f}".format(value / 100)
        elif kind == "number":
            changes[field] = "{0:.6f}".format(value)
        elif kind == "choice":
            changes[field] = str(extra.index(value))
        else:
            changes[field] = str(value)
    codes = {name: code for code, name in gamesettings.KEYS.items()}
    key_changes = {}
    for control, (widgets, before) in state["keys"].items():
        after = [codes.get(dpg.get_value(w), old) for w, old in zip(widgets, before)]
        if after != before:
            key_changes[control] = after
    if not changes and not key_changes:
        popup("Nothing has changed.")
        return
    path = gamesettings.profile_path(user_dir(), state["profile"])
    try:
        gamesettings.backup(path)
        if changes:
            gamesettings.save(path, changes)
        if key_changes:
            gamesettings.save_controls(gamesettings.controls_path(path), key_changes)
    except (OSError, UnicodeError) as error:
        popup("Could not save: {0}".format(error))
        return
    build_game_settings()
    popup("Saved {0} change(s).".format(len(changes) + len(key_changes)))


def restore_game_settings():
    if game_is_running():
        popup("Close Kart Racing Pro first.")
        return
    restored = gamesettings.restore(gamesettings.profile_path(user_dir(), state["profile"]))
    build_game_settings()
    popup("Restored the file from before your last save." if restored else "There's no backup yet.")


# ---------- Updates ----------
def check_for_updates(quiet=False):
    """Runs in the background so the window doesn't freeze. quiet: only speak up if there's an update."""
    def work():
        try:
            state["update"] = (updates.check(), quiet, None)
        except Exception as error:
            state["update"] = (None, quiet, error)

    threading.Thread(target=work, daemon=True).start()


def show_update_result():
    tag, quiet, error = state.pop("update")
    if tag:
        popup("KRPManager {0} is available. You have {1}.".format(tag, updates.APP_VERSION),
              "Open download page", lambda: connect_to_webpage(updates.RELEASES_PAGE))
    elif quiet:
        return
    elif error:
        popup("Could not check for updates: {0}".format(error), "Open releases page",
              lambda: connect_to_webpage(updates.RELEASES_PAGE))
    else:
        popup("You have the latest version ({0}).".format(updates.APP_VERSION))


def show_page(sender, app_data, page):
    state["page"] = page
    if page == "game":
        build_game_settings()
    for other in PAGES:
        dpg.configure_item("page_" + other, show=other == page)
        dpg.bind_item_theme("nav_" + other, active_theme if other == page else 0)


def show_in_folder(sender, app_data, item):
    full = os.path.join(item_root(item), item[1])
    if os.path.exists(full):
        os.startfile(full if os.path.isdir(full) else os.path.dirname(full))
    else:
        popup("That file is no longer there. Click Rescan.")


def ask_remove(sender, app_data, name):
    if game_is_running():
        popup("Close Kart Racing Pro before removing mods.")
        return
    count = len(modmanager.load_manifest().get(name, []))
    popup("Remove the whole mod \"{0}\"? This deletes the {1} files it installed.".format(name, count),
          "Remove mod", lambda: remove_mod(name))


def remove_mod(name):
    try:
        modmanager.remove(name, mods_dir())
    except Exception as error:
        popup("Could not remove: {0}".format(error))
    refresh_list()


def rescan():
    modmanager.ensure_folders(mods_dir())
    if not os.path.isdir(mods_dir()):
        popup("Mods folder not found:\n" + mods_dir() + "\n\nChoose it on the Settings page.")
        return
    dependencies.index.cache_clear()
    refresh_list()
    counts = ["{0}: {1}".format(k.title(), len(modmanager.list_mods(mods_dir(), k))) for k in KINDS]
    popup("Scan complete.\n\n" + "\n".join(counts))


# ---------- Installing ----------
def install_paths(paths):
    pictures = [p for p in paths if p.lower().endswith(previews.IMAGE_TYPES)]
    if pictures:
        set_picture(pictures[0])
        paths = [p for p in paths if p not in pictures]
        if not paths:
            return
    if game_is_running():
        popup("Close Kart Racing Pro before installing mods.")
        return
    results = []
    for path in paths:
        try:
            results.append("Installed " + modmanager.install(path, mods_dir(), dpg.get_value("pkz_kind")))
        except Exception as error:
            results.append("Not installed: {0}".format(error))
    dependencies.index.cache_clear()
    refresh_list()
    missing = missing_warnings()
    if missing:
        results.append("\nNot found, so check the mod's download page:\n" + "\n".join(missing[:10]))
    popup("\n".join(results))


def install_from_dialog(sender, app_data):
    install_paths(list(app_data["selections"].values()))


# ---------- Settings page ----------
def set_mods_folder(path):
    path = path.strip().strip('"')
    if not os.path.isdir(path):
        popup("That folder doesn't exist:\n" + path)
        return
    config.set("DIRECTORIES", "PIBOSO_KRP_MODS_DIRECTORY", path)
    save_settings()
    dpg.set_value("mods_folder_input", path)
    refresh_list()
    popup("Mods folder saved.")


def open_mods_folder():
    if os.path.isdir(mods_dir()):
        os.startfile(mods_dir())
    else:
        popup("That folder doesn't exist:\n" + mods_dir())


# ---------- Window ----------
dpg.create_context()
dpg.create_viewport(title="KRPManager", width=1200, height=700, min_width=900, min_height=560,
                    small_icon="Graphics\\KRPManager_logo_32x.ico", large_icon="Graphics\\KRPManager_logo_256x.ico")

with dpg.font_registry():
    regular_font = dpg.add_font(os.path.join("Graphics", "Fonts", "RobotoMono-SemiBold.ttf"), 17)
    title_font = dpg.add_font(os.path.join("Graphics", "Fonts", "Serpentine Sans ICG Bold.ttf"), 30)

with dpg.theme() as global_theme:
    with dpg.theme_component(dpg.mvAll):
        for target, colour in ((dpg.mvThemeCol_WindowBg, (24, 26, 30)), (dpg.mvThemeCol_ChildBg, (31, 34, 39)),
                               (dpg.mvThemeCol_PopupBg, (31, 34, 39)), (dpg.mvThemeCol_Text, (232, 234, 237)),
                               (dpg.mvThemeCol_Button, (43, 47, 54)), (dpg.mvThemeCol_ButtonHovered, (62, 67, 77)),
                               (dpg.mvThemeCol_ButtonActive, ACCENT), (dpg.mvThemeCol_FrameBg, (43, 47, 54)),
                               (dpg.mvThemeCol_Header, ACCENT), (dpg.mvThemeCol_HeaderHovered, (62, 67, 77)),
                               (dpg.mvThemeCol_HeaderActive, ACCENT), (dpg.mvThemeCol_TitleBgActive, (43, 47, 54)),
                               (dpg.mvThemeCol_CheckMark, ACCENT), (dpg.mvThemeCol_Separator, (62, 67, 77))):
            dpg.add_theme_color(target, colour)
        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 12, 10)
        dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 14, 7)
        dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 6, 6)
        dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 2)

with dpg.theme() as active_theme:
    with dpg.theme_component(dpg.mvButton):
        dpg.add_theme_color(dpg.mvThemeCol_Button, ACCENT)
        dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, ACCENT)

with dpg.window(tag="main", no_scrollbar=True, no_scroll_with_mouse=True):
    with dpg.group(horizontal=True):
        brand = dpg.add_text("KRPManager")
        dpg.bind_item_font(brand, title_font)
        dpg.add_spacer(width=30)
        for page in PAGES:
            dpg.add_button(label={"game": "Game settings"}.get(page, page.title()), tag="nav_" + page, user_data=page, callback=show_page)
        dpg.add_spacer(width=30)
        launch = dpg.add_button(label="Launch KRP", callback=lambda: launch_krp())
        dpg.bind_item_theme(launch, active_theme)
    dpg.add_separator()

    with dpg.child_window(tag="page_content", height=-52, border=False):
        with dpg.group(horizontal=True):
            for kind in KINDS:
                dpg.add_button(label=kind.title(), tag="tab_" + kind, user_data=kind, callback=show_kind)
        with dpg.group(horizontal=True):
            with dpg.child_window(width=340):
                dpg.add_input_text(tag="search", hint="Search", width=-1, callback=lambda: refresh_list())
                dpg.add_child_window(tag="item_list", border=False)
            dpg.add_child_window(tag="details")

    dpg.add_child_window(tag="page_game", height=-52, show=False)

    with dpg.child_window(tag="page_settings", height=-52, show=False):
        dpg.add_text("Mods folder")
        dpg.add_input_text(tag="mods_folder_input", width=-1, default_value=mods_dir())
        with dpg.group(horizontal=True):
            dpg.add_button(label="Save", callback=lambda: set_mods_folder(dpg.get_value("mods_folder_input")))
            dpg.add_button(label="Browse", callback=lambda: dpg.show_item("mods_folder_dialog"))
            dpg.add_button(label="Open folder", callback=lambda: open_mods_folder())
            dpg.add_button(label="Reset to default", callback=lambda: set_mods_folder(default_mods_folder()))
        dpg.add_spacer(height=20)
        dpg.add_text("Game folder (used for crash reports)")
        dpg.add_input_text(tag="game_folder_input", width=-1, default_value=game_dir())
        dpg.add_button(label="Save game folder",
                       callback=lambda: set_game_folder(dpg.get_value("game_folder_input")))
        dpg.add_spacer(height=20)
        dpg.add_text("If a mod's type can't be detected, install it as:")
        dpg.add_radio_button(["engines", "karts", "tracks", "tyres", "helmets"], tag="pkz_kind",
                             default_value="engines", horizontal=True)

    with dpg.child_window(tag="page_about", height=-52, show=False):
        dpg.add_text(ABOUT_TEXT, wrap=0)
        dpg.add_spacer(height=16)
        dpg.add_text("Version " + updates.APP_VERSION)
        with dpg.group(horizontal=True):
            dpg.add_button(label="Check for updates", callback=lambda: check_for_updates())
            dpg.add_button(label="Releases page", callback=lambda: connect_to_webpage(updates.RELEASES_PAGE))

    dpg.add_separator()
    with dpg.group(horizontal=True):
        dpg.add_button(label="Install mod", callback=lambda: dpg.show_item("mod_file_dialog"))
        dpg.add_button(label="Rescan", callback=lambda: rescan())
        dpg.add_text("  Drag mods onto this window to install them", color=(150, 154, 160))

    # pos is kept in the bottom right corner by the main loop
    dpg.add_text("v" + updates.APP_VERSION, tag="version_label", pos=[1100, 655], color=(150, 154, 160))

with dpg.file_dialog(tag="mod_file_dialog", show=False, modal=True, width=700, height=420,
                     callback=install_from_dialog):
    dpg.add_file_extension("Mod files (*.zip *.pkz){.zip,.pkz}")
dpg.add_file_dialog(tag="mods_folder_dialog", directory_selector=True, show=False, modal=True, width=700, height=420,
                    callback=lambda sender, app_data: set_mods_folder(app_data["file_path_name"]))

dpg.add_texture_registry(tag="textures")
with dpg.file_dialog(tag="picture_dialog", show=False, modal=True, width=700, height=420,
                     callback=lambda sender, app_data: set_picture(list(app_data["selections"].values())[0])):
    dpg.add_file_extension("Pictures (*.png *.jpg *.jpeg *.bmp *.tga){.png,.jpg,.jpeg,.bmp,.tga}")

dpg.bind_theme(global_theme)
dpg.bind_font(regular_font)
modmanager.ensure_folders(mods_dir())
show_page(None, None, "content")
show_kind(None, None, "engines")

dpg.setup_dearpygui()
dpg.show_viewport()
dpg.set_primary_window("main", True)

if not dragdrop.enable():
    popup("Drag and drop is unavailable. Use Install mod instead.")
check_for_updates(quiet=True)
while dpg.is_dearpygui_running():
    width = dpg.get_item_rect_size("version_label")[0]
    dpg.set_item_pos("version_label", [dpg.get_viewport_client_width() - width - 16,
                                       dpg.get_viewport_client_height() - 43])
    if "update" in state:
        show_update_result()
    if dragdrop.dropped:
        paths = dragdrop.dropped[:]
        dragdrop.dropped.clear()
        install_paths(paths)
    dpg.render_dearpygui_frame()
dpg.destroy_context()
