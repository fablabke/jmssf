# Messagerie micro:bit -> imprimante

Chaque enfant a une micro:bit avec deux messages. Bouton A : l'imprimante thermique imprime `lina : <message A>`. Bouton B : `lina : <message B>`.

```
[cartes enfants] --radio--> [micro:bit passerelle] --USB--> pont.py --MQTT--> imprimante ESP32
```

Même architecture que le sismographe (`../../02_sismographe`) : même broker, même topic d'imprimante. Seul le groupe radio change (8 au lieu de 7), pour que les deux activités puissent tourner en même temps dans la salle.

## Contenu

| Fichier | Rôle |
| --- | --- |
| `config.py` | Tous les réglages : broker, topic, largeur du papier, garde-fous |
| `pont.py` | Lit la passerelle, recolle les morceaux de chaque message, l'envoie à l'imprimante |
| `microbit/carte_simple.js` | Programme des cartes enfants, version simple : messages de 19 caractères maximum |
| `microbit/carte_message.js` | Programme des cartes enfants, version longue : messages de toute longueur |
| `microbit/passerelle.js` | Programme de la carte passerelle, branchée en USB |
| `venv/` | Environnement Python avec les bibliothèques (créé à l'installation, ne pas modifier) |

## Installation (Ubuntu)

Les bibliothèques Python sont installées dans un environnement virtuel (`venv/`, dans ce dossier), séparé du Python du système. À faire une seule fois :

```bash
sudo apt install python3-venv
cd 01_imprimante_thermique_manoah/messagerie
python3 -m venv venv
venv/bin/pip install paho-mqtt pyserial
sudo usermod -aG dialout $USER       # accès au port série, puis se déconnecter / reconnecter
```

Ensuite, **dans chaque nouveau terminal**, activer l'environnement avant de lancer le pont :

```bash
cd 01_imprimante_thermique_manoah/messagerie
source venv/bin/activate             # l'invite commence alors par (venv)
```

Toutes les commandes `python3 ...` ci-dessous supposent que l'environnement est activé. On peut aussi lancer directement `venv/bin/python3 pont.py`.

Tout passe par le broker public `test.mosquitto.org`, sur le topic `jmssf/print` qu'écoute l'imprimante ESP32 (`../mqtt/main.py`). L'ordinateur et l'imprimante doivent avoir accès à Internet. Ce broker est public : n'importe qui peut lire ce topic et y publier.

## Vérifications, dans l'ordre

1. **L'imprimante reçoit-elle ?** `python3 pont.py --texte "Bonjour"` doit imprimer « Bonjour ».
2. **Les tickets sans micro:bit.** `python3 pont.py --simulation --sans-mqtt --duree 10` affiche dans le terminal quelques messages imaginaires.
3. **Toute la chaîne sans micro:bit.** `python3 pont.py --simulation` : l'imprimante imprime un message toutes les 3 à 8 secondes.
4. **Avec les cartes.** Flasher `passerelle.js` sur une carte et la brancher en USB (un ✓ s'affiche). Flasher `carte_message.js` sur chaque carte enfant, en changeant le prénom et les deux messages. Lancer `python3 pont.py`, appuyer sur A : le point central de la passerelle clignote, le terminal affiche `[message] lina : ...` et l'imprimante l'imprime.

## Sur la carte enfant

Deux programmes au choix, compris tous les deux par la même passerelle et le même `pont.py` :

### Version simple (`carte_simple.js`) — pour débuter

Chaque bouton envoie un seul paquet radio, `"lina:Bonjour !"` : le prénom, deux-points, le message. Un paquet radio contient **19 caractères au maximum, prénom et « : » compris** ; au-delà, la fin est coupée. Pour changer de prénom ou de message, modifier directement le texte dans les deux blocs « envoyer chaîne par radio ».

### Version longue (`carte_message.js`)

- Au démarrage, un cœur s'affiche : le programme tourne.
- **A** envoie `message_a`, **B** envoie `message_b`. Une flèche s'affiche pendant l'envoi, puis ✓.
- Les messages peuvent être plus longs que 19 caractères (la limite d'un paquet radio) : la carte les découpe, `pont.py` les recolle.

## Garde-fous (`config.py`)

| Réglage | Effet |
| --- | --- |
| `DELAI_ENTRE_MESSAGES` | Une même carte ne peut imprimer qu'un message toutes les 5 s ; les autres sont ignorés (et signalés dans le terminal) |
| `LONGUEUR_MAX` | Coupe les messages trop longs (200 caractères) |
| `DELAI_MESSAGE_INCOMPLET` | Si le dernier paquet radio se perd, le message est imprimé quand même au bout de 3 s |
| `LIGNES_APRES_MESSAGE` | Lignes vides après chaque message, pour pouvoir le déchirer |
| `ASCII_SEULEMENT` | Retire les accents, que la plupart des imprimantes thermiques n'impriment pas |

Si un morceau du milieu se perd en radio (rare, cartes très éloignées), le message s'imprime avec un trou : rapprocher la carte de la passerelle.

Une seule passerelle peut être branchée par activité : si plusieurs micro:bit sont branchées en USB, `pont.py` choisit celle qui envoie « passerelle » chaque seconde.
