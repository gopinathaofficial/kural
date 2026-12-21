"""A small neural network with a pulse flowing through it. Params: layers (default [3,5,5,2]),
direction ("forward" or "backward"), aspect ("9:16" full-screen backdrop, or "4:3" / "16:9" / "1:1" card)."""
import json
import os

from manim import *  # noqa: F403

P = json.loads(os.environ.get("KURAL_MANIM_PARAMS", "{}"))
ASPECTS = {"9:16": (1080, 1920, 9.0, 16.0), "4:3": (1440, 1080, 12.0, 9.0), "16:9": (1920, 1080, 16.0, 9.0), "1:1": (1080, 1080, 9.0, 9.0)}
ASPECT = P.get("aspect") if P.get("aspect") in ASPECTS else "9:16"
config.pixel_width, config.pixel_height, config.frame_width, config.frame_height = ASPECTS[ASPECT]
config.background_color = "#06080f"
FONT = "Sans"
CARD = ASPECT != "9:16"
FS = 1.25 if CARD else 1.0


class NetworkFlow(Scene):
    def construct(self):
        layers = [max(1, min(8, int(n))) for n in P.get("layers", [3, 5, 5, 2])][:6]
        backward = P.get("direction") == "backward"
        fw, fh = config.frame_width, config.frame_height
        nodes = []
        if CARD:
            # layers run left to right, errors travel right to left
            gap = (fw * 0.7) / max(1, len(layers) - 1)
            for li, n in enumerate(layers):
                col = VGroup(*[
                    Circle(radius=0.3, color=TEAL, fill_color="#0b1230", fill_opacity=1, stroke_width=5)
                    for _ in range(n)
                ]).arrange(DOWN, buff=0.32)
                col.move_to(RIGHT * (-fw * 0.35 + li * gap) + UP * 0.2)
                nodes.append(col)
        else:
            gap = 6.4 / max(1, len(layers) - 1)
            for li, n in enumerate(layers):
                # layers run top to bottom so the net fits a portrait frame
                col = VGroup(*[
                    Circle(radius=0.3, color=TEAL, fill_color="#0b1230", fill_opacity=1, stroke_width=5)
                    for _ in range(n)
                ]).arrange(RIGHT, buff=0.5)
                col.move_to(UP * (3.6 - li * gap))
                nodes.append(col)
        edges = VGroup()
        for a, b in zip(nodes[:-1], nodes[1:], strict=False):
            for na in a:
                for nb in b:
                    edges.add(Line(na.get_center(), nb.get_center(), stroke_width=1.5, color=GREY_D))
        self.play(FadeIn(edges), *[FadeIn(c) for c in nodes], run_time=1.2)
        order = list(range(len(nodes)))
        if backward:
            order.reverse()
        color = PINK if backward else YELLOW
        for li in order:
            self.play(*[n.animate.set_fill(color, 1).set_stroke(color) for n in nodes[li]], run_time=0.5)
            self.play(*[n.animate.set_fill("#0b1230", 1).set_stroke(TEAL) for n in nodes[li]], run_time=0.25)
        label = Text("error flows backwards" if backward else "signal flows forward", font=FONT, font_size=42 * FS, color=color)
        label.to_edge(DOWN, buff=0.4 if CARD else 2.2)
        self.play(FadeIn(label), run_time=0.5)
        self.wait(1.0)
