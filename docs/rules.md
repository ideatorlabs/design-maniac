# Linter rules

Every finding from `designmaniac lint` links to its rule on this page. The severity shown is the default; `--fail-on` decides what fails a build. Rules marked *practice* come from the method, not a standard.

## Accessibility

<a id="a11y.contrast"></a>

### `a11y.contrast`

**error** · Text colour against its background is below WCAG AA.

**Fix:** darken the text or lighten the background until the ratio is at least 4.5:1 (3:1 for large text).

**Source:** WCAG 2.2 SC 1.4.3 Contrast (Minimum) <https://www.w3.org/TR/WCAG22/#contrast-minimum>

**Roast:** *this text is whispering. let it speak*

<a id="a11y.focus-hidden"></a>

### `a11y.focus-hidden`

**error** · The focus outline is removed with no :focus-visible style to replace it.

**Fix:** keep the outline, or add a clear :focus-visible style (outline or ring) for keyboard users.

**Source:** WCAG 2.2 SC 2.4.7 Focus Visible <https://www.w3.org/TR/WCAG22/#focus-visible>

**Roast:** *keyboard users are playing hide and seek with no seeker*

<a id="a11y.target-size"></a>

### `a11y.target-size`

**warning** · A button-like target is smaller than 24px tall (44px is the comfortable size).

**Fix:** give buttons a min-height of at least 24px; 44px is the comfortable touch size.

**Source:** WCAG 2.2 SC 2.5.8 Target Size (Minimum) <https://www.w3.org/TR/WCAG22/#target-size-minimum>

**Roast:** *this button is fun size. thumbs want the full bar*

<a id="a11y.reduced-motion"></a>

### `a11y.reduced-motion`

**warning** · Animations or movement with no prefers-reduced-motion fallback.

**Fix:** add @media (prefers-reduced-motion: reduce) and stop or shorten the movement there.

**Source:** WCAG 2.2 SC 2.3.3 Animation from Interactions <https://www.w3.org/TR/WCAG22/#animation-from-interactions>

**Roast:** *it moves, it slides, it never asks if that is okay*

<a id="a11y.img-alt"></a>

### `a11y.img-alt`

**warning** · An image has no alt attribute.

**Fix:** describe the image in alt="…", or use alt="" when it is decoration.

**Source:** WCAG 2.2 SC 1.1.1 Non-text Content <https://www.w3.org/TR/WCAG22/#non-text-content>

**Roast:** *this image has no caption for screen readers. mystery picture unlocked*

<a id="a11y.zoom-blocked"></a>

### `a11y.zoom-blocked`

**error** · The viewport meta tag blocks pinch zoom.

**Fix:** remove user-scalable=no and maximum-scale from the viewport meta tag.

**Source:** WCAG 2.2 SC 1.4.4 Resize Text <https://www.w3.org/TR/WCAG22/#resize-text>

**Roast:** *no zoom allowed? tiny text gatekeeping*

## Product UI

<a id="ux.native-dialog"></a>

### `ux.native-dialog`

**warning** · A native alert(), confirm() or prompt() call.

**Fix:** use a themed sheet or dialog that matches the product and can be styled and tested.

**Source:** NN/g usability heuristics 4 and 3: consistency and standards, user control and freedom <https://www.nngroup.com/articles/ten-usability-heuristics/>

**Roast:** *a grey browser alert in 2026 is a jump scare*

<a id="ux.spinner-only"></a>

### `ux.spinner-only`

**info** · A spinner or loader with no progress shown anywhere.

**Fix:** long work shows progress: a <progress> bar or aria-valuenow with steps people can follow.

**Source:** NN/g, progress indicators <https://www.nngroup.com/articles/progress-indicators/>

**Roast:** *a spinner with no progress is just hope on loop*

## Type

<a id="type.too-many-families"></a>

### `type.too-many-families`

**warning** · More than three font families.

**Fix:** pick a display face and a body face (a code face is fine on top) and drop the rest.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#type.too-many-families>

**Roast:** *this page has a font for every mood*

<a id="type.default-face"></a>

### `type.default-face`

**info** · The only typeface is a default one.

**Fix:** a default face; choose one for this brand.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#type.default-face>

**Roast:** *the default font is doing all the work and getting none of the credit*

<a id="type.caps-eyebrow"></a>

### `type.caps-eyebrow`

**info** · Small uppercase text with wide letter-spacing (the generated-eyebrow look).

**Fix:** use sentence case or a plain label; save tracked caps for one deliberate spot.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#type.caps-eyebrow>

**Roast:** *TINY SPACED CAPS, the generated-page starter kit*

## AI-slop tells

<a id="slop.purple-gradient"></a>

### `slop.purple-gradient`

**info** · A gradient whose stops all sit in the purple-to-blue band.

**Fix:** the default AI gradient; use a flat brand colour or a gradient that comes from this brand.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#slop.purple-gradient>

**Roast:** *purple-to-blue gradient? the AI starter pack called 🫠*

<a id="slop.uniform-radius"></a>

### `slop.uniform-radius`

**info** · One border-radius used almost everywhere.

**Fix:** radius should follow hierarchy: small for controls, larger for cards and sheets, pill for chips.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#slop.uniform-radius>

**Roast:** *everything is the same roundness. hierarchy took a day off*

<a id="slop.soft-shadow-everywhere"></a>

### `slop.soft-shadow-everywhere`

**info** · The same soft shadow on many components.

**Fix:** keep elevation for things that float (menus, sheets, toasts); flat cards can use a hairline.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#slop.soft-shadow-everywhere>

**Roast:** *every card is floating. nothing is grounded*

<a id="slop.arrow-cta"></a>

### `slop.arrow-cta`

**info** · Button or link text ending in an arrow.

**Fix:** say what happens in plain words; an arrow is decoration, not a label.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#slop.arrow-cta>

**Roast:** *the arrow is doing the talking. let the words do it*

<a id="slop.dot-meta"></a>

### `slop.dot-meta`

**info** · A line of text strung together with · separators.

**Fix:** use real structure (a list, a table, labelled fields) instead of dot-separated fragments.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#slop.dot-meta>

**Roast:** *dot · dot · dot is not a layout*

## Copy

<a id="copy.title-case-button"></a>

### `copy.title-case-button`

**info** · Button text in Title Case.

**Fix:** use sentence case: 'Save changes', not 'Save Your Changes'.

**Source:** Microsoft Writing Style Guide, capitalization <https://learn.microsoft.com/en-us/style-guide/capitalization>

**Roast:** *Every Word Capitalised Is A Lot Of Shouting*

<a id="copy.filler"></a>

### `copy.filler`

**info** · Filler words in UI copy.

**Fix:** cut the filler: say what happened and what to do next ('Saved', 'Could not save: retry').

**Source:** Microsoft Writing Style Guide, top 10 tips <https://learn.microsoft.com/en-us/style-guide/top-10-tips-style-voice>

**Roast:** *'successfully' adds nothing the checkmark did not already say*

<a id="copy.emoji-overload"></a>

### `copy.emoji-overload`

**info** · More than one emoji in a single button, label or heading.

**Fix:** keep one emoji at most, or none.

**Source:** practice (anti-slop) <https://ideatorlabs.github.io/design-maniac/anti-slop/#copy.emoji-overload>

**Roast:** *one emoji is seasoning. three is the whole spice rack*

## CSS hygiene

<a id="css.important"></a>

### `css.important`

**info** · More than 10 !important in one file.

**Fix:** fix the specificity instead: flatter selectors, layers, or tokens.

**Source:** MDN, !important <https://developer.mozilla.org/en-US/docs/Web/CSS/important>

**Roast:** *!important everywhere means nothing is*

<a id="css.inline-style"></a>

### `css.inline-style`

**info** · More than 5 inline style attributes in one file.

**Fix:** move inline styles into classes so the design stays in one place.

**Source:** MDN, the style attribute <https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/style>

**Roast:** *inline styles all over the markup, the design is couch-surfing*

<a id="css.hardcoded-colors"></a>

### `css.hardcoded-colors`

**info** · Many hard-coded hex colours and no custom properties.

**Fix:** move colours into tokens (CSS custom properties) and use var() everywhere.

**Source:** MDN, CSS custom properties <https://developer.mozilla.org/en-US/docs/Web/CSS/Using_CSS_custom_properties>

**Roast:** *this many raw hex codes is a palette with no plan*

