# The brief

`design-brief.toml` is the single source for every design decision. `designmaniac brief init` writes a template;
`designmaniac brief check` reports what is missing, stale or unsourced, and the limits your users impose.

| Section | Fields | Why it matters |
|---|---|---|
| `[product]` | `name`, `one_liner` (required), `category`, `platforms`, `stage` | The subject's own world is where distinctive choices come from |
| `[market]` | `regions`, `languages`, `competitors` (name, url, notes), `conventions`, `differentiate_on` | What users already know, and where standing out helps or hurts |
| `[[users]]` | `who`, `age_range`, `tech_comfort`, `context`, `frequency`, `session`, `devices`, `accessibility`, `goals`, `pains` | Sets the floors: size, contrast, targets, density, motion |
| `[brand]` | `colors`, `must_keep`, `personality` | What can't change, and the words the brand wants to be known by |
| `[tone]` | `humor`, `formality`, `respect`, `enthusiasm` (1–5) | The four NN/g tone dimensions (`voice.md`) |
| `[feel]` | `energy` (calm→loud), `density` (airy→dense), `warmth` (cool→warm), `craft` (polished→handmade), 1–5 | The axes the directions move along |
| `[[trends]]` | `name`, `fit`, `source`, `checked` | Only trends with a reason to fit these users |
| `[[evidence]]` | `claim`, `source`, `checked` | Every fact the design leans on |
| `[constraints]` | `items` | Platform rules, brand rules, deadlines, budget |

## Filling it honestly

- Write what you **observed or were told**, not what sounds right. "Uses it on a ladder in daylight (site visit,
  3 technicians, 2026-11)" beats "on the go".
- If you don't know, leave the field empty and add an assumption to test. The check will remind you.
- `differentiate_on` names the axes to move ("warmer than the category", "denser", "less corporate type"), not
  adjectives with no direction ("modern", "clean").
- Personality words are the brand's wishes; users' needs win when they conflict.
