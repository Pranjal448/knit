"""knit join [ADDRESS]: this computer becomes a member of another one's Knit."""
import sys, threading
from .link import Link
from . import trust
import queue
def main(a):
    from gi.repository import GLib; threading.Thread(target=GLib.MainLoop().run, daemon=True).start(); q = queue.Queue(); l = Link({'ch': 'main'}, q.put, lambda d: None, lambda: q.put({'t': 'gone'}))
    def until(*t):
        while (m := q.get(timeout=130)).get('t') not in t:
            if m.get('t') == 'gone': raise SystemExit('The Knit service of this computer does not run.')
        return m
    host, port = (a[0].rsplit(':', 1) if a and ':' in a[0] else (a[0], trust.PORT)) if a else (None, None)
    if not host:
        print('On the other computer: open Knit and press "Add a device". Looking…'); l.put({'t': 'nearby'}); f = until('nearby')['v']
        if not f: print('Nobody was found. Give the address: knit join 192.168.…'); return 1
        for i, x in enumerate(f): print(f'{i + 1}. {x[0]} ({x[1]})')
        n = '1' if len(f) == 1 else input('Which one? '); _, host, port = f[int(n) - 1]
    l.put({'t': 'joinup', 'host': host, 'port': int(port)}); m = until('updigits', 'joined')
    if m['t'] == 'updigits': print(f'{m["name"]} must show the same digits: {m["digits"][:3]} {m["digits"][3:]}'); l.put({'t': 'upyes', 'yes': input('The same? (y/n) ').lower().startswith('y')}); m = until('joined')
    print(m.get('say') or 'Not joined.'); return 0 if m.get('ok') else 1
