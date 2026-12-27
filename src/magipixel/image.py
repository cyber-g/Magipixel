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
from math import ceil
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from . import ErreurMagipixel

TAILLE = (64, 64)
EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
IMAGES_MAX = 100
POLICE = Path(__file__).parent / "police" / "DejaVuSansCondensed-Bold.ttf"
COULEURS = {"blanc": (255, 255, 255), "rouge": (255, 0, 0), "orange": (255, 100, 0),
            "jaune": (255, 220, 0), "vert": (0, 255, 0), "bleu": (0, 80, 255),
            "violet": (150, 0, 255), "rose": (255, 60, 150),
            "doré": (255, 170, 0)}
LETTRE_MIN = 5  # pixels : hauteur minimale d'une minuscule lisible
CONSEIL = 'Pour un long texte, essaie : magipixel ecris "Ton texte" --long --defile H'
# Texte qui s'éloigne dans l'espace
ZOOM = 4
FUITE = -20  # ligne du point de fuite, au-dessus de l'écran
IMAGES_ESPACE = 1200
AVANCE = 2  # pixels entre deux images
ELARGI = 1.6  # élargissement maximal d'un mot court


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


def trouve_couleur(couleur):
    nom = couleur.lower().replace("dore", "doré")
    if nom not in COULEURS:
        raise ErreurMagipixel(
            f"Je ne connais pas cette couleur. Choisis : {', '.join(COULEURS)}.")
    return COULEURS[nom]


def en_mots(texte):
    texte = " ".join(unicodedata.normalize("NFC", texte).split())
    if not texte:
        raise ErreurMagipixel('Ton texte est vide. Essaie : magipixel ecris "Bonjour"')
    texte = re.sub(" ([?!:;»])", "\u00a0\\1", texte)  # garde « garçon ? » sur une ligne
    mots = texte.replace("« ", "«\u00a0").split(" ")
    verifie_caracteres(mots)
    return mots


def dessine(lignes, police, couleur, marge=0, largeur=None):
    """Dessine les lignes centrées, avec `marge` pixels noirs avant et après."""
    dessin = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    dessin.fontmode = "1"  # contours nets
    style = {"font": police, "spacing": max(2, police.size // 5), "align": "center"}
    gauche, haut, droite, bas = dessin.multiline_textbbox((0, 0), lignes, **style)
    largeur = largeur or ceil(droite - gauche)
    image = Image.new("RGB", (largeur, ceil(bas - haut) + 2 * marge))
    dessin = ImageDraw.Draw(image)
    dessin.fontmode = "1"
    position = ((largeur - ceil(droite - gauche)) // 2 - gauche, marge - haut)
    dessin.multiline_text(position, lignes, couleur, **style)
    return image


def hauteur_lettre(lettre, police):
    _, haut, _, bas = police.getbbox(lettre, mode="1")
    return bas - haut


def ecrit(texte, couleur):
    """Écrit le texte le plus gros possible. Renvoie l'image et True si elle est lisible."""
    couleur = trouve_couleur(couleur)
    mots = en_mots(texte)
    image = noire()
    dessin = ImageDraw.Draw(image)
    dessin.fontmode = "1"  # contours nets
    for taille in range(60, 3, -1):
        police = ImageFont.truetype(str(POLICE), taille)
        style = {"font": police, "spacing": 2, "align": "center"}
        lignes = coupe(mots, police)
        gauche, haut, droite, bas = dessin.multiline_textbbox((0, 0), lignes, **style)
        largeur, hauteur = droite - gauche, bas - haut
        if largeur <= TAILLE[0] and hauteur <= TAILLE[1]:
            position = ((TAILLE[0] - largeur) // 2 - gauche,
                        (TAILLE[1] - hauteur) // 2 - haut)
            dessin.multiline_text(position, lignes, couleur, **style)
            return image, hauteur_lettre("x", police) >= LETTRE_MIN
    raise ErreurMagipixel(f"Ton texte est trop long pour l'écran. {CONSEIL}")


def choisit_police(hauteur, convient):
    """Renvoie la plus grande police dont les majuscules font au plus `hauteur`
    (part de l'écran, de 0 à 1) et qui convient au texte."""
    pixels = round(hauteur * TAILLE[1])
    for taille in range(100, 3, -1):
        police = ImageFont.truetype(str(POLICE), taille)
        if hauteur_lettre("E", police) <= pixels and convient(police):
            return police
    raise ErreurMagipixel("Un mot est trop long pour l'écran. Essaie avec --defile H.")


def defile_horizontal(texte, couleur, hauteur):
    """Renvoie une longue image de 64 pixels de haut, noire aux deux bouts."""
    ligne = " ".join(en_mots(texte))
    couleur = trouve_couleur(couleur)
    police = choisit_police(
        hauteur, lambda police: hauteur_lettre(ligne, police) <= TAILLE[1])
    dessin = dessine(ligne, police, couleur)
    bande = Image.new("RGB", (dessin.width + 2 * TAILLE[0], TAILLE[1]))
    bande.paste(dessin, (TAILLE[0], (TAILLE[1] - dessin.height) // 2))
    return bande


def defile_vertical(texte, couleur, hauteur):
    """Renvoie une longue image de 64 pixels de large, noire aux deux bouts."""
    mots = en_mots(texte)
    police = choisit_police(hauteur, lambda police: all(
        police.getlength(mot) <= TAILLE[0] for mot in mots))
    return dessine(coupe(mots, police), police, trouve_couleur(couleur),
                   marge=TAILLE[1], largeur=TAILLE[0])


def pose_au_sol(texte, hauteur):
    """Dessine le texte, environ un mot par ligne, suivi d'une ligne vide.

    Chaque ligne prend si possible toute la largeur, pour bien montrer la perspective.
    Un mot court est élargi. Un mot long est resserré, au plus de moitié, puis réduit.
    """
    mots = en_mots(texte)
    police = choisit_police(hauteur, lambda police: True)
    grande = ImageFont.truetype(str(POLICE), police.size * ZOOM)
    cote, interligne = TAILLE[0] * ZOOM, sum(grande.getmetrics())
    lignes = []
    for ligne in coupe(mots, police).split("\n"):
        dessin = Image.new("L", (ceil(grande.getlength(ligne)), interligne))
        ImageDraw.Draw(dessin).text((0, 0), ligne, 255, font=grande)
        reduction = min(1, 2 * cote / dessin.width)
        lignes.append(dessin.resize(
            (min(cote, int(dessin.width * ELARGI)), ceil(interligne * reduction)),
            Image.Resampling.LANCZOS))
    sol = Image.new("L", (cote, sum(ligne.height for ligne in lignes) + interligne))
    haut = 0
    for ligne in lignes:
        sol.paste(ligne, ((cote - ligne.width) // 2, haut))
        haut += ligne.height
    return sol


def defile_espace(texte, hauteur, une_passe=False):
    """Renvoie les images en gris d'un texte qui s'éloigne de AVANCE pixels à chaque fois.

    Le texte est posé sur un sol vu en perspective. À la ligne y de l'écran, il est
    réduit d'un facteur (y - FUITE) / (bas - FUITE). Tout est calculé en 4 fois plus
    grand, puis réduit, pour garder des lettres lisses. Le texte est répété sur le sol :
    la dernière image rejoint la première. Avec `une_passe`, il est posé une seule fois :
    la première et la dernière image sont noires.
    Coefficients : https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.PerspectiveTransform
    """
    texte = pose_au_sol(texte, hauteur)
    cote = TAILLE[0] * ZOOM
    fuite = -FUITE * ZOOM  # distance entre le haut de l'écran et le point de fuite
    bas = cote + fuite
    visible = ceil(bas * (bas / fuite - 1))  # longueur de sol visible
    trajet = texte.height + (visible if une_passe else 0)
    nombre = ceil(trajet / ZOOM / AVANCE)
    if nombre > IMAGES_ESPACE:
        raise ErreurMagipixel(
            "Ton texte est trop long pour cet effet. Essaie avec --defile V.")
    tour = nombre * AVANCE * ZOOM  # longueur d'une répétition
    sol = Image.new("L", (cote, visible + tour))
    debut = visible if une_passe else visible % tour - tour
    for haut in range(debut, sol.height, tour):
        sol.paste(texte, (0, haut))
    # plus sombre au loin
    voile = Image.new("L", (1, TAILLE[1]))
    voile.putdata([min(255, 60 + 8 * y) for y in range(TAILLE[1])])
    voile = voile.resize(TAILLE)
    images = []
    for numero in range(nombre):
        position = visible + numero * AVANCE * ZOOM  # ligne du sol en bas de l'écran
        image = sol.transform((cote, cote), Image.Transform.PERSPECTIVE, (
            bas / fuite, cote / 2 / fuite, cote / 2 * (1 - bas / fuite),
            0, (position + bas) / fuite, position + bas - bas * bas / fuite,
            0, 1 / fuite), Image.Resampling.BILINEAR)
        image = image.resize(TAILLE, Image.Resampling.BOX)
        images.append(ImageChops.multiply(image, voile))
    return images


def en_nuances(image):
    """Convertit une image en gris en 16 nuances, deux pixels par octet."""
    nuances = [(gris + 8) // 17 for gris in image.tobytes()]
    return bytes(a | b << 4 for a, b in zip(nuances[::2], nuances[1::2]))


def en_rgb565(image):
    """Convertit une image RGB en octets RGB565, petit-boutistes."""
    octets = image.tobytes()
    pixels = [(r & 0xF8) << 8 | (v & 0xFC) << 3 | b >> 3
              for r, v, b in zip(octets[::3], octets[1::3], octets[2::3])]
    return struct.pack(f"<{len(pixels)}H", *pixels)
