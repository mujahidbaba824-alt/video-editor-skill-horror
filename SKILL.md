---
name: video-editor-skill-horror
description: Video Editor Skill Horror. Turns the user's own voiceover of one or more horror stories into a finished 2D cartoon horror video in the editing style measured on IMR Scary Tales - story cards, the same characters through a whole story, a new cast and colour for each story, blinking and moving figures, slow camera, quiet horror music and sound effects. Works in parts of about 60 seconds (15 minutes gives 15 parts), shows the first part for approval, makes the rest by itself and joins them. Text on screen is in the language of the voiceover. Use whenever the user gives a voiceover or audio file for the horror channel, or says "horror video banao", "is voice ki horror video", "animated horror", "next part", "part 3 dobara banao" or "sab parts jor do" for a horror video, even without naming the skill. For FBI, crime or documentary videos use video-editor-fbi.
---

# Video Editor Skill Horror

Input: a **voiceover file**, nothing else. Output: `<title>\<title>.mp4` and `Description.txt` in `E:\fbi m`, or in `Videos\Horror` of the user's folder on a computer without an E: drive.

Take the title from the user, or from the story if none is given. Start at once; don't ask for a plan to be approved. Talk to the user in the language they have asked for.

**The voice is the user's.** Never rewrite, reorder, drop or replace a word. Only silence changes.

**Text follows the voice.** Cards, labels, chats and captions are in the language of the voiceover: English voice, English text; Urdu voice, Urdu text; French voice, French text; German voice, German text; the same for every other language. Never two languages in one video, except names. Captions are off, as on the reference channel; if the user wants them set `"captions": true` in story.json.

**Style yes, content no.** Editing method, pace and look come from `references/style.md`. Never use the reference channel's drawings, characters, stories, logo, name, clips or thumbnails.

## Setup
Once per computer, with the user's OK: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1` (about 25 GB, continues after an interruption; it also installs Python 3.12 and FFmpeg if they are missing). Before it, check that there is an NVIDIA card with 8 GB (`nvidia-smi`) and 40 GB of free space; without the card tell the user it can't work there. Run it in the background. Then:

`PY = E:/horror-video/venv/Scripts/python.exe`    `DIR = E:/fbi-working-files/<short-title>`

Without an E: drive: `PY = <user folder>/horror-video/venv/Scripts/python.exe` and `DIR = <user folder>/horror-video/work/<short-title>`; the scripts find the rest by themselves.

Run one Python or ffmpeg job at a time and keep all files out of AppData (it can crash Windows). Every script keeps what is finished, so after a restart run the same command again. Run `art.py` and full renders in the background. Drawing needs 6 GB of free graphics memory: if `art.py` prints WAITING, tell the user which program holds it (often a game) and let it wait; never close the user's programs.

## 1. Voice
```
PY scripts/voice.py transcribe VOICE --project DIR [--lang ur]
PY scripts/voice.py split --project DIR --stories "0,41,83" [--pauses "12:1.2,57:1.5"]
```
- The language is recognised by itself; pass `--lang` if you know it. What sounds like Urdu or Hindi is written as Urdu; for a Hindi video pass `--lang hi`.
- Read the whole transcript. `--stories` lists the sentence each story begins with; the first is always 0. Silence for the card goes in front of it. If the narrator says "story number one", the card stands before those words.
- `--pauses`: 0.8-1.5 s after a sentence, before a reveal. Three per minute at most.
- Never change stories or pauses after a part is rendered.

## 2. Cast and look
Read `references/style.md` and `references/shots.md`. Write `DIR/story.json`: for each story its own look, everybody who is seen, and the places that return. The narrator is a person on screen; take age and sex from the text and the voice.

**People and places come from the story, new every time.** Cast exactly the people the story speaks of, when it speaks of them. Their looks, clothes, houses, streets, vehicles and objects fit the country and time of the story. If it names no country, go by its names and details, then by the language of the voice: English - an American or British setting, Urdu - Pakistan, French - France, German - Germany. Write country and clothes into `cast` and `places`, or the drawing model picks its own. A story set elsewhere keeps its own country, whatever the language. Never take a cast, place or colour look from an earlier video or from the examples in references/; inside one story the same person stays the same in every shot.

Then
```
PY scripts/art.py cast --project DIR
PY scripts/art.py sheet --project DIR        -> look at art_sheet.jpg
```
Redraw a weak one with `cast --only NAME --redo`. This decides the whole story, so don't go on with a face that is unclear, realistic instead of drawn, or close to another person of the story.

## 3. Each part
1. Write `part_NN/shots.json` from `timing.json`. Cut on the word that names the new thing. 8-14 shots a minute: slow (6-10 s) while the narrator watches or waits, fast (2-4 s) when things happen. The picture shows what the sentence says. Change the shot size at every cut.
2. `PY scripts/art.py part --project DIR --part N`, then `sheet --part N`, and **look at it**: same person in every shot, right number of people, hands, the action the voice describes, no letters. Redraw with `part --part N --only id --redo` after making `scene` clearer.
3. `PY scripts/render_part.py --project DIR --part N --check`, then `--preview`, and look at `preview.jpg`: figures cut out cleanly, no double outline, text correct and not over a face.
4. `render_part.py --part N` renders the mp4.

**First part of a video: stop, send `part_01.mp4` and ask if it is right.** Change what the user wants, in story.json if it concerns the whole video. After the yes make all other parts one after another without asking, one line of news per part. If the user later wants one part changed, redo only that part.

## 4. Finish
Write `DIR/description.txt` in the language of the voice: two or three sentences, chapter times of the stories, three hashtags. The music credits are added by themselves; the licence requires them. Then
```
PY scripts/deliver.py --project DIR --title "TITLE"
```
It must print OK. Look at frames around two joins. Give the user the E: path, say once that you can't hear the result and that they should check music level and effects, remind them to tick YouTube's altered-content box only if a scene could be taken for real, then ask before deleting `DIR`.

## Limits
Figures move like cut-out puppets, as in the reference: poses, blinking, talking, swaying. No walking cycle: show walking from the back, from the waist up, or as a cut between two places. No gore, no sexual pictures, nobody under 18 hurt on screen: show the door, the shadow, a face, the empty place.
