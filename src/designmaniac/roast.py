"""Optional playful one-liners for findings (``--roast``).

The lines are about the design, never the person. Short, kind, one emoji at most. A line is picked
deterministically from the rule and location, so the same finding always gets the same line.
"""

from __future__ import annotations

import zlib

from .findings import Finding

__all__ = ["ROASTS", "roast_for"]

ROASTS: dict[str, list[str]] = {
    "a11y.contrast": [
        "this text is whispering. let it speak",
        "grey on grey is a mood, just not a readable one 👀",
        "squinting is not a feature",
    ],
    "a11y.focus-hidden": [
        "keyboard users are playing hide and seek with no seeker",
        "outline: none? the focus ring left the chat",
        "where did focus go? nobody knows 🫥",
    ],
    "a11y.target-size": [
        "this button is fun size. thumbs want the full bar",
        "tiny tap target, big rage tap energy",
        "pixel-perfect aim should not be a requirement 🎯",
    ],
    "a11y.reduced-motion": [
        "it moves, it slides, it never asks if that is okay",
        "some folks get motion sick. give them an off switch",
        "the animations are on main character mode with no chill setting 🌀",
    ],
    "a11y.img-alt": [
        "this image has no caption for screen readers. mystery picture unlocked",
        "alt text missing, the picture goes unspoken",
        "a picture is worth a thousand words. it has zero right now 🖼️",
    ],
    "a11y.zoom-blocked": [
        "no zoom allowed? tiny text gatekeeping",
        "let people pinch. it is their screen",
        "locking zoom is a choice, and not a great one 🔒",
    ],
    "ux.native-dialog": [
        "a grey browser alert in 2026 is a jump scare",
        "confirm() said 'this page says' and the brand said nothing",
        "the native popup is serving 2004 realness 📟",
    ],
    "ux.spinner-only": [
        "a spinner with no progress is just hope on loop",
        "spinning forever is not a status update",
        "how long? the spinner refuses to say 🌀",
    ],
    "type.too-many-families": [
        "this page has a font for every mood",
        "four typefaces walk into a page. none of them leave",
        "pick a lane, maybe two 🔤",
    ],
    "type.default-face": [
        "the default font is doing all the work and getting none of the credit",
        "same face as every other app on the block",
        "a brand with no voice of its own yet 🫠",
    ],
    "type.caps-eyebrow": [
        "TINY SPACED CAPS, the generated-page starter kit",
        "the eyebrow is wearing the uniform",
        "letter-spaced caps above every heading is a pattern, not a personality ✨",
    ],
    "slop.purple-gradient": [
        "purple-to-blue gradient? the AI starter pack called 🫠",
        "this gradient has been on every landing page since the dawn of prompts",
        "indigo to violet: the default sky of generated sites",
    ],
    "slop.uniform-radius": [
        "everything is the same roundness. hierarchy took a day off",
        "one radius for everything. hierarchy said brb",
        "cards, buttons, inputs: all wearing the same corners 🟦",
    ],
    "slop.soft-shadow-everywhere": [
        "every card is floating. nothing is grounded",
        "the soft shadow is on everything, like glitter after a party ✨",
        "if everything is elevated, nothing is",
    ],
    "slop.arrow-cta": [
        "the arrow is doing the talking. let the words do it",
        "button text ending in an arrow is the generated-copy signature →",
        "we get it, it goes somewhere",
    ],
    "slop.dot-meta": [
        "dot · dot · dot is not a layout",
        "a sentence made of middots is a cry for structure",
        "metadata confetti spotted 🎉",
    ],
    "copy.title-case-button": [
        "Every Word Capitalised Is A Lot Of Shouting",
        "sentence case feels calmer, promise",
        "this button sounds like a movie title 🎬",
    ],
    "copy.filler": [
        "'successfully' adds nothing the checkmark did not already say",
        "less please, less oops, more what happened",
        "copy with filler is like a sandwich that is all bread 🥪",
    ],
    "copy.emoji-overload": [
        "one emoji is seasoning. three is the whole spice rack",
        "this label is giving group chat energy 🎊",
        "emoji stacking is not a design system",
    ],
    "css.important": [
        "!important everywhere means nothing is",
        "this file is winning specificity wars by yelling",
        "the cascade has left the building 📣",
    ],
    "css.inline-style": [
        "inline styles all over the markup, the design is couch-surfing",
        "these styles want a home in a stylesheet",
        "style attributes are a quick fix that stayed forever 🧷",
    ],
    "css.hardcoded-colors": [
        "this many raw hex codes is a palette with no plan",
        "tokens exist. these colours deserve names",
        "twelve shades of almost the same blue, no tokens in sight 🎨",
    ],
}

_FALLBACK = [
    "small fix, big glow up",
    "close, but the details want a second look",
    "the design is almost there, this bit is not ✨",
]


def roast_for(finding: Finding) -> str:
    """A deterministic playful line for a finding."""
    lines = ROASTS.get(finding.rule, _FALLBACK)
    key = f"{finding.rule}|{finding.where}".encode()
    return lines[zlib.crc32(key) % len(lines)]
