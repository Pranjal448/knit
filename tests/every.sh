#!/bin/bash
# every.sh TEST...   runs them one after another (they share a port) and says what failed
n=0; for t in "$@"; do n=$((n+1)); s=$SECONDS; o=$(LIMIT=${LIMIT:-80} ./go.sh $t.py 2>&1); echo "[$n/$#] $t  $(echo "$o" | /usr/bin/grep -c '^ok') ok, $((SECONDS-s)) s"; echo "$o" | /usr/bin/grep -A3 "^FAIL\|Error\|Traceback" | cut -c1-420 | head -${HEAD:-14}; done
