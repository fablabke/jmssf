"""Affiche dans le terminal les messages MQTT reçus sur le broker de config.py.

    venv/bin/python ecoute.py            # topics jmssf/... (ceux de l'imprimante)
    venv/bin/python ecoute.py "#"        # TOUT le broker (très bavard sur test.mosquitto.org)
    venv/bin/python ecoute.py autre/topic/#

Ctrl+C pour arrêter.
"""

import sys
import time

import paho.mqtt.client as mqtt

import config

FILTRE = sys.argv[1] if len(sys.argv) > 1 else "jmssf/#"


def connecte(client, userdata, flags, reason_code, properties):
    print(f"Connecté à {config.MQTT_HOTE}:{config.MQTT_PORT} ({reason_code}), écoute de '{FILTRE}'")
    client.subscribe(FILTRE)


def message(client, userdata, msg):
    try:
        contenu = msg.payload.decode("utf-8")
    except UnicodeDecodeError:
        contenu = f"<{len(msg.payload)} octets binaires>"
    print(f"{time.strftime('%H:%M:%S')}  {msg.topic}  {contenu}", flush=True)


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=config.identifiant())
if config.MQTT_UTILISATEUR:
    client.username_pw_set(config.MQTT_UTILISATEUR, config.MQTT_MOT_DE_PASSE)
client.on_connect = connecte
client.on_message = message
client.connect(config.MQTT_HOTE, config.MQTT_PORT)
try:
    client.loop_forever()
except KeyboardInterrupt:
    print("\nArrêt.")
