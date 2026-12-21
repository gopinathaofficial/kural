"""Load visual director prompts from ``.j2`` files in this directory."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

_ENV = Environment(
    loader=FileSystemLoader(Path(__file__).parent),
    undefined=StrictUndefined,
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_prompt(name: str, **kwargs: object) -> str:
    return _ENV.get_template(name).render(**kwargs)
