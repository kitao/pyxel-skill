# Music and sound effects

## Give each part a channel

A channel plays one sound at a time, and Pyxel starts with four. Decide which channels carry the music and which are left for effects before writing either. Three parts of music on 0 to 2 with effects on 3 suits many games. When the music needs all four, or two effects should overlap, add channels during setup:

```python
for _ in range(2):
    pyxel.channels.append(pyxel.Channel())  # 4 and 5, for effects
```

Each channel starts with a `gain` of 0.125. Keep the total for channels that sound together at or below 1.0 to avoid clipping. The bundled `14_synthesizer` builds a larger set.

An effect played on a music channel ends that part. The other parts carry on without it, even with `loop=True`. Use a free channel, or pass `resume=True` so the interrupted part returns in time with the others:

```python
pyxel.play(3, JUMP)               # channel 3 is reserved for effects
pyxel.play(2, JUMP, resume=True)  # borrow a music channel, then give it back
```

Two effects on the same channel cut each other off. Decide which one the player needs to hear when a pickup and a hit land on the same update. Start the music once, when the scene changes. Calling `playm` on every update holds it on its first instant.

## Write an effect

Describe the event before choosing notes. A pickup can rise, a miss can fall, and a landing can be one low, short note. Give events with different meanings a different direction or rhythm, so they remain distinct without looking at the screen.

```python
pyxel.sounds[0].set("e3a3", "p", "65", "nf", 6)   # pickup
pyxel.sounds[1].set("b2e2", "p", "43", "f", 8)    # miss
```

`speed` is the length of each note in 1/120 second. Two notes at 6 last 0.1 second, or three updates at 30 FPS. Compare that with the pose or flash it accompanies. The tones differ in loudness at the same volume. Triangle and noise measure about twice as strong as square and pulse, so a triangle bass can bury a pulse melody or a pickup. Lower the louder part, or raise the default 0.3 of `pyxel.tones[1].gain` (square) or `pyxel.tones[2].gain` (pulse). A tone's gain applies to every sound that uses it, and it does show in a render.

Start the effect in `update`, from the state change that caused it. See [tuning feedback](design.md#tune-feedback-in-play) for timing it against the action.

## Write or generate the music

For a composed score, `Sound.mml` takes one part per sound. Read `pyxel://examples/09_shooter` or the installed `09_shooter.py` for two finished three-part pieces, and the [MML commands](https://github.com/kitao/pyxel/blob/main/docs/mml-commands.md) for the current syntax. Three details are easy to miss:

- Octave numbers differ between the two notations. The A at 440 Hz is `a2` in `Sound.set` and `O4 A` in MML.
- A number after an MML note is its length. `O5 C8` is an eighth note in octave 5, and `C5` is an error.
- Parts loop separately. If one is shorter, it starts again early and drifts away from the rest. Give every part the same `total_sec()`.

For a quick original score, `pyxel.gen_bgm` returns MML parts. The preset sets the mood, the seed varies the tune, and `instr=1` gives melody, bass and drums, which leaves channel 3 for effects.

```python
parts = pyxel.gen_bgm(preset=4, transp=0, instr=1, seed=3)[:3]
for i, part in enumerate(parts):
    pyxel.sounds[10 + i].mml(part)
pyxel.musics[0].set([10], [11], [12])
pyxel.playm(0, loop=True)
```

Compare a few seeds and presets before settling. When the music covers the effects, lower the `gain` of its channels in `pyxel.channels` (0.125 by default) or its `V` values instead of raising every effect to full volume.

## Check what you wrote

Render one slot at a time. To hear sound 0 from an editor resource, substitute its absolute path in this `read_audio` call. A script path works too, once the script has filled its sounds before `run`.

```json
{
  "script": "/absolute/path/game.pyxres",
  "target": {"sound": 0},
  "inline": true
}
```

The result gives the duration, peak and a WAV path. The `notes` list covers tracker sounds only. Use the render for MML or PCM. Without the server, call `Sound.save` or `Music.save` with a length in seconds. Look for a cue that is silent, longer than its action or in the wrong octave. The peak is a poor guide to loudness. To compare parts, compute the RMS of each WAV. A rendered slot leaves out channel gain and whatever else is playing, so it cannot settle the balance of the mix.

Then check the requests during play. Trace every `play` line on a route with a success and a miss. For [Star Bell](../examples/star_bell.py), this route catches the first star, swings the wrong way at the second and ignores the third.

```json
{
  "script": "/absolute/path/examples/star_bell.py",
  "frames": 180,
  "inputs": [
    {"frame": 32, "buttons": ["KEY_RIGHT"]},
    {"frame": 33, "buttons": []},
    {"frame": 92, "buttons": ["KEY_RIGHT"]}
  ],
  "trace": [{"line": 93}, {"line": 96}, {"line": 103}],
  "snapshots": [{"kind": "changes", "on": ["score", "result"]}]
}
```

The catch plays line 93 once, on frame 36 with the score. The wrong swing plays line 96 on frame 96. Line 103 plays the miss cue on frames 100 and 160. Find the lines again if the source has changed.

A trace shows that execution reached the call. For a cue that goes missing, look for another play or stop on the same channel, including on the same update. Watch for a cue that fires twice and for music that doubles or keeps playing after a restart.

If you cannot listen, say so. Report the measurements and leave the tune, the timbre and the mix for the user to judge by ear.
