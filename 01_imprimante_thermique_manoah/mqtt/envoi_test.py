# Test : envoie un texte à l'imprimante via MQTT depuis l'ordi
# installation : pip install paho-mqtt
# usage : python3 envoi_test.py "mon texte"
import sys
import paho.mqtt.publish as publish

texte = sys.argv[1] if len(sys.argv) > 1 else "Bonjour depuis l'ordi !"

# même broker et même canal que l'ESP32
# le \n final fait avancer le papier (l'ESP32 n'ajoute pas de saut de ligne)
publish.single('jmssf/print', texte + '\n', hostname='test.mosquitto.org')
print('envoyé :', texte)
