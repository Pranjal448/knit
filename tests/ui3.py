"""The two new pages of the window, with the app on the emulator (paired by app8.py, KEEP=1): devices used together, and a phone out of reach."""
import os; os.environ['PART'] = 'none'
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ui2.py')).read(); exec(compile(src[:src.index('def story(app):')], 'ui2.py', 'exec'), globals())
def rows(w):
    c = w.get_first_child()
    while c: yield c; yield from rows(c); c = c.get_next_sibling()
def named(w, t): return [x for x in rows(w) if hasattr(x, 'get_title') and x.get_title() == t]
def story(app):
    sh(f'am start -n {P}/.MainActivity'); W = w.Window(app); W.present(); yield from wait(lambda: any(d['on'] and d['id'] != 'laptop' for d in W.devices), 15); d = next((d for d in W.devices if d['on'] and d['id'] != 'laptop'), None); ok('the device is there', d, W.devices)
    W.scene({'of': 'laptop'}); yield .6; S = W.get_visible_dialog(); l = named(S, d['name']); ok('screen and mouse can be chosen', len(l) >= 2, texts(S)); l[0].set_active(True); l[1].set_active(True); e = named(S, 'Name, for example Coding'); e[0].set_text('Coding'); yield from shot('x1-together'); b = next(x for x in rows(S) if hasattr(x, 'get_label') and x.get_label() == 'Keep'); b.emit('clicked'); yield from wait(lambda: W.scenes, 5); yield .5; yield from shot('x2-kept'); ok('it is kept and shown', W.scenes and W.scenes[0]['name'] == 'Coding' and 'Coding' in texts(W), (W.scenes, texts(S)))
    s = W.scenes[0]; W.ask('laptop', 'scene', s['id']); yield from wait(lambda: 'ViewActivity' in sh('dumpsys window | grep mCurrentFocus'), 8); ok('one press: the phone shows the laptop', 'ViewActivity' in sh('dumpsys window | grep mCurrentFocus')); yield 1; W.ask('laptop', 'sceneoff', s['id']); yield from wait(lambda: 'ViewActivity' not in sh('dumpsys window | grep mCurrentFocus'), 6); ok('and ends', 'ViewActivity' not in sh('dumpsys window | grep mCurrentFocus')); W.ask('laptop', 'scenedrop', s['id']); yield from wait(lambda: not W.scenes, 4); ok('gone again', not W.scenes)
    W.afar(d); yield from shot('x3-afar'); S = W.get_visible_dialog(); ok('the steps for a phone out of reach', S and any('Wireless debugging' in t for t in texts(S)), S and texts(S)); S and S.close(); yield .3
    print(A.good, 'good', A.bad, 'bad'); app.quit()
exec(compile(src[src.index('\napp = w.Adw'):], 'ui2.py', 'exec'), globals())
