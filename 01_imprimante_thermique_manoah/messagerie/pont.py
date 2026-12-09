#!/usr/bin/env python3
"""Pont de la messagerie : micro:bit passerelle (USB série) -> MQTT -> imprimante.

- lit les paquets radio recopiés par la micro:bit passerelle ("serie:paquet") ;
- recolle les morceaux de chaque message (la radio limite un paquet à 19 caractères) ;
- envoie le message mis en page à l'imprimante thermique (config.TOPIC_IMPRIMANTE).

Version simple (carte_simple.js) : un seul paquet "lina:Bonjour !" (19 caractères en tout).

Version longue (carte_message.js), paquets envoyés pour un message :
    "#lina"                  début du message, avec le prénom
    ">Bonjour tout le mon"   un morceau de texte (18 caractères maximum), autant que nécessaire
    "."                      fin du message

Utilisation :
    python3 pont.py                     # avec la micro:bit passerelle branchée
    python3 pont.py --simulation        # messages imaginaires, sans micro:bit
    python3 pont.py --sans-mqtt         # affiche les tickets dans le terminal au lieu de les imprimer
    python3 pont.py --texte "Bonjour"   # imprime un texte et quitte

Commandes au clavier pendant l'exécution :
    t <texte>  imprimer un texte libre
    q  quitter
"""
import argparse
import random
import sys
import textwrap
import threading
import time
import unicodedata

import config as C

# ----------------------------------------------------------------------------- outils


def sans_accents(texte):
    if not C.ASCII_SEULEMENT:
        return texte
    normal = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in normal if not unicodedata.combining(c)).encode("ascii", "replace").decode()


def ticket(nom, texte):
    """Met un message en page pour le papier : "nom : texte", coupé aux mots, puis une marge."""
    texte = " ".join(texte.split())[: C.LONGUEUR_MAX]
    lignes = textwrap.wrap(f"{nom} : {texte}", C.LARGEUR_CARACTERES)
    lignes += [""] * C.LIGNES_APRES_MESSAGE
    return lignes


# ----------------------------------------------------------------------------- sortie vers l'imprimante


class Sortie:
    """Publie vers le broker, ou affiche dans le terminal avec --sans-mqtt."""

    def __init__(self, sans_mqtt):
        self.sans_mqtt = sans_mqtt
        self.client = None
        self.verrou = threading.Lock()
        if sans_mqtt:
            return
        import paho.mqtt.client as mqtt
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=C.identifiant())
        except AttributeError:                       # paho-mqtt 1.x
            self.client = mqtt.Client(client_id=C.identifiant())
        if C.MQTT_UTILISATEUR:
            self.client.username_pw_set(C.MQTT_UTILISATEUR, C.MQTT_MOT_DE_PASSE)
        self.client.on_connect = lambda *args: print(f"[mqtt] connecté à {C.MQTT_HOTE}:{C.MQTT_PORT}")
        self.client.connect(C.MQTT_HOTE, C.MQTT_PORT, keepalive=30)
        self.client.loop_start()

    def imprimer(self, lignes):
        # Le "\n" final est nécessaire : l'imprimante ESP32 n'ajoute pas de saut de ligne.
        texte = "\n".join(sans_accents(l) for l in lignes) + "\n"
        with self.verrou:
            if self.sans_mqtt:
                sys.stdout.write(texte)
                sys.stdout.flush()
            else:
                self.client.publish(C.TOPIC_IMPRIMANTE, texte.encode("utf-8"), qos=1)

    def fermer(self):
        if self.client:
            time.sleep(0.5)
            self.client.loop_stop()
            self.client.disconnect()


# ----------------------------------------------------------------------------- assemblage des messages


class Courrier:
    """Recolle les morceaux reçus de chaque carte (repérée par son numéro de série)."""

    def __init__(self, sortie):
        self.sortie = sortie
        self.verrou = threading.Lock()
        self.en_cours = {}          # serie -> {"nom", "morceaux", "vu"}
        self.dernier_envoi = {}     # serie -> heure du dernier message imprimé

    def recevoir(self, serie, paquet):
        maintenant = time.monotonic()
        with self.verrou:
            if paquet.startswith("#"):                       # début : un message précédent sans fin part tel quel
                self._terminer(serie)
                self.en_cours[serie] = {"nom": paquet[1:].strip()[:8] or "?", "morceaux": [], "vu": maintenant}
            elif paquet.startswith(">") and serie in self.en_cours:
                m = self.en_cours[serie]
                m["morceaux"].append(paquet[1:])
                m["vu"] = maintenant
            elif paquet == ".":
                self._terminer(serie)
            elif ":" in paquet:                              # version simple : un seul paquet "lina:Bonjour"
                nom, _, texte = paquet.partition(":")
                self._imprimer("nom:" + nom, nom.strip()[:8] or "?", texte)

    def verifier_incomplets(self):
        """Imprime les messages dont le paquet de fin s'est perdu."""
        maintenant = time.monotonic()
        with self.verrou:
            for serie in [s for s, m in self.en_cours.items() if maintenant - m["vu"] > C.DELAI_MESSAGE_INCOMPLET]:
                self._terminer(serie)

    def _terminer(self, serie):
        m = self.en_cours.pop(serie, None)
        if not m or not m["morceaux"]:
            return
        self._imprimer(serie, m["nom"], "".join(m["morceaux"]))

    def _imprimer(self, cle, nom, texte):
        """cle repère la carte pour l'anti-rafale : numéro de série, ou prénom pour la version simple."""
        maintenant = time.monotonic()
        if maintenant - self.dernier_envoi.get(cle, -1e9) < C.DELAI_ENTRE_MESSAGES:
            print(f"[message] {nom} : ignoré (trop rapproché du précédent) — {texte!r}")
            return
        self.dernier_envoi[cle] = maintenant
        print(f"[message] {nom} : {texte}")
        self.sortie.imprimer(ticket(nom, texte))


# ----------------------------------------------------------------------------- sources


def source_serie(courrier, stop):
    import serial
    from serial.tools import list_ports

    def est_la_passerelle(port):
        """La passerelle écrit "passerelle" chaque seconde, même sans message."""
        try:
            with serial.Serial(port, C.VITESSE_SERIE, timeout=0.5) as essai:
                fin = time.monotonic() + 3
                while time.monotonic() < fin:
                    ligne = essai.readline()
                    if b"passerelle" in ligne or b":" in ligne:
                        return True
        except Exception:
            pass
        return False

    def trouver_port():
        if C.PORT_SERIE:
            return C.PORT_SERIE
        microbits = [p.device for p in list_ports.comports() if p.vid == 0x0D28]  # identifiant USB des micro:bit
        if len(microbits) <= 1:
            return microbits[0] if microbits else None
        # Plusieurs micro:bit branchées (ex. une carte en train d'être flashée) : on garde la passerelle.
        for port in microbits:
            if est_la_passerelle(port):
                return port
        print(f"[série] {len(microbits)} micro:bit branchées ({', '.join(microbits)}) mais aucune n'est"
              " la passerelle : est-elle bien flashée avec passerelle.js ?")
        return None

    while not stop.is_set():
        port = trouver_port()
        if not port:
            print("[série] micro:bit passerelle introuvable, nouvel essai dans 2 s…")
            stop.wait(2)
            continue
        try:
            with serial.Serial(port, C.VITESSE_SERIE, timeout=1) as liaison:
                print(f"[série] connecté à {port}")
                while not stop.is_set():
                    brut = liaison.readline().decode("utf-8", "ignore").rstrip("\r\n")
                    serie, deux_points, paquet = brut.partition(":")
                    if deux_points:
                        courrier.recevoir(serie, paquet)
        except Exception as erreur:            # câble débranché, port occupé…
            print(f"[série] {erreur} — reconnexion dans 2 s")
            if "multiple access" in str(erreur):
                print("[série] le port est peut-être pris ailleurs : onglet MakeCode connecté en USB,"
                      " console série, ou un autre pont.py")
            stop.wait(2)


def source_simulation(courrier, stop):
    exemples = {
        "lina": "Bonjour l'imprimante !",
        "tom": "J'ai fini mon exercice, est-ce que je peux aider quelqu'un ?",
        "zoe": "Vive le fablab",
    }
    while not stop.is_set():
        nom, texte = random.choice(list(exemples.items()))
        serie = str(hash(nom) % 100000)
        courrier.recevoir(serie, "#" + nom)
        for i in range(0, len(texte), 18):          # mêmes morceaux que la carte micro:bit
            courrier.recevoir(serie, ">" + texte[i : i + 18])
        courrier.recevoir(serie, ".")
        stop.wait(random.uniform(3, 8))


# ----------------------------------------------------------------------------- programme principal


def main():
    parser = argparse.ArgumentParser(description="Messagerie micro:bit -> MQTT -> imprimante")
    parser.add_argument("--simulation", action="store_true", help="messages imaginaires, sans micro:bit")
    parser.add_argument("--sans-mqtt", action="store_true", help="afficher les tickets dans le terminal")
    parser.add_argument("--texte", help="imprimer ce texte puis quitter")
    parser.add_argument("--duree", type=float, help="s'arrêter après N secondes")
    args = parser.parse_args()

    sortie = Sortie(args.sans_mqtt)
    if args.texte:
        sortie.imprimer([args.texte])
        sortie.fermer()
        return

    courrier = Courrier(sortie)
    stop = threading.Event()
    source = source_simulation if args.simulation else source_serie
    threading.Thread(target=source, args=(courrier, stop), daemon=True).start()

    def surveiller():
        while not stop.wait(0.5):
            courrier.verifier_incomplets()

    threading.Thread(target=surveiller, daemon=True).start()

    try:
        if args.duree:
            time.sleep(args.duree)
        else:
            print(__doc__.split("Commandes")[1])
            while True:
                commande = input("> ").strip()
                if commande.startswith("t "):
                    sortie.imprimer([commande[2:]])
                elif commande == "q":
                    break
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop.set()
        sortie.fermer()


if __name__ == "__main__":
    main()
