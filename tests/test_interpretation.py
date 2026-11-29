import pytest

from cqcopy.interpretation import interpret, plausible_callsign


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Kilo Foxtrot Six Uniform Foxtrot Oscar", ["KF6UFO"]),
        ("KiloFoxtrot 6 Uniform Foxtrot Oscar", ["KF6UFO"]),
        ("Three Delta2 Uniform Sierra Uniform", ["3D2USU"]),
        ("Kilo Foxtrot Six Uniform Foxtrot Oskar", ["KF6UFO"]),
        ("Kilo Foxtrot Six United Florida Ontario", ["KF6UFO"]),
        ("CQ CQ, Whiskey One Alpha Whiskey, calling CQ", ["W1AW"]),
        ("Victor Kilo Three America Boston Canada", ["VK3ABC"]),
        ("Three Delta Two Uniform Sierra Uniform", ["3D2USU"]),
        ("Four Uniform One Uniform November", ["4U1UN"]),
        ("3DA0RU", ["3DA0RU"]),
        ("7Q7ABC", ["7Q7ABC"]),
        ("9A1A", ["9A1A"]),
        ("Whiskey One Alpha Whiskey Kilo Seven Alpha Bravo Charlie", ["W1AW", "K7ABC"]),
        ("CQ W1AW, this is K7ABC", ["W1AW", "K7ABC"]),
        ("w1aw and k7abc", ["W1AW", "K7ABC"]),
        ("KF6UFO/P", ["KF6UFO/P"]),
        ("EA8/KF6UFO", ["EA8/KF6UFO"]),
        ("DL/KF6UFO/P", ["DL/KF6UFO/P"]),
        ("Kilo Foxtrot Six Uniform Foxtrot Oscar slash Papa", ["KF6UFO/P"]),
        ("KF6UFO / P", ["KF6UFO/P"]),
        ("K F 6 U F O", ["KF6UFO"]),
        ("KF6 UFO", ["KF6UFO"]),
        ("Kilo Foxtrot 6 U F O", ["KF6UFO"]),
        ("Kilo Niner X-ray Yankee Zulu", ["K9XYZ"]),
        ("Kilo Niner X ray Yankee Zulu", ["K9XYZ"]),
        ("Kilo One Québec Bravo Charlie", ["K1QBC"]),
        ("CQ America Boston One Canada", ["AB1C"]),
        ("Kilo Foxtrott Six Uniform Foxtrot Oscar", ["KF6UFO"]),
        ("Kilo Foxtrot for Uniform Foxtrot Oscar", ["KF4UFO"]),
        ("Kilo Foxtrot oh Uniform Foxtrot Oscar", ["KF0UFO"]),
        ("W100AW", ["W100AW"]),
        ("W1AW W1AW", ["W1AW"]),
        ("", []),
        ("[static]", []),
        ("Thanks, you're five nine into Colorado", []),
        ("We flew to Canada for one evening in Ontario", []),
        ("United Florida Ontario", []),
        ("America Boston One Canada", []),
        ("Kilo Foxtrot Six", []),
        ("Uniform 3 Delta2 Uniform", []),
        ("Six Uniform Foxtrot Oscar", []),
        ("Kilo Foxtrot Six garbled Uniform Foxtrot Oscar", []),
        ("Kilo Foxtrot Six Uniform Foxtrot Oscar Alpha Bravo Charlie Delta Echo", []),
        ("The IC7300 and FT8 are working with 25 watts", []),
        ("RTX4090Ti and GPT6mini", []),
        ("My B12 level is normal", []),
        ("THE STATION IS W1AW", ["W1AW"]),
    ],
)
def test_interpretation_examples(text, expected):
    assert [c.callsign for c in interpret(text)] == expected


def test_evidence_and_review_are_preserved():
    text = "Kilo Foxtrot Six United Florida Ontario"
    (candidate,) = interpret(text)
    assert candidate.review_required
    assert candidate.evidence == "tentative"
    assert "nonstandard phonetic" in candidate.reasons
    assert candidate.reasons == ("nonstandard phonetic",)
    assert [m.characters for m in candidate.mapping] == list("KF6UFO")
    for mapping in candidate.mapping:
        assert text[mapping.start : mapping.end] == mapping.token


def test_ambiguous_back_to_back_phonetics_disclose_other_boundaries():
    candidates = interpret("Whiskey One Alpha Whiskey Kilo Seven Alpha Bravo Charlie")
    assert all(c.evidence == "tentative" for c in candidates)
    assert any("W1A WK7ABC" in reason for c in candidates for reason in c.reasons)


def test_fuzzy_can_be_disabled_and_never_claims_exactness():
    text = "Kilo Foxtrott Six Uniform Foxtrot Oscar"
    (candidate,) = interpret(text)
    assert candidate.evidence == "tentative"
    assert "approximate phonetic match" in candidate.reasons
    assert interpret(text, fuzzy=False) == []


def test_do_not_fuzzy_match_ordinary_words_without_a_phonetic_context():
    assert interpret("Foxtrott one Hotel") == []


@pytest.mark.parametrize("value", ["KF6UFO", "3D2USU", "4U1UN", "3DA0RU", "VK3ABC/P", "F/K7ABC"])
def test_common_international_shapes(value):
    assert plausible_callsign(value)


@pytest.mark.parametrize("value", ["123ABC", "KF6", "UFO", "FT8", "W1AW/K7ABC", "W1AW/", "A1B/XYZ"])
def test_incomplete_or_unsupported_shapes(value):
    assert not plausible_callsign(value)
