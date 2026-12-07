# Heuristics, accessibility and motion

Universal checks that apply whatever the direction. Sources checked 2026-12-07.

## Usability: Nielsen's 10 heuristics

From https://www.nngroup.com/articles/ten-usability-heuristics/:

1. Visibility of system status
2. Match between the system and the real world
3. User control and freedom
4. Consistency and standards
5. Error prevention
6. Recognition rather than recall
7. Flexibility and efficiency of use
8. Aesthetic and minimalist design
9. Help users recognize, diagnose, and recover from errors
10. Help and documentation

In practice: show progress for anything slow (https://www.nngroup.com/articles/progress-indicators/); confirm and
undo with the product's own UI rather than browser dialogs; keep standard placements for navigation and actions.

## Accessibility: WCAG 2.2 essentials

From https://www.w3.org/TR/WCAG22/:

| Check | Level | Rule |
|---|---|---|
| Text contrast 4.5:1, large text 3:1 | AA | SC 1.4.3 |
| Text contrast 7:1, large text 4.5:1 | AAA | SC 1.4.6 |
| UI parts and focus indicators 3:1 | AA | SC 1.4.11 |
| Never colour alone | A | SC 1.4.1 |
| Text resizes to 200% | AA | SC 1.4.4 (don't block zoom) |
| Focus always visible | AA | SC 2.4.7 |
| Targets at least 24×24 px | AA | SC 2.5.8 |
| Targets at least 44×44 px | AAA | SC 2.5.5 |
| Motion from interaction can be turned off | AAA | SC 2.3.3 |
| Images have text alternatives | A | SC 1.1.1 |

## Motion

- Motion should show what changed in response to a person: opening, closing, moving, confirming.
- Animate `transform` and `opacity`; exits faster than entrances; nothing blocks input.
- Respect `prefers-reduced-motion`: keep the state change, drop the travel.

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

`designmaniac lint` checks contrast, focus, target size, reduced motion, zoom and alt text in your source files.
