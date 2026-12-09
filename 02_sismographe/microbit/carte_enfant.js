// Carte de chaque enfant — à coller dans l'onglet JavaScript de MakeCode,
// puis revenir à l'onglet Blocs pour la version en blocs.
// Remplacer "lina" par le prénom de l'enfant (8 lettres maximum, sans accent).

let maxi = 0
let mouvement = 0
let battement = false
// Mouvement (en mg) qui allume toute la matrice. Plus petit = plus sensible.
// N'agit que sur l'affichage : la valeur envoyée au sismographe ne change pas.
let echelle_ecran = 400
radio.setGroup(7)

// Au démarrage : on montre que le programme tourne.
basic.showIcon(IconNames.Heart)
basic.pause(500)

// Mesure en continu : on garde le plus grand mouvement depuis le dernier envoi.
basic.forever(function () {
    mouvement = Math.abs(input.acceleration(Dimension.Strength) - 1000)
    if (mouvement > maxi) {
        maxi = mouvement
    }
})

// Quatre fois par seconde : envoi au sismographe, affichage, puis remise à zéro.
loops.everyInterval(250, function () {
    radio.sendValue("lina", maxi)
    led.plotBarGraph(maxi, echelle_ecran)
    // Le coin en haut à droite clignote : la carte est vivante même immobile.
    battement = !battement
    if (battement) {
        led.plot(4, 0)
    }
    maxi = 0
})
