"""Õppimise planeerija.

Autorid: Anna Katlerova, Liisa Alop
Allikad: Koodi ülevaatamisel kasutati Claude'i abi.
"""

from datetime import date, datetime, timedelta
# andmete hoidmiseks json kujul
import json
import tkinter as tk
from tkinter import ttk, messagebox
import os
from PIL import Image, ImageTk

paevane_limiit = 2
fnimi = 'ulesanded.txt'
edasiminek_fail = 'edasiminek.json'


def loe_ulesanne_failist(fnimi):
    """Loeb ülesanded JSON-failist ja tagastab need sõnastikuna."""
    try:
        f = open(fnimi, encoding='utf-8')
        massiiv = json.load(f)
        f.close()
        andmed = {}
        for element in massiiv:
            element['tahtaeg'] = datetime.strptime(element['tahtaeg'], '%Y-%m-%d').date()
            andmed[element['kood']] = element
        return andmed
    except FileNotFoundError:
        return {}


def loe_edasiminek():
    """Loeb punktid ja päevase limiidi failist; kui faili pole, alustab nullist."""
    try:
        with open(edasiminek_fail, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"punktid": 0}


def salvesta_edasiminek(andmed):
    """Kirjutab punktid ja limiidi faili."""
    with open(edasiminek_fail, 'w', encoding='utf-8') as f:
        json.dump(andmed, f)


def tehtud(kood):
    """Küsib kinnitust, eemaldab ülesande ja annab punkte (1 tund = 1 punkt)."""
    ulesanne = ulesanded[kood]
    if not messagebox.askyesno('Tehtud?', f"Kas {ulesanne['aine']}: {ulesanne['kirjeldus']} on tehtud?"):
        varskenda_nimekiri()
        return
    ulesanded.pop(kood)
    salvesta_ulesanne_faili(fnimi, ulesanded)
    edasiminek["punktid"] = edasiminek["punktid"] + ulesanne["maht"]
    salvesta_edasiminek(edasiminek)
    varskenda_nimekiri()
    varskenda_tegelane()
    plaan_nupp()


def varskenda_nimekiri():
    """Koostab ülesannete nimekirja uuesti tähtaja järjekorras."""
    for vidin in ulesanded_raam.winfo_children():
        vidin.destroy()
    if len(ulesanded) == 0:
        ttk.Label(ulesanded_raam, text='Aktiivseid ülesandeid ei ole!').pack(anchor='w')
    for ulesanne in sorted(ulesanded.values(), key=vota_tahtaeg):
        tekst = f"{ulesanne['tahtaeg'].strftime('%d.%m')}   {ulesanne['aine']}: {ulesanne['kirjeldus']} ({ulesanne['maht']} h)"
        ttk.Checkbutton(ulesanded_raam, text=tekst,
                        command=lambda k=ulesanne['kood']: tehtud(k)).pack(anchor='w', pady=2)


def varskenda_tegelane():
    """Uuendab taset, punkte ja edenemist (tase tõuseb iga 10 punkti järel)."""
    punktid = edasiminek["punktid"]
    tase_silt.config(text=f"Tase {int(punktid // 10) + 1}")
    punktide_silt.config(text=f"Punkte: {punktid}")
    edenemine['value'] = punktid % 10


def salvesta_ulesanne_faili(fnimi, ulesanded):
    """Kirjutab ülesanded sõnastikust json kujul faili."""
    kirjed = []
    for ulesanne in ulesanded.values():
        koopia = ulesanne.copy()
        koopia['tahtaeg'] = koopia['tahtaeg'].isoformat()
        kirjed.append(koopia)
    f = open(fnimi, 'w', encoding='utf-8')
    json.dump(kirjed, f, indent=4, ensure_ascii=False)
    f.close()


def vota_tahtaeg(ulesanne):
    """Tagastab ülesande tähtaja, et seda saaks kasutada sorteerimisel."""
    return ulesanne['tahtaeg']


def koosta_jarjekord():
    """Koostab ülesannete põhjal ajakava ja kirjutab järgmise 7 päeva plaani faili ajakava.txt.

    Ülesanded planeeritakse tähtaja järjekorras nii, et päevas ei ole rohkem kui paevane_limiit tundi.
    Tagastab sõnastiku hoiatustest ülesannete kohta, mis ei mahu tähtajaks või mille tähtaeg on möödas.
    """

    ulesanded_loendina = sorted(ulesanded.values(), key=vota_tahtaeg)
    ajakava = {}  # kuupäev -> mida sel päeval teha
    koormus = {}  # kuupäev -> mitu tundi sellel päeval juba planeeritud on
    hoiatused = {}  # ülesanded, mis tähtajaks ära ei mahu või tähtaeg on möödas

    for ulesanne in ulesanded_loendina:
        if ulesanne["tahtaeg"] < date.today():
            # tähtaeg on juba möödas, seda ei planeerita
            hoiatused[ulesanne["kood"]] = f'{ulesanne["aine"]} {ulesanne["kirjeldus"]}: tähtaeg möödas ({ulesanne["tahtaeg"].strftime("%d.%m")})'
            continue
        jaanud = ulesanne["maht"]   # mitu tundi on veel planeerimata
        paev = date.today()
        while jaanud > 0 and paev < ulesanne["tahtaeg"]:
            vaba = paevane_limiit - koormus.get(paev, 0)   # mitu tundi sel päeval veel vaba on
            if vaba > 0:
                tunnid = min(vaba, jaanud)
                if paev not in ajakava:
                    ajakava[paev] = []
                ajakava[paev].append(f'{ulesanne["aine"]}: {ulesanne["kirjeldus"]} - {tunnid} h')
                koormus[paev] = koormus.get(paev, 0) + tunnid
                jaanud = jaanud - tunnid
            paev = paev + timedelta(days=1)
        if jaanud > 0:
            # ülesanne ei mahu enne tähtaega ära, anname hoiatuse
            hoiatused[ulesanne["kood"]] = f'{ulesanne["aine"]} {ulesanne["kirjeldus"]} ({ulesanne["maht"]} h): tähtajaks mahub ainult {ulesanne["maht"] - jaanud} h, {jaanud} h jääb puudu'
    # kirjutame faili hoiatused ja järgmised 7 päeva, tühjad päevad märgime vabaks
    with open('ajakava.txt', 'w', encoding='utf-8') as file:
        if hoiatused:
            file.write('HOIATUS:\n')
            for hoiatus in hoiatused.values():
                file.write(f' {hoiatus}\n')
            file.write('\n')
        for i in range(7):
            paev = date.today() + timedelta(days=i)
            file.write(f'{paev}\n')
            if paev in ajakava:
                for rida in ajakava[paev]:
                    file.write(f'  {rida}\n')
            else:
                file.write('  vaba päev\n')
    return hoiatused


def lisa_ulesanne(aine, kirjeldus, tahtaeg, maht):
    """Lisab ülesande sõnastikku, kui see mahub tähtajaks ära."""
    kood = 1
    while str(kood) in ulesanded:
        kood = kood + 1
    kood = str(kood)

    ulesanne = {
        "kood": kood,
        "aine": aine,
        "kirjeldus": kirjeldus,
        "tahtaeg": tahtaeg,
        "maht": maht
        }
    
    # lisame ajutiselt ülesande nimekirja, et kontrollida ajakava arvutust
    ulesanded[kood] = ulesanne
    hoiatused = koosta_jarjekord()
    if kood in hoiatused:
        # uus ülesanne ei mahu ära: eemaldame ja koostame plaani uuesti selleta
        ulesanded.pop(kood)
        koosta_jarjekord()
        messagebox.showerror('Ei mahu ära', hoiatused[kood] + '\n\nÜlesande lisamine ei õnnestu, küsi pikendust või suurenda õppimise limiiti.')
        return False
    else:
        salvesta_ulesanne_faili(fnimi, ulesanded)
        return True
                  

def lisa_nupp():
    """Kontrollib vormi andmeid ja lisab ülesande."""
    try:
        tahtaeg = datetime.strptime(tahtaeg_sisend.get(), '%Y-%m-%d').date()
    except ValueError:
        messagebox.showerror('Viga', 'Sisesta kuupäev kujul aaaa-kk-pp')
        return
    if tahtaeg <= date.today():
        messagebox.showerror('Viga', 'Kuupäev ei tohi olla minevikus')
        return
    if not maht_sisend.get().isdigit():
        messagebox.showerror('Viga', 'Maht peab olema täisarv')
        return
    onnestus = lisa_ulesanne(aine_sisend.get(), kirjeldus_sisend.get(), tahtaeg, int(maht_sisend.get()))
    if onnestus:
        messagebox.showinfo('Lisatud', 'Ülesanne on lisatud')
        # tühjendame vormi järgmise ülesande jaoks
        for silt, vali in silt_ja_valjad:
            vali.delete(0, tk.END)
    varskenda_nimekiri()
    plaan_nupp()


def salvesta_limiit():
    """Loeb kasutaja valitud päevase limiidi ja salvestab selle faili."""
    global paevane_limiit
    if not limiit_sisend.get().isdigit() or int(limiit_sisend.get()) == 0:
        messagebox.showerror('Viga', 'Tunde päevas peab olema positiivne täisarv')
        return
    paevane_limiit = int(limiit_sisend.get())
    edasiminek["paevane_limiit"] = paevane_limiit
    salvesta_edasiminek(edasiminek)
    messagebox.showinfo('Salvestatud', f'Päevane limiit on nüüd {paevane_limiit} h')
    plaan_nupp()


def plaan_nupp():
    """Koostab ajakava uuesti ja näitab seda plaani vahekaardil."""
    koosta_jarjekord()
    with open('ajakava.txt', encoding='utf-8') as f:
        plaan_tekst.delete('1.0', tk.END)
        plaan_tekst.insert(tk.END, f.read())


# --- põhiprogramm ---

ulesanded = loe_ulesanne_failist(fnimi)
edasiminek = loe_edasiminek()
# kui limiit on varem salvestatud, võtame selle
paevane_limiit = edasiminek.get("paevane_limiit", paevane_limiit)

aken = tk.Tk()
aken.title('Õppimise planeerija')
aken.geometry('1000x700')
ttk.Style().theme_use('clam')

# --- vasak pool: tegelane ---
vasak = ttk.Frame(aken, padding=15)
vasak.pack(side='left', fill='y')
ttk.Separator(aken, orient='vertical').pack(side='left', fill='y')

kaust = os.path.dirname(os.path.abspath(__file__))

try:
    pildi_tee = os.path.join(kaust, 'tegelane.png')

    algne_pilt = Image.open(pildi_tee).convert("RGBA")

    algne_pilt.thumbnail((270, 550), Image.Resampling.LANCZOS)

    pilt = ImageTk.PhotoImage(algne_pilt)

    tegelane_pilt = ttk.Label(vasak, image=pilt)
    tegelane_pilt.image = pilt

except Exception as viga:
    print('Pildi viga:', viga)
    tegelane_pilt = ttk.Label(vasak, text='(siia tuleb tegelane)')

tegelane_pilt.pack(pady=10)

tase_silt = ttk.Label(vasak, text='', font=('Arial', 20))
tase_silt.pack(pady=5)
punktide_silt = ttk.Label(vasak, text='')
punktide_silt.pack()
edenemine = ttk.Progressbar(vasak, maximum=10, length=200)
edenemine.pack(pady=10)

# --- parem pool: ülesanded, lisamine, plaan ---
parem = ttk.Frame(aken, padding=15)
parem.pack(side='left', fill='both', expand=True)

kaardid = ttk.Notebook(parem)
kaardid.pack(fill='both', expand=True)

# vahekaart 1: ülesanded
ulesanded_leht = ttk.Frame(kaardid, padding=15)
kaardid.add(ulesanded_leht, text='Ülesanded')
ttk.Label(ulesanded_leht, text='Ülesanded', font=('Arial', 18)).pack(anchor='w', pady=(0, 10))
ulesanded_raam = ttk.Frame(ulesanded_leht)
ulesanded_raam.pack(fill='both', expand=True)

# vahekaart 2: lisa
lisa_leht = ttk.Frame(kaardid, padding=15)
kaardid.add(lisa_leht, text='Lisa')
aine_sisend = ttk.Entry(lisa_leht, width=30)
kirjeldus_sisend = ttk.Entry(lisa_leht, width=30)
tahtaeg_sisend = ttk.Entry(lisa_leht, width=30)
maht_sisend = ttk.Entry(lisa_leht, width=30)
silt_ja_valjad = [('Aine:', aine_sisend), ('Kirjeldus:', kirjeldus_sisend),
                  ('Tähtaeg (aaaa-kk-pp):', tahtaeg_sisend), ('Maht (h):', maht_sisend)]
for rida, (silt, vali) in enumerate(silt_ja_valjad):
    ttk.Label(lisa_leht, text=silt).grid(row=rida, column=0, sticky='e', padx=5, pady=5)
    vali.grid(row=rida, column=1, padx=5, pady=5)
ttk.Button(lisa_leht, text='Lisa ülesanne', command=lisa_nupp).grid(row=4, column=0, columnspan=2, pady=10)

# vahekaart 3: plaan
plaan_leht = ttk.Frame(kaardid, padding=15)
kaardid.add(plaan_leht, text='Plaan')
limiidi_rida = ttk.Frame(plaan_leht)
limiidi_rida.pack()
ttk.Label(limiidi_rida, text='Õpin päevas (h):').pack(side='left', padx=5)
limiit_sisend = ttk.Spinbox(limiidi_rida, from_=1, to=24, width=5)
limiit_sisend.set(paevane_limiit)
limiit_sisend.pack(side='left', padx=5)
ttk.Button(limiidi_rida, text='Salvesta limiit', command=salvesta_limiit).pack(side='left', padx=5)
ttk.Button(plaan_leht, text='Näita plaani', command=plaan_nupp).pack(pady=5)
plaan_raam = ttk.Frame(plaan_leht)
plaan_raam.pack(fill='both', expand=True, pady=10)
plaan_tekst = tk.Text(plaan_raam, width=45, wrap='word')
kerimisriba = ttk.Scrollbar(plaan_raam, command=plaan_tekst.yview)
plaan_tekst.config(yscrollcommand=kerimisriba.set)
kerimisriba.pack(side='right', fill='y')
plaan_tekst.pack(side='left', fill='both', expand=True)

varskenda_nimekiri()
varskenda_tegelane()
plaan_nupp()
aken.mainloop()
