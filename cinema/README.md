# Midnight for CLIPIT

Open Discover → Story 3D → Load Midnight → Render private preview. Keep the tab open until the MP4 appears. A preview is temporary, bypasses the publishing queue and is discarded by the server after delivery. Use the normal original or series workflow to save work with rights evidence. Those paths retain existing approval and duplicate checks.

## Local setup

Use the CLIPIT voice and caption setup in the root README. The local renderer uses Node 24, Chromium with WebGL, FFmpeg with libass, Three.js, Remotion interpolation, and Rapier physics. Install the locked packages with `npm ci --prefix cinema`. For speech-dependent music levels, install the optional isolated audio environment below. Without it the mix has fixed levels.

```sh
python3 -m venv cinema/.venv
cinema/.venv/bin/python -m pip install librosa==0.11.0
python3 cinema_preview.py cinema/story.txt preview.mp4 --blender
```

Omit `--blender` to skip the Blender 4.3 video sequence export. Keep the MP4 beside the .blend. The timeline has one video strip per shot and a single mixed audio strip. Source geometry remains in scene.js. Use fresh filenames.

## Direction

Write 4–12 English lines totaling 45–72 seconds in the local voice. Start the first line with `[midnight rabbit]`. The compiler fits the voice and shot boundaries to 60 seconds. Tag subsequent lines with `[rabbit run]`, `[rabbit throw ball]`, `[empty ball]`, `[rabbit ghost scared]` or `[ghost]`. “Two bounces” requests a second audible impact. The forest, actor designs and supported motions are preset. This is a scripted renderer, with no external AI generation or social network requests.

Use a trusted local environment. Chromium runs a bundled scene offline with its sandbox disabled for container compatibility. No user scripts, HTML or external resources are loaded. Review Remotion licensing before commercial scaling. The renderer uses npm distributions and does not depend on the neighboring Git clones.

The included story, The Blue Scarf, uses an original generated forest plate (moonwood.png). The foreground is rendered in Three.js. The rabbit reacts to narration amplitude, which approximates speech movement without phoneme tracking. Mentioning a blue scarf adds that prop to the creature. If FFmpeg includes rubberband, a closing ghost shot with “voice” in the line can shift pitch after a pause. Caption grouping in the private preview respects punctuation.

## World mode

Choose Discover → Story 3D → Load The Ferryman’s Price. Keep the leading `[world]` once and write 4–12 lines, each one a shot. Preview shot list shows the inferred setting, cast and action. Render private preview makes the captioned film. The CLI equivalent with Blender editing strips is

```sh
python3 cinema_preview.py cinema/ferry.txt ferry.mp4 --blender
```

The local English cue parser builds the two woodland figures from the first two distinct species (fox, bear, rabbit or cat), with rabbit defaults. Try “a fox named Lark in a purple coat” and “a bear named Bo with a green scarf.” Red, green, purple, yellow and blue are supported for the lead coat and companion scarf. Names, roles and clothes stay consistent within the script. The ferryman and window silhouette have separate models.

The five background plates are original images bundled with the project. Kitchen, orchard, forest, river and house are selected by words in the narration. Locations carry over until the next setting cue. Snow, rain, twilight and pine trees modify the scene. The ferry, bell, lantern, ball, voice trail and moving characters are built locally. New story concepts outside this vocabulary need new art or direction logic. The Blender export is a video edit, with the rigs kept in the JS source.

## Local AI direction

Use Node 24 on Linux x64 and run `sh scripts/prepare-director.sh` after the existing voice, Chromium, FFmpeg and caption setup. The installer verifies the SHA-256 of Qwen2.5-0.5B-Instruct Q4_K_M from the official Qwen Hugging Face repository. The model runs on CPU through node-llama-cpp. This mode does not require API keys or send scripts to a remote provider.

In Story 3D, write a narrated English script with 4–12 beats and select Design with local AI. This strips manual scene tags and adds [ai]. Preview shot list runs inference. An in-memory cache reuses up to eight designs so the following preview matches the shot list. Render private preview produces the captioned video. The first design and render can take several minutes.

The director emits data constrained by a JSON grammar. It designs two performers and three settings, profiles for revolved 3D surfaces, attachments, landmarks and a direction per beat. Each story can introduce new names and combinations. The renderer uses a common articulated body, a limited set of actions, colors and geometric building blocks. The small model can misread relationships, choose generic settings or repeat itself. This is a stylized procedural renderer.

Load Going Down uses a separately directed film with its own plate art and acting cues. Its [lift] marker is reserved for that exact narration. Click Design with local AI to reinterpret it. The two cuts share the story, voice and timing. The detailed hotel artwork is supplied with the authored cut.

### Movement

The lift and AI renderers share a distance-based gait. The planted shoe moves backwards relative to the hips during contact. The returning shoe lifts along a curved path. Shoulder swing, hip sway, eye movement, tapping, recoil and reaching have separate animation channels. Run `node --test cinema/motion.test.mjs` to check contact, lift and continuity. Run `CLIPIT_TEST_DIRECTOR=1 python3 scripts/check-interface.py` to exercise local inference from the dashboard.
