"""Installation de CircuitPython et du programme de la carte, par le port UART.

CircuitPython est téléchargé sans changement depuis circuitpython.org. Seul son
amorçage est modifié, et seulement pour la puce flash XMC 20 7018 : voir
corrige_amorcage().

Sources :
- Firmware : https://circuitpython.org/board/yd_esp32_s3_n16r8/
- esptool : https://docs.espressif.com/projects/esptool/en/latest/esp32s3/
- Format de l'amorçage (segments, somme de contrôle, SHA-256) :
  https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/firmware-image-format.html
- Table des partitions :
  https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/partition-tables.html
- Format FAT16 : http://elm-chan.org/docs/fat_e.html
"""
import hashlib
import os
import re
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from . import ErreurMagipixel

PROGRAMME = Path(__file__).parent / "carte" / "code.py"
VERSION_ESSAYEE = "11.0.1"
DERNIERE = "https://github.com/adafruit/circuitpython/releases/latest"
FIRMWARE = ("https://downloads.circuitpython.org/bin/yd_esp32_s3_n16r8/fr/"
            "adafruit-circuitpython-yd_esp32_s3_n16r8-fr-{}.bin")
# Début de bootloader_flash_xmc_startup(), compilé pour l'ESP32-S3 (Xtensa) :
#   36 41 00   entry            début de la fonction
#   (12 octets)                 appel de is_xmc_chip_strict(), réponse dans a10
#   16 3a 00   beqz a10, ...    puce inconnue : saute au contrôle qui échoue
#   0c 02      movi.n a2, 0     réponse ESP_OK
#   1d f0      retw.n           fin de la fonction
REFUS = re.compile(rb"(\x36\x41\x00.{12})\x16\x3a\x00(?=\x0c\x02\x1d\xf0)", re.DOTALL)
NOP = b"\xf0\x20\x00"
TABLE = 0x8000  # adresse de la table des partitions, juste après l'amorçage
SECTEUR = 512
GRAPPE = 4 * SECTEUR


def esptool(port, *arguments):
    commande = [sys.executable, "-m", "esptool", "--chip", "esp32s3", "--port", port,
                "--baud", "921600", *arguments]
    resultat = subprocess.run(commande, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              encoding="utf-8", errors="replace",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if resultat.returncode:
        raise ErreurMagipixel(
            "Je n'arrive pas à préparer la carte. Maintiens son bouton BOOT, appuie une "
            "fois sur RST, relâche BOOT, puis relance la commande."
        ) from RuntimeError(resultat.stdout)
    return resultat.stdout


def verifie_carte(port):
    """Contrôle le modèle de la carte. Renvoie True si sa puce flash est la XMC 20 7018."""
    infos = esptool(port, "flash-id")
    if not re.search(r"flash size:\s*16MB", infos) or "PSRAM 8MB" not in infos:
        raise ErreurMagipixel(
            "Cette carte n'est pas le bon modèle. Il faut une ESP32-S3 N16R8."
        ) from RuntimeError(infos)
    return bool(re.search(r"Manufacturer:\s*20\b", infos)
                and re.search(r"Device:\s*7018\b", infos))


def telecharge(version=None):
    """Renvoie la version (la dernière stable par défaut) et son contenu."""
    try:
        if version is None:
            with urllib.request.urlopen(DERNIERE, timeout=30) as page:
                version = page.geturl().rsplit("/", 1)[-1]
        with urllib.request.urlopen(FIRMWARE.format(version), timeout=60) as reponse:
            firmware = reponse.read()
            empreinte = reponse.headers.get("ETag", "").strip('"')
    except urllib.error.HTTPError as erreur:
        raise ErreurMagipixel(
            f"Je ne trouve pas CircuitPython {version} pour ta carte. "
            f"Essaie : magipixel installe --version {VERSION_ESSAYEE}") from erreur
    except OSError as erreur:
        raise ErreurMagipixel("Je n'arrive pas à télécharger CircuitPython. "
                              "Vérifie ta connexion à Internet, puis réessaie.") from erreur
    if hashlib.md5(firmware).hexdigest() != empreinte:
        raise ErreurMagipixel("Le téléchargement est abîmé. Relance la commande.")
    return version, firmware


def corrige_amorcage(firmware):
    """Fait accepter la puce flash XMC 20 7018 par l'amorçage.

    Code d'origine : bootloader_flash_xmc_startup(), dans ESP-IDF (licence Apache 2.0),
    version utilisée par CircuitPython 11.0.1 :
    https://github.com/adafruit/esp-idf/blob/cb7331710226bb08461b1bde337f87610e5c53a9/components/bootloader_support/bootloader_flash/src/bootloader_flash.c#L942
    Cette puce manque dans la liste de is_xmc_chip_strict() : la fonction renvoie
    ESP_FAIL et la carte redémarre en boucle.

    Modifications :
    1. Le saut « beqz » devient « nop » : la fonction renvoie toujours ESP_OK.
    2. La somme de contrôle et l'empreinte SHA-256 de l'amorçage sont recalculées.
    """
    amorcage, remplacements = REFUS.subn(rb"\g<1>" + NOP, firmware[:TABLE])
    if remplacements != 1:
        raise ErreurMagipixel(
            "Cette version de CircuitPython ne convient pas à ta carte. "
            f"Essaie : magipixel installe --version {VERSION_ESSAYEE}")
    amorcage = bytearray(amorcage)
    position, controle = 24, 0xEF
    for _ in range(amorcage[1]):  # segments de l'image
        taille = struct.unpack_from("<I", amorcage, position + 4)[0]
        position += 8
        for octet in amorcage[position:position + taille]:
            controle ^= octet
        position += taille
    fin = (position // 16 + 1) * 16
    amorcage[fin - 1] = controle
    amorcage[fin:fin + 32] = hashlib.sha256(amorcage[:fin]).digest()
    return bytes(amorcage) + firmware[TABLE:]


def trouve_disque(firmware):
    """Renvoie l'adresse et la taille de la partition CIRCUITPY."""
    for position in range(TABLE, TABLE + 0xC00, 32):
        marque, adresse, taille, nom = struct.unpack_from("<2s2xII16s", firmware, position)
        if marque == b"\xaa\x50" and nom.rstrip(b"\0") == b"user_fs":
            return adresse, taille
    raise ErreurMagipixel(
        "Cette version de CircuitPython ne convient pas à ta carte. "
        f"Essaie : magipixel installe --version {VERSION_ESSAYEE}")


def cree_disque(taille, contenu):
    """Renvoie le début d'un disque FAT16 nommé CIRCUITPY, qui contient code.py."""
    reserves, racine = 8, 32  # en secteurs
    secteurs = taille // SECTEUR
    fat = -(-(taille // GRAPPE + 2) * 2 // SECTEUR)
    fat += -fat % 4  # aligne les données sur les blocs de la mémoire flash
    amorce = struct.pack(
        "<3s8sHBHBHHBHHHII", b"\xeb\x3c\x90", b"MSDOS5.0", SECTEUR, GRAPPE // SECTEUR,
        reserves, 2, racine * SECTEUR // 32, secteurs if secteurs < 65536 else 0, 0xF8,
        fat, 63, 255, 0, 0 if secteurs < 65536 else secteurs)
    amorce += struct.pack("<BBBI11s8s", 0x80, 0, 0x29, 0x4D504958, b"CIRCUITPY  ",
                          b"FAT16   ")
    amorce = amorce.ljust(510, b"\0") + b"\x55\xaa"
    grappes = -(-len(contenu) // GRAPPE)
    chaine = [0xFFF8, 0xFFFF, *range(3, grappes + 2), 0xFFFF]
    table = struct.pack(f"<{len(chaine)}H", *chaine).ljust(fat * SECTEUR, b"\0")
    date = (2026 - 1980) << 9 | 1 << 5 | 1
    fiche = "<11sBBBHHHHHHHI"
    dossier = struct.pack(fiche, b"CIRCUITPY  ", 0x08, 0, 0, 0, 0, 0, 0, 0, date, 0, 0)
    dossier += struct.pack(fiche, b"CODE    PY ", 0x20, 0x18, 0, 0, date, date, 0, 0,
                           date, 2, len(contenu))  # 0x18 : nom en minuscules
    return (amorce.ljust(reserves * SECTEUR, b"\0") + table * 2
            + dossier.ljust(racine * SECTEUR, b"\0")
            + contenu.ljust(grappes * GRAPPE, b"\0"))


def installe(port, firmware, puce_xmc):
    """Efface la carte, puis écrit CircuitPython et le programme."""
    adresse, taille = trouve_disque(firmware)
    if puce_xmc:
        firmware = corrige_amorcage(firmware)
    with tempfile.TemporaryDirectory() as dossier:
        systeme, disque = Path(dossier, "systeme.bin"), Path(dossier, "disque.bin")
        systeme.write_bytes(firmware)
        disque.write_bytes(cree_disque(taille, PROGRAMME.read_bytes()))
        esptool(port, "write-flash", "--erase-all", "0x0", str(systeme),
                hex(adresse), str(disque))
