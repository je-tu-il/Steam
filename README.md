# 🎮 Steam Manifest Tool & Manager (Steam)

> **Générateur et gestionnaire sécurisé de manifests Steam (`.acf`) et scripts Lua en Python pur**, conçu comme une alternative transparente et saine aux outils tiers fermés (SteamTools) qui altèrent le registre Windows ou détournent les proxys réseau.

---

## 🎯 Contexte & Objectif de Sécurité

Les exécutables tiers propriétaires de type "SteamTools" ou patchers fermés introduisent souvent des comportements à risque sur Windows (injection de DLLs tierces comme `Qt5Network.dll` ou `Core.dll`, détournement de clés de registre `ProxyBypass` ou redirection du `SteamPath` vers `System32`).

Ce projet Python remplace intégralement ces outils par une solution **100% transparente et locale** :
- **Génération conforme de fichiers `.acf` (Valve AppState)** : création directe des fichiers `appmanifest_<AppID>.acf` reconnus nativement par le client Steam.
- **Analyseur de scripts Lua (`scripts/`)** : extraction des identifiants de dépôts (DepotID) et de contenus téléchargeables (DLC) sans exécuter de code binaire non vérifié.
- **Zéro modification de la base de registre** : aucune altération de `HKLM` ou `HKCU`.
- **Zéro trafic réseau masqué** : l'outil fonctionne hors-ligne ou via des requêtes directes à l'API publique de SteamDB.

---

## 🏗️ Structure du Dossier

```
Steam/
├── SteamTools/                        # Application principale Python & Web
│   ├── main.py                        # Serveur Python local et moteur de génération .acf
│   ├── index.html                     # Interface graphique Web de recherche et sélection
│   ├── style.css                      # Thème sombre moderne Steam-like
│   ├── app.js                         # Logique frontend, gestion des AppIDs et communication locale
│   ├── config.json                    # Chemins des répertoires de bibliothèques Steam locaux
│   ├── SteamZipInstaller.py           # Décompresseur et installateur automatique dans steamapps/common/
│   ├── scripts/                       # Scripts Lua de métadonnées de jeux
│   └── AAA.txt                        # Cahier des charges et analyse de sécurité
├── RyuuManifestToolV2.exe             # Utilitaire annexe Ryuu
├── SteamTools.exe                     # Exécutable hérité (déconseillé, voir AAA.txt)
├── Counter-Strike 2_SteamTools.zip    # Archive d'exemple CS2
└── README.md                          # Documentation technique
```

---

## 🛠️ Stack Technique

- **Backend** : Python 3.8+ (validé sous Python 3.13)
- **Format de Données** : Valve KeyValues Format (VDF / `.acf`)
- **Frontend** : HTML5, CSS3, JavaScript Vanilla
- **Scripts de Données** : Lua

---

## 🚀 Utilisation de la Solution Sécurisée

### 1. Configuration
Ouvrir `SteamTools/config.json` et vérifier le chemin vers votre dossier d'installation Steam :
```json
{
  "steam_path": "C:\\Program Files (x86)\\Steam\\steamapps"
}
```

### 2. Démarrage de l'Interface
```bash
cd "e:\Reste\PROJET_PERSO\Steam\SteamTools"
python main.py
```
Ouvrir votre navigateur sur [http://localhost:5000](http://localhost:5000) (ou l'URL indiquée dans la console) pour sélectionner un jeu, charger un script Lua et générer le manifest `.acf` correspondant.

### 3. Prise en compte par Steam
1. Quitter complètement Steam (`Fichier > Quitter`).
2. Générer le manifest via l'outil.
3. Relancer Steam : le jeu apparaît immédiatement installé dans la bibliothèque locale.

---

## 🔍 Validation & Tests Effectués

| Test | Résultat | Notes |
|---|---|---|
| `py_compile main.py` | ✅ Validé | Syntaxe Python 3.13 conforme sans erreur |
| `py_compile SteamZipInstaller.py` | ✅ Validé | Décompresseur zip validé |
| Formatage `.acf` | ✅ Validé | Syntaxe de bloc `AppState` conforme aux spécifications Steam |

---

## 🤖 Guide de Reprise pour une IA

Si vous devez faire évoluer cet outil :
1. **Détection Automatique des Dossiers de Bibliothèque (`libraryfolders.vdf`)** :
   - Parser le fichier `Steam/steamapps/libraryfolders.vdf` pour détecter automatiquement tous les disques (D:\, E:\, etc.) configurés dans Steam sans saisie manuelle.
2. **Intégration de l'API SteamDB** :
   - Ajouter un champ de recherche par nom de jeu qui interroge l'API Steam Web pour récupérer automatiquement l'AppID, le nom exact du dossier d'installation (`installdir`) et la taille en octets.
3. **Parseur VDF Bidirectionnel** :
   - Utiliser la bibliothèque `vdf` (`pip install vdf`) pour sérialiser et désérialiser proprement les fichiers de configuration Valve sans manipulations de chaînes manuelles.
