# advocatesetu-social

Public hosting for AdvocateSetu's daily social media posts (served via GitHub Pages so Instagram/LinkedIn can fetch them).

- `brand/` — logo, avatar, X header, LinkedIn cover
- `daily/YYYY-MM-DD/` — `content.json` (copy + captions), `banner.jpg` (1080×1350), `reel.mp4` (1080×1920), `cover.jpg`, `log.json` (what was posted)
- `tools/make_post.py` — renders banner and reel from `content.json`: `python3 tools/make_post.py daily/YYYY-MM-DD/content.json`

Public URL base: https://iampankaj0601.github.io/advocatesetu-social/

## Story format (from 2026-11-27)

- `tools/make_story.py` — bold-colour story posts with original illustrated characters: `python3 tools/make_story.py daily/YYYY-MM-DD/content.json`
  - reads `content.story` (characters, hook, dialogue, facts, ending, cta) and `content.banner` (+ `banner.highlight`)
  - writes `reel.mp4` (chat-story reel with an original synthesised music track + pop/whoosh SFX), `cover.jpg`, `carousel_1..N.jpg` (1080×1350) and `banner.jpg`
  - palettes rotate daily (`punch`, `electric`, `sunset`, `mint`) or set `story.palette`
- `tools/story_art.py` (characters, bubbles, highlights), `tools/story_music.py` (royalty-free music, generated from scratch)
- Example: `samples/2026-11-26-story/content.json`

## Voice reels (from 2026-12-02)

- `tools/make_voice_reel.py` — narrated explainer reel: `python3 tools/make_voice_reel.py daily/YYYY-MM-DD/content.json`
  - reads `content.voice_reel` (lang `hi`/`en`/`mix`, narrator look, kicker, title, source, `script` segments with `say` / `show` / `card` / `emoji`, `cta`) — schema in the script's docstring
  - writes `voice_reel.mp4` (1080×1920, ~30–45 s: illustrated narrator with lip-sync, word-by-word captions, numbered point cards, soft original music ducked under the voice) and `voice_cover.jpg`
  - language rotates by date (hi → en → mix) unless `lang` is set
- `tools/voice_tts.py` — offline TTS (Kokoro-82M via `kokoro-onnx`, Apache-2.0). Model (~120 MB) downloads once from GitHub releases to `~/.cache/advocatesetu-tts`. Voices: Hindi `hf_alpha`/`hf_beta` (female), `hm_omega`/`hm_psi` (male); these also read English with an Indian accent.
- Two-character conversations: set `voice_reel.characters` {A, B} (name, gender, look) and `who` per script line; each gets its own voice and lip-synced avatar, with speaker name tags on captions. Example: `samples/2026-12-02-voice-duo/content.json`.
- Captions for it go in `content.caption_voice_reel`.
