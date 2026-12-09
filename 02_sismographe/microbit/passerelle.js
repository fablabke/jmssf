// Micro:bit passerelle — reste branchée en USB à l'ordinateur qui exécute pont.py.
// Elle recopie chaque mesure reçue par radio sur la liaison série, sous la forme "lina:340".

radio.setGroup(7)
serial.setBaudRate(BaudRate.BaudRate115200)

radio.onReceivedValue(function (name, value) {
    serial.writeLine(name + ":" + value)
    led.toggle(2, 2)   // le point central clignote à chaque message : la passerelle vit
})

basic.showIcon(IconNames.Yes)
