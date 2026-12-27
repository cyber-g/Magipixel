"""Commandes de magipixel.

Source : https://docs.python.org/fr/3/library/argparse.html
"""
import argparse
import sys
import time
import traceback

from PIL import Image

from . import ErreurMagipixel, image, installation, liaison


class Analyseur(argparse.ArgumentParser):
    def error(self, message):
        print("Je n'ai pas compris la commande. Essaie : magipixel montre chat.png",
              file=sys.stderr)
        if "--debug" in sys.argv:
            print(message, file=sys.stderr)
        raise SystemExit(2)


def envoie(contenu, options, message):
    print(message if liaison.envoie(image.en_rgb565(contenu), options.port) else
          f"{message} La carte ne s'en souviendra pas une fois éteinte. "
          "Pour qu'elle s'en souvienne, relance la commande.")


def montre(options):
    envoie(image.ouvre(options.image), options, "Ton image est affichée !")


def ecris(options):
    texte = " ".join(options.texte)
    if options.long or options.defile or options.hauteur or options.unepasse:
        return defile(texte, options)
    contenu, lisible = image.ecrit(texte, options.couleur or "blanc")
    envoie(contenu, options, "Ton texte est affiché !")
    if not lisible:
        print(f"Tes lettres sont toutes petites. {image.CONSEIL}")


def defile(texte, options):
    effet = (options.defile or "H").upper()
    if effet not in ("H", "V", "SW"):
        raise ErreurMagipixel("Je ne connais pas cet effet. Choisis : H, V ou SW.")
    try:
        hauteur = float((options.hauteur or ("0.4" if effet == "SW" else "0.2")).replace(",", "."))
    except ValueError:
        hauteur = 0
    if not 0.1 <= hauteur <= 1:
        raise ErreurMagipixel(
            "La hauteur va de 0.1 (petit) à 1 (tout l'écran). Essaie : --hauteur 0.3")
    couleur = options.couleur or ("doré" if effet == "SW" else "blanc")
    if effet == "H":  # lignes et colonnes échangées : la carte avance de 2 colonnes
        bande = image.defile_horizontal(texte, couleur, hauteur)
        pixels = image.en_rgb565(bande.transpose(Image.Transpose.TRANSPOSE))
        reglages = {"duree": 0.03, "pas": 2 * liaison.LIGNE, "format": liaison.COUCHE}
    elif effet == "V":
        pixels = image.en_rgb565(image.defile_vertical(texte, couleur, hauteur))
        reglages = {"duree": 0.08, "pas": liaison.LIGNE, "format": liaison.NORMAL}
    else:
        nuances = {"format": liaison.NUANCES, "couleur": image.trouve_couleur(couleur)}
        pixels = b"".join(map(image.en_nuances, image.defile_espace(texte, hauteur, options.unepasse)))
        reglages = {"duree": 0.02, "pas": liaison.ECRAN_NUANCES, **nuances}
        print("Cet effet est long à envoyer : attends une ou deux minutes.")
    if options.unepasse:
        reglages["format"] += liaison.UNE_PASSE
    print("J'envoie ton texte. L'écran s'éteint un moment, c'est normal.", flush=True)
    liaison.envoie_animation(pixels, port=options.port, **reglages)
    print("Ton texte passe une fois, puis l'écran reste noir." if options.unepasse else
          "Ton texte défile ! Il marche aussi sans l'ordinateur.")


def efface(options):
    envoie(image.noire(), options, "L'écran est effacé !")


def diaporama(options):
    try:
        duree = float(options.duree.replace(",", "."))
    except ValueError:
        duree = 0
    if not 1 <= duree <= 3600:
        raise ErreurMagipixel(
            "La durée est un nombre de secondes, de 1 à 3600. Essaie : --duree 5")
    images = [image.en_rgb565(image.ouvre(chemin))
              for chemin in image.trouve_images(options.images)]
    print("J'envoie tes images. L'écran s'éteint un moment, c'est normal.", flush=True)
    liaison.envoie_animation(b"".join(images), duree, port=options.port)
    print("Ton diaporama est lancé ! Il marche aussi sans l'ordinateur.")


def installe(options):
    port = options.port or liaison.trouve_port()
    print("Je regarde ta carte...", flush=True)
    puce_xmc = installation.verifie_carte(port)
    print("Tout ce qui est sur la carte sera effacé.")
    if input("Tape oui pour continuer : ").strip().lower() != "oui":
        print("D'accord, je ne change rien.")
        return
    print("Je télécharge CircuitPython...", flush=True)
    version, firmware = installation.telecharge(options.version)
    print(f"J'installe CircuitPython {version}. Attends quelques minutes et ne "
          "débranche rien.", flush=True)
    installation.installe(port, firmware, puce_xmc)
    time.sleep(8)  # la carte démarre
    liaison.envoie(image.en_rgb565(image.ecrit("Bonjour !", "vert")[0]), port)
    print("Ta carte est prête ! Elle te dit bonjour sur l'écran.")


def lit_options():
    communes = argparse.ArgumentParser(add_help=False)
    communes.add_argument("--port", help="port de la carte, par exemple COM3")
    communes.add_argument("--debug", action="store_true",
                          help="affiche les détails techniques")

    analyseur = Analyseur(prog="magipixel",
                          description="Affiche tes images sur la matrice LED.")
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    commande = commandes.add_parser("montre", parents=[communes],
                                    help="affiche une image")
    commande.add_argument("image", help="ton image, par exemple chat.png")
    commande.set_defaults(action=montre)
    commande = commandes.add_parser("ecris", parents=[communes],
                                    help="affiche un texte")
    commande.add_argument("texte", nargs="+", help='ton texte, par exemple "Bonjour"')
    commande.add_argument("--couleur", help=", ".join(image.COULEURS))
    commande.add_argument("--long", action="store_true",
                          help="fait défiler un long texte")
    commande.add_argument("--defile", "--défile", metavar="EFFET",
                          help="H : vers la gauche, V : vers le haut, "
                          "SW : vers l'espace")
    commande.add_argument("--unepasse", action="store_true",
                          help="fait passer le texte une seule fois, puis éteint l'écran")
    commande.add_argument("--hauteur", help="hauteur des lettres qui défilent, "
                          "de 0.1 à 1 (0.2 par défaut, 0.4 pour SW)")
    commande.set_defaults(action=ecris)
    commande = commandes.add_parser("efface", parents=[communes],
                                    help="efface l'écran")
    commande.set_defaults(action=efface)
    commande = commandes.add_parser("diaporama", parents=[communes],
                                    help="affiche plusieurs images en boucle")
    commande.add_argument("images", nargs="+", help="tes images, ou leur dossier")
    commande.add_argument("--duree", default="5",
                          help="secondes par image (5 par défaut)")
    commande.set_defaults(action=diaporama)
    commande = commandes.add_parser("installe", parents=[communes],
                                    help="prépare une carte neuve")
    commande.add_argument("--version", help="version de CircuitPython, par exemple "
                          f"{installation.VERSION_ESSAYEE} (la dernière par défaut)")
    commande.set_defaults(action=installe)
    return analyseur.parse_args()


def main():
    options = lit_options()
    try:
        options.action(options)
    except ErreurMagipixel as erreur:
        print(erreur, file=sys.stderr)
        if options.debug:
            traceback.print_exc()
        return 1
    return 0
