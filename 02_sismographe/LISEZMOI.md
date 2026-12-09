# Sismographe de la classe

Chaque enfant porte une micro:bit qui mesure ses mouvements. Une imprimante thermique trace en direct une piste par enfant sur le ruban de papier, et un écran affiche les mêmes mesures en lignes de couleur.

```
[cartes enfants] --radio--> [micro:bit passerelle] --USB--> pont.py --MQTT--> imprimante
                                                                      \--MQTT--> ecran.py
```

## Contenu

| Fichier | Rôle |
| --- | --- |
| `config.py` | Tous les réglages : broker, topics, largeur du papier, rythme, couleurs |
| `pont.py` | Lit la passerelle, publie les mesures, compose le ruban de texte |
| `ecran.py` | Graphique en direct (axes noirs, fond blanc, une couleur par enfant) |
| `microbit/carte_enfant.js` | Programme des cartes enfants (MakeCode, onglet JavaScript) |
| `microbit/passerelle.js` | Programme de la carte passerelle, branchée en USB |
| `venv/` | Environnement Python avec les bibliothèques (créé à l'installation, ne pas modifier) |

## Installation (Ubuntu)

Les bibliothèques Python sont installées dans un environnement virtuel (`venv/`, dans ce dossier), séparé du Python du système. À faire une seule fois :

```bash
sudo apt install python3-venv
cd 02_sismographe
python3 -m venv venv
venv/bin/pip install paho-mqtt pyserial pygame
sudo usermod -aG dialout $USER       # accès au port série, puis se déconnecter / reconnecter
```

Ensuite, **dans chaque nouveau terminal**, activer l'environnement avant de lancer les programmes :

```bash
cd 02_sismographe
source venv/bin/activate             # l'invite commence alors par (venv)
```

Toutes les commandes `python3 ...` ci-dessous supposent que l'environnement est activé. Sans lui, Python ne trouve pas `paho`, `serial` ou `pygame` (`ModuleNotFoundError`). On peut aussi s'en passer en lançant directement `venv/bin/python3 pont.py`.

Pas besoin d'installer de broker : tout passe par le broker public `test.mosquitto.org`, celui qu'utilise déjà l'imprimante ESP32 (`01_imprimante_thermique_manoah/mqtt/main.py`). Le ruban est envoyé sur le topic `jmssf/print`, que l'imprimante écoute. L'ordinateur et l'imprimante doivent donc avoir accès à Internet.

Ce broker est public : n'importe qui peut lire les topics `jmssf/...` et y publier, donc aussi faire imprimer ou démarrer une manche. Pour un atelier fermé, installer Mosquitto sur l'ordinateur (`listener 1883` + `allow_anonymous true` dans `/etc/mosquitto/conf.d/atelier.conf`), puis mettre son adresse IP (`hostname -I`) dans `MQTT_HOTE` de `config.py` **et** dans `MQTTClient(...)` du code de l'ESP32.

## Vérifications, dans l'ordre

1. **L'imprimante reçoit-elle ?** `python3 pont.py --texte "Bonjour"` doit imprimer « Bonjour ». C'est aussi l'outil du tutoriel 1.
2. **Le ruban sans micro:bit.** `python3 pont.py --simulation 6 --sans-mqtt --duree 10` affiche dans le terminal 10 secondes de ruban pour 6 enfants imaginaires.
3. **Toute la chaîne sans micro:bit.** Dans un terminal : `python3 pont.py --simulation 6`. Dans un autre : `python3 ecran.py`. Appuyer sur Espace dans l'écran : l'imprimante démarre.
4. **Avec les cartes.** Flasher `passerelle.js` sur une carte et la brancher en USB. Flasher `carte_enfant.js` sur chaque carte enfant, en changeant le prénom. Lancer `python3 pont.py`, puis `e` pour vérifier que toutes les cartes apparaissent.

## En séance

- `python3 pont.py` dans un terminal, `python3 ecran.py` sur le vidéoprojecteur (touche F : plein écran). Activer le venv dans les deux terminaux (`source venv/bin/activate`).
- Les pistes sont attribuées dans l'ordre où les cartes apparaissent. Pour un ordre fixe, remplir `ENFANTS` dans `config.py`.
- **Espace** dans l'écran, ou `d` / `s` dans le terminal : démarrer / arrêter une manche. Chaque manche imprime un en-tête avec les prénoms, le ruban, puis la durée.
- Pendant une manche, les pistes sont figées : une carte allumée en retard n'apparaît qu'à la manche suivante.
- Une carte qui n'envoie plus rien depuis 2 secondes s'imprime en `:` au lieu d'une trace.

## Limite du mode texte

Le ruban ne fait que 32 caractères de large (papier 58 mm). Plus il y a d'enfants, moins chaque piste a de niveaux :

| Enfants | Largeur d'une piste | Niveaux de mouvement visibles |
| --- | --- | --- |
| 4 | 8 caractères | 6 |
| 6 | 5 caractères | 3 |
| 8 | 4 caractères | 2 |
| 10 | 3 caractères | 1 (bouge / ne bouge pas) |

Au-delà de 6 enfants, faire jouer par groupes, ou passer `LARGEUR_CARACTERES` à 48 avec du papier de 80 mm.

## Réglages utiles (`config.py`)

| Réglage | Effet |
| --- | --- |
| `ECHELLE_MAX` | Baisser (ex. 600) rend le ruban plus sensible aux petits mouvements |
| `PERIODE_IMPRESSION` | Rythme des lignes ; 0,5 s ≈ 50 cm de papier par minute |
| `CARACTERE_TRACE` | `#` par défaut ; `█` si l'imprimante utilise la table CP437 |
| `LIGNES_PAR_MESSAGE` | Regrouper les lignes si l'imprimante sature ou saccade |
| `FIN_DE_LIGNE` | Laisser `"\n"` : l'imprimante ESP32 n'ajoute pas de saut de ligne elle-même |

Si le client de l'imprimante attend du JSON plutôt que du texte brut, adapter la méthode `imprimer` de la classe `Sortie` dans `pont.py`.
