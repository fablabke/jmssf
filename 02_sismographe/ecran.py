#!/usr/bin/env python3
"""Écran du sismographe : graphique en direct, axes noirs sur fond blanc,
une ligne de couleur par enfant.

S'abonne au topic config.TOPIC_DONNEES publié par pont.py.

Touches :
    Espace   démarrer / arrêter une manche (imprime sur le ruban)
    F        plein écran
    Échap    quitter
"""
import collections
import json
import threading
import time

import pygame

import config as C

FOND = (255, 255, 255)
NOIR = (0, 0, 0)
GRIS = (150, 150, 150)
MARGE_G, MARGE_D, MARGE_H, MARGE_B = 90, 200, 60, 70


def couleur(i):
    h = C.COULEURS[i % len(C.COULEURS)].lstrip("#")
    return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4))


class Donnees:
    """Historique des mesures reçues par MQTT."""

    def __init__(self):
        self.verrou = threading.Lock()
        self.series = collections.defaultdict(collections.deque)   # nom -> deque[(t, v)]
        self.pistes = []
        self.manche = False
        self.dernier_t = None
        self.recu = 0.0

    def ajouter(self, paquet):
        t = paquet["t"]
        with self.verrou:
            self.pistes = paquet["pistes"]
            self.manche = paquet.get("manche", False)
            self.dernier_t = t
            self.recu = time.monotonic()
            for nom, v in paquet["v"].items():
                serie = self.series[nom]
                serie.append((t, v))
                while serie and serie[0][0] < t - C.FENETRE_SECONDES - 1:
                    serie.popleft()

    def instantane(self):
        with self.verrou:
            return (list(self.pistes), {n: list(s) for n, s in self.series.items()},
                    self.manche, self.dernier_t, self.recu)


def connecter_mqtt(donnees):
    import paho.mqtt.client as mqtt
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=C.identifiant("ecran"))
    except AttributeError:
        client = mqtt.Client(client_id=C.identifiant("ecran"))
    if C.MQTT_UTILISATEUR:
        client.username_pw_set(C.MQTT_UTILISATEUR, C.MQTT_MOT_DE_PASSE)

    def connecte(c, *args):
        c.subscribe(C.TOPIC_DONNEES)

    def message(c, userdata, msg):
        try:
            donnees.ajouter(json.loads(msg.payload))
        except (ValueError, KeyError):
            pass

    client.on_connect = connecte
    client.on_message = message
    client.connect(C.MQTT_HOTE, C.MQTT_PORT, keepalive=30)
    client.loop_start()
    return client


def dessiner(ecran, polices, donnees):
    p_petite, p_moyenne, p_titre = polices
    L, H = ecran.get_size()
    x0, x1 = MARGE_G, L - MARGE_D
    y0, y1 = H - MARGE_B, MARGE_H              # y0 = bas de l'axe, y1 = haut
    ecran.fill(FOND)

    pistes, series, manche, t_fin, recu = donnees.instantane()

    # Titre et état
    ecran.blit(p_titre.render("Sismographe de la classe", True, NOIR), (x0, 16))
    if t_fin is None or time.monotonic() - recu > 3:
        etat, couleur_etat = "en attente du pont…", GRIS
    elif manche:
        etat, couleur_etat = "● manche en cours — impression", (200, 0, 0)
    else:
        etat, couleur_etat = "prêt — Espace pour démarrer", GRIS
    surf = p_moyenne.render(etat, True, couleur_etat)
    ecran.blit(surf, (L - MARGE_D - surf.get_width(), 22))

    # Axes noirs
    pygame.draw.line(ecran, NOIR, (x0, y0), (x1, y0), 2)
    pygame.draw.line(ecran, NOIR, (x0, y0), (x0, y1), 2)

    # Graduations verticales (mouvement en mg)
    for frac in (0, 0.25, 0.5, 0.75, 1.0):
        y = y0 - frac * (y0 - y1)
        pygame.draw.line(ecran, NOIR, (x0 - 6, y), (x0, y), 2)
        txt = p_petite.render(str(int(frac * C.ECHELLE_MAX)), True, NOIR)
        ecran.blit(txt, (x0 - 10 - txt.get_width(), y - txt.get_height() / 2))
    lbl = pygame.transform.rotate(p_petite.render("mouvement", True, NOIR), 90)
    ecran.blit(lbl, (14, (y0 + y1) / 2 - lbl.get_height() / 2))

    # Graduations horizontales (secondes écoulées, la plus récente à droite)
    t_droite = t_fin if t_fin is not None else 0.0
    t_gauche = t_droite - C.FENETRE_SECONDES
    pas = 5
    t = max(0, (int(t_gauche) // pas + 1) * pas)
    while t <= t_droite:
        x = x0 + (t - t_gauche) / C.FENETRE_SECONDES * (x1 - x0)
        pygame.draw.line(ecran, NOIR, (x, y0), (x, y0 + 6), 2)
        txt = p_petite.render(f"{t:.0f} s", True, NOIR)
        ecran.blit(txt, (x - txt.get_width() / 2, y0 + 10))
        t += pas

    # Une ligne de couleur par enfant ; une coupure là où la carte est absente
    ecran.set_clip(pygame.Rect(x0 + 1, y1, x1 - x0, y0 - y1))
    for i, nom in enumerate(pistes):
        segment = []
        for t, v in series.get(nom, []):
            if v is None or t < t_gauche:
                if len(segment) > 1:
                    pygame.draw.lines(ecran, couleur(i), False, segment, 3)
                segment = []
                continue
            x = x0 + (t - t_gauche) / C.FENETRE_SECONDES * (x1 - x0)
            y = y0 - min(1.0, v / C.ECHELLE_MAX) * (y0 - y1)
            segment.append((x, y))
        if len(segment) > 1:
            pygame.draw.lines(ecran, couleur(i), False, segment, 3)
    ecran.set_clip(None)

    # Légende : pastille + prénom + valeur actuelle
    y = y1
    for i, nom in enumerate(pistes):
        serie = series.get(nom, [])
        v = serie[-1][1] if serie else None
        pygame.draw.line(ecran, couleur(i), (x1 + 24, y + 11), (x1 + 52, y + 11), 5)
        texte = f"{nom.capitalize()}" + ("  —" if v is None else f"  {v}")
        ecran.blit(p_moyenne.render(texte, True, NOIR if v is not None else GRIS), (x1 + 62, y))
        y += 32


def main():
    pygame.init()
    pygame.display.set_caption("Sismographe")
    ecran = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
    polices = (pygame.font.SysFont("dejavusans,arial", 16),
               pygame.font.SysFont("dejavusans,arial", 20),
               pygame.font.SysFont("dejavusans,arial", 28, bold=True))
    donnees = Donnees()
    client = connecter_mqtt(donnees)
    horloge = pygame.time.Clock()
    plein = False
    try:
        while True:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                    return
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE:
                    ordre = "arreter" if donnees.instantane()[2] else "demarrer"
                    client.publish(C.TOPIC_COMMANDE, ordre)
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_f:
                    plein = not plein
                    ecran = pygame.display.set_mode((0, 0) if plein else (1280, 720),
                                                    pygame.FULLSCREEN if plein else pygame.RESIZABLE)
            dessiner(ecran, polices, donnees)
            pygame.display.flip()
            horloge.tick(30)
    finally:
        client.loop_stop()
        client.disconnect()
        pygame.quit()


if __name__ == "__main__":
    main()
