// ---------------------------------------------------------------------------
// This is the only file you edit to make a new reel.
// `narration` is what the TTS reads; `caption` (optional) overrides the
// on-screen text. `type` selects a pattern from src/template/patterns/.
// ---------------------------------------------------------------------------
export default {
  meta: {
    slug: "multithreading",
    brand: "C/",
    handle: "@yourhandle",
    category: "OS BASICS",
    title: "Multitasking vs Multithreading",
    hashtags: ["#leetcode", "#operatingsystem", "#multithreading", "#systemdesign", "#dsa"],
    voice: "af_heart",
    speed: 1.1,
  },
  scenes: [
    {
      id: "title",
      type: "title",
      narration: "Multitasking versus multithreading — what's the difference?",
      eyebrow: "TECH EXPLAINED",
      headline: "What's the difference?",
      sub: "multitasking vs multithreading",
      hint: "SAVE THIS FOR YOUR NEXT INTERVIEW",
      chips: [
        { icon: "spotify", label: "Spotify" },
        { icon: "vscode", label: "VS Code" },
        { icon: "chrome", label: "Chrome" },
      ],
    },
    {
      id: "comparison",
      type: "comparison",
      narration:
        "Spotify, V S Code and Chrome running together? Each app is a process — and running many processes at once is multitasking.",
      vs: "VS",
      left: {
        title: "Multitasking",
        sub: "many apps at once",
        accent: "blue",
        rows: [
          { icon: "spotify", label: "Spotify" },
          { icon: "vscode", label: "VS Code" },
          { icon: "chrome", label: "Chrome" },
        ],
        note: "3 processes",
      },
      right: {
        title: "Multithreading",
        sub: "many jobs in one app",
        accent: "amber",
        rows: [
          { icon: "note", label: "play" },
          { icon: "download", label: "download" },
          { icon: "scroll", label: "scroll" },
        ],
        note: "1 process · 3 threads",
      },
    },
    {
      id: "process",
      type: "process",
      narration: "Your operating system gives each process its own memory.",
      osLabel: "Operating System",
      apps: [
        { icon: "spotify", label: "Spotify", accent: "green" },
        { icon: "vscode", label: "VS Code", accent: "blue" },
        { icon: "chrome", label: "Chrome", accent: "amber" },
      ],
    },
    {
      id: "threads",
      type: "threads",
      narration:
        "Inside Spotify, one thread plays the song, one downloads the next track, and one keeps scrolling smooth. Threads share the app's memory, so they are fast and light.",
      accent: "green",
      process: { icon: "spotify", label: "Spotify" },
      threads: [
        { icon: "note", label: "play" },
        { icon: "download", label: "download" },
        { icon: "scroll", label: "scroll" },
      ],
      shared: "shared memory",
      chips: [
        { label: "fast", icon: "bolt" },
        { label: "light" },
      ],
    },
    {
      id: "race",
      type: "race",
      narration: "But if two threads change the same data at the same time, you get a race condition bug.",
      data: "count = 5",
      left: "Thread A",
      right: "Thread B",
    },
    {
      id: "isolation",
      type: "isolation",
      narration:
        "And because processes are isolated, a V S Code crash takes down V S Code, while Spotify keeps playing.",
      crash: { icon: "vscode", label: "VS Code" },
      keep: { icon: "spotify", label: "Spotify" },
    },
    {
      id: "keypoint",
      type: "keypoint",
      narration: "So remember: processes are isolated, threads share memory.",
      eyebrow: "KEY TAKEAWAY",
      term: "Processes vs Threads",
      definition: "isolated memory vs shared memory",
      accent: "blue",
    },
    {
      id: "cta",
      type: "cta",
      narration: "Follow for more simple tech recipes.",
      kicker: "ONE MORE THING",
      line1: "Simple tech",
      line2: "recipes.",
      follow: "Follow",
    },
  ],
};
