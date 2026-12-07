# Anti-slop: the defaults to avoid

Generated interfaces fall into the same looks again and again. None of these is wrong for every brief; they are
wrong as defaults, chosen because nothing else was. If a brief asks for one, do it well. If not, choose.

Sources for this list, read 2026-12-07: Anthropic's `frontend-design` skill
(https://github.com/anthropics/skills/tree/main/skills/frontend-design), which lists the traits generated design
clusters around, and Impeccable (https://github.com/pbakaus/impeccable), whose README names the same tells. The
linter rule that catches each one is in brackets.

| The default | Why it reads as generated | Do instead |
|---|---|---|
| Purple-to-blue gradients [`slop.purple-gradient`] | The most common generated accent | A palette from the subject; gradients only with a reason |
| Inter, Roboto or Arial for everything [`type.default-face`] | Nobody chose it | A face that fits the subject, one or two families |
| Tracked-out ALL-CAPS labels above every heading [`type.caps-eyebrow`] | Template chrome | Let the heading work alone; labels only when they carry information |
| One radius on everything [`slop.uniform-radius`] | No hierarchy | Containers rounder than cards, cards rounder than chips |
| The same soft grey shadow under every card [`slop.soft-shadow-everywhere`] | The SaaS card kit | Borders or one elevation level; a depth style chosen from the brief |
| `→` appended to every link and button [`slop.arrow-cta`] | Decoration posing as direction | Verbs that say where the link goes |
| Meta strings joined with middle dots, "A · B · C" [`slop.dot-meta`] | Template chrome | A table, a list, or fewer facts |
| Cream background, thin serif, one italic accent word, terracotta accent | The "tasteful" generated look | Only if the subject calls for it |
| Near-black page with one acid-green or vermilion accent | The "edgy" generated look | Only if the subject calls for it |
| Identical rounded cards in a 3-column grid with an icon tile on each | Content chopped to fit a template | Layout that follows the content's shape |
| Numbered markers 01 / 02 / 03 on things that aren't a sequence | Fake structure | Numbers only for real steps or ranks |
| Fade-and-slide-up on every section | Motion nobody asked for | Motion only where it shows a change |
| Grey browser alerts [`ux.native-dialog`] | Off-brand and jarring | A themed sheet |
| A spinner with no words [`ux.spinner-only`] | Feels broken after 3 s | Progress with a count |

## The check

Before building, write the plan (palette, type, layout, the one loud thing) and ask of each choice: would I have
made this for any page like this? If yes, change it, and write down what changed and why.
