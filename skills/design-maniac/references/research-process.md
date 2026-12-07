# Research process

Design research answers four questions before anything is drawn: **who is this for, where will they use it, what
does the category already teach them to expect, and what is happening right now that they will compare it to.**

## Choosing methods

Pick methods by what you need to know (NN/g's landscape of research methods places 20 methods on three dimensions:
attitudinal vs behavioural, qualitative vs quantitative, and the context of product use; source:
https://www.nngroup.com/articles/which-ux-research-methods/, checked 2026-12-07). In short:

| You need to know | Use | Cost |
|---|---|---|
| Who the users are and what they are trying to do | Interviews, contextual inquiry, support and review mining | Days |
| Where and how they use it (light, noise, gloves, one hand, interruptions) | Field visits, diary studies, a photo of the real setting | Days |
| What the category looks like and expects | Competitor audit (`market.md`) | Hours |
| What feels current to these users | Trend scan with sources (`trends.md`) | Hours |
| Which direction people prefer and why | Preference test, five-second test (`validation.md`) | Hours |
| Whether it works | Usability test of the main task | Days |

When there is no time for users, say so, use the best secondary evidence (support tickets, reviews, analytics,
published research), and mark every conclusion that rests on assumption.

## Steps

1. **Brief**: fill what you know, mark what you don't (`brief.md`).
2. **Users**: write each user group's context and limits (`users.md`). These become hard floors.
3. **Market**: audit 3–5 competitors and write down the conventions (`market.md`).
4. **Trends**: scan, then test each trend for fit with these users (`trends.md`).
5. **Synthesis**: three to five design principles, each one sentence, each tied to a finding ("Readable at arm's
   length outdoors, because technicians check it on a ladder in daylight").
6. **Directions**: generate and refine two or three (`direction.md`).
7. **Validate** and choose (`validation.md`).

## The report

```markdown
# <Product>: design research
Date · who did it · how (methods, how many people, which sources)

## Brief
Product, market, users, constraints (summary of design-brief.toml)

## What we found
Users · Market and conventions · Trends that fit (and ones that don't) — each with source and date

## Principles
3–5 one-line principles, each with the finding behind it

## Directions
For each: one-paragraph idea, the specimen, the key tokens, what it gets right, what it risks

## Recommendation
Which direction leads, why, and what would change our mind

## Assumptions and how to test them
## Validation plan
```
