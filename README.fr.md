🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md)

# MCP Calculatrice 🧮

## Ce qu'elle fait

Les modèles de langage, surtout les petits, se trompent dans les calculs. Ce serveur MCP leur donne une
calculatrice qui fait les opérations **pour de vrai**, avec une arithmétique décimale à 60 chiffres :
sommes, puissances, racines, logarithmes, trigonométrie, arrondis et factorielles.

- **Sûre :** elle n'exécute aucun code. Elle ne comprend que des nombres, des opérateurs et une liste fermée
  de fonctions, avec des limites pour qu'aucun calcul ne puisse la bloquer.
- **Locale :** elle n'écoute que sur cet ordinateur (127.0.0.1), fonctionne hors ligne et n'enregistre rien.
- **En quatre langues :** espagnol, anglais, français et italien, la même que celle de KASAII.
- Fonctionne sous Linux, macOS et Windows, sur processeurs x64 et ARM64.

Les extensions du navigateur (par exemple Page Assist) peuvent aussi l'utiliser. Si vous ne le souhaitez
pas, activez le jeton (voir « Configuration initiale »).

## Captures d'écran

Il n'y a pas encore de captures d'écran.

## Installation depuis la boutique de KASAII

Dans KASAII, ouvrez la boutique de serveurs MCP, cherchez **Calculatrice** et appuyez sur **Installer**.
Rien d'autre n'est nécessaire : KASAII la démarre tout seul.

## Installation à la main

Téléchargez le code de la dernière version puis, depuis son dossier :

| Système | Commande |
| --- | --- |
| Linux | `./install.sh` |
| macOS | `./install.sh` |
| Windows | double-cliquez sur `install.bat` |

Elle s'installe dans `~/IA/MCP/calculator/` (ou `IA_DIR/MCP/calculator/`) sans créer de service. À la fin,
ouvrez KASAII ou appuyez sur ▶ dans 🧠 → Serveurs MCP.

Options utiles : `-y` (sans questions), `--status` (état), `--uninstall` (désinstaller), `--lang es|en|fr|it`.
Sous Windows : `install.bat -Yes`, `-Status`, `-Uninstall`, `-Lang`. La liste complète se trouve dans
[docs/desarrollo.md](docs/desarrollo.md) (en espagnol).

## Configuration initiale

Aucune n'est nécessaire. Vous pouvez, si vous le souhaitez, exiger un jeton : installez avec `--token` (sous
Windows, `-Token`) et seuls ceux qui le connaissent, comme KASAII, pourront l'utiliser. Le jeton est
enregistré dans `mcp-calculator.env`, dans son dossier.

## Outils

| Outil | Ce qu'il fait | Exemple de question |
| --- | --- | --- |
| `calcular` | Calcule une expression mathématique avec 60 chiffres de précision | « Quelle est la racine carrée de 2 avec 20 décimales ? » |

Il accepte `+ - * / ^ % //`, `sqrt`, `cbrt`, `exp`, `ln`, `log10`, `log2`, `log(x, base)`, `abs`, `floor`,
`ceil`, `round`, `factorial`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `sinh`, `cosh`, `tanh`,
`radians`, `degrees`, `min`, `max`, `pow` et les constantes `pi` et `e`.

## Prérequis

- **Depuis KASAII :** rien ; KASAII fournit Python.
- **À la main :** Python 3.10 ou plus récent. Sous Debian et Ubuntu, aussi `python3-venv`. Sous macOS, le
  Python de Homebrew (`brew install python`) ou de python.org ; celui fourni par Apple ne convient pas. Sous
  Windows, celui de python.org ou du Microsoft Store.
- Environ 60 Mo de disque et 50 Mo de mémoire. Elle n'utilise Internet que pendant l'installation, pour
  télécharger ses bibliothèques Python.

## Licence

GPL-3.0-or-later. Voir [LICENSE](LICENSE) et, pour les bibliothèques téléchargées à l'installation,
[THIRD_PARTY.md](THIRD_PARTY.md).
