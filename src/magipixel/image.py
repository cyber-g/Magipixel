"""Préparation des images et des textes pour la matrice.

Sources :
- Cadrage des images : https://pillow.readthedocs.io/en/stable/reference/ImageOps.html
- Dessin du texte : https://pillow.readthedocs.io/en/stable/reference/ImageDraw.html
- Polices : https://pillow.readthedocs.io/en/stable/reference/ImageFont.html
- Police DejaVu, fournie sans changement : https://dejavu-fonts.github.io/
"""
import re
import struct
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from . import ErreurMagipixel

TAILLE = (64, 64)
EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
IMAGES_MAX = 100
POLICE = Path(__file__).parent / "police" / "DejaVuSansCondensed-Bold.ttf"
COULEURS = {"blanc": (255, 255, 255), "rouge": (255, 0, 0), "orange": (255, 100, 0),
            "jaune": (255, 220, 0), "vert": (0, 255, 0), "bleu": (0, 80, 255),
            "violet": (150, 0, 255), "rose": (255, 60, 150)}


def ouvre(chemin):
    """Renvoie l'image entière, centrée sur un fond noir de 64×64 pixels."""
    chemin = Path(chemin)
    if not chemin.is_file():
        raise ErreurMagipixel(
            f"Je ne trouve pas l'image « {chemin} ». Vérifie son nom et son dossier.")
    try:
        with Image.open(chemin) as source:
            image = ImageOps.exif_transpose(source).convert("RGBA")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as erreur:
        raise ErreurMagipixel(
            f"Je n'arrive pas à lire « {chemin} ». Essaie avec une image PNG ou JPG."
        ) from erreur
    image = ImageOps.pad(image, TAILLE, Image.Resampling.LANCZOS, color=(0, 0, 0, 0))
    fond = Image.new("RGBA", TAILLE, "black")
    return Image.alpha_composite(fond, image).convert("RGB")


def trouve_images(chemins):
    """Remplace chaque dossier par ses images, dans l'ordre alphabétique."""
    images = []
    for chemin in map(Path, chemins):
        if chemin.is_dir():
            images += sorted((f for f in chemin.iterdir()
                              if f.suffix.lower() in EXTENSIONS),
                             key=lambda f: f.name.lower())
        else:
            images.append(chemin)
    if not images:
        raise ErreurMagipixel("Je ne trouve pas d'image dans ce dossier. "
                              "Mets-y des images PNG ou JPG, puis réessaie.")
    if len(images) > IMAGES_MAX:
        raise ErreurMagipixel(f"Tu as choisi {len(images)} images. "
                              f"Choisis-en {IMAGES_MAX} au maximum.")
    return images


def noire():
    return Image.new("RGB", TAILLE)


def coupe(mots, police):
    """Répartit les mots en lignes de 64 pixels de large."""
    lignes = [mots[0]]
    for mot in mots[1:]:
        if police.getlength(f"{lignes[-1]} {mot}") <= TAILLE[0]:
            lignes[-1] += f" {mot}"
        else:
            lignes.append(mot)
    return "\n".join(lignes)


def verifie_caracteres(mots):
    police = ImageFont.truetype(str(POLICE), 20)
    inconnu = bytes(police.getmask("\uffff"))  # dessin des caractères absents
    for caractere in "".join(mots):
        if bytes(police.getmask(caractere)) == inconnu:
            raise ErreurMagipixel(
                f"Je ne sais pas dessiner « {caractere} ». Enlève-le, puis réessaie.")


def ecrit(texte, couleur):
    """Renvoie une image du texte, écrit le plus gros possible."""
    if couleur.lower() not in COULEURS:
        raise ErreurMagipixel(
            f"Je ne connais pas cette couleur. Choisis : {', '.join(COULEURS)}.")
    texte = " ".join(unicodedata.normalize("NFC", texte).split())
    if not texte:
        raise ErreurMagipixel('Ton texte est vide. Essaie : magipixel ecris "Bonjour"')
    texte = re.sub(" ([?!:;»])", "\u00a0\\1", texte)  # garde « garçon ? » sur une ligne
    mots = texte.replace("« ", "«\u00a0").split(" ")
    verifie_caracteres(mots)
    image = noire()
    dessin = ImageDraw.Draw(image)
    dessin.fontmode = "1"  # contours nets
    for taille in range(60, 8, -1):
        police = ImageFont.truetype(str(POLICE), taille)
        style = {"font": police, "spacing": 2, "align": "center"}
        lignes = coupe(mots, police)
        gauche, haut, droite, bas = dessin.multiline_textbbox((0, 0), lignes, **style)
        largeur, hauteur = droite - gauche, bas - haut
        if largeur <= TAILLE[0] and hauteur <= TAILLE[1]:
            position = ((TAILLE[0] - largeur) // 2 - gauche,
                        (TAILLE[1] - hauteur) // 2 - haut)
            dessin.multiline_text(position, lignes, COULEURS[couleur.lower()], **style)
            return image
    raise ErreurMagipixel("Ton texte est trop long pour l'écran. Raccourcis-le.")


def en_rgb565(image):
    """Convertit une image RGB en octets RGB565, petit-boutistes."""
    octets = image.tobytes()
    pixels = [(r & 0xF8) << 8 | (v & 0xFC) << 3 | b >> 3
              for r, v, b in zip(octets[::3], octets[1::3], octets[2::3])]
    return struct.pack(f"<{len(pixels)}H", *pixels)
