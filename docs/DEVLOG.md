# Cozy Arcade SFX — build log

Not a changelog. A changelog tells you what moved; this tells you what was wrong
and how it got measured. Every number below came out of running `generate.py`
and reading the bytes it wrote, on 2026-12-11, Python 3.9.6 / numpy 2.0.2.

---

## 1. Peak normalisation is a lie we tell ourselves

The first version of this pack peak-normalised all 24 sounds to −1.0 dBFS and
called it done. That is the standard thing to do, and it is the reason free
sound packs still feel uneven: **peak says nothing about loudness.** A 70 ms tick
and a 690 ms jackpot can share a peak and be worlds apart in energy.

So the files were measured after writing, from the int16 data on disk:

```
RMS spread across the pack:  7.04 dB
quietest   steam.wav    -18.75 dB
loudest    lose.wav     -11.71 dB
```

Seven decibels. If you dropped all 24 into an engine at unity gain, `steam` would
sound like it was in the next room and `lose` would slap you.

The fix is not to normalise RMS at build time — that would crush the dynamics the
sounds are designed around, and a UI "tick" *should* be transient-sharp. Instead
each file ships with a **suggested gain trim** toward a −15 dB RMS reference,
clamped to ±9/+6 dB so no sound gets a silly amount of makeup:

```python
def suggested_gain(rms_db: float) -> float:
    g = TARGET_RMS_DB - rms_db
    return max(GAIN_MIN_DB, min(GAIN_MAX_DB, g))
```

`steam` gets +3.8 dB, `lose` gets −3.3 dB. The table in the README is that output
verbatim. Nothing in the pack is loudness-normalised to a game-bus standard, and
that is stated as a limit rather than hidden.

## 2. The fade has to happen before the peak is taken

`render()` does this, in this order, and the order is the whole point:

```python
x = fade(x, FADE_IN, FADE_OUT)
pk = float(np.max(np.abs(x)))
x = x / pk * _db(PEAK_DBFS)
```

Normalise first and fade second, and the reported peak is a number the file does
not contain any more — the fade shaved it. That is the kind of thing that passes
every review until someone opens the WAV and finds the pack is not at the level
the documentation claims.

Then there is a second, uglier version of the same trap: the in-memory float is
not the file either. `write_wav()` quantises to int16, which can move the peak by
a hair. So the measurement is taken from the bytes that were written:

```python
write_wav(path, x)
rows.append((name, title, params, measure(read_wav(path))))
```

`read_wav()` asserts mono, 16-bit, 44.1 kHz and converts back to float. Every
duration, peak, RMS and crest factor in this repository is read off the shipped
artifact. If the script ever lies, the assertion catches the format part of it.

Result, across all 24 files: `i[0] == i[N] == 0`. Every file starts and ends on
exact digital silence. No clicks when a loop restarts, no click when a one-shot
lands on a frame boundary.

The honest wrinkle: the fade is 4 ms in, 45 ms out, and some sounds have real
transient energy inside that 4 ms window. `tick.wav` reaches 11.52 % of its own
peak within the first 32 samples, `blip.wav` 6.97 %. Those are *supposed* to be
sharp. The fade is a DC-click guard, not a softener, and the numbers make it
visible which ones are doing that job under time pressure.

## 3. Aliasing was designed out, not filtered out

Every pitched sound is additive partials, and the partial count is capped against
the fundamental, not chosen by hand:

```python
PARTIAL_CAP = 0.44
kmax = max(1, min(harmonics, int(PARTIAL_CAP * SR / max(f0, 1.0))))
```

A saw at 1200 Hz with `harmonics=8` would put the 8th partial at 9.6 kHz — fine.
The same shape at 6 kHz would put it at 48 kHz, past Nyquist, and it would fold
back down as a phantom tone that *sounds like a different pitch*, not like noise.
Capping at 44 % of the sample rate leaves room for the filters' overshoot and
means no partial in the pack can alias, at any parameter a user edits.

`bell_tone()` — the inharmonic stack used for metal, ceramic and glass — skips a
ratio outright rather than clamping it:

```python
if f >= PARTIAL_CAP * SR:
    continue
```

A clamped partial would pile several ratios onto the same frequency and produce a
loud bump that isn't in the design. Dropping it just makes the bell darker.

Worth admitting: the comment on that constant and the README both said "44 % of
Nyquist" for a while. The code is `PARTIAL_CAP * SR`, which is 44 % of the *sample
rate* — 19 404 Hz, or 88 % of Nyquist. Half the claimed margin. The behaviour was
always fine (19 404 Hz is still below 22 050 Hz, so nothing aliases), but the
documentation described a tighter guard than the one that exists, and a reader who
trusted it would have picked a much higher `PARTIAL_CAP` than is safe. Both places
now state the real number.

## 4. Glides need phase, not time

The naive sweep is `sin(2π f(t) t)`. It is wrong: when f changes, the argument
jumps, and you hear a discontinuity — a click, mid-swoosh.

`tone()` accumulates phase instead:

```python
freq = float(f0) * (float(f1) / float(f0)) ** g   # exponential glide
ph = 2.0 * np.pi * np.cumsum(freq) / SR
```

Summing frequency over samples keeps phase continuous no matter how fast the
pitch moves, which is what makes `whoosh`, `lose` and the filter sweeps read as
motion rather than as an artifact. Exponential, not linear, because pitch is
perceived logarithmically — a linear Hz ramp sounds like it accelerates into the
wrong end.

Same idea in the filter: `biq()` re-evaluates the RBJ coefficients **per sample**
and accepts a whole curve as the cutoff, so a sweep from 400 Hz to 6 kHz is one
smooth move instead of a staircase of clicks at each coefficient update boundary.
It is a Python loop over 44100 samples per second of audio and it is slow, and it
is the reason `power_up` and `menu_open` do not crackle.

## 5. A reverb with no impulse response

18 of the 24 sounds have a tail. There is no IR file and no FFT — just a
Schroeder plate, four serial comb filters into two serial allpasses, with integer
sample delays:

```python
combs=(537, 691, 877, 1031)     # 12.18 / 15.67 / 19.89 / 23.38 ms
allpass=(225, 409)              # 5.10 / 9.27 ms
```

Those delay lengths are deliberately not multiples of each other. Two combs whose
lengths share a factor reinforce the same set of frequencies and the tail turns
into a metallic ringing "boing" instead of a space. Uneven, near-prime spacing is
what makes four feedback delays pass for a room.

The part that keeps the pack honest is at the end:

```python
wet = wet * (x_pk / wet_pk)
return x * (1.0 - mix) + wet * mix
```

The wet path is rescaled to the dry peak before mixing, so adding reverb **cannot
raise the file's peak.** Without that, `--format markdown` would report a peak
that only exists because of the tail, and the normalisation step would be trading
down the actual sound to pay for a reverb that nobody asked to be loud.

Mix runs 7–26 %, comb feedback 0.42–0.76. `bell` and `win` sit near the top;
`tick` and `ui_hover` are dry on purpose — a hover sound plays dozens of times a
minute, and a tail on a hover sound is how you make a player hate a UI.

## 6. Reproducibility, checked instead of assumed

Each sound gets its own noise stream from one master seed:

```python
rng = np.random.default_rng(SEED + 101 * idx)
```

`101 * idx` rather than `idx` so the per-sound streams do not sit close together
in the generator's state — neighbouring seeds in a PCG64 stream can still be
correlated over short windows, and `steam`, `pour` and `splash` all draw noise
from the same place.

The claim "this pack is rebuildable from one file" is worthless if nobody reruns
it. So it was rerun, into a separate directory, and compared byte for byte:

```
$ python3 generate.py --out /tmp/rerun
$ for f in wavs/*.wav; do cmp -s "$f" "/tmp/rerun/$(basename $f)" || echo "DIFFERS $f"; done
byte-identical=24 differing=0
$ cat wavs/*.wav | shasum -a 256
169703e8fbaaa2d3ecbd92520c9942d701ced785a1ff46abb5c4562ac09a615a
```

24 files, 755 610 bytes, same hash. That is also why the pack is 738 kB and not
40 MB: the artifact is a script, and the WAVs are a build output. If every WAV in
this repository were deleted tomorrow, `python3 generate.py` brings them all back,
bit for bit.

Floating point determinism is not a universal guarantee and the README says so —
this holds for a given numpy version. `standard_normal` internals could change in
a future release, and then the hashes would move while the pack stayed correct.

---

## What this pack will not do for you

- It is mono. There are no stereo files, so nothing here will widen a mix.
- The Schroeder plate is glue for a coin or a bell, not a room simulation. Do not
  use it to fake a cave.
- These are UI sounds. 24 of them, 8.56 seconds of audio total. If you need
  footsteps, weapons or music, this is the wrong pack and the licence is not the
  reason.

*Made by one person at Upstate Interactive, with AI assistance on the synthesis
code and this write-up. Every figure quoted above was produced by running the
script in this repository and reading its output; nothing here was estimated.*

---

# Türkçe

Bu paket 24 UI sesinden oluşuyor ve hepsi `generate.py` ile sıfırdan üretiliyor —
hazır sample yok, dolayısıyla lisansı takip edilecek üçüncü taraf ses de yok.

Tepe (peak) normalizasyonu sesleri eşitlemiyor: 24 dosyanın RMS değerleri arasında
**7.04 dB** fark kaldı (`steam` −18.75, `lose` −11.71). Bu yüzden her dosya, −15 dB
RMS referansına göre ölçülmüş bir **önerilen kazanç** değeriyle geliyor; README'deki
tablo `generate.py`'nin doğrudan çıktısı.

Üç detay önemli: (1) fade, peak normalizasyonundan **önce** uygulanıyor, böylece
raporlanan tepe gerçekten dosyada var — 24 dosyanın da ilk ve son örneği tam sessiz.
(2) Hiçbir harmonik örnekleme hızının %44'ünü (19 404 Hz, Nyquist'in %88'i) geçemiyor;
aliasing filtreyle bastırılmıyor, tasarım aşamasında ortadan kalkıyor. (3) Kayan tonlar `sin(2π·f(t)·t)` yerine birikimli
faz (`cumsum`) ile üretiliyor, bu yüzden whoosh ve power_up seslerinde orta yerde klik
duymuyorsun.

Reverb için impulse response dosyası yok: 4 comb + 2 allpass'tan oluşan bir Schroeder
plaka, ve ıslak sinyal kuru sinyalin tepesine ölçeklenerek karıştırılıyor — yani reverb
dosyanın peak'ini yükseltemiyor.

`generate.py` ikinci kez çalıştırıldı ve 24 dosyanın tamamı bayt bayt aynı çıktı
(SHA-256 `169703e8…`). Tüm WAVlar silinse bile tek dosyadan geri üretilebiliyor.
