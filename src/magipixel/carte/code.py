"""Reçoit des images 64x64 par le port UART et les affiche (matrice HUB75, ESP32-S3).

Matériel : ESP32-S3 N16R8 et adaptateur Seengreat RGB Matrix (E) V2.x.
Le protocole est décrit dans liaison.py, côté PC.

La puce se bloque si sa mémoire flash travaille pendant que la matrice est pilotée.
La matrice est donc en pause pendant l'enregistrement d'une image, et tant que le
port USB est relié à un PC, qui peut lire ou écrire sur CIRCUITPY à tout moment.
"""
import array
import binascii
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
import supervisor

WIDTH = HEIGHT = 64
TAILLE = WIDTH * HEIGHT * 2
MARQUE = b"MPX1"
RGB = (board.GPIO18, board.GPIO8, board.GPIO17,   # R1 G1 B1
       board.GPIO16, board.GPIO1, board.GPIO15)   # R2 G2 B2
ADDR = (board.GPIO7, board.GPIO48, board.GPIO6, board.GPIO47, board.GPIO2)  # A B C D E
CLK, LAT, OE = board.GPIO5, board.GPIO21, board.GPIO4


def init_fm6126a():
    """Active les pilotes FM6126A du panneau."""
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


def affiche(pixels):
    bitmaptools.arrayblit(bitmap, array.array("H", pixels))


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


def lit(liaison, taille):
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


def attend_marque(liaison):
    fenetre = b""
    while fenetre != MARQUE:
        fenetre = (fenetre + (liaison.read(1) or b""))[-len(MARQUE):]
        regle_ecran()


def recoit(liaison):
    """Attend une image. Renvoie ses pixels, ou None si elle est mal arrivée."""
    attend_marque(liaison)
    entete = lit(liaison, 8)
    if entete is None:
        return None
    taille, controle = struct.unpack("<II", entete)
    if taille != TAILLE:
        return None
    pixels = lit(liaison, taille)
    if pixels is None or binascii.crc32(pixels) != controle:
        return None
    return pixels


displayio.release_displays()
init_fm6126a()
matrix = rgbmatrix.RGBMatrix(
    width=WIDTH, height=HEIGHT, bit_depth=4, rgb_pins=RGB, addr_pins=ADDR,
    clock_pin=CLK, latch_pin=LAT, output_enable_pin=OE)
matrix.brightness = 0
display = framebufferio.FramebufferDisplay(matrix)

bitmap = displayio.Bitmap(WIDTH, HEIGHT, 65536)
couleurs = displayio.ColorConverter(input_colorspace=displayio.Colorspace.RGB565)
scene = displayio.Group()
scene.append(displayio.TileGrid(bitmap, pixel_shader=couleurs))
affiche(microcontroller.nvm[:TAILLE])
display.root_group = scene

debut = time.monotonic()
while not supervisor.runtime.usb_connected and time.monotonic() - debut < 3:
    time.sleep(0.1)  # laisse au PC le temps de reconnaître la carte
regle_ecran()

liaison = busio.UART(microcontroller.pin.GPIO43, microcontroller.pin.GPIO44,
                     baudrate=921600, timeout=0.5, receiver_buffer_size=16384)
while True:
    pixels = recoit(liaison)
    if pixels is None:
        liaison.reset_input_buffer()
        liaison.write(b"ERREUR\n")
        continue
    affiche(pixels)
    gardee = garde(pixels)
    if supervisor.runtime.usb_connected:
        liaison.write(b"USB\n")
    else:
        liaison.write(b"OK\n" if gardee else b"TEMPORAIRE\n")
