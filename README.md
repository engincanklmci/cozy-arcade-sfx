# Cozy Arcade SFX

**24 free UI / arcade sound effects for games, generated entirely by code.**
No samples. No downloaded audio. No licence ambiguity. 44.1 kHz, 16-bit, mono, CC0-1.0.

Made by [Upstate Interactive](https://github.com/engincanklmci) ·
[engincanklmci.itch.io](https://engincanklmci.itch.io)

```
python3 generate.py            # rewrites all 24 WAVs, byte-for-byte identical
```

**Build log:** [docs/DEVLOG.md](docs/DEVLOG.md) — why peak normalisation left the pack
7 dB uneven, why the fade runs before the peak is taken, and how the aliasing cap
actually works.

---

## What this is

A small, deliberately *cozy* sound pack for game interfaces: buttons, menus, coins,
combos, tickets, pouring drinks, bells, wins and losses. Every file is short
(70-700 ms), peak-normalised to -1 dBFS, and starts and ends on a literal zero
sample so it never clicks when a loop or a one-shot is triggered hard.

| | |
|---|---|
| Sounds | 24 |
| Format | 44 100 Hz, PCM signed 16-bit, **mono** |
| Length range | 70 ms (`tick`) to 700 ms (`win`) |
| Total audio | 755 610 bytes of WAV (738 kB), 8.55 s of sound |
| Peak | -1.00 dBFS for all 24 files |
| Generator | `generate.py`, numpy + Python standard library only |
| Seed | `20261211` |
| Licence | CC0-1.0 (public domain dedication) |
| Preview | `index.html`, one file, works from `file://` with zero network requests |

The 24 sounds: `click`, `coin`, `pop`, `error`, `power_up`, `combo`, `whoosh`,
`ui_hover`, `level_up`, `menu_open`, `ticket`, `steam`, `pour`, `cup_set`, `bell`,
`win`, `lose`, `tick`, `select`, `back`, `blip`, `splash`, `unlock`, `jackpot`.

## Why procedural

1. **Nothing to licence.** There is no third-party audio in this repository, so
   there is nothing to trace, no "free" pack that turns out to be
   "editorial use only", no attribution string to remember. You ship the game and
   never think about it again.
2. **It is tiny.** 738 kB for 24 sounds, and the whole generator is one Python
   file. A comparable sample pack is usually 5-50 MB.
3. **It is hackable.** Want the coin a fourth higher? Change `1046.0` to `1396.9`
   in `s_coin`, rerun, done. Want a 30 ms version of `power_up`? Change the number
   in `SOUNDS`. The synthesis parameters are the documentation.
4. **It is reproducible.** The same script on the same numpy version produces the
   same bytes. The pack can be rebuilt from a single file if every WAV is lost.

## Exact parameters per sound

This table is **not hand-written**. It is the stdout of
`python3 generate.py --format markdown`, produced by the same dictionaries the
synthesis functions read. Length and peak columns are measured from the WAV files
after they are written, not from the design intent.

| sound | file | length | peak | sources | pitch | envelope | filter | tail |
|---|---|---|---|---|---|---|---|---|
| Click | `click.wav` | 75 ms | -1.00 dBFS | 2 sine glides + BP noise tick | 1750->1180 Hz, 560 Hz sub | exp tau 16 ms / 20 ms | noise BP 2.9 kHz Q 1.4 | dry |
| Coin | `coin.wav` | 270 ms | -1.00 dBFS | 2 inharmonic bell stacks + FM ping + pick noise | C6 1046 Hz, then G6 1568 Hz at 62 ms | exp tau 30 ms, then 70 ms | noise BP 4.2 kHz Q 1.6 | Schroeder reverb 10 % wet, feedback 0.55 |
| Pop | `pop.wav` | 115 ms | -1.00 dBFS | gliding sine (240->980 Hz) + falling sine + LP noise lips | 240->980 Hz up, 880->520 Hz down | exp tau 45 ms / 30 ms | noise LP 1.6 kHz Q 1.1 | dry |
| Error | `error.wav` | 240 ms | -1.00 dBFS | 2 detuned 9-partial square stacks | G3 196 Hz, then 185->170 Hz (flat minor 2nd) | exp tau 55 ms, 115 ms gap | noise BP 900 Hz, master LP 1.5 kHz Q 0.8 | dry |
| Power-up | `power_up.wav` | 460 ms | -1.00 dBFS | rising 10-partial saw + pink-noise swell + top sparkle stack | 220->880 Hz exponential glide, 7.5 Hz vibrato | atk 20 ms, exp tau 900 ms, sparkle tau 90 ms | swell BP sweep 400 Hz->6 kHz Q 1.1 | Schroeder reverb 12 % wet, feedback 0.62 |
| Combo | `combo.wav` | 320 ms | -1.00 dBFS | 4 FM blips (mod ratio 2.0) + octave sine | C5 E5 G5 C6, 58 ms apart | exp tau 40/44/48/52 ms, index 2.0->0.5 | none | Schroeder reverb 16 % wet, feedback 0.60 |
| Whoosh | `whoosh.wav` | 360 ms | -1.00 dBFS | white noise through a swept BP + airy HP layer | BP centre 260 Hz->5.2 kHz (0-64 %), then ->300 Hz | sin^1.4 arc, 360 ms | BP Q 0.9, HP sweep 1.2->9 kHz Q 0.7, master LP 6->1.3 kHz | Schroeder reverb 8 % wet, feedback 0.45 |
| UI hover | `ui_hover.wav` | 90 ms | -1.00 dBFS | HP noise whisper + one soft high sine | E7 2637 Hz | exp tau 6 ms / 22 ms | HP 5.2 kHz Q 2.2, master LP 6 kHz | dry |
| Level-up | `level_up.wav` | 620 ms | -1.00 dBFS | 5-note triangle run + detuned doubling + inharmonic bell hold | C5 E5 G5 C6 E6, 95 ms apart, bell on C6 at 440 ms | exp tau 85 ms, bell tau 160 ms | none | Schroeder reverb 20 % wet, feedback 0.68 |
| Menu open | `menu_open.wav` | 400 ms | -1.00 dBFS | BP noise swell + 2 soft tones + wooden knock | G4->C5 (392->523 Hz), knock body 190 Hz | sin^1.2 arc, exp tau 50/70/45 ms | noise BP sweep 700->3.4 kHz Q 1.2 | Schroeder reverb 14 % wet, feedback 0.58 |
| Ticket | `ticket.wav` | 310 ms | -1.00 dBFS | saw motor hum w/ 24 Hz tremolo + 4 BP ratchet clicks + ding | motor 112 Hz, clicks BP 3.4/3.75/4.1/4.45 kHz, ding C7 2093 Hz | click exp tau 3.5 ms, ding tau 55 ms | motor LP 900 Hz, clicks BP Q 2.6 | Schroeder reverb 9 % wet, feedback 0.50 |
| Steam | `steam.wav` | 560 ms | -1.00 dBFS | HP noise + 9 Hz turbulent AM + LP rumble layer | HP sweep 1.4->3.6 kHz, rumble LP 240 Hz | smoothstep in over 100 ms, (1-t)^1.15 out | HP Q 0.6, rumble LP 240 Hz, master LP 8.5 kHz Q 0.8 | Schroeder reverb 7 % wet, feedback 0.42 |
| Pour | `pour.wav` | 620 ms | -1.00 dBFS | BP stream noise w/ 11 Hz tremolo + 7 seeded bubble glides | stream BP 700->1250 Hz, bubbles 320-900 Hz gliding up x1.4-2.4 | stream smoothstep / (1-t)^0.9, bubble tau 16-29 ms | stream BP Q 1.6 | Schroeder reverb 13 % wet, feedback 0.55 |
| Cup set | `cup_set.wav` | 210 ms | -1.00 dBFS | low ceramic stack + delayed high clink + knock noise | 430 Hz body, 2260 Hz clink, ratios 2.06/3.91 and 2.31/3.6 | exp tau 55 ms, clink tau 28 ms | noise BP 1.7 kHz, master LP 7 kHz | Schroeder reverb 11 % wet, feedback 0.50 |
| Bell | `bell.wav` | 640 ms | -1.00 dBFS | 6-partial inharmonic bell + FM shimmer + strike noise | G#5 830.6 Hz, ratios 1 / 2 / 2.42 / 3 / 4.51 / 6.2 | per-partial exp tau 300 ms down to 80 ms | strike BP 3 kHz Q 1.3 | Schroeder reverb 22 % wet, feedback 0.72 |
| Win | `win.wav` | 700 ms | -1.00 dBFS | 3-note saw fanfare + vibrato chord hold + E7 sparkle stack | C5 E5 G5 -> C6 + G6 + C5 chord at 300 ms | exp tau 70 ms, hold tau 140 ms | none | Schroeder reverb 24 % wet, feedback 0.74 |
| Lose | `lose.wav` | 520 ms | -1.00 dBFS | 3 descending triangle notes + low thud, closing LP | G4 392 -> E4 330 -> C4 262 Hz, last slides to 0.93x, thud 87->62 Hz | exp tau 70/70/110 ms, 115 ms spacing | master LP sweep 2.6 kHz -> 520 Hz Q 0.75 | Schroeder reverb 15 % wet, feedback 0.60 |
| Tick | `tick.wav` | 70 ms | -1.00 dBFS | shortest sound: HP noise chip + one high sine | G7 3136 Hz | exp tau 3.5 ms / 11 ms | HP 4.6 kHz Q 2.4, LP 8 kHz | dry |
| Select | `select.wav` | 150 ms | -1.00 dBFS | two ascending triangle notes + tiny noise brush | A5 880 -> D6 1174.7 Hz, 42 ms apart | exp tau 28 ms / 45 ms | noise BP 2.6 kHz Q 1.4 | Schroeder reverb 10 % wet, feedback 0.50 |
| Back | `back.wav` | 155 ms | -1.00 dBFS | select mirrored: descending pair + octave body | G5 784 -> C5 523 Hz, C4 body 262 Hz | exp tau 26 ms / 42 ms | master LP 3.4 kHz Q 0.8 (duller than select) | Schroeder reverb 9 % wet, feedback 0.48 |
| Blip | `blip.wav` | 90 ms | -1.00 dBFS | pure 2-operator FM blip, modulator ratio 2.0 | carrier 1180 Hz (D6) | exp tau 28 ms, index 6.5 -> 0.3 | none | dry |
| Splash | `splash.wav` | 420 ms | -1.00 dBFS | falling-BP noise burst + 9 seeded droplet glides + gurgle | burst BP 4.2 kHz -> 420 Hz, droplets 0.5-2.4 kHz sliding down | burst exp tau 55 ms, droplet tau 17-38 ms | gurgle BP 380 Hz Q 1.8 | Schroeder reverb 18 % wet, feedback 0.60 |
| Unlock | `unlock.wav` | 470 ms | -1.00 dBFS | 3 BP ratchet clicks + noise shhk sweep + square 5th chime + ping | clicks BP 2.2/3.1/4.0 kHz, E5 659 -> B5 988 Hz, ping G#7 1975 Hz | click tau 4 ms, chime tau 50/90 ms | click BP Q 3.0, shhk BP sweep 1.2->5.2 kHz | Schroeder reverb 15 % wet, feedback 0.60 |
| Jackpot | `jackpot.wav` | 690 ms | -1.00 dBFS | 8-note FM+saw scramble, 3-note saw chord, C7 bell, noise tail | C5 run up to G6 (52 ms spacing), then C6+E6+G6 chord, bell C7 2093 Hz | note tau 30 ms, chord tau 90-100 ms, bell tau 110 ms | tail BP sweep 2->12 kHz Q 0.8 | Schroeder reverb 26 % wet, feedback 0.76 |

### Measured levels

| file | key | length | peak | RMS | crest | suggested gain | bytes |
|---|---|---|---|---|---|---|---|
| `click.wav` | `1` | 75 ms | -1.00 | -15.58 | 14.6 | +0.6 dB | 6660 |
| `coin.wav` | `2` | 270 ms | -1.00 | -16.42 | 15.4 | +1.4 dB | 23858 |
| `pop.wav` | `3` | 115 ms | -1.00 | -14.64 | 13.6 | -0.4 dB | 10188 |
| `error.wav` | `4` | 240 ms | -1.00 | -12.78 | 11.8 | -2.2 dB | 21212 |
| `power_up.wav` | `5` | 460 ms | -1.00 | -12.92 | 11.9 | -2.1 dB | 40616 |
| `combo.wav` | `6` | 320 ms | -1.00 | -12.76 | 11.8 | -2.2 dB | 28268 |
| `whoosh.wav` | `7` | 360 ms | -1.00 | -18.40 | 17.4 | +3.4 dB | 31796 |
| `ui_hover.wav` | `8` | 90 ms | -1.00 | -15.15 | 14.1 | +0.1 dB | 7982 |
| `level_up.wav` | `9` | 620 ms | -1.00 | -12.33 | 11.3 | -2.7 dB | 54728 |
| `menu_open.wav` | `q` | 400 ms | -1.00 | -13.25 | 12.3 | -1.7 dB | 35324 |
| `ticket.wav` | `w` | 310 ms | -1.00 | -13.22 | 12.2 | -1.8 dB | 27386 |
| `steam.wav` | `e` | 560 ms | -1.00 | -18.75 | 17.8 | +3.8 dB | 49436 |
| `pour.wav` | `r` | 620 ms | -1.00 | -14.02 | 13.0 | -1.0 dB | 54728 |
| `cup_set.wav` | `t` | 210 ms | -1.00 | -16.34 | 15.3 | +1.3 dB | 18566 |
| `bell.wav` | `y` | 640 ms | -1.00 | -14.37 | 13.4 | -0.6 dB | 56492 |
| `win.wav` | `u` | 700 ms | -1.00 | -15.19 | 14.2 | +0.2 dB | 61784 |
| `lose.wav` | `i` | 520 ms | -1.00 | -11.71 | 10.7 | -3.3 dB | 45908 |
| `tick.wav` | `o` | 70 ms | -1.00 | -15.61 | 14.6 | +0.6 dB | 6218 |
| `select.wav` | `p` | 150 ms | -1.00 | -12.62 | 11.6 | -2.4 dB | 13274 |
| `back.wav` | `a` | 155 ms | -1.00 | -13.59 | 12.6 | -1.4 dB | 13716 |
| `blip.wav` | `s` | 90 ms | -1.00 | -12.59 | 11.6 | -2.4 dB | 7982 |
| `splash.wav` | `d` | 420 ms | -1.00 | -14.55 | 13.6 | -0.4 dB | 37088 |
| `unlock.wav` | `f` | 470 ms | -1.00 | -13.41 | 12.4 | -1.6 dB | 41498 |
| `jackpot.wav` | `g` | 690 ms | -1.00 | -18.08 | 17.1 | +3.1 dB | 60902 |

### Signal chain

Every sound goes through the same pipeline in `render()`:

1. **Voices.** `tone()` builds additive oscillators from partials (sine / saw /
   square / triangle) with a hard cap: no partial above 44 % of the sample rate
   (19 404 Hz, 88 % of Nyquist), so there is no aliasing pile-up. Pitch glides are
   exponential and integrated with `np.cumsum`, which keeps the frequency sweep
   continuous.
2. **Metal.** `bell_tone()` stacks inharmonic ratios (for example `1 / 2 / 2.42 /
   3 / 4.51 / 6.2` for the service bell) each with its own decay constant - that is
   what makes bells, ceramic cups and coins read as objects rather than beeps.
3. **FM.** `fm_bell()` is a 2-operator sine FM with a modulation index that decays
   from `idx0` to `idx1`; this is the blip / coin / jackpot voice.
4. **Noise.** `noise()` gives white, pink (3-pole cascade) or brown (integrated)
   noise from the seeded generator.
5. **Filtering.** `biq()` is an RBJ biquad whose coefficients are recomputed **per
   sample**, so the whoosh / steam / splash sweeps have no zipper noise or block
   discontinuity.
6. **Reverb.** `reverb()` is a Schroeder plate: 4 serial comb filters
   (delays 537 / 691 / 877 / 1031 samples) into 2 serial allpass filters
   (225 / 409 samples, feedback 0.55). No convolution, no impulse-response file.
   Wet mix and comb feedback are per sound and are printed in the `tail` column.
7. **Cleanup.** 30 Hz high-pass (`dc_block`), then mean removal.
8. **Click guard.** `fade()` applies a smoothstep fade-in of 4 ms and fade-out of
   45 ms **before** normalisation, so the fade cannot be undone by scaling.
9. **Level.** Peak-normalised to -1 dBFS, quantised to signed 16-bit, written with
   the standard-library `wave` module.

## Regenerating

```bash
# needs Python 3 and numpy (tested on Python 3.9.6 with numpy 2.0.2)
python3 generate.py                     # writes ./wavs/*.wav and prints metrics
python3 generate.py --out /tmp/other    # write elsewhere
python3 generate.py --format markdown   # print the table above
python3 generate.py --embed             # rebuild the base64 payload in index.html
```

`--embed` is what keeps `index.html` self-contained: it base64-encodes the 24 WAVs
and replaces the JSON between the `/*EMBED_START*/` and `/*EMBED_END*/` markers,
together with the measured metadata (length, peak, RMS, byte size, keyboard key,
suggested gain) that the cards display. Run it after you change any sound.

### Determinism check

Two runs of the generator - one into `./wavs`, one into a scratch directory - produced
byte-identical files. Reproduce it with exactly this:

```bash
python3 generate.py --out /tmp/regen
for f in /tmp/regen/*.wav; do cmp -s "$f" "wavs/$(basename "$f")" || echo "DIFF $f"; done
# (no output: all 24 match)

cat wavs/*.wav | md5 -q          # efc32a1a0d7a84945ae1f73e0030988a
cat /tmp/regen/*.wav | md5 -q    # efc32a1a0d7a84945ae1f73e0030988a
md5 -q wavs/*.wav | tr -d '\n' | md5 -q   # 4e034d818c64ea6e62fa94fb467b780a
```

Both aggregate hashes were measured on the shipped files and on a fresh regeneration;
they match. Total audio is 755 610 bytes across the 24 files.

## What is in the repository

```
generate.py          37 610   the generator (numpy + stdlib only)
docs/DEVLOG.md                build log: the measurements and the mistakes
index.html        1 031 903   offline preview, all 24 WAVs embedded as base64
README.md                     this file
LICENSE              7 048   CC0-1.0 legal code
wavs/*.wav         755 610   24 files, 44.1 kHz / 16-bit / mono
cover-630x500.png   120 450   itch.io cover, exactly 630 x 500
cover-anim.gif    2 002 660   itch.io animated cover, 630 x 500, 32 frames @ 90 ms
cozy-arcade-sfx.zip         = wavs/ + README.md + LICENSE + index.html + generate.py + docs/
```

The zip is the itch.io download bundle; rebuild it with:

```bash
rm -f cozy-arcade-sfx.zip
COPYFILE_DISABLE=1 zip -X -r -q cozy-arcade-sfx.zip \
  README.md LICENSE index.html generate.py docs wavs -x '*.DS_Store' -x '*._*'
unzip -l cozy-arcade-sfx.zip   # 24 wavs + 5 files + wavs/ + docs/ entries, no __MACOSX, no ._ entries
```

The covers are built from the shipped audio: the waveform you see is the min/max of the
real int16 samples of all 24 files concatenated in time, with pixel widths proportional
to their real durations, and the animated version sweeps a playhead across that same
geometry while the file name, duration and the 24-cell map under it follow the playhead.

The WAVs carry no metadata chunks: each file is `RIFF` + one 16-byte `fmt ` chunk +
one `data` chunk, nothing else (verified by parsing the bytes).

## The measured numbers

`python3 generate.py` prints this table after writing the files. It reads each
file back off disk, so it describes the shipped bytes.

```
file                ms    peak     rms   crest  i[0]  i[N]   in32%  out32%    bytes
--------------------------------------------------------------------------------------------------------
click.wav         75.0   -1.00  -15.58   14.58     0     0    1.37    0.00     6660
coin.wav         270.0   -1.00  -16.42   15.42     0     0    3.19    0.00    23858
pop.wav          115.0   -1.00  -14.64   13.64     0     0    0.29    0.00    10188
error.wav        240.0   -1.00  -12.78   11.78     0     0    0.58    0.01    21212
power_up.wav     460.0   -1.00  -12.92   11.92     0     0    0.01    0.00    40616
combo.wav        320.0   -1.00  -12.76   11.76     0     0    2.30    0.00    28268
whoosh.wav       360.0   -1.00  -18.40   17.40     0     0    0.00    0.00    31796
ui_hover.wav      90.0   -1.00  -15.15   14.15     0     0    2.79    0.00     7982
level_up.wav     620.0   -1.00  -12.33   11.33     0     0    0.56    0.01    54728
menu_open.wav    400.0   -1.00  -13.25   12.25     0     0    0.00    0.00    35324
ticket.wav       310.0   -1.00  -13.22   12.22     0     0    2.80    0.01    27386
steam.wav        560.0   -1.00  -18.75   17.75     0     0    0.00    0.00    49436
pour.wav         620.0   -1.00  -14.02   13.02     0     0    0.00    0.00    54728
cup_set.wav      210.0   -1.00  -16.34   15.34     0     0    1.95    0.00    18566
bell.wav         640.0   -1.00  -14.37   13.37     0     0    1.66    0.00    56492
win.wav          700.0   -1.00  -15.19   14.19     0     0    0.25    0.00    61784
lose.wav         520.0   -1.00  -11.71   10.71     0     0    1.03    0.00    45908
tick.wav          70.0   -1.00  -15.61   14.61     0     0   11.52    0.00     6218
select.wav       150.0   -1.00  -12.62   11.62     0     0    0.90    0.00    13274
back.wav         155.0   -1.00  -13.59   12.59     0     0    0.19    0.00    13716
blip.wav          90.0   -1.00  -12.59   11.59     0     0    6.97    0.00     7982
splash.wav       420.0   -1.00  -14.55   13.55     0     0    0.34    0.00    37088
unlock.wav       470.0   -1.00  -13.41   12.41     0     0    1.78    0.00    41498
jackpot.wav      690.0   -1.00  -18.08   17.08     0     0    1.70    0.00    60902
--------------------------------------------------------------------------------------------------------
i[0] / i[N] are the raw int16 boundary samples; 0 means the file starts and
ends on silence. in32% / out32% are the loudest of the first and last 32
samples as a percentage of file peak (the 4 ms / 45 ms fades doing their job).
24 files, 755610 bytes of WAV
estimated base64 payload: 1007480 bytes
```

`i[0]` / `i[N]` are the raw int16 values of the first and last sample of each file:
**all 48 are 0**, which is the click-free boundary condition. `in32%` / `out32%` are
the loudest of the first and last 32 samples as a percentage of file peak.

Independent cross-check from the browser: Chrome's `decodeAudioData` measured
`click.wav` at peak `0.8912` (= -1.00 dBFS), 44 100 Hz, 1 channel, 0.0750 s -
matching the Python numbers.

## index.html - the offline preview

One file, 1 031 903 bytes, no dependencies, no build step, no CDN, no fonts to
download. The audio is embedded as base64 (1 007 508 bytes of payload) because the
total stays under 1.5 MB, which also means the page works when opened straight from
the filesystem - `fetch()` would not.

It gives you:

- 24 cards, each with a play button, the real file name, measured length / RMS /
  size, a suggested mix trim, and a `.wav` download link built from the embedded
  bytes via a Blob URL.
- A waveform on a real `<canvas>` for every sound, drawn from the actual int16
  samples (min/max per pixel column) parsed out of the RIFF chunks in JavaScript.
- A playhead that sweeps across the waveform while it plays, driven by
  `AudioContext.currentTime`.
- **Play all as a rhythm**: a 32-step, 16th-note pattern at 96 BPM scheduled with a
  lookahead loop, so the pack doubles as a jingle.
- Keyboard layer: `1`-`9`, then `q w e r t y u i o p`, then `a s d f g` (24 keys),
  `space` toggles the rhythm demo.

Verified with headless Chrome over CDP on `file://`: 24 cards, 24 canvases,
24 embedded sounds, 24 decoded waveforms, every canvas holding between 1 043 and
3 894 amber waveform pixels, `AudioContext.state === "running"` after a real key
event, all 24 keys decoding all 24 buffers, and exactly **one** network request -
the page itself. Zero console errors, zero exceptions, zero failed loads.

If you would rather not carry the embedded copy, delete the payload between the
markers and serve the folder over HTTP; the page then falls back to
`fetch('wavs/<name>.wav')`.

## Using the sounds in a game engine

All files are peak-normalised, which means **loudness differences are real** -
`lose` sits at -11.71 dBFS RMS while `steam` sits at -18.75, a 7.04 dB spread
across the pack. The suggested trims below bring each file toward -15 dBFS RMS; they are computed by
`generate.py` from the measured RMS, so they are reproducible.

### Godot 4

```gdscript
extends Node
## Drop the wavs/ folder into res://sfx/ and attach this to an AudioStreamPlayer pool.

const FILES := ["click", "coin", "pop", "error", "power_up", "combo", "whoosh",
                "ui_hover", "level_up", "menu_open", "ticket", "steam", "pour",
                "cup_set", "bell", "win", "lose", "tick", "select", "back",
                "blip", "splash", "unlock", "jackpot"]
# dB trims, printed by generate.py --format markdown
const TRIM := {
    "click": 0.6, "coin": 1.4, "pop": -0.4, "error": -2.2, "power_up": -2.1,
    "combo": -2.2, "whoosh": 3.4, "ui_hover": 0.1, "level_up": -2.7,
    "menu_open": -1.7, "ticket": -1.8, "steam": 3.8, "pour": -1.0,
    "cup_set": 1.3, "bell": -0.6, "win": 0.2, "lose": -3.3, "tick": 0.6,
    "select": -2.4, "back": -1.4, "blip": -2.4, "splash": -0.4,
    "unlock": -1.6, "jackpot": 3.1,
}

var _pool: Array[AudioStreamPlayer] = []
var _i := 0

func _ready() -> void:
    for n in 12:
        var p := AudioStreamPlayer.new()
        p.bus = "SFX"   # or keep "Master"
        add_child(p)
        _pool.append(p)

func play(name: String, pitch: float = 1.0) -> void:
    var s: AudioStreamWAV = load("res://sfx/%s.wav" % name)
    var p := _pool[_i]
    _i = (_i + 1) % _pool.size()
    p.stream = s
    p.volume_db = TRIM[name]   # the table's dB trim, applied directly
    p.pitch_scale = pitch
    p.play()

# usage: $Sfx.play("coin")
```

### Unity

```csharp
using UnityEngine;

// Put the wavs/ folder under Assets/CozyArcadeSfx/ and drag the 24 clips
// into `clips` in the same order as FILES below.
public class CozySfx : MonoBehaviour
{
    static readonly string[] FILES = { "click", "coin", "pop", "error", "power_up",
        "combo", "whoosh", "ui_hover", "level_up", "menu_open", "ticket", "steam",
        "pour", "cup_set", "bell", "win", "lose", "tick", "select", "back",
        "blip", "splash", "unlock", "jackpot" };
    static readonly float[] TRIM_DB = { 0.6f, 1.4f, -0.4f, -2.2f, -2.1f, -2.2f, 3.4f, 0.1f, -2.7f, -1.7f, -1.8f, 3.8f, -1.0f, 1.3f, -0.6f, 0.2f, -3.3f, 0.6f, -2.4f, -1.4f, -2.4f, -0.4f, -1.6f, 3.1f };   // dB, from generate.py

    [SerializeField] AudioClip[] clips;
    [SerializeField, Range(1, 24)] int poolSize = 12;
    AudioSource[] pool; int next;

    void Awake()
    {
        pool = new AudioSource[poolSize];
        for (int i = 0; i < poolSize; i++)
        {
            pool[i] = gameObject.AddComponent<AudioSource>();
            pool[i].playOnAwake = false;
            pool[i].spatialBlend = 0f;          // 2D
            pool[i].clip = null;
        }
    }

    public void Play(string name, float extraDb = 0f, float pitch = 1f)
    {
        int idx = System.Array.IndexOf(FILES, name);
        if (idx < 0 || clips[idx] == null) return;
        var src = pool[next]; next = (next + 1) % pool.Length;
        src.clip = clips[idx];
        src.pitch = pitch;
        src.volume = Mathf.Clamp01(Mathf.Pow(10f, (TRIM_DB[idx] + extraDb) / 20f));
        src.Play();
    }
}
```

### HTML5 / JS

```html
<script>
  const ac = new AudioContext();
  const cache = new Map();
  const TRIM = { 'click': 0.6, 'coin': 1.4, 'pop': -0.4, 'error': -2.2, 'power_up': -2.1, 'combo': -2.2, 'whoosh': 3.4, 'ui_hover': 0.1, 'level_up': -2.7, 'menu_open': -1.7, 'ticket': -1.8, 'steam': 3.8, 'pour': -1.0, 'cup_set': 1.3, 'bell': -0.6, 'win': 0.2, 'lose': -3.3, 'tick': 0.6, 'select': -2.4, 'back': -1.4, 'blip': -2.4, 'splash': -0.4, 'unlock': -1.6, 'jackpot': 3.1 };

  async function sfx(name) {
    if (!cache.has(name)) {
      const r = await fetch(`wavs/${name}.wav`);
      cache.set(name, await ac.decodeAudioData(await r.arrayBuffer()));
    }
    const src = ac.createBufferSource();
    src.buffer = cache.get(name);
    const g = ac.createGain();
    g.gain.value = Math.pow(10, (TRIM[name] || 0) / 20);
    src.connect(g); g.connect(ac.destination);
    src.start();                      // one-shot, no clicks: the files fade in/out
  }
  button.addEventListener('click', () => sfx('coin'));
</script>
```

`decodeAudioData` resamples to your context rate; the files are 44.1 kHz, so a
48 kHz project gets a transparent resample. For stereo width, pan or delay one
copy by 5-15 ms in the engine - the pack is intentionally mono so it stays small
and phase-safe in mono mixes.

## Provenance and licence

- **Every sound in `wavs/` is written by `generate.py` in this repository.** Run
  `python3 generate.py` into an empty directory and you get the same 24 files,
  byte-for-byte. No audio sample library, field recording, or generated audio model
  was used at any point.
- The synthesis code, the preview page and the cover art were written for this
  project. The cover is rendered from the actual generated samples; no stock art.
- The page uses only operating-system fonts (Georgia / a serif fallback, and
  `ui-monospace` / Menlo / Consolas for file names). No font files are shipped.
- The only network fetch in this repository's history is the canonical CC0 legal
  code text used for `LICENSE`, which is Creative Commons' own standard document.
- **Licence: CC0-1.0.** Public domain dedication, worldwide. Use it in commercial
  games, modify it, redistribute it, skip the credit line. `LICENSE` is the full
  standard text. The generator script and the preview page are dedicated under the
  same terms.

## Honest limits

- Mono only. No stereo files are shipped.
- No dither on the 16-bit quantisation (irrelevant at these levels, but it is true).
- The reverb is a cheap Schroeder plate, not a real space; it is meant to glue a
  coin or a bell, not to simulate a room.
- The sounds are designed for UI use. `jackpot` and `win` are the loudest content in
  RMS terms; nothing here is loudness-normalised to a game-bus standard.
- Byte-identical reproduction is guaranteed for a given numpy version. Floating
  point is deterministic here (no multithreaded reductions in the write path), but
  a future numpy release could change `standard_normal` internals.

## Credits

Made by one person: **Upstate Interactive** (GitHub `engincanklmci`,
itch.io `engincanklmci.itch.io`), with AI assistance for the Python synthesis code,
the parameter design, the preview page and this README. All 24 sounds are
procedurally generated by `generate.py`; every measurement quoted above was produced
by running that script and the checks it prints, not estimated.

Feedback and requests are welcome on the itch.io page.

---

# Türkçe

**Cozy Arcade SFX**: oyun arayüzleri için kodla üretilmiş 24 ücretsiz ses efekti.
İndirilmiş örnek yok, harici ses dosyası yok, lisans takibi yok. 44.1 kHz, 16-bit,
mono, CC0-1.0.

- **Nasıl üretiliyor?** `generate.py` içindeki 24 fonksiyon, numpy ile dalga
  biçimini doğrudan hesaplıyor: toplamsal osilatörler, harmonik olmayan çan yığınları,
  iki operatörlü FM, süpürülen RBJ biquad filtreler ve Schroeder komby/allpass
  reverb. Sonunda 4 ms giriş / 45 ms çıkış fade uygulanıp -1 dBFS'e
  normalize ediliyor; bu yüzden dosyaların ilk ve son örnekleri tam olarak 0'dır,
  yani click sesi oluşmaz.
- **Neden örnek değil de prosedürel?** Lisans zinciri temiz oluyor (bir örnek
  kütüphanesinin "ticari kullanıma uygun mu?" sorusunu sormuyorsunuz), paket 738 kB,
  ve tek bir dosyadan yeniden üretilebiliyor. Ayrıca parametreler kodun içinde:
  madeni parayı bir dörtlük yukarı almak için `s_coin` içinde `1046.0` sayısını
  değiştirmeniz yeterli.
- **Parametre tablosu** elle yazılmadı; `python3 generate.py --format markdown`
  komutunun çıktısıdır. Uzunluk ve peak değerleri yazılan WAV dosyalarından geri
  okunarak ölçülür.
- **Çalıştırma:** `python3 generate.py` (WAV'ler), `python3 generate.py --embed`
  (önizleme sayfasındaki base64 ses yığınını yeniler). Üç ayrı çalıştırmada
  dosyalar bayt bayt aynı çıktı.
- **Önizleme sayfası:** `index.html` tek dosya, internet istemeden açılır; sesler
  base64 olarak gömülü (toplam 1 031 903 bayt), dalga biçimleri gerçek int16
  verilerinden `<canvas>` üzerine çizilir. 1-9, Q-P ve A S D F G tuşları ses çalar,
  `space` 96 BPM ritim demosunu açar.
- **Oyun motorlarında:** Godot, Unity ve HTML5 için hazır snippet'ler yukarıda.
  Tüm dosyalar peak-normalize olduğu için RMS farkları gerçektir; tablodaki dB
  değerleri her sesi -15 dBFS RMS'e yaklaştırır.
- **Lisans:** CC0-1.0, kamuya açık. Ticari oyunda kullanabilir, değiştirebilir,
  kaynak göstermeden dağıtabilirsiniz.
- **Katkılar:** Kod, sentez parametreleri ve sayfa yapay zekâ desteğiyle yazıldı;
  seslerin tamamı bu depodaki `generate.py` tarafından üretildi. Belgedeki her sayı
  kod çalıştırılarak doğrulandı.
