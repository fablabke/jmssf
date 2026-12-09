"""Réglages communs du sismographe (pont.py et ecran.py).

Modifiez uniquement ce fichier pour adapter l'installation à votre matériel.
"""

# --- Broker MQTT -------------------------------------------------------------
MQTT_HOTE = "test.mosquitto.org" # broker public utilisé par l'imprimante ESP32
MQTT_PORT = 1883
MQTT_UTILISATEUR = None          # ou "nom" si le broker demande un identifiant
MQTT_MOT_DE_PASSE = None

# Le broker est public : on préfixe tous les topics par "jmssf/" pour ne pas croiser ceux des autres.
TOPIC_DONNEES = "jmssf/sismo/donnees"     # mesures brutes (JSON), lues par ecran.py
TOPIC_IMPRIMANTE = "jmssf/print"          # topic écouté par l'imprimante (code_mqtt_printer_complet.py)
TOPIC_COMMANDE = "jmssf/sismo/commande"   # "demarrer" / "arreter", envoyés par l'écran


def identifiant(role):
    """Identifiant MQTT unique : sur un broker public, deux clients au même nom s'éjectent l'un l'autre."""
    import os
    return f"jmssf-sismo-{role}-{os.urandom(3).hex()}"

# --- Imprimante ----------------------------------------------------------------
LARGEUR_CARACTERES = 32          # 32 pour du papier 58 mm, 48 pour du 80 mm
ASCII_SEULEMENT = True           # retire les accents (beaucoup d'imprimantes ne les gèrent pas)
CARACTERE_TRACE = "#"            # remplacer par "█" (█) si l'imprimante utilise la table CP437
CARACTERE_ABSENT = ":"           # trace d'une carte qui n'envoie plus rien
FIN_DE_LIGNE = "\n"              # nécessaire : l'imprimante ESP32 n'ajoute pas de saut de ligne
LIGNES_PAR_MESSAGE = 1           # >1 regroupe plusieurs lignes par message MQTT (soulage l'imprimante)

# --- Mesure et rythme ----------------------------------------------------------
PERIODE_IMPRESSION = 0.5         # secondes entre deux lignes imprimées (l'axe du temps du ruban)
PERIODE_DONNEES = 0.1            # secondes entre deux envois vers l'écran
ECHELLE_MAX = 1000               # mouvement (en mg) qui remplit toute la largeur d'une piste
DELAI_ABSENCE = 2.0              # secondes sans message avant de considérer une carte absente

# Ordre et liste des pistes. Vide = les cartes sont ajoutées dans l'ordre où elles apparaissent.
ENFANTS = []                     # ex. ["lina", "tom", "zoe", "nour"]

# --- Liaison série avec la micro:bit passerelle --------------------------------
PORT_SERIE = None                # None = détection automatique ; sinon "/dev/ttyACM0" ou "COM3"
VITESSE_SERIE = 115200

# --- Écran ---------------------------------------------------------------------
FENETRE_SECONDES = 30            # durée visible sur le graphique
COULEURS = [                     # une couleur par enfant, dans l'ordre des pistes
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b",
    "#e377c2", "#17becf", "#bcbd22", "#7f7f7f", "#003f5c", "#ffa600",
]
