// Micro:bit passerelle — reste branchée en USB à l'ordinateur qui exécute pont.py.
// Elle recopie chaque paquet radio sur la liaison série, précédé du numéro de série
// de la carte qui l'a envoyé : "-123456789:#lina". pont.py recolle les morceaux.

radio.setGroup(8)   // groupe différent du sismographe (7) : les deux peuvent fonctionner ensemble
serial.setBaudRate(BaudRate.BaudRate115200)

radio.onReceivedString(function (receivedString) {
    serial.writeLine("" + radio.receivedPacket(RadioPacketProperty.SerialNumber) + ":" + receivedString)
    led.toggle(2, 2)   // le point central clignote à chaque paquet : la passerelle reçoit
})

// Signe de vie, pour que pont.py la reconnaisse parmi plusieurs micro:bit branchées.
loops.everyInterval(1000, function () {
    serial.writeLine("passerelle")
})

basic.showIcon(IconNames.Yes)
