#!/bin/bash
# all.sh OUT TEST…   one after the other (they share the phone and the hidden screen)
cd "$(dirname "$0")"; O=$1; shift; : > $O; for t in "$@"; do echo "=== $t"; KEEP=1 LIMIT=${LIMIT:-150} ./go.sh $t.py > $O.one 2>&1; pkill -P 1 -f 'testsrc2=s=1280x720:r=60'; cut -c1-600 $O.one | /usr/bin/grep -v '^    \|\^\^\|^  File'; done >> $O 2>&1; echo finished >> $O
