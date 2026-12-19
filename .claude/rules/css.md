---
paths:
  - "web/**/*.css"
---

# CSS rules

The visual style is a classic reading club in an **achromatic** palette: greys only. The source of truth is the design
canvas linked in the brief (section 7) and the tokens in `web/src/app/globals.css`.

- **CSS Modules** for components (`Component.module.css` next to `Component.tsx`). `globals.css` holds only the
  tokens, the reset and element defaults. No Tailwind, no CSS-in-JS.
- **Use the tokens.** Colours, fonts, sizes and focus styles come from the custom properties in `globals.css`
  (`var(--paper)`, `var(--ink)`, `var(--font-display)`...). A raw colour value in a module is a bug. A new token goes
  into `globals.css` and the brief's table first.
- No colour outside the grey scale, ever: no hue, not even for errors or success. Use weight, italics, borders and
  icons instead.
- No leaves or plants in icons or decorations: the logo is the only emblem.
- Shapes: no rounded corners on buttons or cards. Inputs have no box, only a 2 px dotted bottom line. Primary buttons
  are `--primary` with `--paper` text; secondary buttons are transparent with a 1 px border.
- Focus: never remove the outline. The global `:focus-visible` style (3 px `--border-strong`, 3 px offset) applies
  everywhere.
- Layout: a 1200 px max container with 40 px side gutters. Grids fold to one column on mobile and the navigation
  wraps to a second line. Prefer `clamp()` and intrinsic layouts to many breakpoints.
- Respect `prefers-reduced-motion` (handled globally); keep any animation subtle and optional.
- Prettier formats CSS. Order inside a rule: layout, box, typography, visual, misc.
