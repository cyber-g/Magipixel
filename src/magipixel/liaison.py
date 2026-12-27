"""Dialogue avec la carte par son port UART (parfois marqué COM).

Image : le PC envoie b"MPX1", taille (uint32), CRC32 (uint32), puis les pixels RGB565.
Diaporama : le PC envoie b"MPXD". La carte répond ATTENDS, redémarre matrice éteinte et
répond PRET. Le PC envoie b"MPX2", taille, CRC32, puis la durée d'une image en
millisecondes (uint32) suivie des pixels de toutes les images.
Les nombres sont petit-boutistes. La carte termine par une ligne :
OK (affichée et gardée), TEMPORAIRE (affichée seulement), USB (écran éteint, car le
port USB est relié à un PC) ou ERREUR (à renvoyer).

Sources :
- pyserial : https://pyserial.readthedocs.io/en/latest/pyserial_api.html
- Recherche des ports : https://pyserial.readthedocs.io/en/latest/tools.html
- struct et formats binaires : https://docs.python.org/fr/3/library/struct.html
"""
import struct
import time
import zlib

import serial
from serial.tools import list_ports

from . import ErreurMagipixel

PORT_UART = (0x1A86, 0x55D3)
VITESSE = 921600
IMAGE, DEMANDE, DIAPORAMA = b"MPX1", b"MPXD", b"MPX2"
DELAI = 5
ENREGISTREMENT = 60  # secondes : délai maximal pour garder un diaporama
REDEMARRAGE = 6  # secondes : la carte se bloque parfois, puis redémarre seule
REPONSES = (b"OK", b"TEMPORAIRE", b"USB")


def trouve_port():
    for port in list_ports.comports():
        if (port.vid, port.pid) == PORT_UART:
            return port.device
    raise ErreurMagipixel(
        "Je ne trouve pas la carte. Branche le câble sur sa prise marquée UART ou COM.")


def prepare(marque, donnees):
    return marque + struct.pack("<II", len(donnees), zlib.crc32(donnees)) + donnees


def demande(liaison, message):
    """Envoie un message et renvoie la réponse de la carte."""
    liaison.reset_input_buffer()
    liaison.write(message)
    return liaison.readline().strip()


def envoie(pixels, port=None):
    """Envoie une image. Renvoie True si la carte l'a gardée en mémoire."""
    message = prepare(IMAGE, pixels)
    return dialogue(lambda liaison: demande(liaison, message), DELAI, port)


def envoie_diaporama(images, duree, port=None):
    """Envoie des images à afficher en boucle, `duree` secondes chacune."""
    donnees = struct.pack("<I", int(duree * 1000)) + b"".join(images)
    message = prepare(DIAPORAMA, donnees)

    def echange(liaison):
        liaison.timeout = DELAI
        reponse = demande(liaison, DEMANDE)
        if reponse != b"ATTENDS":
            return reponse
        for _ in range(5):  # les messages de démarrage de la puce précèdent PRET
            reponse = liaison.readline().strip()
            if reponse.endswith(b"PRET"):
                liaison.timeout = ENREGISTREMENT
                return demande(liaison, message)
        return reponse

    return dialogue(echange, DELAI + len(message) / 50000, port)


def dialogue(echange, delai_envoi, port):
    """Mène un échange avec la carte, et le recommence une fois s'il échoue."""
    port = port or trouve_port()
    try:
        with serial.Serial(port, VITESSE, timeout=DELAI,
                           write_timeout=delai_envoi) as liaison:
            for attente in (REDEMARRAGE, 0):  # deux essais
                reponse = echange(liaison)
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
