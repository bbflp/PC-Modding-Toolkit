from __future__ import annotations
import hashlib, json, os, re, shutil, threading, zipfile
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

VERSION = "0.1.0"
APP_ID = "1284190"
CATEGORIES = ("Rendering", "Building", "Terrain", "UI", "General")
DLLS = ("Assembly-CSharp.dll", "UnityEngine.CoreModule.dll", "UnityEngine.dll", "UnityEngine.PhysicsModule.dll")

def local_root():
    p = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PCModdingToolkit" / "Library"
    for name in (*CATEGORIES, "Packages/Diagnostics"):
        (p / name).mkdir(parents=True, exist_ok=True)
    return p

def parse_acf(path):
    raw = path.read_text(encoding="utf-8", errors="ignore")
    result = {}
    for key in ("appid", "name", "buildid", "installdir", "LastUpdated"):
        m = re.search(r'"' + key + r'"\s+"([^"]*)"', raw, re.I)
        if m: result[key] = m.group(1)
    return result

def steam_libraries():
    roots = []
    for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        for suffix in ("Steam", "Program Files (x86)/Steam", "Program Files/Steam"):
            p = Path(f"{drive}:/") / suffix
            if (p / "steamapps").is_dir(): roots.append(p)
    for env in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
        if os.environ.get(env):
            p = Path(os.environ[env]) / "Steam"
            if (p / "steamapps").is_dir(): roots.append(p)
    seen, result = set(), []
    for steam in roots:
        candidates = [steam / "steamapps"]
        vdf = steam / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            raw = vdf.read_text(encoding="utf-8", errors="ignore")
            for value in re.findall(r'"path"\s+"([^"]+)"', raw, re.I):
                candidates.append(Path(value.replace("\\\\", "\\")) / "steamapps")
        for p in candidates:
            key = str(p).lower()
            if key not in seen and p.is_dir():
                seen.add(key); result.append(p)
    return result

def detect_game():
    for lib in steam_libraries():
        acf = lib / f"appmanifest_{APP_ID}.acf"
        if acf.exists():
            meta = parse_acf(acf)
            game = lib / "common" / meta.get("installdir", "The Planet Crafter")
            if game.is_dir(): return game, meta, acf
    return None, {}, None

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""): h.update(chunk)
    return h.hexdigest()

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"PC Modding Toolkit {VERSION}")
        self.geometry("1000x720"); self.minsize(850, 600); self.configure(bg="#101318")
        self.library = local_root()
        self.notes_file = self.library / "screenshots.json"
        try: self.notes = json.loads(self.notes_file.read_text(encoding="utf-8"))
        except Exception: self.notes = {}
        self.game, self.meta, self.acf = None, {}, None
        self.hotkey_stop = threading.Event()
        self.hotkey_thread = None
        self.style_ui(); self.build_ui(); self.refresh()
        self.after(200, self.scan)

    def style_ui(self):
        s = ttk.Style(self)
        try: s.theme_use("clam")
        except tk.TclError: pass
        s.configure(".", background="#171c23", foreground="#e8edf4", fieldbackground="#202833")
        s.configure("TFrame", background="#101318")
        s.configure("TLabel", background="#101318", foreground="#e8edf4", font=("Segoe UI", 10))
        s.configure("Title.TLabel", font=("Segoe UI Semibold", 20), foreground="white")
        s.configure("Muted.TLabel", foreground="#9aa7b7")
        s.configure("TButton", padding=8, background="#263342", foreground="white")
        s.map("TButton", background=[("active", "#34485d")])
        s.configure("Treeview", background="#171c23", fieldbackground="#171c23", foreground="#e8edf4", rowheight=27)
        s.configure("Treeview.Heading", background="#263342", foreground="white")

    def build_ui(self):
        top=ttk.Frame(self); top.pack(fill="x",padx=22,pady=(18,6))
        ttk.Label(top,text="PC Modding Toolkit",style="Title.TLabel").pack(side="left")
        ttk.Label(top,text=f"v{VERSION} · The Planet Crafter",style="Muted.TLabel").pack(side="right",pady=8)
        self.status=tk.StringVar(value="Ready")
        ttk.Label(self,textvariable=self.status,style="Muted.TLabel").pack(fill="x",padx=24)
        tabs=ttk.Notebook(self); tabs.pack(fill="both",expand=True,padx=18,pady=12)
        self.home=ttk.Frame(tabs); self.shots=ttk.Frame(tabs); self.collect=ttk.Frame(tabs); self.export=ttk.Frame(tabs)
        for frame,label in ((self.home,"Обзор"),(self.shots,"Скриншоты"),(self.collect,"Файлы игры"),(self.export,"Экспорт")): tabs.add(frame,text=label)
        self.home_ui(); self.shots_ui(); self.collect_ui(); self.export_ui()

    def home_ui(self):
        ttk.Label(self.home,text="Установка игры",style="Title.TLabel").pack(anchor="w",padx=18,pady=(18,10))
        self.game_text=tk.StringVar(value="Поиск The Planet Crafter…")
        self.build_text=tk.StringVar(value="Steam Build ID: не определён")
        ttk.Label(self.home,textvariable=self.game_text,wraplength=850).pack(anchor="w",padx=18,pady=5)
        ttk.Label(self.home,textvariable=self.build_text,style="Muted.TLabel").pack(anchor="w",padx=18)
        row=ttk.Frame(self.home); row.pack(anchor="w",padx=18,pady=14)
        ttk.Button(row,text="Выбрать папку игры",command=self.choose_game).pack(side="left",padx=(0,8))
        ttk.Button(row,text="Повторить поиск",command=self.scan).pack(side="left")
        ttk.Separator(self.home).pack(fill="x",padx=18,pady=12)
        ttk.Label(self.home,text="Локальная библиотека",style="Title.TLabel").pack(anchor="w",padx=18,pady=8)
        ttk.Label(self.home,text=str(self.library),style="Muted.TLabel",wraplength=850).pack(anchor="w",padx=18)
        ttk.Label(self.home,text="GitHub хранит исходники и документацию. Скриншоты, DLL, логи и ZIP-пакеты остаются локально.",wraplength=850).pack(anchor="w",padx=18,pady=14)

    def shots_ui(self):
        left=ttk.Frame(self.shots); left.pack(side="left",fill="both",expand=True,padx=12,pady=12)
        right=ttk.Frame(self.shots); right.pack(side="right",fill="y",padx=12,pady=12)
        self.tree=ttk.Treeview(left,columns=("cat","date","file"),show="headings")
        for col,title,width in (("cat","Категория",105),("date","Добавлен",150),("file","Файл",340)):
            self.tree.heading(col,text=title); self.tree.column(col,width=width)
        self.tree.pack(fill="both",expand=True); self.tree.bind("<<TreeviewSelect>>",self.select_shot)
        ttk.Button(right,text="Импортировать изображения",command=self.add_shots).pack(fill="x",pady=4)
        ttk.Button(right,text="Удалить выбранный",command=self.delete_shot).pack(fill="x",pady=4)
        ttk.Separator(right).pack(fill="x",pady=9)
        ttk.Label(right,text="Категория").pack(anchor="w")
        self.cat=tk.StringVar(value="General")
        ttk.Combobox(right,textvariable=self.cat,values=CATEGORIES,state="readonly",width=24).pack(fill="x",pady=(2,8))
        ttk.Label(right,text="Проблема / что изображено").pack(anchor="w")
        self.problem=tk.Text(right,width=30,height=5,bg="#202833",fg="#e8edf4",insertbackground="white",relief="flat",wrap="word")
        self.problem.pack(fill="x",pady=(2,8))
        ttk.Label(right,text="Желаемый результат").pack(anchor="w")
        self.goal=tk.Text(right,width=30,height=4,bg="#202833",fg="#e8edf4",insertbackground="white",relief="flat",wrap="word")
        self.goal.pack(fill="x",pady=(2,8))
        ttk.Label(right,text="Приоритет").pack(anchor="w")
        self.priority=tk.StringVar(value="Средний")
        ttk.Combobox(right,textvariable=self.priority,values=("Низкий","Средний","Высокий"),state="readonly",width=24).pack(fill="x",pady=(2,8))
        ttk.Button(right,text="Сохранить описание",command=self.save_note).pack(fill="x",pady=4)
        ttk.Separator(right).pack(fill="x",pady=9)
        ttk.Label(right,text="Захват: Ctrl + Shift + F9\nГорячая клавиша сохраняет весь основной экран.",style="Muted.TLabel",wraplength=210).pack(anchor="w")
        ttk.Button(right,text="Включить горячую клавишу",command=self.enable_hotkey).pack(fill="x",pady=5)

    def collect_ui(self):
        ttk.Label(self.collect,text="Сбор игровых материалов",style="Title.TLabel").pack(anchor="w",padx=18,pady=(18,8))
        ttk.Label(self.collect,text="Собираются только отмеченные файлы. Полная папка игры не копируется.",style="Muted.TLabel").pack(anchor="w",padx=18)
        self.want_dll=tk.BooleanVar(value=True); self.want_acf=tk.BooleanVar(value=True); self.want_logs=tk.BooleanVar(value=False)
        for label,var in (("Assembly-CSharp.dll и основные Unity DLL",self.want_dll),("Steam appmanifest с Build ID",self.want_acf),("Логи BepInEx / Player.log, если найдены",self.want_logs)):
            ttk.Checkbutton(self.collect,text=label,variable=var).pack(anchor="w",padx=22,pady=8)
        ttk.Button(self.collect,text="Собрать выбранное",command=self.collect_files).pack(anchor="w",padx=22,pady=14)
        self.collect_text=tk.StringVar(value="Диагностика ещё не собиралась.")
        ttk.Label(self.collect,textvariable=self.collect_text,wraplength=850).pack(anchor="w",padx=22)

    def export_ui(self):
        ttk.Label(self.export,text="Экспорт исследовательского пакета",style="Title.TLabel").pack(anchor="w",padx=18,pady=(18,8))
        ttk.Label(self.export,text="ZIP включает скриншоты выбранной категории, описания и манифест с SHA-256.",style="Muted.TLabel").pack(anchor="w",padx=18)
        self.export_cat=tk.StringVar(value="All")
        ttk.Label(self.export,text="Категория").pack(anchor="w",padx=22,pady=(18,3))
        ttk.Combobox(self.export,textvariable=self.export_cat,values=("All",*CATEGORIES),state="readonly",width=25).pack(anchor="w",padx=22)
        self.include_diag=tk.BooleanVar(value=True)
        ttk.Checkbutton(self.export,text="Включить ранее собранную диагностику",variable=self.include_diag).pack(anchor="w",padx=22,pady=12)
        ttk.Button(self.export,text="Создать ZIP",command=self.export_zip).pack(anchor="w",padx=22)
        self.export_text=tk.StringVar(value="Пакет ещё не создан.")
        ttk.Label(self.export,textvariable=self.export_text,wraplength=850).pack(anchor="w",padx=22,pady=10)

    def scan(self):
        self.game,self.meta,self.acf=detect_game()
        if self.game:
            self.game_text.set(f"Найдена игра: {self.game}")
            self.build_text.set(f"Steam Build ID: {self.meta.get('buildid','не найден')} · App ID: {APP_ID}")
            self.status.set("Игра обнаружена.")
        else:
            self.game_text.set("Автоматический поиск не удался. Укажите папку игры вручную.")
            self.build_text.set("Steam Build ID: не определён")

    def choose_game(self):
        raw=filedialog.askdirectory(title="Папка The Planet Crafter")
        if not raw:return
        p=Path(raw)
        if not (p/"The Planet Crafter_Data").is_dir():
            messagebox.showerror("Неверная папка","В ней нет The Planet Crafter_Data."); return
        self.game=p; self.meta={}; self.acf=None
        self.game_text.set(f"Путь задан вручную: {p}"); self.status.set("Папка игры выбрана.")

    def persist(self):
        self.notes_file.write_text(json.dumps(self.notes,ensure_ascii=False,indent=2),encoding="utf-8")

    def refresh(self):
        if not hasattr(self,"tree"):return
        for item in self.tree.get_children():self.tree.delete(item)
        for rel,n in sorted(self.notes.items(),key=lambda x:x[1].get("added",""),reverse=True):
            self.tree.insert("","end",iid=rel,values=(n.get("category","General"),n.get("added",""),Path(rel).name))

    def add_shots(self):
        paths=filedialog.askopenfilenames(filetypes=[("Изображения","*.png *.jpg *.jpeg *.webp *.bmp")])
        for raw in paths:
            src=Path(raw); stamp=datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            dest=self.library/"General"/f"{stamp}_{src.name}"
            try:
                shutil.copy2(src,dest)
                self.notes[str(dest.relative_to(self.library))]={"category":"General","problem":"","goal":"","priority":"Средний","added":datetime.now().isoformat(timespec="seconds")}
            except Exception as e:messagebox.showerror("Копирование",str(e))
        self.persist();self.refresh();self.status.set(f"Импортировано: {len(paths)}")

    def selected(self):
        selection=self.tree.selection()
        return selection[0] if selection else None

    def select_shot(self,_=None):
        rel=self.selected()
        if not rel:return
        n=self.notes.get(rel,{})
        self.cat.set(n.get("category","General"));self.priority.set(n.get("priority","Средний"))
        self.problem.delete("1.0","end");self.problem.insert("1.0",n.get("problem",""))
        self.goal.delete("1.0","end");self.goal.insert("1.0",n.get("goal",""))

    def save_note(self):
        rel=self.selected()
        if not rel:messagebox.showinfo("Выбор","Сначала выберите скриншот.");return
        old=self.notes[rel];src=self.library/rel;cat=self.cat.get()
        dest=self.library/cat/src.name
        if src.exists() and src!=dest:
            shutil.move(str(src),str(dest));del self.notes[rel];rel=str(dest.relative_to(self.library))
        self.notes[rel]={"category":cat,"problem":self.problem.get("1.0","end").strip(),"goal":self.goal.get("1.0","end").strip(),"priority":self.priority.get(),"added":old.get("added",datetime.now().isoformat(timespec="seconds"))}
        self.persist();self.refresh();self.tree.selection_set(rel);self.status.set("Описание сохранено.")

    def delete_shot(self):
        rel=self.selected()
        if not rel:return
        if not messagebox.askyesno("Удалить","Удалить выбранное изображение из локальной библиотеки?"):return
        p=self.library/rel
        if p.exists():p.unlink()
        self.notes.pop(rel,None);self.persist();self.refresh()

    def enable_hotkey(self):
        try: import keyboard
        except ImportError:
            messagebox.showwarning("Компонент не установлен","Запустите: py -3.12 -m pip install keyboard pillow");return
        if self.hotkey_thread and self.hotkey_thread.is_alive():return
        self.hotkey_stop.clear()
        def run():
            try:
                keyboard.add_hotkey("ctrl+shift+f9",self.capture_clipboard)
                while not self.hotkey_stop.wait(.4):pass
                keyboard.remove_hotkey("ctrl+shift+f9")
            except Exception as e:self.after(0,lambda:messagebox.showerror("Горячая клавиша",str(e)))
        self.hotkey_thread=threading.Thread(target=run,daemon=True);self.hotkey_thread.start()
        self.status.set("Активна Ctrl + Shift + F9")

    def capture_clipboard(self):
        try:
            import mss
            from PIL import Image
            with mss.mss() as screen:
                monitor = screen.monitors[1]
                shot = screen.grab(monitor)
                image = Image.frombytes("RGB", shot.size, shot.rgb)
            dest=self.library/"General"/f"capture_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.png"
            image.save(dest);rel=str(dest.relative_to(self.library))
            self.notes[rel]={"category":"General","problem":"","goal":"","priority":"Средний","added":datetime.now().isoformat(timespec="seconds")}
            self.persist();self.after(0,self.refresh);self.after(0,lambda:self.status.set(f"Снимок экрана сохранён: {dest.name}"))
        except Exception as e:self.after(0,lambda:self.status.set(f"Захват не удался: {e}"))

    def collect_files(self):
        if not self.game:messagebox.showwarning("Нет игры","Сначала выберите папку игры.");return
        dest=self.library/"Packages"/"Diagnostics";dest.mkdir(parents=True,exist_ok=True);copied=[]
        managed=self.game/"The Planet Crafter_Data"/"Managed"
        if self.want_dll.get():
            for name in DLLS:
                src=managed/name
                if src.exists():shutil.copy2(src,dest/name);copied.append(name)
        if self.want_acf.get() and self.acf and self.acf.exists():
            shutil.copy2(self.acf,dest/self.acf.name);copied.append(self.acf.name)
        if self.want_logs.get():
            candidates=[self.game/"BepInEx"/"LogOutput.log",Path(os.environ.get("LOCALAPPDATA",""))/"Low"/"MijuGames"/"Planet Crafter"/"Player.log"]
            for src in candidates:
                if src.exists():shutil.copy2(src,dest/src.name);copied.append(src.name)
        manifest={"toolkit_version":VERSION,"collected_at":datetime.now().isoformat(timespec="seconds"),"steam":self.meta,"files":[]}
        for p in dest.iterdir():
            if p.is_file():manifest["files"].append({"name":p.name,"size":p.stat().st_size,"sha256":digest(p)})
        (dest/"diagnostics_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
        self.collect_text.set("Собрано: "+(", ".join(copied) if copied else "не найдено файлов"))
        self.status.set("Сбор диагностики завершён.")

    def export_zip(self):
        cat=self.export_cat.get();stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        out=filedialog.asksaveasfilename(initialfile=f"PlanetCrafter_{cat}_{stamp}.zip",defaultextension=".zip",filetypes=[("ZIP","*.zip")])
        if not out:return
        files=[]
        for rel,n in self.notes.items():
            if cat!="All" and n.get("category")!=cat:continue
            p=self.library/rel
            if p.exists():files.append((p,Path("Screenshots")/rel))
        diag=self.library/"Packages"/"Diagnostics"
        if self.include_diag.get() and diag.exists():
            for p in diag.iterdir():
                if p.is_file():files.append((p,Path("Diagnostics")/p.name))
        manifest={"toolkit_version":VERSION,"exported_at":datetime.now().isoformat(timespec="seconds"),"category":cat,"steam":self.meta,"screenshots":self.notes,"files":[]}
        try:
            with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
                for src,arc in files:
                    z.write(src,str(arc));manifest["files"].append({"path":str(arc),"size":src.stat().st_size,"sha256":digest(src)})
                z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
                z.writestr("README.txt","PC Modding Toolkit research package. Game files were not modified.\\n")
            self.export_text.set(f"Создан {out} · файлов: {len(files)}")
            messagebox.showinfo("Экспорт готов",f"{out}\\nФайлов: {len(files)}")
        except Exception as e:messagebox.showerror("Экспорт",str(e))

    def close(self):
        self.hotkey_stop.set();self.destroy()

if __name__=="__main__":
    app=App();app.protocol("WM_DELETE_WINDOW",app.close);app.mainloop()
