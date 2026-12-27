"""Dialogue avec la carte par son port UART (parfois marqué COM).

Le PC envoie : b"MPX1", taille (uint32), CRC32 (uint32), puis les pixels RGB565.
Les nombres sont petit-boutistes. La carte répond par une ligne :
OK (affichée et gardée), TEMPORAIRE (affichée seulement), USB (écran éteint, car le
port USB est relié à un PC) ou ERREUR (à renvoyer).
"""
import struct
import time
import zlib

import serial
from serial.tools import list_ports

from . import ErreurMagipixel

PORT_UART = (0x1A86, 0x55D3)
VITESSE = 921600
MARQUE = b"MPX1"
DELAI = 5
REDEMARRAGE = 6  # secondes : la carte se bloque parfois, puis redémarre seule
REPONSES = (b"OK", b"TEMPORAIRE", b"USB")


def trouve_port():
    for port in list_ports.comports():
        if (port.vid, port.pid) == PORT_UART:
            return port.device
    raise ErreurMagipixel(
        "Je ne trouve pas la carte. Branche le câble sur sa prise marquée UART ou COM.")


def envoie(pixels, port=None):
    """Envoie les pixels. Renvoie True si la carte a gardé l'image en mémoire."""
    port = port or trouve_port()
    message = MARQUE + struct.pack("<II", len(pixels), zlib.crc32(pixels)) + pixels
    try:
        with serial.Serial(port, VITESSE, timeout=DELAI, write_timeout=DELAI) as liaison:
            for attente in (REDEMARRAGE, 0):  # deux essais
                liaison.reset_input_buffer()
                liaison.write(message)
                reponse = liaison.readline().strip()
                if reponse in REPONSES:
                    break
                time.sleep(attente)
    except serial.SerialTimeoutException as erreur:
        raise ErreurMagipixel(
            "La carte n'écoute pas. Appuie sur son bouton RST, puis réessaie.") from erreur
    except (OSError, ValueError) as erreur:
        raise ErreurMagipixel(
            "Je n'arrive pas à parler à la carte. Ferme les autres programmes "
            "qui l'utilisent, rebranche le câble USB, puis réessaie.") from erreur
    if reponse in (b"OK", b"TEMPORAIRE"):
        return reponse == b"OK"
    if reponse == b"USB":
        raise ErreurMagipixel(
            "L'écran est en pause. Débranche le câble de la prise marquée USB "
            "pour le rallumer.")
    if reponse == b"ERREUR":
        raise ErreurMagipixel("L'envoi s'est mal passé. Relance la commande.")
    raise ErreurMagipixel(
        "La carte ne répond pas. Appuie sur son bouton RST, puis réessaie."
    ) from ValueError(f"réponse reçue sur {port} : {reponse!r}")
