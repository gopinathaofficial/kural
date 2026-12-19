from kural.agents.pack.nodes.originality import check_originality
from kural.kb.embed import keyword_embed

SOURCE = "A hash map stores each key in a bucket chosen by mixing the bits of that key."


def test_verbatim_sentence_is_flagged() -> None:
    draft = SOURCE
    result = check_originality(draft, [SOURCE], embed_fn=keyword_embed)
    assert result["ok"] is False
    assert result["flagged"]


def test_paraphrase_is_not_flagged() -> None:
    draft = "Keys land in slots after the map scrambles their bits."
    result = check_originality(draft, [SOURCE], embed_fn=keyword_embed)
    assert result["ok"] is True
