# From evidence to directions

A direction is a coherent answer to the brief: colour, type, space, shape, depth, motion and voice that work
together, each choice traceable to a finding.

## Generate

`designmaniac direction design-brief.toml --count 3 -o directions/` writes, for each direction, a DTCG 2025.10
token file, CSS custom properties, a specimen page and a rationale ("decision | value | because | source"):

| Direction | Idea |
|---|---|
| **Close to category** | Sits at the brief's own feel values; meets conventions; lowest risk |
| **Differentiate** | Moves the axes named in `differentiate_on` away from the category |
| **Stretch** | Pushes energy and craft further, never past the limits the users impose |

How the generator decides (all documented in each rationale):

- **Colour**: base hue from the brand colour, or from personality words through an editable table (a starting
  heuristic, not science); neutrals tinted by warmth; accent strength by energy; state colours kept apart in hue
  for colour-blind users; every text pair checked against the users' contrast floor.
- **Type**: from a catalogue of open-licence families by classification and legibility, picked by tone and users
  (legibility first for 60+ and low vision); a base size from the users and a scale ratio from density.
- **Space and size**: spacing steps from density; touch targets from the users' context.
- **Shape and depth**: radius from warmth and craft; shadows none, soft or hard offset from craft and energy.
- **Motion**: duration and easing from energy, always with a reduced-motion path.

## Refine by hand

The generator gets you to a defensible starting point. A designer then:

1. Looks at the three specimens side by side. Which one would these users recognise as for them?
2. Adjusts what numbers can't judge: the specific typeface within the class, illustration and imagery style, the
   one signature moment.
3. Checks each change against the brief and the limits, and updates the rationale.
4. Runs `designmaniac tokens check` on the edited tokens and `designmaniac lint` on the build.

## Write the rationale

Every decision names its reason: "Base text 18 px, because 40% of users are over 60 (support data, 2026-10);
WCAG 1.4.6". A decision with no reason is a preference; mark it so, or drop it.
