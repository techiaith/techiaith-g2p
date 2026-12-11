"""English stretches inside a Welsh sentence (bangor_g2p._english_islands) and the CMUdict
"rainforest" correction (english_g2p._EN_PRON_OVERRIDE). Owner, 2026-11-07, listening to
the November models: "Is comes out Welsh" in "Mae'r app yn wych, ond the battery is
terrible.", and "Rainforest is said wrong by all"."""
from pathlib import Path
import ctypes

import pytest

from techiaith.g2p.bangor_g2p import BangorG2P, WORD_SEP
from techiaith.g2p.english_g2p import EnglishG2P

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def g2p():
    return BangorG2P(english_mode="native")


def words(g, text, lang=None):
    """The utterance as one phone string per spoken word."""
    toks = g.phonemize(g.normalize(text), on_oov="lts", lang=lang)
    out, cur = [], []
    for t in toks:
        if t == WORD_SEP:
            out.append(" ".join(cur))
            cur = []
        else:
            cur.append(t)
    out.append(" ".join(cur))
    return out


@pytest.mark.parametrize("text, index, phones", [
    # the defect: shared words read Welsh among English ones
    ("Mae'r app yn wych, ond the battery is terrible.", 5, "dh @"),
    ("Mae'r app yn wych, ond the battery is terrible.", 7, "ˈ i z"),
    ("Dw i wedi bod yn gweithio ar y project for a few weeks now.", 9, "f ˈ oo ɹ"),
    ("Dw i wedi bod yn gweithio ar y project for a few weeks now.", 13, "n ˈ au ."),
    ("Cyfres deledu Americanaidd yw The Office.", 4, "dh @"),
    # a weaker word between two strong English-only words
    ("Mae hi'n byw yn y Rhondda ond she works in Cardiff.", 8, "w ˈ @r k s"),
])
def test_english_island_reads_english(g2p, text, index, phones):
    assert words(g2p, text)[index] == phones


@pytest.mark.parametrize("text, index, phones", [
    ("Mae'r tymheredd yn is na ddoe.", 3, "ˈ ii s"),      # is = lower, among Welsh words
    ("Roedd y to yn gollwng.", 2, "ˈ t oo"),             # to = roof
    ("Mike, Jim a Kelly yw'r ffrindiau.", 2, "a"),       # Welsh "and" between English names
    ("Awduron yw Bethan Mair Hughes a Bet Jones.", 7, "ˈ jh oo n s ."),   # a Welsh surname
    ("dydi be odd yn iawn", 1, "b e"),                   # colloquial "beth" (_ISLAND_KEEP)
    ("Dw i wedi bod yn gweithio ar y project for a few weeks now.", 8, "ˈ p r o | jh e k t"),
])
def test_welsh_holds(g2p, text, index, phones):
    assert words(g2p, text)[index] == phones


def test_url_dots_read_alike(g2p):
    """A weak neighbour (bbc -14) must not switch one "dot" of a spoken URL on its own."""
    w = words(g2p, "Ewch i www.bbc.co.uk/cymrufyw am y newyddion.")
    dots = [p for p in w if p in ("ˈ d o t", "d ˈ aa t")]
    assert len(dots) == 3 and len(set(dots)) == 1, dots


def test_rainforest_correction():
    g = EnglishG2P()
    assert g.phonemize("rainforest") == ["ɹ", "ˈ", "ei", "n", "f", "oo", "ɹ", "@", "s", "t"]
    assert g.phonemize("rainforests")[:3] == ["ɹ", "ˈ", "ei"]
    assert g.phonemize("rain")[:3] == ["ɹ", "ˈ", "ei"]


def test_rainforest_in_english_and_welsh_sentences(g2p):
    assert words(g2p, "Scientists found a butterfly in the rainforest.")[-1].startswith("ɹ ˈ ei n")
    assert words(g2p, "Mae'r rainforest yn bwysig.")[1].startswith("ɹ ˈ ei n")


def test_c_agrees(g2p):
    so = REPO / "techiaith" / "g2p" / "c" / "libcy_phonemize.so"
    if not so.exists():
        pytest.skip("libcy_phonemize.so not built")
    lib = ctypes.CDLL(str(so))
    lib.cyp_create.restype = ctypes.c_void_p
    lib.cyp_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    lib.cyp_text_to_ids.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                    ctypes.POINTER(ctypes.c_int32), ctypes.c_int]
    h = lib.cyp_create(str(REPO / "techiaith" / "g2p").encode(), b"native")
    assert h
    for text in ("Mae'r app yn wych, ond the battery is terrible.",
                 "Dw i wedi bod yn gweithio ar y project for a few weeks now.",
                 "Mae hi'n byw yn y Rhondda ond she works in Cardiff.",
                 "Scientists found a butterfly in the rainforest.", "Mae'r rainforest yn bwysig.",
                 "Mike, Jim a Kelly yw'r ffrindiau.", "dydi be odd yn iawn",
                 "Ewch i www.bbc.co.uk/cymrufyw am y newyddion.",
                 "Mae'r tymheredd yn is na ddoe. The weather, though, is fine for a walk."):
        buf = (ctypes.c_int32 * 8192)()
        n = lib.cyp_text_to_ids(h, text.encode("utf-8"), buf, 8192)
        assert list(buf[:n]) == g2p.text_to_ids(text), text
