# Voice and tone

NN/g describes tone along four dimensions: **funny ↔ serious, formal ↔ casual, respectful ↔ irreverent,
enthusiastic ↔ matter-of-fact**. In their study, changing only the tone changed how friendly, trustworthy and
desirable people found an organisation; casual, conversational and enthusiastic tones did best overall, but a funny
or chummy tone isn't right for every organisation (https://www.nngroup.com/articles/tone-of-voice-dimensions/,
checked 2026-12-07).

## Setting tone from research

| Signal from the brief | Tends towards |
|---|---|
| Money, health, legal, safety, consent | serious, respectful, matter-of-fact |
| Experts using it all day | matter-of-fact, casual, brief |
| Young users in a leisure context | casual, more enthusiastic, humour allowed |
| Anxious moments (errors, waiting, payment) | serious and respectful, whatever the brand's usual tone |

Set the four values in `[tone]` (1–5) and write two example lines at those settings: a button and an error.

## Patterns that hold at any tone

- **Buttons say what happens**: a verb and an object ("Send invoice"), not "Submit" or "OK".
- **Messages say what, to what, and what next**: "Invoice 1042 sent. Undo".
- **Errors say how to fix it**, in the user's words, without blame (NN/g heuristic 9).
- **Empty states** say what will appear and offer the one action that fills them.
- **Long waits** say what is happening and how far along it is.
- Sentence case for UI text; no filler ("successfully", "please", "oops", "click here"); no claims the product can't
  back up.

`designmaniac lint` flags filler, Title Case buttons and emoji overload in markup.
