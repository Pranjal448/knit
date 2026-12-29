#!/bin/bash
# scr.sh TEST.py   on the hidden screen, without the hub
N=/run/media/pranjal/hdd/claude-night; export PIPEWIRE_RUNTIME_DIR=/run/user/$(id -u)/soundlab PULSE_SERVER=unix:/run/user/$(id -u)/soundlab/pulse/native KNIT_SOCKET=knit-test.sock OUTFILM=${OUTFILM:-$N/knit/run/film.mp4}; kill -0 -- -$(cat $N/sound/pid) 2>/dev/null || $N/sound/lab.sh start; [ "$FRESH" ] && { $N/screen/screen.sh stop; sleep .5; }; kill -0 -- -$(cat $N/screen/pid) 2>/dev/null || $N/screen/screen.sh start 1920x1080 >/dev/null
export KEEPX=1 PYTHONPATH=~/knit/linux DISPLAY=$(/usr/bin/grep -o "public X11 display :[0-9]*" $N/screen/log | /usr/bin/grep -o ":[0-9]*") XAUTHORITY=$(ls -t /run/user/$(id -u)/.mutter-Xwaylandauth* | head -1)
exec $N/screen/screen.sh run timeout ${LIMIT:-100} python3 "$@"
