"""
Õppimise planeerija (Study Planner).
Autorid: Anna Katlerova, Liisa Alop
"""

import calendar
import json
import os
import math
from datetime import date, datetime, timedelta
from tkinter import messagebox
import customtkinter as ctk
from PIL import Image

# =====================================
# SEADED
# =====================================

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

COLORS = {
    "background": "#FFF7F0", "white": "#FFFFFF", "cream": "#FFF0E3",
    "soft_orange": "#FFE2CC", "orange": "#F57C32", "orange_dark": "#DE6620",
    "text": "#3B2A21", "secondary": "#9C8577", "border": "#F4E3D5",
    "danger": "#E8A0A0", "danger_hover": "#D98585",
}
FONT = "Arial"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TASKS_FILE = os.path.join(BASE_DIR, "ulesanded.txt")
PROGRESS_FILE = os.path.join(BASE_DIR, "edasiminek.json")
CHARACTER_FILE = os.path.join(BASE_DIR, "tegelane.png")

DAILY_LIMIT = 2            # tunde päevas kõigi ülesannete peale kokku (kasutaja saab muuta)
MAX_DAY_HOURS = 8          # suurim päevane limiit, miad kasutaja saab valida
FOCUS_SECONDS = 25 * 60    # Pomodoro: töö
BREAK_SECONDS = 5 * 60     # Pomodoro: paus

PAGE_DASH, PAGE_TASKS, PAGE_PLAN = "Töölaud", "Ülesanded", "Minu plaan"
MODE_FOCUS, MODE_BREAK = "Fookus", "Paus"

# Eesti keele nimed (ei sõltu arvuti keeleseadetest)
EST_MONTHS = ["Jaanuar", "Veebruar", "Märts", "Aprill", "Mai", "Juuni",
              "Juuli", "August", "September", "Oktoober", "November", "Detsember"]
EST_WEEKDAYS = ["Esmaspäev", "Teisipäev", "Kolmapäev", "Neljapäev", "Reede", "Laupäev", "Pühapäev"]
EST_WEEKDAYS_SHORT = ["E", "T", "K", "N", "R", "L", "P"]
EST_WEEKDAYS_LETTER = "ETKNRLP"


# =====================================
# ANDMED (ülesanded ja tegelase edenemine)
# =====================================

def load_tasks():
    """Loeb ülesanded JSON-failist ja tagastab need sõnastikuna (kood -> ülesanne)."""
    try:
        with open(TASKS_FILE, encoding="utf-8") as file:
            data = json.load(file)
        for item in data:
            item["tahtaeg"] = datetime.strptime(item["tahtaeg"], "%Y-%m-%d").date()
        return {item["kood"]: item for item in data}
    except (FileNotFoundError, json.JSONDecodeError, ValueError, KeyError):
        return {}


def save_tasks():
    """Kirjutab ülesanded JSON-kujul faili."""
    data = [{**task, "tahtaeg": task["tahtaeg"].isoformat()} for task in tasks.values()]
    with open(TASKS_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def load_player_data():
    """Loeb punktid ja päevase limiidi failist; kui faili pole, alustab nullist."""
    try:
        with open(PROGRESS_FILE, encoding="utf-8") as file:
            data = json.load(file)
        data.setdefault("punktid", 0)
        return data
    except (FileNotFoundError, json.JSONDecodeError):
        return {"punktid": 0}


def save_player_data():
    """Kirjutab punktid ja limiidi faili."""
    with open(PROGRESS_FILE, "w", encoding="utf-8") as file:
        json.dump(player_data, file, ensure_ascii=False, indent=4)


tasks = load_tasks()
player_data = load_player_data()
DAILY_LIMIT = player_data.get("paevane_limiit", DAILY_LIMIT)   # varem salvestatud limiit


# =====================================
# LOOGIKA (ajakava, statistika, XP)
# =====================================

def generate_schedule():
    """Koostab ajakava tähtaja järjekorras ületamata päevast limiiti.

    Tagastab (ajakava, hoiatused): ajakava on sõnastik kuupäev -> tööde loend,
    hoiatused on sõnastik ülesande kood -> tekst ülesannetele, mis tähtajaks
    ära ei mahu või mille tähtaeg on möödas.
    """
    schedule, warnings = {}, {}
    daily_load = {}       # kuupäev -> tunnid sel päeval kõigi ülesannete peale kokku
    today = date.today()

    for task in sorted(tasks.values(), key=lambda t: t["tahtaeg"]):
        code = task["kood"]
        name = f"{task['aine']}: {task['kirjeldus']}"

        if task["tahtaeg"] < today:   # tähtaeg on möödas, seda ei planeerita
            warnings[code] = f"{name} — tähtaeg möödas ({task['tahtaeg'].strftime('%d.%m')})."
            continue
        # planeerime tegemata osa ümardatuna ülespoole täistundideks
        remaining = math.ceil(task["maht"] - hours_spent(task, task.get("progress", 0)))
        day = today
        while day < task["tahtaeg"] and remaining > 0:
            available = min(remaining, DAILY_LIMIT - daily_load.get(day, 0))
            if available > 0:
                schedule.setdefault(day, []).append(
                    {"subject": task["aine"], "description": task["kirjeldus"], "hours": available})
                daily_load[day] = daily_load.get(day, 0) + available
                remaining -= available
            day += timedelta(days=1)

        if remaining > 0:
            warnings[code] = f"{name} — tähtajaks jääb puudu {remaining} h."

    return schedule, warnings


def subject_stats():
    """Arvutab iga aine ülesannete keskmise edenemise."""
    grouped = {}
    for task in tasks.values():
        grouped.setdefault(task["aine"], []).append(task.get("progress", 0))
    return {subject: round(sum(v) / len(v)) for subject, v in grouped.items()}


def week_load():
    """Tagastab jooksva nädala planeeritud tunnid iga päeva kohta."""
    schedule, _ = generate_schedule()
    monday = date.today() - timedelta(days=date.today().weekday())
    days = [monday + timedelta(days=i) for i in range(7)]
    return [(day, sum(item["hours"] for item in schedule.get(day, []))) for day in days]


def format_time(seconds):
    """Teisendab sekundid kujule MM:SS."""
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def hours_spent(task, percent):
    """Arvutab, mitu tundi ülesandest on selle edenemise juures tehtud."""
    return round(task["maht"] * percent / 100, 2)


def set_task_progress(code, percent):
    """Salvestab ülesande edenemise ja annab tegelasele XP-d (1 tund = 1 XP).

    XP antakse ainult uue maksimumi eest, nii et liuguri edasi-tagasi liigutamine
    punkte juurde ei anna. Kui edenemine jõuab 100%-ni, ülesanne kustutatakse.
    """
    task = tasks.get(code)
    if task is None:
        return

    percent = int(percent)
    task["progress"] = percent
    earned, given = hours_spent(task, percent), task.get("xp_given", 0)

    if earned > given:
        player_data["punktid"] = round(player_data["punktid"] + earned - given, 2)
        task["xp_given"] = earned
        save_player_data()

    save_tasks()
    refresh_character()
    refresh_subjects()
    refresh_week_chart()
    refresh_schedule()

    if percent >= 100:
        # Viivitus, et elementi ei kustutataks selle enda sündmuse sees
        app.after(250, lambda: complete_task(code))


def complete_task(code):
    """Eemaldab tehtud ülesande ja annab ülejäänud XP, et kokku saaks ülesande tundide arv."""
    if code not in tasks or tasks[code].get("progress", 0) < 100:
        return
    if not messagebox.askyesno("Ülesanne valmis",
                               "Kas ülesanne on valmis? Valmis ülesanne eemaldatakse nimekirjast."):
        return
    task = tasks.pop(code)
    leftover = task["maht"] - task.get("xp_given", 0)
    if leftover > 0:
        player_data["punktid"] = round(player_data["punktid"] + leftover, 2)
    save_tasks()
    save_player_data()
    refresh_all()


def delete_task(code):
    """Kustutab ülesande pärast kasutaja kinnitust, lõpuboonust ei anta."""
    if messagebox.askyesno("Kustuta ülesanne", "Kas oled kindel, et soovid selle ülesande kustutada?"):
        tasks.pop(code)
        save_tasks()
        refresh_all()


def add_task(subject, description, deadline, hours):
    """Lisab ülesande, kui see ja varasemad ülesanded mahuvad tähtajaks ära.

    Vastasel korral näitab veateate ja tagastab False.
    """
    old_warnings = generate_schedule()[1]  # hoiatused enne lisamist
    code = str(max([int(k) for k in tasks if str(k).isdigit()], default=0) + 1)
    tasks[code] = {"kood": code, "aine": subject, "kirjeldus": description,
                   "tahtaeg": deadline, "maht": hours, "progress": 0, "xp_given": 0}

    new_warnings = [text for key, text in generate_schedule()[1].items() if old_warnings.get(key) != text]
    if new_warnings:   # ei mahu ära: eemaldame ülesande tagasi
        tasks.pop(code)
        messagebox.showerror("Ei mahu ära",
                             "\n".join(new_warnings) +
                             "\n\nÜlesande lisamine ei õnnestu, küsi pikendust või suurenda õppimise limiiti.")
        return False

    save_tasks()
    return True


def save_limit():
    """Loeb kasutaja valitud päevase limiidi, salvestab selle faili ja koostab plaani uuesti."""
    global DAILY_LIMIT
    value = limit_entry.get().strip()
    if not value.isdigit() or not 1 <= int(value) <= MAX_DAY_HOURS:
        messagebox.showerror("Viga", f"Tunde päevas peab olema 1 kuni {MAX_DAY_HOURS}.")
        return
    DAILY_LIMIT = int(value)
    player_data["paevane_limiit"] = DAILY_LIMIT
    save_player_data()
    refresh_all()
    messagebox.showinfo("Salvestatud", f"Päevane limiit on nüüd {DAILY_LIMIT} h")


# =====================================
# ABIFUNKTSIOONID ELEMENTIDE LOOMISEKS
# =====================================

def col(name):
    """Tagastab värvikoodi, kui selle nimi on paletis olemas või antud väärtuse muutmata."""
    return COLORS.get(name, name)


def label(parent, text="", size=13, bold=False, color="text", **kw):
    """Loob teksti sildi."""
    return ctk.CTkLabel(parent, text=text, font=(FONT, size, "bold" if bold else "normal"),
                        text_color=col(color), **kw)


def button(parent, text, command, width=140, height=40, size=14,
           fg="orange", hover="orange_dark", color="white", **kw):
    """Loob nupu."""
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=height,
                         corner_radius=height // 2, font=(FONT, size, "bold"),
                         fg_color=col(fg), hover_color=col(hover), text_color=col(color), **kw)


def box(parent, **kw):
    """Loob läbipaistva raami elementide grupeerimiseks."""
    return ctk.CTkFrame(parent, fg_color="transparent", **kw)


def clear(frame):
    """Eemaldab raamist kõik elemendid."""
    for widget in frame.winfo_children():
        widget.destroy()


def create_card(parent, title=None):
    """Loob kaardi."""
    card = ctk.CTkFrame(parent, fg_color=COLORS["white"], corner_radius=22,
                        border_width=1, border_color=COLORS["border"])
    if title:
        label(card, title, 17, True).pack(anchor="w", padx=20, pady=(16, 8))
    return card


def progress_bar(parent, value, **kw):
    """Loob edenemisriba ja seab paika selle väärtuse nullist üheni."""
    bar = ctk.CTkProgressBar(parent, progress_color=COLORS["orange"], fg_color=COLORS["soft_orange"], **kw)
    bar.set(value)
    return bar


def task_slider(parent, percent, command, **kw):
    """Loob ülesande edenemise liuguri."""
    slider = ctk.CTkSlider(parent, from_=0, to=100, number_of_steps=20,
                           progress_color=COLORS["orange"], button_color=COLORS["orange"],
                           button_hover_color=COLORS["orange_dark"], fg_color=COLORS["soft_orange"],
                           command=command, **kw)
    slider.set(percent)
    return slider


def on_slide(code, value, percent_label, text):
    """Uuendab liuguri liigutamisel protsendi silti ja salvestab edenemise."""
    percent_label.configure(text=text.format(int(value)))
    set_task_progress(code, value)


# =====================================
# PEAAKEN JA ÜLEMINE NAVIGATSIOONIPANEEL
# =====================================

app = ctk.CTk()
app.title("Study Planner")
app.geometry("1400x900")
app.minsize(1100, 750)
app.configure(fg_color=COLORS["background"])


def set_zoomed():
    """Maksimeerib akna Windowsis."""
    try:
        app.state("zoomed")
    except Exception:
        pass


def toggle_fullscreen(event=None):
    """Lülitab täisekraani sisse või välja."""
    app.attributes("-fullscreen", not app.attributes("-fullscreen"))


def exit_fullscreen(event=None):
    """Väljub täisekraanist."""
    app.attributes("-fullscreen", False)
    set_zoomed()


set_zoomed()
app.bind("<F11>", toggle_fullscreen)
app.bind("<Escape>", exit_fullscreen)
app.grid_columnconfigure(0, weight=1)
app.grid_rowconfigure(1, weight=1)

topbar = create_card(app)
topbar.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
topbar.grid_columnconfigure(1, weight=1)

label(topbar, "✿ Study Planner", 20, True, "orange").grid(row=0, column=0, padx=(22, 30), pady=14)

nav_frame = box(topbar)
nav_frame.grid(row=0, column=1, sticky="w")
nav_buttons = {}
for page_name in (PAGE_DASH, PAGE_TASKS, PAGE_PLAN):
    nav_buttons[page_name] = button(
        nav_frame, page_name, lambda n=page_name: open_page(n), width=120, height=38,
        fg="transparent", hover="soft_orange", color="text")
    nav_buttons[page_name].pack(side="left", padx=4)

right_frame = box(topbar)
right_frame.grid(row=0, column=2, padx=(10, 18))
level_badge = label(right_frame, "★ Tase 1", 13, True, "orange_dark", fg_color=COLORS["soft_orange"],
                    corner_radius=14, width=90, height=30)
level_badge.pack(side="left", padx=(0, 12))
button(right_frame, "+ Uus ülesanne", lambda: add_task_window(), height=38).pack(side="left")

# =====================================
# LEHEKÜLGEDE ALA
# =====================================

content = box(app)
content.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
content.grid_columnconfigure(0, weight=1)
content.grid_rowconfigure(0, weight=1)

dashboard, tasks_page, plan_page = (ctk.CTkScrollableFrame(content, fg_color="transparent") for _ in range(3))
pages = {PAGE_DASH: dashboard, PAGE_TASKS: tasks_page, PAGE_PLAN: plan_page}


def open_page(name):
    """Näitab aktiivset lehte ja tõstab esile aktiivse menüünupu."""
    for page in pages.values():
        page.grid_remove()
    pages[name].grid(row=0, column=0, sticky="nsew")

    for page_name, nav_button in nav_buttons.items():
        active = page_name == name
        nav_button.configure(fg_color=col("orange" if active else "transparent"),
                             hover_color=col("orange_dark" if active else "soft_orange"),
                             text_color=col("white" if active else "text"))

    # Värskendame avatud lehe, et liugurid ja protsendid oleksid ühtsed
    if name == PAGE_DASH:
        refresh_tasks()
    elif name == PAGE_TASKS:
        refresh_task_page()


# =====================================
# TÖÖLAUD: 3 võrdset veergu
#   vasakul (veerud 0–1): tervitus, ülesanded + Pomodoro, statistika + ained
#   paremal (veerg 2): kalender ja tegelane
# =====================================

for column in range(3):
    dashboard.grid_columnconfigure(column, weight=1, uniform="dash")
PAD = 8

# ---------- Tervitus ----------
hero_card = ctk.CTkFrame(dashboard, fg_color=COLORS["soft_orange"], corner_radius=22)
hero_card.grid(row=0, column=0, columnspan=2, padx=PAD, pady=PAD, sticky="nsew")
hour = datetime.now().hour
greeting = "Tere hommikust" if hour < 12 else "Tere päevast" if hour < 18 else "Tere"
label(hero_card, f"{greeting}!", 32, True).pack(anchor="w", padx=26, pady=(24, 2))
hero_info = label(hero_card, "", 15, color="secondary")
hero_info.pack(anchor="w", padx=26)
button(hero_card, "Alusta fookust  ▶", lambda: start_focus(), width=170).pack(anchor="w", padx=26, pady=(16, 24))

# ---------- Ülesanded ----------
tasks_card = create_card(dashboard, "Kõik ülesanded")
tasks_card.grid(row=1, column=0, padx=PAD, pady=PAD, sticky="nsew")
tasks_label = label(tasks_card, "", color="secondary")
tasks_label.pack(anchor="w", padx=20, pady=(0, 4))
tasks_list = ctk.CTkScrollableFrame(tasks_card, fg_color="transparent", height=230)
tasks_list.pack(fill="both", expand=True, padx=10, pady=(0, 12))

# ---------- Pomodoro ----------
pomodoro_card = ctk.CTkFrame(dashboard, fg_color=COLORS["orange"], corner_radius=22)
pomodoro_card.grid(row=1, column=1, padx=PAD, pady=PAD, sticky="nsew")
label(pomodoro_card, "Pomodoro", 17, True, "white").pack(anchor="w", padx=20, pady=(16, 0))
timer_mode_label = label(pomodoro_card, MODE_FOCUS, color="soft_orange")
timer_mode_label.pack(anchor="w", padx=20)
timer_label = label(pomodoro_card, format_time(FOCUS_SECONDS), 64, True, "white")
timer_label.pack(pady=(14, 10))
timer_buttons = box(pomodoro_card)
timer_buttons.pack(pady=(0, 22))
start_button = button(timer_buttons, "Alusta", lambda: toggle_timer(), width=110,
                      fg="white", hover="cream", color="orange_dark")
start_button.pack(side="left", padx=6)
button(timer_buttons, "Nulli", lambda: reset_timer(), width=90,
       fg="orange_dark", hover="#C95A1A").pack(side="left", padx=6)

# ---------- Nädala ülevaade ----------
weekly_card = create_card(dashboard, "Nädala ülevaade")
weekly_card.grid(row=2, column=0, padx=PAD, pady=PAD, sticky="nsew")
week_chart = box(weekly_card)
week_chart.pack(fill="x", padx=16, pady=(4, 6))
week_total_label = label(weekly_card, "", color="secondary")
week_total_label.pack(anchor="w", padx=20, pady=(0, 16))

# ---------- Ainete edenemine ----------
subjects_card = create_card(dashboard, "Ainete edenemine")
subjects_card.grid(row=2, column=1, padx=PAD, pady=PAD, sticky="nsew")
subjects_body = box(subjects_card)
subjects_body.pack(fill="both", expand=True, padx=20, pady=(0, 16))

# ---------- Parem veerg: kalender + tegelane ----------
right_col = box(dashboard)
right_col.grid(row=0, column=2, rowspan=3, padx=PAD, pady=PAD, sticky="nsew")
right_col.grid_columnconfigure(0, weight=1)

calendar_card = create_card(right_col)
calendar_card.grid(row=0, column=0, sticky="ew", pady=(0, 2 * PAD))
calendar_head = box(calendar_card)
calendar_head.pack(fill="x", padx=14, pady=(14, 6))
arrow = dict(width=32, height=32, size=16, fg="cream", hover="soft_orange", color="text")
button(calendar_head, "‹", lambda: shift_month(-1), **arrow).pack(side="left")
month_label = label(calendar_head, "", 16, True)
month_label.pack(side="left", expand=True)
button(calendar_head, "›", lambda: shift_month(1), **arrow).pack(side="right")
calendar_grid = box(calendar_card)
calendar_grid.pack(padx=14, pady=(0, 6))
label(calendar_card, "Oranž — täna   •   Virsik — tähtaeg", 11, color="secondary").pack(pady=(0, 14))

character_card = create_card(right_col, "Sinu tegelane")
character_card.grid(row=1, column=0, sticky="nsew")
try:
    original_image = Image.open(CHARACTER_FILE).convert("RGBA")
    character_image = ctk.CTkImage(light_image=original_image, dark_image=original_image, size=(120, 240))
    ctk.CTkLabel(character_card, text="", image=character_image).pack(pady=(0, 6))
except Exception as error:
    print("Tegelase pildi viga:", error)
    label(character_card, "Tegelase pilti ei leitud", color="secondary").pack(pady=20)

level_label = label(character_card, "", 22, True)
level_label.pack(pady=(4, 0))
xp_label = label(character_card, "", color="secondary")
xp_label.pack(pady=2)
xp_bar = progress_bar(character_card, 0, height=10, width=180)
xp_bar.pack(padx=20, pady=(6, 20))

# =====================================
# ÜLESANDED (leht)
# =====================================

tasks_page.grid_columnconfigure(0, weight=1)
tasks_header = box(tasks_page)
tasks_header.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
label(tasks_header, "Minu ülesanded", 30, True).pack(anchor="w")
label(tasks_header, "Korralda oma õpingud ja saavuta oma eesmärgid.", 14, color="secondary").pack(anchor="w", pady=4)

task_container = create_card(tasks_page, "Aktiivsed ülesanded")
task_container.grid(row=1, column=0, sticky="ew", padx=8, pady=8)
task_page_list = box(task_container)
task_page_list.pack(fill="both", expand=True, padx=15, pady=(0, 12))

# =====================================
# MINU PLAAN (leht)
# =====================================

label(plan_page, "Minu õppeplaan", 30, True).pack(anchor="w", padx=8, pady=(8, 4))

limit_row = box(plan_page)
limit_row.pack(anchor="w", padx=8, pady=(6, 0))
label(limit_row, "Õpin päevas kokku (h):", 14).pack(side="left", padx=(0, 8))
limit_entry = ctk.CTkEntry(limit_row, width=60, border_color=COLORS["border"],
                           fg_color=COLORS["white"], text_color=COLORS["text"])
limit_entry.insert(0, str(DAILY_LIMIT))
limit_entry.pack(side="left", padx=4)
button(limit_row, "Salvesta limiit", lambda: save_limit(), width=130, height=34).pack(side="left", padx=8)

button(plan_page, "Koosta ajakava", lambda: refresh_schedule()).pack(anchor="w", padx=8, pady=10)
schedule_content = create_card(plan_page)
schedule_content.pack(fill="both", expand=True, padx=8, pady=8)


# =====================================
# LIIDESE VÄRSKENDAMINE
# =====================================

def refresh_hero():
    """Uuendab aktiivsete ülesannete arvu ja lähimat tähtaega."""
    if tasks:
        nearest = min(t["tahtaeg"] for t in tasks.values())
        word = "aktiivne ülesanne" if len(tasks) == 1 else "aktiivset ülesannet"
        hero_info.configure(text=f"Sul on {len(tasks)} {word}. Lähim tähtaeg: {nearest.strftime('%d.%m')}")
    else:
        hero_info.configure(text="Aktiivseid ülesandeid pole — naudi vaba päeva!")


def refresh_tasks():
    """Töölaua ülesannete nimekiri (tähtaja järjekorras) liugurite ja protsentidega."""
    clear(tasks_list)
    tasks_label.configure(text=f"{len(tasks)} aktiivne" if len(tasks) == 1 else f"{len(tasks)} aktiivset")

    if not tasks:
        label(tasks_list, "Aktiivseid ülesandeid pole!", color="secondary").pack(pady=20)
        return

    for code, task in sorted(tasks.items(), key=lambda i: i[1]["tahtaeg"]):
        percent = task.get("progress", 0)
        row = ctk.CTkFrame(tasks_list, fg_color=COLORS["cream"], corner_radius=12)
        row.pack(fill="x", pady=4, padx=2)

        top = box(row)
        top.pack(fill="x", padx=12, pady=(9, 0))
        label(top, f"{task['aine']}: {task['kirjeldus']}", 13, True).pack(side="left")
        label(top, task["tahtaeg"].strftime("%d.%m"), 12, color="secondary").pack(side="right")

        bottom = box(row)
        bottom.pack(fill="x", padx=12, pady=(2, 9))
        percent_label = label(bottom, f"{percent}%", 13, True, "orange_dark", width=44)
        percent_label.pack(side="right")
        task_slider(bottom, percent, lambda v, k=code, lbl=percent_label: on_slide(k, v, lbl, "{}%"),
                    height=16).pack(side="left", fill="x", expand=True)


def refresh_task_page():
    """Joonistab ülesannete lehele kaardid koos edenemise liuguri ja kustutamisnupuga."""
    clear(task_page_list)

    if not tasks:
        label(task_page_list, "Ülesandeid veel pole. Lisa oma esimene ülesanne!", 15,
              color="secondary").pack(pady=25)
        return

    for code, task in sorted(tasks.items(), key=lambda i: i[1]["tahtaeg"]):
        percent = task.get("progress", 0)
        card = ctk.CTkFrame(task_page_list, fg_color=COLORS["cream"], corner_radius=16)
        card.pack(fill="x", pady=7, padx=5)

        label(card, f"{task['aine']}  •  {task['kirjeldus']}", 16, True).pack(anchor="w", padx=16, pady=(12, 4))
        label(card, f"Tähtaeg: {task['tahtaeg'].strftime('%d.%m.%Y')}   •   {task['maht']} h",
              color="secondary").pack(anchor="w", padx=16)
        percent_label = label(card, f"Edenemine: {percent}%")
        percent_label.pack(anchor="w", padx=16, pady=(10, 3))
        task_slider(card, percent, lambda v, k=code, lbl=percent_label: on_slide(k, v, lbl, "Edenemine: {}%")
                    ).pack(fill="x", padx=16, pady=7)
        ctk.CTkButton(card, text="Kustuta", width=90, fg_color=COLORS["danger"],
                      hover_color=COLORS["danger_hover"], command=lambda k=code: delete_task(k)
                      ).pack(anchor="e", padx=16, pady=(4, 12))


def refresh_subjects():
    """Näitab kuni viie aine edenemist."""
    clear(subjects_body)
    stats = subject_stats()

    if not stats:
        label(subjects_body, "Lisa ülesandeid, et näha\nedenemist ainete kaupa",
              color="secondary", justify="left").pack(anchor="w", pady=10)
        return

    for subject, percent in sorted(stats.items(), key=lambda i: -i[1])[:5]:
        head = box(subjects_body)
        head.pack(fill="x", pady=(8, 3))
        label(head, subject).pack(side="left")
        label(head, f"{percent}%", 13, True, "orange_dark").pack(side="right")
        progress_bar(subjects_body, percent / 100, height=8).pack(fill="x")


def refresh_week_chart():
    """Joonistab jooksva nädala planeeritud tundide tulpdiagrammi."""
    clear(week_chart)
    load = week_load()
    bar_height = 110

    for index, (day, hours) in enumerate(load):
        week_chart.grid_columnconfigure(index, weight=1)
        column = box(week_chart)
        column.grid(row=0, column=index)

        track = ctk.CTkFrame(column, width=26, height=bar_height, corner_radius=10, fg_color=COLORS["soft_orange"])
        track.pack_propagate(False)
        track.pack()
        if hours > 0:
            fill = max(10, min(bar_height, int(hours / DAILY_LIMIT * bar_height)))
            ctk.CTkFrame(track, width=26, height=fill, corner_radius=10,
                         fg_color=COLORS["orange"]).pack(side="bottom")

        is_today = day == date.today()
        label(column, EST_WEEKDAYS_SHORT[day.weekday()], 11, is_today,
              "orange_dark" if is_today else "secondary").pack(pady=(6, 0))

    week_total_label.configure(text=f"Sel nädalal planeeritud: {sum(h for _, h in load):g} h")


calendar_state = {"year": date.today().year, "month": date.today().month}


def shift_month(delta):
    """Liigub kalendris kuu võrra edasi või tagasi."""
    month = calendar_state["month"] + delta
    year = calendar_state["year"]
    if month < 1:
        month, year = 12, year - 1
    elif month > 12:
        month, year = 1, year + 1
    calendar_state.update(year=year, month=month)
    refresh_calendar()


def refresh_calendar():
    """Joonistab valitud kuu kalendri tänase päeva ja tähtaegadega."""
    clear(calendar_grid)
    year, month = calendar_state["year"], calendar_state["month"]
    month_label.configure(text=f"{EST_MONTHS[month - 1]} {year}")
    deadlines = {task["tahtaeg"] for task in tasks.values()}

    for index, letter in enumerate(EST_WEEKDAYS_LETTER):
        label(calendar_grid, letter, 12, True, "secondary", width=34).grid(row=0, column=index, pady=(0, 4))

    for row, week in enumerate(calendar.monthcalendar(year, month), start=1):
        for index, day_number in enumerate(week):
            if day_number == 0:
                continue
            current = date(year, month, day_number)
            if current == date.today():
                bg, fg = "orange", "white"
            elif current in deadlines:
                bg, fg = "soft_orange", "orange_dark"
            else:
                bg, fg = "transparent", "text"
            label(calendar_grid, str(day_number), 13, color=fg, width=34, height=34,
                  corner_radius=17, fg_color=col(bg)).grid(row=row, column=index, padx=1, pady=1)


def refresh_character():
    """Uuendab taset, XP-d ja edenemisriba (tase tõuseb iga 10 punkti järel)."""
    points = player_data["punktid"]
    level, current_xp = int(points // 10) + 1, points % 10
    level_label.configure(text=f"Tase {level}")
    xp_label.configure(text=f"{round(current_xp, 1):g} / 10 XP")
    xp_bar.set(current_xp / 10)
    level_badge.configure(text=f"★ Tase {level}")


def refresh_schedule():
    """Koostab ajakava uuesti ja näitab seda plaani lehel (hoiatustega lõpus)."""
    schedule, warnings = generate_schedule()
    clear(schedule_content)

    if not schedule:
        label(schedule_content, "Ajastatud ülesandeid pole!", color="secondary").pack(pady=20)

    for day in sorted(schedule):
        label(schedule_content, f"{EST_WEEKDAYS[day.weekday()]}, {day.strftime('%d.%m.%Y')}",
              16, True).pack(anchor="w", padx=20, pady=(14, 4))
        for item in schedule[day]:
            label(schedule_content, f"{item['subject']}: {item['description']} — {item['hours']} h",
                  color="secondary", wraplength=650, justify="left").pack(anchor="w", padx=34, pady=2)

    for warning in warnings.values():
        label(schedule_content, "⚠ " + warning, color="#C0555F", wraplength=650,
              justify="left").pack(anchor="w", padx=20, pady=5)


def refresh_all():
    """Värskendab kõiki liidese osasid."""
    for refresh in (refresh_hero, refresh_tasks, refresh_task_page, refresh_subjects,
                    refresh_week_chart, refresh_calendar, refresh_schedule, refresh_character):
        refresh()


# =====================================
# POMODORO
# =====================================

pomodoro = {"remaining": FOCUS_SECONDS, "running": False, "mode": MODE_FOCUS, "job": None}


def update_timer_display():
    """Näitab taimeri järelejäänud aega ja olekut."""
    timer_label.configure(text=format_time(pomodoro["remaining"]))
    timer_mode_label.configure(text=pomodoro["mode"])


def stop_timer():
    """Peatab taimeri."""
    pomodoro["running"] = False
    if pomodoro["job"] is not None:
        app.after_cancel(pomodoro["job"])
        pomodoro["job"] = None
    start_button.configure(text="Alusta")


def tick():
    """Vähendab aega sekundi võrra ja vahetab aja lõppedes fookuse ja pausi."""
    if not pomodoro["running"]:
        return
    pomodoro["remaining"] -= 1
    if pomodoro["remaining"] <= 0:
        app.bell()
        focus = pomodoro["mode"] == MODE_FOCUS
        pomodoro["mode"] = MODE_BREAK if focus else MODE_FOCUS
        pomodoro["remaining"] = BREAK_SECONDS if focus else FOCUS_SECONDS
    update_timer_display()
    pomodoro["job"] = app.after(1000, tick)


def toggle_timer():
    """Käivitab taimeri või peatab selle, kui see juba käib."""
    if pomodoro["running"]:
        stop_timer()
    else:
        pomodoro["running"] = True
        start_button.configure(text="Peata")
        pomodoro["job"] = app.after(1000, tick)


def start_focus():
    """Töölaua nupp: käivitab taimeri, kui see veel ei käi."""
    if not pomodoro["running"]:
        toggle_timer()


def reset_timer():
    """Peatab taimeri ja seab algseisu."""
    stop_timer()
    pomodoro.update(mode=MODE_FOCUS, remaining=FOCUS_SECONDS)
    update_timer_display()


# =====================================
# UUE ÜLESANDE LISAMINE
# =====================================

def add_task_window():
    """Avab akna uue ülesande lisamiseks."""
    window = ctk.CTkToplevel(app)
    window.title("Lisa uus ülesanne")
    window.geometry("450x560")
    window.configure(fg_color=COLORS["background"])
    window.transient(app)
    window.after(150, window.grab_set)

    label(window, "Loo uus ülesanne", 25, True).pack(pady=20)

    def add_field(label_text, placeholder):
        """Lisab aknasse sildi ja sisestusvälja ning tagastab välja."""
        label(window, label_text).pack(anchor="w", padx=35)
        entry = ctk.CTkEntry(window, width=370, placeholder_text=placeholder, border_color=COLORS["border"],
                             fg_color=COLORS["white"], text_color=COLORS["text"])
        entry.pack(pady=7)
        return entry

    subject_entry = add_field("Aine", "Matemaatika...")
    description_entry = add_field("Ülesande kirjeldus", "Kodutöö...")
    deadline_entry = add_field("Tähtaeg (PP-KK-AAAA)", (date.today() + timedelta(days=7)).strftime("%d-%m-%Y"))
    hours_entry = add_field("Hinnanguline maht (tundides)", "3")

    def save_new_task():
        """Kontrollib sisestatud andmeid ja lisab ülesande."""
        subject, description = subject_entry.get().strip(), description_entry.get().strip()
        try:
            deadline = datetime.strptime(deadline_entry.get().strip(), "%d-%m-%Y").date()
            hours = int(hours_entry.get())
        except ValueError:
            messagebox.showerror("Viga", "Kontrolli kuupäeva ja tundide arvu.")
            return

        error = ("Täida kõik väljad." if not subject or not description
                 else "Tähtaeg peab olema tulevikus." if deadline <= date.today()
                 else "Tundide arv peab olema suurem kui null." if hours <= 0 else None)
        if error:
            messagebox.showerror("Viga", error)
            return

        if add_task(subject, description, deadline, hours):
            refresh_all()
            window.destroy()

    button(window, "Salvesta ülesanne", save_new_task, width=220, height=42).pack(pady=25)


# =====================================
# KÄIVITAMINE
# =====================================

refresh_all()
open_page(PAGE_DASH)
app.mainloop()

