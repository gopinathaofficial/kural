"""Load auto-editor prompts from ``.j2`` files next to this module."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

_ENV = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "prompts"),
    undefined=StrictUndefined,
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_prompt(name: str, **kwargs: object) -> str:
    return _ENV.get_template(name).render(**kwargs)
