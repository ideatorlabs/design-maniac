# Users: from who they are to what the design must do

For each user group, write the context of use, then translate it into limits. Limits are floors the directions
can't go below, whatever the brand or trend.

## Questions per user group

- **Who** and what they are trying to get done; what goes wrong today (pains).
- **Age range** and **tech comfort** (low / mid / high).
- **Context**: where they are (desk, on the move, outdoors, a noisy floor, a dark room), what else they are doing,
  how they hold the device, gloves, glare, interruptions.
- **Frequency** (many times a day … occasional) and **session** length (seconds, minutes, hours).
- **Devices** and screen sizes.
- **Accessibility**: low vision, colour blindness, motor, hearing, cognitive; assume some users in every group have
  needs nobody told you about.

## From context to limits

| If the users… | Then the design must… | Source |
|---|---|---|
| use it many times a day | stay calm: low energy, few animations, fast paths, no decoration in the way | practice; NN/g heuristic 7, flexibility and efficiency of use |
| are 60+ or include low vision | base text 18 px or larger, AAA contrast (7:1) for body text | WCAG 2.2 SC 1.4.6 |
| work outdoors or in glare | AAA contrast, large targets (48 px), no meaning in faint tints | WCAG 2.2 SC 1.4.6, 2.5.5 |
| have motor needs or wear gloves | targets of 44 px or more with space between | WCAG 2.2 SC 2.5.5 |
| include colour-blind people | never use colour alone for meaning; add icons, text or patterns | WCAG 2.2 SC 1.4.1 |
| include cognitive or attention needs | low density, plain language, one task per screen, no time limits | W3C Making Content Usable (COGA) |
| have low tech comfort | familiar patterns over novel ones; labels on icons | NN/g heuristic 4, consistency and standards |
| use it in seconds-long sessions | dense is fine if scannable; the main action within thumb reach | practice |
| are young and very fluent | can take more expressive visuals, but still meet every floor | practice |

Sources, checked 2026-12-07: WCAG 2.2 https://www.w3.org/TR/WCAG22/ · NN/g 10 usability heuristics
https://www.nngroup.com/articles/ten-usability-heuristics/ · W3C COGA https://www.w3.org/TR/coga-usable/

`designmaniac brief check` applies these rules to your brief and prints the limits it found.

## Personas

Use them only when they come from research. A persona built from assumptions is an assumption with a face; label it
"proto-persona" and plan the research that would confirm it.
