"""Reçoit des images 64x64 par le port UART et les affiche (matrice HUB75, ESP32-S3).

Matériel : ESP32-S3 N16R8 et adaptateur Seengreat RGB Matrix (E) V2.x.
Le protocole est décrit dans liaison.py, côté PC.

La puce se bloque si sa mémoire flash travaille pendant que la matrice est pilotée.
La matrice est donc en pause pendant l'enregistrement d'une image, et tant que le
port USB est relié à un PC, qui peut lire ou écrire sur CIRCUITPY à tout moment.
Une animation (diaporama ou texte qui défile) est enregistrée après un redémarrage, avant
l'allumage de la matrice, puis jouée depuis la mémoire vive.

Sources :
- Brochage de l'adaptateur : https://seengreat.com/wiki/186
- Matrice et affichage : https://docs.circuitpython.org/en/latest/shared-bindings/rgbmatrix/
  https://docs.circuitpython.org/en/latest/shared-bindings/framebufferio/
  https://docs.circuitpython.org/en/latest/shared-bindings/displayio/
  https://docs.circuitpython.org/en/latest/shared-bindings/bitmaptools/
- Port UART : https://docs.circuitpython.org/en/latest/shared-bindings/busio/
- Mémoire nvm et redémarrage : https://docs.circuitpython.org/en/latest/shared-bindings/microcontroller/
- Écriture de fichiers : https://docs.circuitpython.org/en/latest/shared-bindings/storage/
- État du port USB : https://docs.circuitpython.org/en/latest/shared-bindings/supervisor/
- Pilote de la matrice : https://github.com/adafruit/Adafruit_Protomatter
"""
import array
import binascii
import io
import os
import struct
import time

import bitmaptools
import board
import busio
import digitalio
import displayio
import framebufferio
import microcontroller
import rgbmatrix
import storage
import supervisor

WIDTH = HEIGHT = 64
TAILLE = WIDTH * HEIGHT * 2
IMAGE, DEMANDE, ANIMATION = b"MPX1", b"MPXA", b"MPX3"
FICHIER = "/diaporama.bin"
NORMAL, COUCHE, NUANCES = range(3)  # formats
UNE_PASSE = 128  # s'ajoute au format
REGLAGES = "<IHB3B"  # durée d'une étape (ms), pas (octets), format, couleur
DEBUT = 10  # taille des réglages
IMAGES_MAX = 300
RGB = (board.GPIO18, board.GPIO8, board.GPIO17,   # R1 G1 B1
       board.GPIO16, board.GPIO1, board.GPIO15)   # R2 G2 B2
ADDR = (board.GPIO7, board.GPIO48, board.GPIO6, board.GPIO47, board.GPIO2)  # A B C D E
CLK, LAT, OE = board.GPIO5, board.GPIO21, board.GPIO4


def init_fm6126a():
    """Active les pilotes FM6126A du panneau.

    Registres 12 (luminosité) et 13 (allumage). Leurs valeurs sont aussi dans
    _PM_resetFM6126A() de Protomatter (src/core.c) et dans InitFM6126() :
    https://github.com/hzeller/rpi-rgb-led-matrix/blob/master/lib/framebuffer.cc
    """
    pins = [digitalio.DigitalInOut(p) for p in RGB + (CLK, LAT, OE)]
    for pin in pins:
        pin.switch_to_output(False)
    rgb, (clk, lat, oe) = pins[:6], pins[6:]
    oe.value = True  # LED éteintes pendant la configuration
    for bits, latch in (("0111111111111111", 11), ("0000000001000000", 12)):
        for col in range(WIDTH):
            for pin in rgb:
                pin.value = bits[col % 16] == "1"
            lat.value = col >= WIDTH - latch
            clk.value = True
            clk.value = False
        lat.value = False
    for pin in pins:
        pin.deinit()


def affiche(pixels, format=NORMAL):
    grille.transpose_xy = format == COUCHE
    if format == NUANCES:
        grille.pixel_shader = nuances
        bitmaptools.readinto(bitmap, io.BytesIO(bytes(pixels)), 4)
    else:
        grille.pixel_shader = couleurs
        bitmaptools.arrayblit(bitmap, array.array("H", bytes(pixels)))


def taille_image(format):
    return TAILLE // 4 if format == NUANCES else TAILLE


def regle_ecran():
    """Allume la matrice, ou la met en pause si le port USB est relié à un PC."""
    matrix.brightness = 0 if supervisor.runtime.usb_connected else 1


def garde(pixels):
    """Enregistre l'image pour le prochain démarrage. Renvoie True si c'est réussi."""
    memoire = microcontroller.nvm
    matrix.brightness = 0
    try:
        if memoire[:TAILLE] != pixels:  # épargne la mémoire flash
            memoire[:TAILLE] = pixels
        return True
    except (OSError, RuntimeError, MemoryError):
        return False
    finally:
        regle_ecran()


def lit(taille):
    """Lit exactement `taille` octets, ou renvoie None si l'envoi s'interrompt."""
    tampon = bytearray(taille)
    vue = memoryview(tampon)
    recus = 0
    while recus < taille:
        nombre = liaison.readinto(vue[recus:])
        if not nombre:
            return None
        recus += nombre
    return tampon


def attend_marque(marques, delai=None):
    """Attend une des marques. Renvoie None si `delai` secondes sont passées."""
    debut = time.monotonic()
    fenetre = b""
    liaison.timeout = 0.005  # l'animation avance à l'heure
    while fenetre not in marques:
        fenetre = (fenetre + (liaison.read(1) or b""))[-4:]
        if delai is None:
            regle_ecran()
            fait_defiler()
        elif time.monotonic() - debut > delai:
            return None
    return fenetre


def recoit(taille_max):
    """Lit la suite d'un message. Renvoie None s'il est mal arrivé."""
    liaison.timeout = 0.5
    entete = lit(8)
    if entete is None:
        return None
    taille, controle = struct.unpack("<II", entete)
    if taille > taille_max:
        return None
    donnees = lit(taille)
    if donnees is None or binascii.crc32(donnees) != controle:
        return None
    return donnees


def recoit_animation():
    """Reçoit et enregistre une animation, avant l'allumage de la matrice."""
    with digitalio.DigitalInOut(OE) as oe:
        oe.switch_to_output(True)  # LED éteintes
        liaison.write(b"\nPRET\n")
        if attend_marque((ANIMATION,), 5) is None:
            return
        donnees = recoit(DEBUT + IMAGES_MAX * TAILLE)
        if not donnees or len(donnees) < DEBUT + TAILLE // 4:
            liaison.write(b"ERREUR\n")
            return
        try:
            storage.remount("/", False)  # refusé si le port USB est relié à un PC
            try:
                with open(FICHIER, "wb") as fichier:
                    fichier.write(donnees)
            finally:
                storage.remount("/", True)
            repere = ANIMATION + struct.pack("<I", binascii.crc32(donnees))
            microcontroller.nvm[:TAILLE] = repere + bytes(TAILLE - len(repere))
            liaison.write(b"OK\n")
        except (OSError, RuntimeError, MemoryError):
            liaison.write(b"ERREUR\n")


def charge():
    """Renvoie la durée d'une étape, le pas, le format, la couleur et les pixels."""
    pixels = microcontroller.nvm[:TAILLE]
    if pixels[:4] != ANIMATION:
        return 0, 0, NORMAL, (0, 0, 0), pixels
    try:
        donnees = bytearray(os.stat(FICHIER)[6])
        with open(FICHIER, "rb") as fichier:
            fichier.readinto(donnees)
        if binascii.crc32(donnees) == struct.unpack("<I", pixels[4:8])[0]:
            duree, pas, format, *couleur = struct.unpack(REGLAGES, donnees[:DEBUT])
            return duree, pas, format, couleur, memoryview(donnees)[DEBUT:]
    except (OSError, MemoryError):
        pass
    return 0, 0, NORMAL, (0, 0, 0), bytes(TAILLE)


def fait_defiler():
    """Fait avancer l'animation quand son tour arrive."""
    global position, suivante, duree
    if duree and time.monotonic_ns() >= suivante:
        position += pas
        if position + taille > len(images):
            position = 0
            if une_passe:
                duree = 0  # arrête l'animation
                affiche(bytes(TAILLE))
                return
        affiche(images[position:position + taille], format)
        suivante = time.monotonic_ns() + duree * 1000000


liaison = busio.UART(microcontroller.pin.GPIO43, microcontroller.pin.GPIO44,
                     baudrate=921600, receiver_buffer_size=16384)
if microcontroller.cpu.reset_reason == microcontroller.ResetReason.SOFTWARE:
    recoit_animation()  # redémarrage demandé par DEMANDE
duree, pas, format, couleur, images = charge()
une_passe, format = format & UNE_PASSE, format & ~UNE_PASSE
taille = taille_image(format)
position = 0

displayio.release_displays()
init_fm6126a()
matrix = rgbmatrix.RGBMatrix(
    width=WIDTH, height=HEIGHT, bit_depth=4, rgb_pins=RGB, addr_pins=ADDR,
    clock_pin=CLK, latch_pin=LAT, output_enable_pin=OE)
matrix.brightness = 0
display = framebufferio.FramebufferDisplay(matrix)

bitmap = displayio.Bitmap(WIDTH, HEIGHT, 65536)
couleurs = displayio.ColorConverter(input_colorspace=displayio.Colorspace.RGB565)
nuances = displayio.Palette(16)  # du noir à la couleur choisie
for i in range(16):
    nuances[i] = tuple(c * i // 15 for c in couleur)
scene = displayio.Group()
grille = displayio.TileGrid(bitmap, pixel_shader=couleurs)
scene.append(grille)
affiche(images[:taille], format)
display.root_group = scene

debut = time.monotonic()
while not supervisor.runtime.usb_connected and time.monotonic() - debut < 3:
    time.sleep(0.1)  # laisse au PC le temps de reconnaître la carte
regle_ecran()
suivante = time.monotonic_ns() + duree * 1000000

while True:
    marque = attend_marque((IMAGE, DEMANDE))
    if marque == DEMANDE:
        if supervisor.runtime.usb_connected:
            liaison.write(b"USB\n")
            continue
        liaison.write(b"ATTENDS\n")
        time.sleep(0.1)  # laisse partir la réponse
        microcontroller.reset()
    pixels = recoit(TAILLE)
    if pixels is None or len(pixels) != TAILLE:
        liaison.reset_input_buffer()
        liaison.write(b"ERREUR\n")
        continue
    duree = 0  # arrête l'animation
    affiche(pixels)
    gardee = garde(pixels)
    if supervisor.runtime.usb_connected:
        liaison.write(b"USB\n")
    else:
        liaison.write(b"OK\n" if gardee else b"TEMPORAIRE\n")
