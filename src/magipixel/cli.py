"""Commandes de magipixel."""
import argparse
import sys
import traceback

from . import ErreurMagipixel, image, liaison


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
    contenu = image.ecrit(" ".join(options.texte), options.couleur)
    envoie(contenu, options, "Ton texte est affiché !")


def efface(options):
    envoie(image.noire(), options, "L'écran est effacé !")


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
    commande.add_argument("--couleur", default="blanc",
                          help=", ".join(image.COULEURS))
    commande.set_defaults(action=ecris)
    commande = commandes.add_parser("efface", parents=[communes],
                                    help="efface l'écran")
    commande.set_defaults(action=efface)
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
