"""Réglages de la messagerie micro:bit -> imprimante (pont.py).

Modifiez uniquement ce fichier pour adapter l'installation à votre matériel.
"""

# --- Broker MQTT -------------------------------------------------------------
MQTT_HOTE = "test.mosquitto.org" # broker public utilisé par l'imprimante ESP32
MQTT_PORT = 1883
MQTT_UTILISATEUR = None          # ou "nom" si le broker demande un identifiant
MQTT_MOT_DE_PASSE = None

#TOPIC_IMPRIMANTE = "jmssf/print" # topic écouté par l'imprimante (mqtt/code_mqtt_printer_complet.py)
TOPIC_IMPRIMANTE = "jmssf/print" # topic écouté par l'imprimante (mqtt/code_mqtt_printer_complet.py)


def identifiant():
    """Identifiant MQTT unique : sur un broker public, deux clients au même nom s'éjectent l'un l'autre."""
    import os
    return f"jmssf-messagerie-{os.urandom(3).hex()}"


# --- Imprimante ----------------------------------------------------------------
LARGEUR_CARACTERES = 32          # 32 pour du papier 58 mm, 48 pour du 80 mm
ASCII_SEULEMENT = True           # retire les accents (beaucoup d'imprimantes ne les gèrent pas)
LIGNES_APRES_MESSAGE = 2         # lignes vides après chaque message, pour pouvoir le déchirer

# --- Garde-fous ----------------------------------------------------------------
LONGUEUR_MAX = 200               # caractères au-delà desquels un message est coupé
DELAI_ENTRE_MESSAGES = 5.0       # secondes minimum entre deux messages d'une même carte (anti-rafale)
DELAI_MESSAGE_INCOMPLET = 3.0    # secondes avant d'imprimer un message dont la fin s'est perdue

# --- Liaison série avec la micro:bit passerelle --------------------------------
PORT_SERIE = None                # None = détection automatique ; sinon "/dev/ttyACM0" ou "COM3"
VITESSE_SERIE = 115200
