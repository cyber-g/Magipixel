# Magipixel

Affiche des images et des textes sur une matrice LED 64×64 HUB75, pilotée par un ESP32-S3 sous CircuitPython.

| Commande | Rôle |
|---|---|
| `magipixel montre chat.png` | Affiche une image |
| `magipixel ecris "Bonjour" --couleur rouge` | Affiche un texte |
| `magipixel diaporama chat.png chien.png --duree 5` | Affiche des images en boucle, même sans PC |
| `magipixel efface` | Efface l'écran |
| `magipixel installe` | Prépare une carte neuve (efface tout son contenu) |

`diaporama` accepte aussi un dossier, et 100 images au maximum. `montre`, `ecris` et `efface` arrêtent le diaporama.

`installe` télécharge la dernière version stable de CircuitPython. Pour en choisir une : `magipixel installe --version 11.0.1`. C'est la version essayée avec ce projet.

## Organisation du projet

```
pyproject.toml        fiche d'identité du projet, lue par pip
src/magipixel/        programme du PC
├── __init__.py       erreur commune du projet
├── cli.py            commandes tapées par l'utilisateur
├── image.py          préparation des images et des textes en 64×64
├── installation.py   installation de CircuitPython et du programme
├── liaison.py        envoi à la carte
├── police/           police des textes, avec sa licence
└── carte/code.py     programme de l'ESP32
```

- **`pyproject.toml`** crée la commande `magipixel`, installe les dépendances (`pyserial`, `Pillow`, `esptool`) et embarque la police et le programme de la carte.
- **`carte/`** sépare les deux machines : `code.py` tourne sur l'ESP32, avec des modules propres à CircuitPython. CircuitPython impose ce nom de fichier.
- **`src/magipixel/`** regroupe les modules sous un même nom (`magipixel.image`, `magipixel.cli`) et évite les conflits avec d'autres modules Python, comme `code`.
- **`src/`** est une convention : les essais utilisent la version installée du projet.
