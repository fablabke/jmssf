// Carte de chaque enfant, version simple — à coller dans l'onglet JavaScript de MakeCode,
// puis revenir à l'onglet Blocs pour la version en blocs.
// Un paquet radio contient 19 caractères au maximum : "lina:Bonjour !" doit tenir dedans.
// Donc prénom + ":" + message = 19 caractères maximum (au-delà, la fin est coupée).

radio.setGroup(8)

input.onButtonPressed(Button.A, function () {
    radio.sendString("lina:Bonjour !")
    basic.showIcon(IconNames.Yes)
    basic.pause(500)
    basic.clearScreen()
})

input.onButtonPressed(Button.B, function () {
    radio.sendString("lina:J'ai fini !")
    basic.showIcon(IconNames.Yes)
    basic.pause(500)
    basic.clearScreen()
})
