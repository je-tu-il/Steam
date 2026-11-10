import os
import sys
import zipfile
import re
import tkinter as tk
from tkinter import filedialog, messagebox

def detect_steam_paths():
    found_paths = []
    common_locations = [
        r"C:\Program Files (x86)\Steam",
        r"C:\Program Files\Steam"
    ]
    for dl in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        for fn in ["Steam", "SteamLibrary"]:
            common_locations.append(f"{dl}:\\{fn}")

    seen = set()
    for loc in common_locations:
        steamapps = os.path.join(loc, "steamapps")
        if os.path.isdir(steamapps):
            norm = os.path.normcase(os.path.normpath(steamapps))
            if norm not in seen:
                seen.add(norm)
                found_paths.append(steamapps)

    for base_path in found_paths[:]:
        vdf_path = os.path.join(base_path, "libraryfolders.vdf")
        if os.path.isfile(vdf_path):
            try:
                with open(vdf_path, "r", encoding="utf-8") as f:
                    content = f.read()
                paths = re.findall(r'"path"\s+"([^"]+)"', content)
                for p in paths:
                    p = p.replace("\\\\", "\\")
                    steamapps = os.path.join(p, "steamapps")
                    norm = os.path.normcase(os.path.normpath(steamapps))
                    if os.path.isdir(steamapps) and norm not in seen:
                        seen.add(norm)
                        found_paths.append(steamapps)
            except Exception:
                pass
    return found_paths

def install_zip(zip_path, steam_path):
    installed_files = []
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            for file_info in zf.infolist():
                if file_info.is_dir():
                    continue
                
                filename = os.path.basename(file_info.filename)
                ext = os.path.splitext(filename)[1].lower()
                
                if ext == ".acf":
                    dest = os.path.join(steam_path, filename)
                    with open(dest, "wb") as f:
                        f.write(zf.read(file_info.filename))
                    installed_files.append(filename)
                
                elif ext == ".lua":
                    # Mettre les scripts lua dans le dossier 'scripts' a la racine de l'outil ou du steam_path ?
                    # L'utilisateur utilise SteamTools, qui a generalement un dossier 'scripts' a sa racine.
                    # On va le mettre dans steamapps/../scripts par defaut, ou a cote de l'executable.
                    scripts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts")
                    os.makedirs(scripts_dir, exist_ok=True)
                    dest = os.path.join(scripts_dir, filename)
                    with open(dest, "wb") as f:
                        f.write(zf.read(file_info.filename))
                    installed_files.append(filename)
                    
        return True, installed_files
    except Exception as e:
        return False, str(e)

def main():
    root = tk.Tk()
    root.withdraw() # Cache la fenetre principale
    
    zip_path = None
    if len(sys.argv) > 1:
        zip_path = sys.argv[1]
    else:
        zip_path = filedialog.askopenfilename(
            title="Sélectionner le ZIP SteamTools",
            filetypes=[("ZIP files", "*.zip")]
        )
        
    if not zip_path or not os.path.isfile(zip_path):
        return

    paths = detect_steam_paths()
    if not paths:
        messagebox.showerror("Erreur", "Aucun dossier Steam detecté sur ce PC.")
        return
        
    # Prendre le premier path par defaut
    steam_path = paths[0]
    
    success, result = install_zip(zip_path, steam_path)
    
    if success:
        msg = f"Installation réussie dans:\n{steam_path}\n\nFichiers installés:\n"
        msg += "\n".join(result)
        messagebox.showinfo("Succès", msg)
    else:
        messagebox.showerror("Erreur", f"Erreur lors de l'installation:\n{result}")

if __name__ == "__main__":
    main()
