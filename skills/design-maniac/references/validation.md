# Validation

Directions are hypotheses. Test them with people who match the brief's users before committing.

| Test | Answers | How |
|---|---|---|
| **Five-second test** | What does this communicate at first glance? | Show the specimen or a key screen for five seconds, ask what it is for and how it felt |
| **Preference test** | Which direction do these users prefer, and why? | Show two or three directions side by side; always ask why, the reasons matter more than the votes |
| **Desirability words** | Does it feel like the brand's personality words? | People pick words from a list for each direction; compare with the brief |
| **Usability test** | Can they do the main task? | 5 people, the main task, think aloud, note where they hesitate |
| **Accessibility check** | Does it meet the floors for real? | `designmaniac lint`, a screen reader pass, zoom to 200%, a colour-blindness simulator, the real device in the real context |

## Reading results honestly

- Small samples find problems; they don't measure preferences precisely. Say "4 of 6 preferred", not "67%".
- If people prefer the safest direction but can't tell it from competitors, that is a finding too.
- Write what would change your mind before you test.

## Before you call it done

`designmaniac lint` has no errors or warnings; the main task works on the smallest supported screen and with a
keyboard; reduced motion is respected; every decision in the rationale still has its reason. Then look once more
and remove one thing.
