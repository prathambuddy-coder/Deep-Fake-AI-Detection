# Dashboard interface

The Verify view pairs a mint inspection form with a lavender guide to the evidence. An apricot note explains when to register a trusted original. The masthead pairs the page title with a teal and violet fingerprint emblem.

## Layout and navigation

Verify, Network, and About share a sticky top navigation. Below 960 pixels the links and New analysis action move into a keyboard-accessible menu. Hash links support direct entry and browser history. New analysis clears the current selection and focuses the upload control.

The inspection form and evidence notes sit side by side at wide widths and stack in reading order on phones. Network uses lavender for the graph field and labeled markers for the source and recipients. About uses matching surfaces for its explanations of metadata, hashing, and sharing paths.

## Assets and tokens

The served palette, typography, spacing, and focus tokens are in `static/css/tokens.css`. The root `tokens.css` is the portable copy. The graph canvas reads the served tokens. Space Grotesk, Inter, and JetBrains Mono have local fallbacks.

The masthead emblem is `static/img/fingerprint-mark.svg`. Its two halves share a set of ridges, echoing the comparison of file fingerprints. The upload workflow uses the actual selected file for its preview and SHA-256 comparison.

## Verification

Headless Chrome rendered all three views at 320, 375, 414, 768, 1024, and 1440 pixels using local fallback fonts. Browser checks covered file categories, preview, registration, matching fingerprints, starting a new analysis, mobile navigation, and network rendering. Uploads, fingerprints, and reports used temporary storage for these checks.

## Credits

The earlier interface pass used unslop by Damir Sokolovsky (@heydamir), CC BY 4.0. The redesign uses the locally installed Hallmark skill. [Unslop](https://heydamir.design/unslop)
