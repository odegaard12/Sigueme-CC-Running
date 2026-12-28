#!/bin/bash
# En el emulador: instala, mete un plan, empieza, mueve el GPS y comprueba que salen los avisos.
set -x
P=cc.sigueme.app
adb shell settings put global hide_error_dialogs 1
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
for p in ACCESS_FINE_LOCATION ACCESS_COARSE_LOCATION POST_NOTIFICATIONS; do adb shell pm grant $P android.permission.$p; done
adb shell dumpsys deviceidle whitelist +$P
adb shell am start -n $P/.MainActivity; sleep 6
adb exec-out screencap -p > capturas/1-sin-configurar.png
python3 android/prueba/plan.py > /tmp/plan.json
adb push /tmp/plan.json /data/local/tmp/plan.json
adb shell "run-as $P mkdir -p files && run-as $P cp /data/local/tmp/plan.json files/plan.json"
adb shell am force-stop $P; adb shell am start -n $P/.MainActivity; sleep 5
adb exec-out screencap -p > capturas/2-plan-listo.png
adb emu geo fix -4.0 40.8
# un aviso del sistema («Pixel Launcher no responde») tapaba la app en el emulador
adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS >/dev/null; sleep 1
bash android/prueba/tocar.sh "Empezar seguimiento"; sleep 4; adb shell input keyevent KEYCODE_BACK; sleep 1
for i in $(seq 0 32); do adb emu geo fix -4.0 $(python3 -c "print(40.8 + $i*0.05/111.195)"); sleep 2; done
# se sale: 400 m a un lado durante algo más de minuto y medio
for i in $(seq 1 55); do adb emu geo fix -3.9953 $(python3 -c "print(40.8 + (1.6 + $i*0.0001)/111.195)"); sleep 2; done
sleep 3
adb exec-out screencap -p > capturas/3-siguiendo.png
adb shell cmd statusbar expand-notifications; sleep 2
adb exec-out screencap -p > capturas/4-avisos.png
adb shell dumpsys notification --noredact > capturas/notificaciones.txt
grep -ci "SUBIDA LARGA" capturas/notificaciones.txt; grep -ci "AVITUALLAMIENTO" capturas/notificaciones.txt
grep -qi "Te has salido de la ruta" capturas/notificaciones.txt && grep -qi "SUBIDA LARGA en" capturas/notificaciones.txt && grep -qi "AVITUALLAMIENTO en" capturas/notificaciones.txt && echo AVISOS_OK > capturas/resultado.txt || echo AVISOS_MAL > capturas/resultado.txt
cat capturas/resultado.txt
