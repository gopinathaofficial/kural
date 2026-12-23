// Sample data and page contents. a.html and b.html supply the look and their own Create screen.
const shots = [
  ["s2", "What happens if you put a server on the internet and tell nobody?", "Earth at night, one light blinks on", 5],
  ["s17", "The first attack came after seventy-four seconds.", "Server rack, login attempts pour out", 6],
  ["s26", "Nobody has to know you exist.", "A list of addresses scrolls and stops on yours", 8],
  ["s36", "Twelve seconds after getting a certificate…", "A new website, bright and empty", 9],
  ["s47", "What are they after? Money.", "A coin turns in the dark", 7],
  ["s58", "They went straight for your passwords.", "Open ports glow green", 8],
  ["s72", "Open only the ports you need, and deny the rest.", "Firewall switches on", 9],
  ["s9", "That is how quiet the internet is.", "Pull back: lines from everywhere", 6],
];
const films = [["s9", "74 seconds online", "Reel, ready to publish"], ["p12", "How AI reads a question", "Reel, published"], ["trains", "Train number secrets", "Reel, needs review"], ["chips", "CPU or GPU?", "Reel, published"], ["neuron", "Counting jellyfish", "Reel, draft"], ["freefall", "Freefall in one minute", "Reel, published"], ["phone", "Run a server on an old phone", "Reel, published"], ["descent", "How models find the valley", "Carousel, draft"]];
const styles = [["s17", "3D night server", "Real 3D, cartoon presenter"], ["p12", "Paper cut", "Torn paper, scissors, warm desk"], ["trains", "Night poster", "Flat scenes, big numbers"], ["freefall", "Sticker pop", "Bold blue, thick outlines"]];
const claude = ["Read the brief and 6 saved facts", "Storyboard approved by you", "Wrote briefs for 3 pieces", "Reviewed the server model: vents too flat, sent back", "Looking at frames 540 to 720", "Caption covers the presenter's hair in shot 3", "Sent fix list to worker 2"];
const cursor = ["Opened src/server.js", "Added 24 vent slots, bevel 0.02", "npm run look: 6 frames written", "check.py: size, sound and length pass", "Editing src/captions.js", "Moved caption safe area up 48px", "Rendering shot 3"];
const facts = [["Bots scan every address", "Claim, 2 sources"], ["ZMap", "Tool"], ["Public certificate log", "Concept"], ["74 seconds online", "Your reel"], ["Firewall", "Concept"], ["Docker skips the firewall", "Claim, 1 source"]];
const lessons = [["Recreate means match the original closely", "You said this on 23 December", "On"], ["Films must not share one kind of animation", "You said this on 23 December", "On"], ["Start with the surprising number, then explain", "Seen in 2 reels you liked. Keep it?", "Suggested"]];
const nav = ["Home", "Create", "Library", "Publish", "Brain"];
const S = { page: "Create", stage: "plan", shot: 1, tab: "Watch", n: 4, from: "Topic", note: "" };
const ask = () => S.note === "open" ? `<form class="ask" onsubmit="event.preventDefault();set({note:'sent'})"><label for="note">What should change in shot ${S.shot + 1}?</label><textarea id="note" rows="2">Make it feel faster</textarea><button class="main">Send to Claude</button></form>` : S.note === "sent" ? `<p class="ask" role="status">Claude has your note on shot ${S.shot + 1}.</p>` : "";
const im = (k, alt = "") => `<img src="img/${k}.jpg" alt="${alt}">`;
const go = (o, text, cls = "") => `<button class="${cls}" data-go='${JSON.stringify(o)}'>${text}</button>`;
const cards = list => `<div class="cards">${list.map(([k, t, s]) => `<article>${im(k)}<h3>${t}</h3><p>${s}</p></article>`).join("")}</div>`;
const log = (list, n) => `<ol class="log" aria-live="off">${list.slice(0, n).map((t, i) => `<li${i === n - 1 ? ' class="now"' : ""}>${t}</li>`).join("")}</ol>`;

const pages = {
  Home: () => `<section class="hello"><div><h1>What should we make today?</h1>${start()}</div><figure>${im("s9", "The internet as lines of light over Europe")}<figcaption>74 seconds online is ready for your last look. ${go({ page: "Create", stage: "review" }, "Review it", "main")}</figcaption></figure></section>
    <section><h2>Carry on</h2>${cards(films.slice(2, 6))}</section>`,
  Library: () => `<section><h1>Library</h1><h2>Styles you can reuse</h2>${cards(styles)}<h2>Videos and posts</h2>${cards(films)}</section>`,
  Publish: () => `<section><h1>Publish</h1><p>Practice mode is on, so nothing is really posted.</p><ol class="days">${["Wed 23", "Thu 24", "Fri 25", "Sat 26", "Sun 27"].map((d, i) => `<li><h3>${d} Dec</h3>${i === 1 ? `<article>${im("s9")}<div><h4>74 seconds online</h4><p>Instagram, 7:00 pm</p></div></article>` : i === 3 ? `<article>${im("chips")}<div><h4>CPU or GPU?</h4><p>LinkedIn, 10:30 am</p></div></article>` : `<p>Nothing planned</p>`}</li>`).join("")}</ol></section>`,
  Brain: () => `<section><h1>What Kural remembers</h1><div class="brain"><div><h2>What you've taught it</h2>${lessons.map(([t, s, on]) => `<article class="lesson"><div><h3>${t}</h3><p>${s}</p></div><button data-done="${on === "On" ? "Editing" : "Kept"}">${on === "On" ? "Edit" : "Keep it"}</button></article>`).join("")}</div>
    <div><h2>How ideas connect</h2><svg viewBox="-30 20 480 320" role="img" aria-label="Six ideas linked to the reel about 74 seconds online">${[[70, 60], [340, 50], [60, 250], [210, 160], [360, 170], [290, 285]].map(([x, y], i, all) => `${i === 3 ? "" : `<line x1="210" y1="160" x2="${x}" y2="${y}"/>`}`).join("")}${[[70, 60], [340, 50], [60, 250], [210, 160], [360, 170], [290, 285]].map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="${i === 3 ? 34 : 14}"${i === 3 ? ' class="hub"' : ""}/><text x="${x}" y="${y + (i === 3 ? 54 : 32)}" text-anchor="middle">${facts[i][0].length > 24 ? facts[i][0].slice(0, 23) + "…" : facts[i][0]}</text>`).join("")}</svg></div></div>
    <h2>Every step, traced</h2><ol class="trace">${[["You approved the storyboard", "7:02", 2], ["Claude wrote 3 briefs", "7:02", 14], ["Cursor built the server model", "7:05", 62], ["Claude sent back 2 fixes", "7:19", 9], ["Cursor fixed the vents", "7:21", 28]].map(([t, at, w]) => `<li><span>${at}</span><b>${t}</b><i style="width:${w}%"></i></li>`).join("")}</ol></section>`,
};
const start = () => `<form class="start" onsubmit="event.preventDefault();set({page:'Create',stage:S.from==='Reel link'?'study':'plan'})"><div class="seg" role="group" aria-label="Start from">${["Topic", "Reel link", "Saved style"].map(t => `<button type="button" aria-pressed="${S.from === t}" data-go='{"from":"${t}"}'>${t}</button>`).join("")}</div><label class="sr" for="ask">Your ${S.from.toLowerCase()}</label><input id="ask" value="${S.from === "Topic" ? "What happens to a server nobody knows about?" : S.from === "Reel link" ? "https://www.instagram.com/reel/…" : "Paper cut: how a QR code works"}"><button class="main">${S.from === "Reel link" ? "Take it apart" : "Start"}</button></form>`;
const study = () => `<section class="study"><div class="orig">${im("p12", "The reel being studied")}<p>Sample: one of our own films</p></div><div><h1>How this reel was made</h1>
  <ol class="shots">${[["p12", "Library slides up", "Paper layers, 12 frames a second", "Measured"], ["p3", "Scissors cut the sentence", "Stop-motion hold on each cut", "Measured"], ["p17", "Words become numbers", "Probably coded, not filmed", "Best guess"]].map(([k, t, s, m]) => `<li>${im(k)}<div><h3>${t}</h3><p>${s}</p></div><span class="${m[0] === "M" ? "sure" : "guess"}">${m}</span></li>`).join("")}</ol>
  <dl><div><dt>Cuts</dt><dd>9</dd></div><div><dt>Words a second</dt><dd>2.6</dd></div><div><dt>Captions</dt><dd>3 to 5 words</dd></div><div><dt>Colours</dt><dd class="sw"><i style="background:#f0b429"></i><i style="background:#ef5b45"></i><i style="background:#f7ecd9"></i><i style="background:#25201c"></i></dd></div></dl>
  <div class="row"><button class="main" id="save">Save as a skill</button>${go({ stage: "plan" }, "Use it for a new topic")}</div></div></section>`;
function set(o) { Object.assign(S, o); draw(); }
function draw() {
  const focus = document.activeElement?.dataset?.go;
  document.querySelector("nav").innerHTML = nav.map(p => `<button aria-current="${S.page === p ? "page" : "false"}" data-go='{"page":"${p}"}'>${p}</button>`).join("");
  document.querySelector("main").innerHTML = S.page !== "Create" ? pages[S.page]() : S.stage === "study" ? study() : create();
  if (focus) [...document.querySelectorAll("[data-go]")].find(e => e.dataset.go === focus)?.focus();
}
document.addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.go) set(JSON.parse(b.dataset.go));
  else if (b.dataset.done) b.textContent = b.dataset.done;
  else if (b.id === "save") b.textContent = "Saved: Paper cut, version 1";
});
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) setInterval(() => { if (S.page === "Create" && S.stage === "build" && !document.querySelector("textarea:focus,input:focus")) set({ n: S.n % 7 + 1 }); }, 2200);
