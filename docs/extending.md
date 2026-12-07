# Extending

- **Tune the heuristics**: `designmaniac.HUE_HINTS` (personality words to hues) and `designmaniac.FONTS` (open-licence
  families with classification, legibility and tone fit) are plain data. Change them for your market or language.
- **Your own tokens**: run `designmaniac tokens check` after editing a generated file, then `tokens export` for CSS
  or Tailwind, and `specimen` to see it.
- **A new lint rule**: add a `Rule` with severity, fix and a public source, a failing and a passing fixture, and a
  roast line.
- **Agents**: copy `skills/design-maniac/` into your agent's skills folder.
