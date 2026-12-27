# Magipixel

Affiche tes images et tes textes sur un écran de 64×64 LED !

```
magipixel ecris "Bonjour" --couleur rouge
```

Magipixel tourne sur un ordinateur et parle à une petite carte, l'ESP32-S3, qui allume les LED.

> Essayé sur Linux. Les essais sur Windows et macOS restent à faire.

## 1. Le matériel

| Élément | Rôle |
|---|---|
| Carte ESP32-S3-DevKitC-1 **N16R8** | Reçoit les images et pilote l'écran |
| Adaptateur Seengreat RGB Matrix (E) **V2.x** | Relie la carte à l'écran et distribue le courant |
| Panneau LED P3 64×64 HUB75 (puces FM6126A) | L'écran |
| Bloc d'alimentation 5 V / 5 A, centre positif | Alimente le tout |
| Câble USB-C **de données** | Relie l'ordinateur à la carte |

La version de l'adaptateur est écrite dessus. La V1.x utilise des broches réservées à la mémoire de la carte : il faut une V2.x.

## 2. Les branchements

**Fais cette partie avec un adulte. Débranche le bloc 5 V et le câble USB avant de toucher aux fils.**

1. **La carte sur l'adaptateur.** Suis la flèche `Direction For ESP32 USB`. Les 22 broches de chaque côté doivent être bien enfoncées, sans décalage : une carte à l'envers peut être détruite.
2. **La nappe.** Relie l'adaptateur à l'**entrée** du panneau (`IN` ou `INPUT`).
3. **L'alimentation du panneau.** Le fil **rouge** va sur `5V` ou `VCC`, le **noir** sur `GND`. Vérifie des deux côtés : une inversion détruit le panneau.
4. **Le bloc 5 V.** Branche-le dans la prise ronde de l'adaptateur, puis au mur.
5. **L'ordinateur.** Branche le câble sur la prise de la carte marquée **UART** ou **COM**. Laisse la prise marquée **USB** libre.

## 3. L'installation

### Windows

1. Installe Python (3.10 ou plus récent) depuis [python.org](https://www.python.org/downloads/windows/). Coche la case **Add python.exe to PATH**.
2. Ouvre le menu Démarrer, tape `cmd`, puis appuie sur Entrée.
3. Tape cette ligne :

```
py -m pip install https://github.com/cyber-g/Magipixel/archive/refs/heads/main.zip
```

### Linux

```bash
sudo usermod -aG dialout $USER      # puis ferme et rouvre ta session
python3 -m venv ~/.venvs/magipixel
source ~/.venvs/magipixel/bin/activate
pip install https://github.com/cyber-g/Magipixel/archive/refs/heads/main.zip
```

### macOS

```bash
python3 -m venv ~/.venvs/magipixel
source ~/.venvs/magipixel/bin/activate
pip install https://github.com/cyber-g/Magipixel/archive/refs/heads/main.zip
```

Sur Linux et macOS, retape la ligne `source …` à chaque nouveau terminal.

### Préparer la carte (une seule fois)

```
magipixel installe
```

Cette commande **efface tout** sur la carte. Elle a besoin d'Internet et dure une à deux minutes. À la fin, l'écran dit « Bonjour ! ».

Elle installe la dernière version stable de CircuitPython. Pour en choisir une : `magipixel installe --version 11.0.1`. La 11.0.1 est la version essayée avec ce projet.

## 4. Les commandes

| Commande | Ce qu'elle fait |
|---|---|
| `magipixel montre chat.png` | Affiche une image |
| `magipixel ecris "Bonjour" --couleur rouge` | Affiche un texte |
| `magipixel ecris "Un long texte..." --long --defile H` | Fait défiler le texte vers la gauche |
| `magipixel ecris "Un long texte..." --long --defile V` | Fait monter le texte, comme à la fin d'un film |
| `magipixel ecris "Un long texte..." --long --defile SW` | Fait partir le texte doré dans l'espace |
| `magipixel diaporama chat.png chien.png --duree 5` | Affiche des images en boucle, même sans l'ordinateur |
| `magipixel diaporama mes-photos` | Pareil, avec toutes les images d'un dossier (100 au maximum) |
| `magipixel efface` | Efface l'écran |
| `magipixel installe` | Prépare une carte neuve |

Les couleurs : blanc, rouge, orange, jaune, vert, bleu, violet, rose, doré.

Pour que le texte passe une seule fois, ajoute `--unepasse` : l'écran reste noir ensuite. Le texte repasse une fois quand tu rallumes la carte.

Pour changer la taille des lettres qui défilent, ajoute `--hauteur 0.3` : les majuscules prennent 0.3 fois la hauteur de l'écran (0.2 par défaut, 0.4 pour `SW`).

La carte se souvient de la dernière image, du dernier diaporama ou du dernier texte qui défile. La commande suivante le remplace.

**Astuce :** tape `magipixel montre `, puis fais glisser ton image dans la fenêtre. Son nom s'écrit tout seul.

## 5. Ça ne marche pas ?

| Problème | À essayer |
|---|---|
| « Je ne trouve pas la carte » | Prise **UART** ou **COM** de la carte ; autre câble, car certains servent seulement à charger |
| « L'écran est en pause » | Débranche le câble de la prise marquée **USB** |
| « Je n'arrive pas à parler à la carte » | Ferme les autres programmes qui l'utilisent ; sur Linux, vérifie le groupe `dialout` |
| L'écran reste noir | Bloc 5 V, fils du panneau, nappe sur l'entrée du panneau |
| La commande met environ 12 secondes | La carte a redémarré et l'image a été renvoyée : c'est prévu |
| `montre` marche, mais ni `diaporama` ni `--long` | Le programme de la carte est ancien : relance `magipixel installe` |
| `installe` ne démarre pas | Maintiens **BOOT**, appuie une fois sur **RST**, relâche **BOOT**, puis relance |
| `magipixel` est inconnu | Windows : réinstalle Python en cochant **Add python.exe to PATH**. Linux et macOS : retape la ligne `source …` |

Ajoute `--debug` à une commande pour voir les détails techniques, et `--port COM3` pour choisir le port toi-même.

## 6. Informations avancées

### Organisation du projet

```
pyproject.toml        fiche d'identité du projet, lue par pip
src/magipixel/        programme de l'ordinateur
├── __init__.py       erreur commune du projet
├── cli.py            commandes tapées par l'utilisateur
├── image.py          préparation des images et des textes en 64×64
├── installation.py   installation de CircuitPython et du programme
├── liaison.py        envoi à la carte
├── police/           police DejaVu, avec sa licence
└── carte/code.py     programme de l'ESP32
```

- **`pyproject.toml`** crée la commande `magipixel`, installe les dépendances (`pyserial`, `Pillow`, `esptool`) et embarque la police et le programme de la carte.
- **`carte/`** sépare les deux machines : `code.py` tourne sur l'ESP32, avec des modules propres à CircuitPython. CircuitPython impose ce nom de fichier.
- **`src/magipixel/`** regroupe les modules sous un même nom et évite les conflits avec d'autres modules Python, comme `code`.

### Le traitement des images

L'ordinateur prépare toute l'image et la carte affiche les pixels reçus. Le fichier d'origine reste intact. La fonction `ouvre()`, dans `image.py`, enchaîne ces étapes avec la bibliothèque Pillow :

1. **Lecture.** Les formats PNG, JPG, GIF, BMP et WebP conviennent. Pour un GIF animé, seule la première image est affichée.
2. **Orientation.** Une photo de téléphone contient souvent une indication de rotation (EXIF). Elle est appliquée, pour que la photo soit à l'endroit.
3. **Résolution.** L'image est réduite, ou agrandie si elle est petite, jusqu'à toucher les bords du carré de 64×64. Ses proportions sont gardées et rien n'est coupé. Le filtre de Lanczos calcule chaque nouveau pixel à partir de plusieurs pixels voisins, ce qui garde des contours assez nets.
4. **Cadrage.** L'image est centrée et la place restante est remplie en noir, donc éteinte.
5. **Transparence.** Les zones transparentes sont posées sur un fond noir.

| Image d'origine | Taille affichée | Bandes noires |
|---|---|---|
| 4000×3000 (photo horizontale) | 64×48 | 8 pixels en haut et en bas |
| 1080×1920 (photo verticale) | 36×64 | 14 pixels à gauche et à droite |
| 32×32 (petit dessin) | 64×64 | aucune |

Une photo de 12 millions de pixels se résume ainsi à 4096 pixels au maximum. Les images simples, avec de grandes formes et des couleurs vives, donnent le meilleur résultat.

**Les couleurs.** Elles sont simplifiées deux fois :

| Étape | Rouge | Vert | Bleu | Couleurs possibles |
|---|---|---|---|---|
| Image préparée (RGB, 24 bits) | 8 bits | 8 bits | 8 bits | environ 16,8 millions |
| Envoi à la carte (RGB565, 16 bits) | 5 bits | 6 bits | 5 bits | 65 536 |
| Affichage (`bit_depth=4` dans `code.py`) | 4 bits | 4 bits | 4 bits | 4096 |

`en_rgb565()` garde les bits les plus importants de chaque couleur et les range dans 2 octets, l'octet de poids faible en premier. Une image occupe donc 64 × 64 × 2 = 8192 octets. Exemple : l'orange `(255, 100, 0)` devient `0xFB20`, envoyé `20 FB`.

Les dégradés peuvent montrer des paliers, car l'écran affiche 16 niveaux par couleur. Aucune correction de luminosité ou de contraste n'est appliquée.

**Les textes.** `ecrit()` essaie les tailles de police de 60 à 4 et garde la première qui tient dans l'écran, en passant à la ligne entre les mots. Le texte est dessiné directement en 64×64, sans lissage, pour des lettres bien nettes. Si la lettre « x » fait moins de 5 pixels de haut, le texte est affiché et la commande conseille `--long`.

**Les textes qui défilent.** Les majuscules mesurent 13 pixels par défaut (0.2 × 64), et 26 pixels pour `SW`. Avec `V`, les lettres rétrécissent jusqu'à ce que le mot le plus long tienne dans la largeur.

| Effet | Ce que l'ordinateur prépare | Ce que fait la carte |
|---|---|---|
| `H` | Une longue bande de 64 pixels de haut | Avance de 2 colonnes toutes les 30 ms |
| `V` | Une longue bande de 64 pixels de large | Avance d'une ligne toutes les 80 ms |
| `SW` | Jusqu'à 1200 images complètes | Change d'image toutes les 20 ms, soit 2 pixels plus loin |

Pour `SW`, le texte est écrit avec environ un mot par ligne, pour garder de grandes lettres. Un mot court est élargi et un mot trop large est resserré : les bords du texte montrent ainsi la perspective. Le texte est posé sur un sol vu en perspective : son point de fuite est 20 pixels au-dessus de l'écran, et il s'assombrit en s'éloignant. Il tourne en boucle, avec une ligne vide entre deux passages. Avec `--unepasse`, il entre par le bas sur un écran noir et part jusqu'à disparaître. Chaque image est calculée en 256×256, puis réduite en 64×64 pour lisser les lettres. Les images sont envoyées en 16 nuances d'une seule couleur, soit 2048 octets chacune : c'est la précision de l'écran, pour 4 fois moins d'octets. Le calcul est dans `defile_espace()`.

**Le diaporama.** Chaque image suit le même traitement. Les images d'un dossier sont prises dans l'ordre alphabétique, 100 au maximum.

### Ce qui est écrit sur la carte

| Élément | Origine | Modifié ? |
|---|---|---|
| CircuitPython | Téléchargé depuis [circuitpython.org](https://circuitpython.org/board/yd_esp32_s3_n16r8/) | Non |
| Amorçage (*bootloader*), au début du même fichier | Téléchargé avec CircuitPython | **Oui, seulement pour la puce flash XMC `20 7018`** |
| `code.py` | Écrit pour ce projet | Sans objet |

`installe` télécharge le fichier original et le modifie en mémoire, juste avant l'écriture. Le dépôt ne contient aucune copie de CircuitPython.

### La correction de l'amorçage

**Le problème.** L'amorçage est le petit programme qui démarre la carte. Il contrôle les puces flash du fabricant XMC avec une liste de modèles connus. La puce `20 7018` (fabricant `0x20`, type `0x70`, capacité `0x18`) est absente de cette liste : l'amorçage signale une erreur et la carte redémarre en boucle.

**Le code d'origine.** C'est la fonction `bootloader_flash_xmc_startup()` d'ESP-IDF, dans [`bootloader_flash.c`](https://github.com/adafruit/esp-idf/blob/cb7331710226bb08461b1bde337f87610e5c53a9/components/bootloader_support/bootloader_flash/src/bootloader_flash.c#L942) (version utilisée par CircuitPython 11.0.1, licence Apache 2.0) :

```c
if (fast_check && is_xmc_chip_strict(g_rom_flashchip.device_id)) {
    return ESP_OK;
}
/* suite : relance de la puce, nouveau contrôle, puis ESP_FAIL */
```

**La modification.** Le saut qui mène à la suite est remplacé par une instruction vide. La fonction répond donc toujours `ESP_OK`, comme pour une puce connue.

| | Octets | Instruction Xtensa |
|---|---|---|
| Avant | `16 3a 00` | `beqz a10, …` (saute si la puce est inconnue) |
| Après | `f0 20 00` | `nop` (ne fait rien) |

La somme de contrôle et l'empreinte SHA-256 de l'amorçage sont ensuite recalculées, sinon la carte le refuserait. Au total, 35 octets changent.

**Les limites.** L'emplacement est trouvé grâce aux octets voisins, présents une seule fois dans les versions 9.2.8, 10.0.3, 10.3.2, 11.0.0 et 11.0.1. Seule la 11.0.1 corrigée a été essayée sur la carte. Si les octets sont introuvables, `installe` s'arrête avant d'effacer la carte. La relance prévue pour certaines puces XMC est ignorée : la correction est donc réservée à la `20 7018`.

Le code est dans `corrige_amorcage()`, fichier `installation.py`.

### Le disque de la carte

`installe` fabrique un petit disque FAT16 nommé `CIRCUITPY`, qui contient déjà `code.py`, et l'écrit directement dans la carte. Un seul câble suffit ainsi. La prise **USB** de la carte montre ce disque à l'ordinateur, pour modifier `code.py` à la main.

### La mémoire flash et l'écran

La puce se bloque puis redémarre (`RTCWDT_RTC_RST`) quand sa mémoire flash est écrite pendant que la matrice est pilotée. `code.py` met donc la matrice en pause pendant l'enregistrement d'une image, et tant que la prise USB est reliée à un ordinateur.

Environ 2 % des envois ont encore bloqué la carte pendant les essais, sans doute à cause du minuteur de la bibliothèque Protomatter. `liaison.py` attend alors le redémarrage et renvoie l'image. Un diaporama ou un texte qui défile est enregistré après un redémarrage, avant l'allumage de la matrice.

### Le dialogue avec la carte

Il passe par la prise UART, à 921600 bauds. Chaque envoi contient une marque, une taille, un contrôle CRC32 et des pixels RGB565. Le détail est en tête de `liaison.py`.

### Documentation utile

Chaque fichier du projet cite en tête les sources qui le concernent. Les principales :

- **Matériel :** [adaptateur Seengreat (E)](https://seengreat.com/wiki/186), [panneau P3 64×64](https://seengreat.com/wiki/74/rgb-matrix-p3-0-64x64)
- **CircuitPython :** [module rgbmatrix](https://docs.circuitpython.org/en/latest/shared-bindings/rgbmatrix/), [code source 11.0.1](https://github.com/adafruit/circuitpython/tree/11.0.1), [bibliothèque Protomatter](https://github.com/adafruit/Adafruit_Protomatter)
- **ESP32-S3 :** [esptool](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/), [amorçage](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/bootloader.html)
- **Python :** [pyserial](https://pyserial.readthedocs.io/en/latest/pyserial_api.html), [Pillow](https://pillow.readthedocs.io/en/stable/reference/ImageDraw.html), [pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)

## Licence

Magipixel est distribué sous licence GPL v3 (voir `LICENSE`). La police DejaVu garde sa propre licence, dans `src/magipixel/police/LICENCE.txt`.
