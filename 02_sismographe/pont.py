#!/usr/bin/env python3
"""Pont du sismographe : micro:bit passerelle (USB série) -> MQTT.

- lit les lignes "prenom:valeur" écrites par la micro:bit passerelle ;
- publie les mesures brutes en JSON pour l'écran (config.TOPIC_DONNEES) ;
- pendant une manche, compose une ligne de texte par période et l'envoie
  à l'imprimante thermique (config.TOPIC_IMPRIMANTE).

Utilisation :
    python3 pont.py                     # avec la micro:bit passerelle branchée
    python3 pont.py --simulation 6      # 6 enfants imaginaires, sans micro:bit
    python3 pont.py --sans-mqtt         # affiche le ruban dans le terminal au lieu de l'envoyer
    python3 pont.py --texte "Bonjour"   # imprime un texte et quitte (tutoriel 1)

Commandes au clavier pendant l'exécution :
    d  démarrer une manche (imprime l'en-tête puis le ruban)
    s  arrêter la manche (imprime le pied de page)
    e  état des cartes détectées
    t <texte>  imprimer un texte libre
    q  quitter
"""
import argparse
import datetime
import json
import math
import random
import sys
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


def centrer(texte, largeur):
    texte = texte[:largeur]
    return " " * ((largeur - len(texte)) // 2) + texte


# ----------------------------------------------------------------------------- état partagé


class Etat:
    """Dernières mesures reçues de chaque carte."""

    def __init__(self):
        self.verrou = threading.Lock()
        self.cartes = {}            # nom -> {"dernier": v, "max": v depuis la dernière ligne, "vu": t}
        self.pistes = list(C.ENFANTS)
        self.manche_active = False
        self.debut_manche = None
        self.debut = time.monotonic()

    def recevoir(self, nom, valeur):
        nom = nom.strip().lower()[:8]
        if not nom:
            return
        maintenant = time.monotonic()
        with self.verrou:
            if nom not in self.cartes:
                print(f"[carte] nouvelle carte : {nom}")
            c = self.cartes.setdefault(nom, {"dernier": 0.0, "max": 0.0, "vu": maintenant})
            c["dernier"] = valeur
            c["max"] = max(c["max"], valeur)
            c["vu"] = maintenant
            # Une carte inconnue reçoit une piste, sauf pendant une manche (pistes figées).
            if not C.ENFANTS and not self.manche_active and nom not in self.pistes:
                self.pistes.append(nom)

    def present(self, c, maintenant):
        return c is not None and maintenant - c["vu"] <= C.DELAI_ABSENCE

    def lire_pour_ruban(self):
        """Maximum de chaque piste depuis la ligne précédente (None = carte absente)."""
        maintenant = time.monotonic()
        with self.verrou:
            valeurs = []
            for nom in self.pistes:
                c = self.cartes.get(nom)
                if self.present(c, maintenant):
                    valeurs.append(c["max"])
                    c["max"] = 0.0
                else:
                    valeurs.append(None)
            return list(self.pistes), valeurs

    def lire_pour_ecran(self):
        maintenant = time.monotonic()
        with self.verrou:
            noms = list(self.pistes) + [n for n in self.cartes if n not in self.pistes]
            v = {}
            for nom in noms:
                c = self.cartes.get(nom)
                v[nom] = round(c["dernier"]) if self.present(c, maintenant) else None
            return {
                "t": round(maintenant - self.debut, 2),
                "pistes": noms,
                "v": v,
                "manche": self.manche_active,
            }


# ----------------------------------------------------------------------------- mise en page du ruban


def largeur_piste(n):
    return max(3, C.LARGEUR_CARACTERES // max(1, n))


def ligne_ruban(valeurs):
    w = largeur_piste(len(valeurs))
    morceaux = []
    for v in valeurs:
        place = w - 2                       # "|" + trace + un espace de séparation
        if v is None:
            morceau = "|" + C.CARACTERE_ABSENT
        else:
            k = round(min(1.0, v / C.ECHELLE_MAX) * place)
            morceau = "|" + C.CARACTERE_TRACE * k
        morceaux.append(morceau.ljust(w))
    return "".join(morceaux)[: C.LARGEUR_CARACTERES].rstrip()


def entete(pistes):
    L = C.LARGEUR_CARACTERES
    w = largeur_piste(len(pistes))
    maintenant = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    lignes = [
        "=" * L,
        centrer("SISMOGRAPHE DE LA CLASSE", L),
        centrer(maintenant, L),
        "=" * L,
    ]
    if w - 1 >= 3:                          # les prénoms tiennent au-dessus des pistes
        lignes.append("".join(n.upper()[: w - 1].ljust(w) for n in pistes)[:L])
    else:                                   # trop de pistes : légende numérotée
        lignes.append("".join(str(i + 1)[: w - 1].ljust(w) for i in range(len(pistes)))[:L])
        for i, n in enumerate(pistes):
            lignes.append(f"{i + 1} = {n.upper()}")
    lignes.append("-" * L)
    return [sans_accents(l) for l in lignes]


def pied(duree):
    L = C.LARGEUR_CARACTERES
    m, s = divmod(int(duree), 60)
    return ["-" * L, centrer(f"FIN - {m} min {s:02d} s", L), "", "", ""]


# ----------------------------------------------------------------------------- MQTT


class Sortie:
    """Publie vers le broker, ou affiche dans le terminal avec --sans-mqtt."""

    def __init__(self, sans_mqtt, etat):
        self.sans_mqtt = sans_mqtt
        self.etat = etat
        self.client = None
        self.tampon = []
        self.verrou = threading.Lock()
        if sans_mqtt:
            return
        import paho.mqtt.client as mqtt
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=C.identifiant("pont"))
        except AttributeError:                       # paho-mqtt 1.x
            self.client = mqtt.Client(client_id=C.identifiant("pont"))
        if C.MQTT_UTILISATEUR:
            self.client.username_pw_set(C.MQTT_UTILISATEUR, C.MQTT_MOT_DE_PASSE)
        self.client.on_connect = self._connecte
        self.client.on_message = self._message
        self.client.connect(C.MQTT_HOTE, C.MQTT_PORT, keepalive=30)
        self.client.loop_start()

    def _connecte(self, client, *args):
        client.subscribe(C.TOPIC_COMMANDE)
        print(f"[mqtt] connecté à {C.MQTT_HOTE}:{C.MQTT_PORT}")

    def _message(self, client, userdata, msg):
        ordre = msg.payload.decode("utf-8", "ignore").strip().lower()
        if ordre == "demarrer":
            demarrer(self.etat, self)
        elif ordre == "arreter":
            arreter(self.etat, self)

    def imprimer(self, lignes, immediat=True):
        """Envoie des lignes à l'imprimante (regroupées si LIGNES_PAR_MESSAGE > 1)."""
        with self.verrou:
            self.tampon.extend(sans_accents(l) for l in lignes)
            if not (immediat or len(self.tampon) >= C.LIGNES_PAR_MESSAGE):
                return
            texte = "\n".join(self.tampon) + C.FIN_DE_LIGNE
            self.tampon = []
            if self.sans_mqtt:
                sys.stdout.write(texte)
                sys.stdout.flush()
            else:
                self.client.publish(C.TOPIC_IMPRIMANTE, texte.encode("utf-8"), qos=1)

    def donnees(self, paquet):
        if not self.sans_mqtt:
            self.client.publish(C.TOPIC_DONNEES, json.dumps(paquet), qos=0)

    def fermer(self):
        if self.client:
            time.sleep(0.5)
            self.client.loop_stop()
            self.client.disconnect()


# ----------------------------------------------------------------------------- manches


def demarrer(etat, sortie):
    with etat.verrou:
        if etat.manche_active:
            return
        if not etat.pistes:
            print("[manche] aucune carte détectée : rien à imprimer.")
            return
        pistes = list(etat.pistes)
        for c in etat.cartes.values():
            c["max"] = 0.0
    sortie.imprimer(entete(pistes))
    with etat.verrou:
        etat.manche_active = True
        etat.debut_manche = time.monotonic()
    print(f"[manche] démarrée avec {len(pistes)} piste(s) : {', '.join(pistes)}")


def arreter(etat, sortie):
    with etat.verrou:
        if not etat.manche_active:
            return
        etat.manche_active = False
        duree = time.monotonic() - etat.debut_manche
    sortie.imprimer(pied(duree))
    print("[manche] arrêtée.")


# ----------------------------------------------------------------------------- boucles


def boucle_periodique(periode, action, stop):
    prochain = time.monotonic()
    while not stop.is_set():
        prochain += periode
        action()
        attente = prochain - time.monotonic()
        if attente > 0:
            stop.wait(attente)
        else:
            prochain = time.monotonic()      # retard : on se recale sans rafale


def source_serie(etat, stop):
    import serial
    from serial.tools import list_ports

    def ecoute_quelque_chose(port):
        """Vrai si le port envoie des lignes "nom:valeur" (c'est la passerelle)."""
        try:
            with serial.Serial(port, C.VITESSE_SERIE, timeout=0.5) as essai:
                fin = time.monotonic() + 2
                while time.monotonic() < fin:
                    if b":" in essai.readline():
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
        # Plusieurs micro:bit branchées (ex. une carte enfant en train d'être flashée) :
        # on garde celle qui envoie des mesures.
        for port in microbits:
            if ecoute_quelque_chose(port):
                return port
        print(f"[série] {len(microbits)} micro:bit branchées ({', '.join(microbits)}) mais aucune n'envoie de mesure :"
              " cartes enfants allumées ? même groupe radio ?")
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
                    brut = liaison.readline().decode("utf-8", "ignore").strip()
                    if ":" not in brut:
                        continue
                    nom, _, valeur = brut.rpartition(":")
                    try:
                        etat.recevoir(nom, float(valeur))
                    except ValueError:
                        pass
        except Exception as erreur:            # câble débranché, port occupé…
            print(f"[série] {erreur} — reconnexion dans 2 s")
            if "multiple access" in str(erreur):
                print("[série] le port est peut-être pris ailleurs : onglet MakeCode connecté en USB,"
                      " console série, ou un autre pont.py")
            stop.wait(2)


def source_simulation(etat, stop, n):
    prenoms = ["lina", "tom", "zoe", "nour", "adam", "sara", "eli", "mila", "noa", "yanis", "ines", "hugo"]
    enfants = prenoms[:n]
    niveaux = {p: random.random() for p in enfants}
    t = 0.0
    while not stop.is_set():
        for i, p in enumerate(enfants):
            if random.random() < 0.02:          # l'enfant change d'humeur de temps en temps
                niveaux[p] = random.choice([0.0, 0.1, 0.4, 0.8, 1.2])
            vague = 0.5 + 0.5 * math.sin(t * 1.3 + i)
            etat.recevoir(p, max(0.0, niveaux[p] * vague * 1000 * random.uniform(0.6, 1.1)))
        t += 0.25
        stop.wait(0.25)


# ----------------------------------------------------------------------------- programme principal


def main():
    parser = argparse.ArgumentParser(description="Pont du sismographe micro:bit -> MQTT")
    parser.add_argument("--simulation", type=int, metavar="N", help="simuler N enfants sans micro:bit")
    parser.add_argument("--sans-mqtt", action="store_true", help="afficher le ruban dans le terminal")
    parser.add_argument("--texte", help="imprimer ce texte puis quitter")
    parser.add_argument("--duree", type=float, help="démarrer tout de suite et s'arrêter après N secondes")
    args = parser.parse_args()

    etat = Etat()
    sortie = Sortie(args.sans_mqtt, etat)

    if args.texte:
        sortie.imprimer([args.texte])
        sortie.fermer()
        return

    stop = threading.Event()
    if args.simulation:
        source = threading.Thread(target=source_simulation, args=(etat, stop, args.simulation), daemon=True)
    else:
        source = threading.Thread(target=source_serie, args=(etat, stop), daemon=True)
    source.start()

    def tic_ruban():
        if etat.manche_active:
            _, valeurs = etat.lire_pour_ruban()
            sortie.imprimer([ligne_ruban(valeurs)], immediat=False)

    def tic_ecran():
        sortie.donnees(etat.lire_pour_ecran())

    threading.Thread(target=boucle_periodique, args=(C.PERIODE_IMPRESSION, tic_ruban, stop), daemon=True).start()
    threading.Thread(target=boucle_periodique, args=(C.PERIODE_DONNEES, tic_ecran, stop), daemon=True).start()

    try:
        if args.duree:                         # mode automatique (tests, démonstration)
            time.sleep(1.5)
            demarrer(etat, sortie)
            time.sleep(args.duree)
            arreter(etat, sortie)
        else:
            print(__doc__.split("Commandes")[1])
            while True:
                commande = input("> ").strip()
                if commande == "d":
                    demarrer(etat, sortie)
                elif commande == "s":
                    arreter(etat, sortie)
                elif commande == "e":
                    paquet = etat.lire_pour_ecran()
                    for nom in paquet["pistes"]:
                        v = paquet["v"][nom]
                        print(f"  {nom:<8} {'absente' if v is None else v}")
                elif commande.startswith("t "):
                    sortie.imprimer([commande[2:]])
                elif commande == "q":
                    break
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        arreter(etat, sortie)
        stop.set()
        sortie.fermer()


if __name__ == "__main__":
    main()
