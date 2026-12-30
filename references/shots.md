# Formats

## story.json (whole video)
```json
{"lang": "en", "captions": false,
 "stories": [{"n": 1,
   "look": {"prompt": "Late at night, dim lamp light, violet and black mood.",
            "grade": {"tint": [160, 122, 232], "strength": 0.72, "dark": -0.38, "contrast": 1.04}},
   "cast": {"daniel": "Daniel, a man of 30, short messy brown hair, stubble, grey guard shirt, black tie."},
   "places": {"lobby": "Front desk of an old motel, key board on the wall, window with rain, old telephone."}}]}
```
- `lang`: language of the voice. All text on screen is in it.
- `cast`: 15-30 words each: age, build, hair, face, clothes with colours. Make people of one story easy to tell apart. Invent them; no real or famous person, no character from a film or from the reference channel.
- `places`: only places seen in two or more shots. Describe them empty.
- `look.prompt`: light, time of day and mood only. No weather here, or it rains indoors; weather belongs in `scene` and `fx`.
- `grade`: `strength` 0.7-0.9 washes the story in one colour; 0.15-0.4 only leans to it; 0 keeps full colour. `dark` below 0 makes it lighter: dark night drawings need -0.3 to -0.4, drawings with a moon or mist only about -0.1 (look at the preview), because the reference is coloured but never hard to see. One look per story, a different one for each story. A single shot can override it with its own `grade`.

## part_NN/shots.json
```json
{"story": 1,
 "shots": [
  {"start": 0, "type": "card", "story": 1},
  {"start": 2.0, "id": "desk", "cast": ["daniel"], "place": "lobby", "scene": "Medium shot from the front. Daniel sits behind the desk and looks tired at the window.", "camera": "push", "fx": ["dust"], "sfx": ["rain"]},
  {"start": 7.4, "id": "knock", "cast": ["daniel"], "scene": "Back view of Daniel in front of a door with the number 12, his right arm at his side.",
   "states": [{"edit": "The man knocks on the door with his right fist raised.", "loop": 0.7, "at": 0.4, "to": 2.6}], "sfx": [{"name": "knock", "at": 0.5}]},
  {"start": 11, "id": "door", "scene": "Close view of an old door handle.", "states": [{"edit": "The door is open a hand's width, black dark behind it.", "at": 2}], "sfx": [{"name": "creak", "at": 1.9}]}
 ],
 "music": [{"start": 0, "mood": "uneasy"}, {"start": 30, "mood": "horror"}]}
```
`story` at the top is the story running when the part begins. A `card` switches to its `story`. `start` is in seconds of the part, taken from the word times in `timing.json`; a shot lasts until the next one starts (12 s at most). `cards` in `timing.json` gives the places for cards; `voice_end` in the last part is where the `end` shot goes.

| Key | Use |
|---|---|
| `id` | Short unique name in the part, letters and digits |
| `scene` | What the camera sees, in English, 15-40 words. Shot size and angle first, then the pose, then the light. Name the people as in `cast` |
| `cast` | Who is in the picture, three at most. `[]` for places and objects |
| `place` | A place from story.json |
| `camera` | `push` `pull` `left` `right` `up` `down` `still`, or `{"move": "push", "amount": 1.5, "shake": 1}`. `amount` 0.5-2, `shake` for running and fear |
| `states` | Other poses of the same picture. `edit` says what is different. `loop` = seconds for there and back (0.5-1.2) for a repeated action; else `at` = when it changes for good. One is usual, three at most |
| `talk` | `[[1.2, 3.8]]` seconds in the shot where a person on screen speaks. `speaker` names who |
| `faces` | `false` for back views and masked people: saves the blink |
| `flat` | `true` when the change concerns the room as well as the person: no separate layers |
| `people` | `true` when unnamed people are in the scene without being in the cast (police far away, a crowd) |
| `remove` | Object that belongs to the figure and must leave the empty background too: `"the chair"` |
| `fx` | `snow` `blizzard` `rain` `dust` `fog` `embers`. Indoors `dust` or nothing |
| `light` | `flicker` `candle` `police` `tv` `lightning` `red` `headlights` |
| `text` | `{"text": "3 days later", "at": 0.4}` or a chat: `{"type": "phone", "from": "Unknown", "x": 0.7, "messages": [{"at": 0.6, "text": "I can see you"}, {"at": 2, "text": "Who is this?", "me": true}]}` |
| `sfx` | Name or `{"name", "at", "gain"}`; gain -6 to 4. List: `sfx.py list`. `silence` with `dur` takes the music away before a scare |
| `seed` | Another number gives another drawing |

End card, last part only: `{"start": <voice_end + 0.4>, "type": "end"}`.

**Language.** `lang` is the language of the voice, and every word on screen is in it: English voice, English text; Urdu, Urdu; French, French; German, German, and so on for any language. Leave `text` out of `card` and `end`: the right words come by themselves for en ur fr de es it pt nl hi ar tr ru pl id sv ja (table `SCREEN` in common.py; for another language write `text` yourself). Labels and chats you write in that language (Urdu: `رات دو بجے`, numbers in words). `--check` refuses text in the wrong script, or a `lang` that differs from the voice; it can't tell French from English, so read those yourself. `scene`, `edit` and `cast` stay English in every video: they are only for the drawing model.

The drawing model can't write. Never ask for words in `scene`; use `text`. Signs that must be read are the exception to avoid: show them from an angle or too far away.

## Drawing problems seen and their cure
- Legs visible through a counter or desk: go closer, "from the chest up, only a strip of the counter top at the bottom edge".
- Somebody should face a door but looks at us: write "seen from behind" or "in profile, facing right", and `"faces": false` for a back view.
- Odd object: name one object and its state ("one old black rotary telephone, handset lying in its cradle").
- A threat that looks friendly: describe eyes, mouth and the light separately ("empty black holes, nothing white inside", "lit from below").
- Still wrong after two tries: choose another shot of the same moment.

## Music moods
`calm` normal life | `uneasy` first odd detail | `dread` alone, watched, waiting | `horror` the threat is there | `chase` running, fighting | `sad` grief, guilt | `after` police, last words

`"pick": 2` takes the second track of a mood, `"track": "Name"` any file in `E:/horror-video/music`. A cue lasts 12 s at least; 1-3 per part. Every part has music from its first to its last second. Continue the mood of the last part at the start of the next.

## Sound effects
Real recordings (CC0, no credit needed), each set to its own level. Few and exact: 5-8 effects a minute, placed on the word. A shot needs none if nothing in it makes a noise; quiet is part of horror. Never two loud ones together, and one `stinger` per story at most.

| Moment | Use |
|---|---|
| Place outside | `wind` `rain` `crickets` `owl` `dog` `thunder`; far `siren`, `train`, `engine` |
| Place inside | `rain_window` `clock` `drip` `drone` (dark room tone) |
| Somebody moves | `footsteps` `stairs` `floorboard` `run` (gravel) `snowsteps` |
| Door | `knock` `bang` `creak` `creak_long` `handle` `latch` `keys` `doorslam` `gate` |
| Phone | `ring` `buzz` `message` `pickup` `hangup` `static` |
| Body | `breath` `pant` `heartbeat` `whisper` `scream` (far away) |
| Fear | `riser` (ends on the cut) `stinger` (the threat appears) `boom` (dark weight under a reveal) `hit` `moan` |
| Other | `glass` `whoosh` `click` |

Before a knock or a reveal take the music away with `silence` for 1.5-5 s. Sounds of a place stop with the shot; `dur` sets another length.

## Sound levels
The music is only just there: about 30 dB under the voice in the finished mix (the user found 25 dB too loud). To change one video write `DIR/settings.json`, for example `{"music_under_voice": -27, "music_in_pauses": -25, "effects": -3}` (3 dB softer than the defaults -24, -22, 0), then `render_part.py --part N --audio-only` for each part and `deliver.py`. The picture is not rendered again.
