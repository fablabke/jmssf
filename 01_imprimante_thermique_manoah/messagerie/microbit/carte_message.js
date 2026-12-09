// Carte de chaque enfant — à coller dans l'onglet JavaScript de MakeCode,
// puis revenir à l'onglet Blocs pour la version en blocs.
// Remplacer "lina" par le prénom de l'enfant (8 lettres maximum, sans accent),
// et écrire ses deux messages (aussi longs qu'on veut).
//
//   A : imprime "lina : <message_a>"
//   B : imprime "lina : <message_b>"

let prenom = "lina"
let message_a = "Bonjour !"
let message_b = "J'ai fini mon exercice"
radio.setGroup(8)
radio.setTransmitSerialNumber(true)   // la passerelle distingue ainsi les cartes
radio.setTransmitPower(7)

// Un paquet radio ne contient que 19 caractères : on envoie le message en morceaux.
function envoyer (texte: string) {
    basic.showArrow(ArrowNames.North)
    radio.sendString("#" + prenom)
    basic.pause(30)
    for (let i = 0; i < texte.length; i += 18) {
        radio.sendString(">" + texte.substr(i, 18))
        basic.pause(30)
    }
    radio.sendString(".")
    basic.showIcon(IconNames.Yes)
    basic.pause(1000)
    basic.clearScreen()
}

input.onButtonPressed(Button.A, function () {
    envoyer(message_a)
})

input.onButtonPressed(Button.B, function () {
    envoyer(message_b)
})

basic.showIcon(IconNames.Heart)   // le programme tourne
basic.pause(500)
basic.clearScreen()
