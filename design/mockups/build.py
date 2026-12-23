"""Join a.html, b.html, shared.js and the pictures into one self-contained index.html."""
import base64, json, pathlib, re

here = pathlib.Path(__file__).parent
read = lambda name: (here / name).read_text()
css, js, fonts = {}, {}, []
for k in "ab":
    page = read(f"{k}.html")
    css[k] = re.search(r"<style>(.*?)</style>", page, re.S)[1]
    fonts.append(re.search(r'<link rel="stylesheet"[^>]+>', page)[0])
    js[k] = re.search(r'<script src="shared.js"></script><script>(.*?)</script>', page, re.S)[1].replace("\ndraw();", "")
used = {p.stem: "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode() for p in sorted((here / "img").glob("*.jpg"))}
shared = read("shared.js").replace('src="img/${k}.jpg"', 'src="${pics[k]}"')
views = "".join(f'views.{k} = (() => {{{js[k].replace("url(img/${s[0]}.jpg)", "url(${pics[s[0]]})")}\nreturn create; }})();\n' for k in "ab")
out = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kural directions</title>
<meta name="claude:search" content="Two clickable mock-ups of a video studio app, shown one at a time with a switch at the top. Cutting room is a dark workstation with a timeline and live agent terminals. Storyboard table is a bright, guided storyboard wall. Used to compare and choose a UI direction.">
{fonts[0]}{fonts[1]}
<style id="css-a">{css['a']}</style><style id="css-b">{css['b']}</style>
<style>#pick{{display:flex;gap:8px 14px;align-items:center;flex-wrap:wrap;padding:8px 16px;background:#fff;color:#111;font:15px/1.4 system-ui,sans-serif}}#pick p{{color:#444}}#pick button{{min-height:44px;padding:0 16px;border:1.5px solid #111;border-radius:8px;background:#fff;color:#111;font-weight:600}}#pick button[aria-pressed=true]{{background:#111;color:#fff}}</style></head>
<body><div id="pick"><button data-look="a">A: Cutting room</button><button data-look="b">B: Storyboard table</button><p>Clickable mock-ups with sample content. Try Approve, the terminals, and every tab.</p></div>
<header><strong>Kural</strong><nav aria-label="Main"></nav></header><main></main>
<script>{{
const pics = {json.dumps(used)};
const views = {{}}; let create;
{shared}
{views}
const look = k => {{ create = views[k]; for (const v of "ab") document.getElementById("css-" + v).disabled = v !== k; for (const b of document.querySelectorAll("[data-look]")) b.setAttribute("aria-pressed", b.dataset.look === k); draw(); }};
for (const b of document.querySelectorAll("[data-look]")) b.onclick = () => look(b.dataset.look);
self.set = set; self.S = S;
look("a");
}}</script></body></html>"""
(here / "index.html").write_text(out)
print(len(out) // 1024, "KB")
