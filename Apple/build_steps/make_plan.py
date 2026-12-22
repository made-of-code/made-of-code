"""
Made of Code - build plan

Reads the script (lines may end with @beat markers that are never read aloud) and decides how many
small build steps ("states") the picture needs in each part, so that the left side changes about
every 5 seconds while the voice talks.

usage:  python make_plan.py episode1_script_v3.txt plan.json [SECONDS_PER_STEP] [WORDS_PER_MINUTE] [SPEED]
"""
import sys, re, json, math

script, out = sys.argv[1], sys.argv[2]
STEP = float(sys.argv[3]) if len(sys.argv) > 3 else 4.5
WPM = float(sys.argv[4]) if len(sys.argv) > 4 else 124.0
SPEED = float(sys.argv[5]) if len(sys.argv) > 5 else 1.125

# what changes during each beat: (mode, start values -> end values). A value that is not listed keeps its last value.
RAMPS = [
    ('pixel',     dict(mode='points', one=dict(dots=.003))),
    ('dots',      dict(mode='points', ramp=dict(dots=(.012, .07)))),
    ('p1',        dict(mode='points', ramp=dict(dots=(.12, 1.0)))),
    ('wire',      dict(mode='wire',   ramp=dict(wire=(.10, 1.0)))),
    ('faces',     dict(mode='solid',  ramp=dict(facets=(1.0, 0.0)), fixed_n=5)),
    ('shoulders', dict(mode='solid',  ramp=dict(sh=(.2, 1.0)))),
    ('diptop',    dict(mode='solid',  ramp=dict(dt=(.25, 1.0)))),
    ('dipbottom', dict(mode='solid',  ramp=dict(db=(.4, 1.0)))),
    ('rand',      dict(mode='solid',  ramp=dict(rd=(.4, 1.0)))),
    ('stem',      dict(mode='solid',  ramp=dict(stem=(.2, 1.0)), last=dict(sepals=1))),
    ('colour',    dict(mode='solid',  ramp=dict(col=(.15, 1.0)))),
    ('streaks',   dict(mode='solid',  ramp=dict(streak=(.25, 1.0)))),
    ('spots',     dict(mode='solid',  ramp=dict(spots=(.15, 1.0)))),
    ('light',     dict(mode='solid',  ramp=dict(key=(.55, 1.0)))),
    ('rim',       dict(mode='solid',  ramp=dict(rim=(.4, 1.0)))),
    ('fill',      dict(mode='solid',  ramp=dict(fill=(.5, 1.0)))),
    ('shadow',    dict(mode='solid',  ramp=dict(shadow=(.3, 1.0)))),
    ('shine',     dict(mode='solid',  ramp=dict(coat=(.2, 1.0)))),
    ('glow',      dict(mode='solid',  ramp=dict(sss=(.4, 1.0)))),
    ('camera',    dict(mode='solid',  ramp=dict(dof=(.2, 1.0)), fixed_n=3)),
]
DEFAULT = dict(mode='solid', facets=0, dots=0, wire=0, sh=0, dt=0, db=0, rd=0, stem=0, sepals=0, col=0, streak=0, spots=0,
               key=.4, rim=0, fill=0, shadow=0, coat=0, sss=0, dof=0)

# ---- seconds of speech between beats
beats, words_since, order, total_words = {}, 0, [], 0
cur_words = []
lines = []
for raw in open(script, encoding='utf-8'):
    t = raw.strip()
    if not t or t.startswith('## '): continue
    m = re.search(r'\s*@(\w+)$', t)
    name = m.group(1) if m else None
    txt = re.sub(r'\s*@\w+$', '', t)
    lines.append((name, len(txt.split())))
pos, acc = 0, 0
beat_words = {}
cum = []
c = 0
for name, n in lines:
    if name: cum.append((name, c))
    c += n
total_words = c
bw = {}
for i, (name, start) in enumerate(cum):
    end = cum[i + 1][1] if i + 1 < len(cum) else total_words
    bw[name] = (start, end - start)
sec = lambda words: words / WPM * 60.0 / SPEED

states = []
cur = dict(DEFAULT)
for name, spec in RAMPS:
    if name not in bw: continue
    dur = sec(bw[name][1])
    cur['mode'] = spec['mode']
    if 'one' in spec:
        cur.update(spec['one']); states.append(dict(beat=name, name=name, P=dict(cur)))
        continue
    n = spec.get('fixed_n') or max(2, int(round(dur / STEP)))
    for k in range(n):
        f = (k + 1) / n if n > 1 else 1.0
        for p, (a, b) in spec['ramp'].items():
            cur[p] = round(a + (b - a) * (k / (n - 1) if n > 1 else 1.0), 4)
        if k == n - 1: cur.update(spec.get('last', {}))
        states.append(dict(beat=name, name='%s_%02d' % (name, k + 1), P=dict(cur)))
json.dump(dict(states=states, seconds_per_step=STEP, words=total_words), open(out, 'w'), indent=1)
by = {}
for s in states: by[s['beat']] = by.get(s['beat'], 0) + 1
print('%d build steps for %d words' % (len(states), total_words))
print(', '.join('%s %d' % kv for kv in by.items()))
