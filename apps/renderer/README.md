# Reel Template

A data-driven vertical explainer template built with **Remotion (React) + GSAP**.
Write one content file (a narration script + a list of scenes) and it generates the
voiceover (local Kokoro TTS), the background music (procedurally synthesized), the
karaoke captions, and the animated video — all rendered to a 1080×1920 MP4.

```
content/<slug>.reel.mjs   ← the only file you edit to make a new reel
        │
        ▼  npm run build  (TTS → timeline → music)
src/template/timeline.generated.json
        │
        ▼  npm run render (or npm run studio)
out/reel.mp4
```

## Quick start

```bash
npm install
npm run build      # generates voiceover + music + timeline for the default content file
npm run render     # out/reel.mp4
```

Build a specific content file:

```bash
REEL=multithreading npm run build && npm run render
```

Live preview while tweaking (remotion studio):

```bash
npm run studio
```

## Making a new reel

1. Copy `content/multithreading.reel.mjs` to `content/my-topic.reel.mjs`.
2. Edit `meta` (brand, handle, category, title, hashtags, voice, speed) and `scenes`.
3. `REEL=my-topic npm run build && npm run render`.

### Content file shape

```js
export default {
  meta: {
    slug: "my-topic",
    brand: "C/",                    // brand mark (1–2 chars)
    handle: "@yourhandle",
    category: "OS BASICS",          // tag shown in the header bar
    title: "My Topic Title",        // header bar title
    hashtags: ["#tag"],
    voice: "af_heart",              // Kokoro voice
    speed: 1.1,
  },
  scenes: [
    { id: "title", type: "title", narration: "...", headline: "...", sub: "..." },
    // ...
  ],
};
```

`narration` is what the TTS reads (spell out acronyms, e.g. `"V S Code"` so it
pronounces right). Optional `caption` overrides the on-screen text for a scene.
`type` selects a pattern from `src/template/patterns/`.

### Scene patterns

| type          | purpose                          | key props |
|---------------|----------------------------------|-----------|
| `title`       | hook + headline                  | `eyebrow`, `headline`, `sub`, `chips[]`, `hint` |
| `comparison`  | two concepts side-by-side + "VS" | `left`, `right`, `vs` |
| `process`     | several boxes → one system       | `apps[]`, `osLabel` |
| `threads`     | one process, many threads        | `process`, `threads[]`, `shared`, `chips[]` |
| `race`        | two threads → shared data → bug  | `data`, `left`, `right` |
| `isolation`   | one crashes, one keeps going     | `crash`, `keep` |
| `keypoint`    | single big takeaway              | `eyebrow`, `term`, `definition` |
| `bullets`     | generic list                     | `title`, `items[]` |
| `code`        | code editor card                 | `lang`, `file`, `lines[]`, `highlight` |
| `cta`         | follow + handle + hashtags       | `kicker`, `line1`, `line2`, `follow` |

Icons are referenced by name (see `src/template/icons.tsx`): `spotify`, `vscode`,
`chrome`, `apple`, `linux`, `windows`, `note`, `download`, `scroll`, `cpu`, `bug`,
`bolt`, `check`, `x`, `shield`, `code`, `terminal`, `database`, `server`, `lock`,
`globe`, `layers`, `cloud`, `box`, `alert`, `arrow`, `plus`.

### Adding a new pattern

1. Create `src/template/patterns/MyPattern.tsx` exporting
   `export const MyPattern: React.FC<{ scene: SceneT }>`.
2. Register it in `src/template/patterns/index.ts`.
3. It is now available as a `type` to content authors.

Patterns use `useSceneTimeline(scope, scene.duration, build)` to scrub a GSAP
timeline to the video clock, and `wordLocal(scene, "word")` to time an animation
to a specific spoken word.

## Rebinding the theme

All visual identity lives in `src/template/theme.ts` (colors, radii, easing) and
`src/template/fonts.ts` (Inter / Space Grotesk / JetBrains Mono). Change the
tokens there to rebrand every reel at once.

## How the pipeline works

- `tools/tts.mjs` — Kokoro TTS, one WAV per narrated scene → `public/audio/<slug>/`.
- `tools/build-timeline.mjs` — ffprobes the WAVs, lays out the scene schedule,
  estimates per-word timings, builds caption chunks → `src/template/timeline.generated.json`.
- `tools/music.mjs` — pure-sine ambient pad → `public/audio/<slug>/music.wav`.

## Layout QA without eyes

The layout is deterministic, so the repo ships a numeric checker:

```bash
bash scripts/qa-layout.sh            # render checkpoint stills + report content bounding boxes
bash scripts/inspect.sh out/stills/f-0070.png   # inspect a single PNG
```

It converts each rendered PNG to raw RGB (ffmpeg) and reports, per vertical band
and per accent colour, where non-background pixels live — useful to confirm nothing
collides with captions or leaves the safe area.

## Notes

- Output is 1080×1920 @ 30fps, 9:16, H.264 + AAC.
- Music is original (synthesized), never the source reel's licensed track.
- Voiceover is generated locally with Kokoro; no cloud TTS.
