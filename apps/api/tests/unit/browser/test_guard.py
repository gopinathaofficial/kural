from kural.browser.guard import is_blocked_mutation


def test_post_to_create_tweet_is_aborted() -> None:
    url = "https://x.com/i/api/graphql/abc123/CreateTweet"
    assert is_blocked_mutation("POST", url) is True
    assert is_blocked_mutation("GET", url) is False


def test_linkedin_voyager_post_is_blocked() -> None:
    url = "https://www.linkedin.com/voyager/api/feed/updates"
    assert is_blocked_mutation("POST", url) is True
