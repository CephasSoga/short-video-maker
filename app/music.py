"""Background music, composed and synthesised here, so there is no licence or copyright claim to worry about."""
import numpy as np
SR = 48000
MOODS = {"none": "No music", "upbeat": "Upbeat", "calm": "Calm", "epic": "Epic", "mystery": "Mysterious", "happy": "Playful"}
P = { # bpm, root midi, chord list (semitones from root), drums, pluck pattern density, brightness
 "upbeat": (112, 45, [(0,3,7,10),(8,12,15,19),(3,7,10,14),(10,14,17,20)], 2, .8, .55),
 "calm":   (72, 48, [(0,4,7,11),(9,12,16,19),(5,9,12,16),(7,11,14,17)], 0, .5, .25),
 "epic":   (90, 38, [(0,3,7,12),(8,12,15,20),(3,7,10,15),(10,14,17,22)], 3, .5, .5),
 "mystery":(80, 40, [(0,3,7,14),(1,5,8,13),(0,3,7,14),(8,11,15,20)], 1, .4, .3),
 "happy":  (124, 48, [(0,4,7,12),(5,9,12,17),(7,11,14,19),(5,9,12,17)], 2, 1., .6)}
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def add(b, x, t, pan=0., g=1.):
    i = int(t * SR); n = min(len(x), b.shape[0] - i)
    if n > 0 and i >= 0:
        b[i:i+n, 0] += x[:n] * g * np.cos((pan + 1) * np.pi / 4); b[i:i+n, 1] += x[:n] * g * np.sin((pan + 1) * np.pi / 4)
def pad(f, d, br):
    t = np.arange(int(d * SR)) / SR; x = 0
    for det in (-.004, 0, .005):
        for k in range(1, 7): x = x + np.sin(2*np.pi*f*(1+det)*k*t + k*det*900) * br ** (k-1) / k
    a = min(.5, d * .3); e = np.minimum(1, np.minimum(t / a, (d - t) / a)); return x * e * .33
def pluck(f, br, d=.9):
    t = np.arange(int(d * SR)) / SR
    return sum(np.sin(2*np.pi*f*k*t) * np.exp(-t * (4 + 3*k)) * (br + .2) ** (k-1) for k in range(1, 6)) * np.minimum(1, t / .004)
def make(mood, secs, seed=0):
    r = np.random.default_rng(seed); bpm, root, ch, dr, dens, br = P[mood]
    root += int(r.integers(-2, 3)); beat = 60 / bpm; n = int(secs * SR); b = np.zeros((n, 2)); drums = np.zeros((n, 2)); cache = {}
    def pl(m):
        if m not in cache: cache[m] = pluck(hz(m), br)
        return cache[m]
    t = np.arange(int(.35 * SR)) / SR; kick = np.sin(2*np.pi*(48*t + 14*(1-np.exp(-t*28)))) * np.exp(-t * 11)
    t2 = np.arange(int(.06 * SR)) / SR; ns = r.standard_normal(len(t2)); hat = np.diff(ns, prepend=0) * np.exp(-t2 * 75) * .5
    t3 = np.arange(int(.22 * SR)) / SR; clap = np.diff(r.standard_normal(len(t3)), prepend=0) * np.exp(-t3 * 22) * .5 + np.sin(2*np.pi*185*t3) * np.exp(-t3*28) * .4
    t4 = np.arange(int(1.1 * SR)) / SR; boom = np.sin(2*np.pi*(44*t4 + 10*(1-np.exp(-t4*14)))) * np.exp(-t4 * 3.5)
    motif = r.integers(0, 4, 8); bar = 4 * beat; k = 0
    while k * bar < secs:
        c = ch[k % 4]; T = k * bar; full = k >= 1 and T + bar < secs + bar * .5
        for i, s in enumerate(c): add(b, pad(hz(root + 12 + s), bar + .4, br), T, (-.5, .4, -.2, .5)[i], .10)
        add(b, pad(hz(root + c[0] % 12), bar, .25), T, 0, .30)
        for e in range(8):
            if r.random() < dens: add(b, pl(root + 24 + c[motif[(e + k) % 8]]), T + e * beat / 2, .5 if e % 2 else -.4, .13)
        if full:
            for q in range(4):
                if dr == 2: add(drums, kick, T + q*beat, 0, .5); add(drums, hat, T + (q+.5)*beat, .3, .16)
                if dr == 2 and q % 2: add(drums, clap, T + q*beat, 0, .20)
                if dr == 3 and q in (0, 2): add(drums, boom, T + q*beat, 0, .55)
                if dr == 3 and q == 3: add(drums, boom, T + 3.5*beat, 0, .4)
                if dr == 1 and q == 0: add(drums, boom, T, 0, .35)
        k += 1
    m = int(1.6 * SR); ir = r.standard_normal((m, 2)) * np.exp(-np.arange(m) / SR * 3.6)[:, None]; ir /= np.sqrt((ir ** 2).sum(0))
    N = 1 << int(np.ceil(np.log2(n + m)))
    wet = np.fft.irfft(np.fft.rfft(b, N, axis=0) * np.fft.rfft(ir, N, axis=0), N, axis=0)[:n]
    x = b + wet * .45 + drums; x = np.tanh(x / (np.abs(x).max() + 1e-9) * 1.4) * .7
    f = np.ones(n); a = int(.4 * SR); z = min(n, int(1.8 * SR)); f[:a] = np.linspace(0, 1, a); f[-z:] *= np.linspace(1, 0, z) ** 1.3
    return (x * f[:, None]).astype(np.float32)
