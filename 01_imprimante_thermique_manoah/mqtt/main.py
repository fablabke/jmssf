import network
import time
from umqtt.robust import MQTTClient
import time
import machine

wifi_network = 'ok'
wifi_password = '123456789'

# connexion au wifi
sta_if = network.WLAN(network.STA_IF); sta_if.active(True)
# sur beaucoup de cartes ESP32-C3 (ex: "Super Mini"), le wifi ne se connecte pas
# si la puissance d'émission est trop forte, on la baisse un peu
try:
    sta_if.config(txpower=8.5)
except Exception:
    pass
sta_if.disconnect() # sur ESP32, évite l'erreur "Wifi Internal State Error"
sta_if.scan()
sta_if.connect(wifi_network, wifi_password)
print("Attente connexion wifi sur", wifi_network)
while not sta_if.isconnected(): time.sleep(1)
print("Connecté au wifi")

# défini la liaison série avec l'imprimante, elle doit être branchée sur les GPIO 0 (TX, fil vert) et GPIO 1 (RX, fil jaune)
# sur l'ESP32-C3 on utilise l'UART 1 : l'UART 0 sert à la console (REPL / Thonny)
printer = machine.UART(1, baudrate=9600, tx=0, rx=1)
printer.write(b'\x1b\x40')
printer.write('connecte a' + wifi_network)
printer.write(b'\n') # ça c'est un saut de ligne

# création d'un client mqtt sur test.mosquitto.org avec l'identifiant de son choix
mqtt = MQTTClient('fabwest-esp32c3', 'test.mosquitto.org')
mqtt.connect()

# définition de la fonction qui sera appellé chaque fois que l'on reçoit un message
# engros, chaque fos qu'on reçoit un message, on le renvoit direct à l'imprimante en série
# et on l'affiche aussi sur la console de Thonny
def mqtt_callback(topic, message):
    # pour un sous-topic (ex: jmssf/print/salle1), on imprime d'abord son nom
    if topic != b'jmssf/print':
        printer.write(b'[' + topic[len(b'jmssf/print/'):] + b']\n')
    printer.write(message)
    # printer.write(b'\n') # ça c'est un saut de ligne
    print('message reçu', topic, message)  

# on défini la fonction callback en cas de message mqtt
mqtt.set_callback(mqtt_callback)

# on s'abonne à jmssf/print et à tous ses sous-topics (jmssf/print/salle1, jmssf/print/a/b...)
# le # final attrape aussi jmssf/print tout seul
mqtt.subscribe('jmssf/print/#')


# on attend à l'infini !
while 1:
    mqtt.check_msg()
    time.sleep_ms(50) # petite pause pour ne pas bloquer le wifi de l'ESP32
