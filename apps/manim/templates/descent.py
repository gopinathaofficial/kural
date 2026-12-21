"""Gradient descent on a bowl, as 3Blue1Brown-style Manim. Params (JSON in KURAL_MANIM_PARAMS):
lr (learning rate, default 0.3), start (default -1.9), steps (default 8), label (default "loss"),
aspect ("9:16" full-screen backdrop, or "4:3" / "16:9" / "1:1" for a card; default "9:16")."""
import json
import os

from manim import *  # noqa: F403

P = json.loads(os.environ.get("KURAL_MANIM_PARAMS", "{}"))
# pixel width, pixel height, frame width, frame height (always 120 px per frame unit)
ASPECTS = {"9:16": (1080, 1920, 9.0, 16.0), "4:3": (1440, 1080, 12.0, 9.0), "16:9": (1920, 1080, 16.0, 9.0), "1:1": (1080, 1080, 9.0, 9.0)}
ASPECT = P.get("aspect") if P.get("aspect") in ASPECTS else "9:16"
config.pixel_width, config.pixel_height, config.frame_width, config.frame_height = ASPECTS[ASPECT]
config.background_color = "#06080f"
FONT = "Sans"
CARD = ASPECT != "9:16"
FS = 1.25 if CARD else 1.0  # cards are shown smaller than the full frame, so type is bigger


class Descent(Scene):
    def construct(self):
        lr = max(0.02, min(1.6, float(P.get("lr", 0.3))))
        x0 = float(P.get("start", -1.9))
        steps = int(P.get("steps", 8))
        dom = 2.2
        fw, fh = config.frame_width, config.frame_height
        if CARD:
            axes = Axes(
                x_range=[-2.5, 2.5, 1], y_range=[0, 5.6, 1], x_length=fw * 0.78, y_length=fh * 0.62, tips=False,
                axis_config={"color": GREY_B, "include_ticks": False, "stroke_width": 3},
            ).shift(DOWN * fh * 0.06)
        else:
            axes = Axes(
                x_range=[-2.5, 2.5, 1], y_range=[0, 5.6, 1], x_length=7.4, y_length=7.2, tips=False,
                axis_config={"color": GREY_B, "include_ticks": False, "stroke_width": 3},
            ).shift(DOWN * 0.9)
        curve = axes.plot(lambda x: x * x, x_range=[-dom, dom], color=TEAL, stroke_width=9 if not CARD else 7)
        title = Text(str(P.get("label", "loss")), font=FONT, font_size=40 * FS, color=GREY_A).next_to(axes.get_corner(UL), RIGHT, buff=0.1).shift(UP * 0.3)
        lr_text = Text(f"learning rate {lr:g}", font=FONT, font_size=38 * FS, color=YELLOW).to_edge(UP, buff=0.35 if CARD else 2.1)
        self.add(axes)
        self.play(Create(curve), FadeIn(title), FadeIn(lr_text), run_time=1.0)
        xs = [x0]
        for _ in range(steps):
            xs.append(xs[-1] * (1 - 2 * lr))

        def pos(x):
            xc = max(-dom - 0.3, min(dom + 0.3, x))
            return axes.c2p(xc, xc * xc if abs(x) <= dom else 5.4)

        ball = Dot(pos(xs[0]), radius=0.24, color=YELLOW)
        glow = Dot(pos(xs[0]), radius=0.5, color=YELLOW).set_opacity(0.2)
        self.play(FadeIn(ball), FadeIn(glow), run_time=0.4)
        per = 0.35 if lr < 0.15 else 0.55
        for x in xs[1:]:
            out = abs(x) > dom
            target = pos(x)
            trail = Dot(ball.get_center(), radius=0.1, color=YELLOW).set_opacity(0.45)
            self.add(trail)
            anims = [ball.animate.move_to(target), glow.animate.move_to(target)]
            if out:
                anims += [ball.animate.set_color(RED), glow.animate.set_color(RED)]
            self.play(*anims, run_time=per, rate_func=smooth)
            if out:
                warn = Text("overshoots!", font=FONT, font_size=64 * FS, color=RED, weight=BOLD).move_to(axes.c2p(0, 3.2))
                self.play(FadeIn(warn, scale=1.3), run_time=0.4)
                break
        self.wait(1.2)
