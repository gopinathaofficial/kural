const icons = {
  studio: "M3 10v4m4-9v14m5-16v18m5-14v10m4-7v4",
  films: "M3 4h18v16H3zM10 8.5v7l6-3.5z",
  home: "M3 10 12 3l9 7v11h-6v-7H9v7H3z",
  ideas: "M9 18c0-4-4-4-4-9a7 7 0 1 1 14 0c0 5-4 5-4 9zM10 21h4",
  projects: "M2 5h8l2 3h10v12H2zM2 11h20",
  library: "M3 4h5v16H3zM11 4v16m3-15 5-1 3 15-5 1z",
  calendar: "M3 5h18v16H3zM3 10h18M8 3v4m8-4v4",
  inbox: "M3 14 6 4h12l3 10v6H3zM3 14h6l1 2h4l1-2h6",
  insights: "M3 3v18h18M8 16v-5m5 5V5m5 11V9",
  settings: "M3 7h4m6 0h8M3 17h8m6 0h4M7 7a3 3 0 1 0 6 0 3 3 0 1 0-6 0m4 10a3 3 0 1 0 6 0 3 3 0 1 0-6 0",
  menu: "M3 6h18M3 12h18M3 18h18",
  search: "M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0m12 5 6 6",
  activity: "M2 12h5l3-9 4 18 3-9h5",
  assistant: "M3 4h18v13H9l-6 4zM7 9h10M7 13h6",
  plus: "M12 4v16M4 12h16",
  document: "M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4",
  reel: "M3 4h18v16H3zM3 8h18M8 4l2 4m4-4 2 4m-6 3 5 3-5 3z",
  back: "M15 5 8 12l7 7",
  undo: "M9 5 3 11l6 6M3 11h12a6 6 0 0 1 6 6v2",
  redo: "M15 5l6 6-6 6m6-6H9a6 6 0 0 0-6 6v2",
  play: "M6 3v18l14-9z",
  pause: "M7 4v16m10-16v16",
  up: "M5 15l7-7 7 7",
  down: "M5 9l7 7 7-7",
};

export function Icon({ name }: { name: keyof typeof icons }) {
  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={icons[name]} />
  </svg>;
}
