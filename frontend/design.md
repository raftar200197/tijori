---
version: alpha
name: Tej.as
description: A warm editorial personal brand system with oversized typography, soft ivory surfaces, and a sharp crimson accent.
colors:
  primary: "#96101c"
  secondary: "#4a4441"
  tertiary: "#d8d3c7"
  neutral: "#f4f1ea"
  surface: "#e8e4da"
  on-surface: "#0a0708"
  error: "#96101c"
typography:
  headline-display:
    fontFamily: Jost
    fontSize: 192px
    fontWeight: 900
    lineHeight: 230px
    letterSpacing: -7.68px
  headline-xl:
    fontFamily: Jost
    fontSize: 119px
    fontWeight: 900
    lineHeight: 143px
    letterSpacing: -2.38px
  headline-lg:
    fontFamily: Jost
    fontSize: 73px
    fontWeight: 700
    lineHeight: 88px
    letterSpacing: -0.224px
  headline-md:
    fontFamily: Switzer
    fontSize: 45px
    fontWeight: 600
    lineHeight: 54px
    letterSpacing: 0px
  body-lg:
    fontFamily: Switzer
    fontSize: 28px
    fontWeight: 400
    lineHeight: 42px
    letterSpacing: -0.224px
  body-md:
    fontFamily: Switzer
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: -0.01em
  body-sm:
    fontFamily: Switzer
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: Switzer
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0.08em
  label-md:
    fontFamily: Geist Mono
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0.14em
  label-sm:
    fontFamily: Geist Mono
    fontSize: 10px
    fontWeight: 400
    lineHeight: 14px
    letterSpacing: 0.16em
  caption:
    fontFamily: Switzer
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0.08em
rounded:
  none: 0px
  sm: 4px
  md: 8px
  lg: 16px
  xl: 24px
  full: 9999px
spacing:
  xs: 2px
  sm: 12px
  md: 24px
  lg: 44px
  xl: 140px
  gutter: 32px
  margin: 24px
components:
  button-primary:
    backgroundColor: "{colors.secondary}"
    textColor: "{colors.neutral}"
    typography: "{typography.body-md}"
    rounded: "{rounded.full}"
    padding: "8px 16px"
    height: "40px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.secondary}"
    typography: "{typography.body-md}"
    rounded: "{rounded.full}"
    padding: "8px 16px"
    height: "40px"
  button-link:
    backgroundColor: "transparent"
    textColor: "{colors.primary}"
    typography: "{typography.body-md}"
    rounded: "{rounded.none}"
    padding: "0px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    rounded: "{rounded.lg}"
    padding: "20px"
  input:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.secondary}"
    rounded: "{rounded.full}"
    padding: "8px 16px"
    height: "40px"
---

# Tej.as

## Overview
Tej.as feels like a personal brand site with magazine-level confidence: bold, expressive, and highly self-assured, but still approachable. The visual tone is warm and editorial rather than corporate, pairing a soft ivory canvas with an oversized typographic hero and a single crimson accent. The layout is spacious and airy, giving the content room to breathe and letting the personality come through in the type and photography.

## Colors
- **Primary (#96101c):** A deep crimson used as the signature accent for links, small graphic marks, and emphasis. It should feel energetic and intentional, never decorative or overly saturated.
- **Secondary (#4a4441):** A warm charcoal-brown used for navigation, body copy, and controls. It replaces pure black for a softer, more human tone.
- **Tertiary (#d8d3c7):** A muted sand-gray border and divider color that supports structure without becoming visually heavy.
- **Neutral (#f4f1ea):** The main page background, a creamy off-white that creates a calm editorial backdrop.
- **Surface (#e8e4da):** A slightly darker warm surface tone for cards and inset panels so layers remain subtle and tonal.
- **On-surface (#0a0708):** Near-black used for the darkest text and high-contrast content when needed.
- **Error (#96101c):** Errors inherit the same crimson family, which keeps alerts consistent with the overall brand accent.

## Typography
The system is built around two complementary sans families: Jost for large display headlines and Switzer for interface and paragraph text. Jost carries the personality of the brand through very heavy weights, tight tracking, and dramatic sizes; it should be reserved for hero statements, section titles, and highly visible editorial moments. Switzer is the practical counterpart, used for body text, navigation, labels, and buttons, with regular weight and clear readability.

Headlines should feel compressed and assertive, especially at `headline-display` and `headline-xl`, where negative letter-spacing is a defining feature. Body copy stays open and measured, with `body-lg` used for the intro paragraph treatment seen in the hero. Labels and utility text can shift into mono styling with `label-md` and `label-sm` for a more technical, curated feel. Uppercase styling and wide tracking are common for small metadata such as location, role, and navigation items.

## Layout
The layout is a wide, fixed-max-width editorial composition with generous negative space. Content sits in a strong left/right split: type-led messaging on the left and portrait imagery on the right, with generous horizontal breathing room between them. Spacing follows a loose but deliberate rhythm based on `xs`, `sm`, `md`, `lg`, and `xl`, where small metadata gets tight spacing and hero sections rely on much larger gaps.

Section padding should feel generous and uncluttered, with large vertical separation between the header and hero content. Cards and inset modules use modest internal padding rather than dense grids, and the page favors a spacious single-screen presentation over compact stacking. Use alignment carefully: the system works best when elements snap to a clear editorial baseline and avoid crowded clustering.

## Elevation & Depth
The interface is intentionally flat and tonal rather than shadow-heavy. Depth is created primarily through contrast, scale, and layered color differences instead of pronounced elevation. Where separation is needed, use the `surface` tone, soft borders, and minimal inset structure rather than large drop shadows.

Photography and oversized type provide most of the perceived depth. Fine borders in `tertiary` help define boundaries without overpowering the background. If shadows are used at all, they should remain extremely subtle and secondary to the strong typographic hierarchy.

## Shapes
The shape language is restrained and mostly rounded, with a friendly but disciplined feel. Interactive pills and buttons use full rounding (`rounded.full`) to soften the otherwise sharp editorial composition. Cards use `rounded.lg` for a modest 16px corner radius, which keeps surfaces calm and modern without looking playful.

Avoid overly ornamental curves. The brand feels best when the primary geometry is simple, clean, and slightly softened rather than fully whimsical.

## Components
Buttons should be compact, pill-shaped, and text-forward. Use `button-primary` for the main call to action: a filled dark charcoal button with ivory text, 8px vertical and 16px horizontal padding, and a 40px height. `button-secondary` should be transparent with a light border and the same pill shape, used for lower-emphasis actions. `button-link` is reserved for inline navigation or editorial links; it should be unboxed, crimson, and underlined.

Cards should use the `card` style: warm surface background, subtle border, 16px rounding, and 20px padding. Keep card content sparse and elegant; the design does not support dense, grid-heavy cards well. Inputs should mirror button geometry with pill rounding and a quiet, bordered appearance, so forms feel consistent with the rest of the system.

Navigation and small utility items should be set in wide-tracked uppercase or uppercase-like labels, often at `label-md` or `label-sm`. Links can use the crimson accent with an underline to preserve the site’s editorial tone. Any small icon rows, metadata strips, or brand lists should remain minimal and evenly spaced, with enough whitespace to look curated rather than crowded.

## Do's and Don'ts
- Do keep layouts spacious and editorial, with large margins and generous whitespace.
- Do use Jost for dramatic headlines and Switzer for all practical reading and UI text.
- Do reserve the crimson primary color for emphasis, active states, and links.
- Do prefer pill buttons and soft rounded cards over sharp rectangular controls.
- Don't introduce heavy shadows or glossy effects; the system is mostly flat.
- Don't crowd multiple accents, borders, or decorative motifs into the same area.
- Don't use pure black as the default text color when the warmer `secondary` tone will do.
- Don't compress hero typography too tightly; the oversized headline needs room to breathe.
