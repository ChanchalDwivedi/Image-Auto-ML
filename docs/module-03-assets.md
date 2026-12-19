# Module 03 asset inventory

The owner-supplied source directories were inspected recursively on 19 December 2026. Original files under `Logo/` and `Illustration/` were preserved.

## Brand assets

| Source label | Observed format/dimensions | Application placement |
| --- | --- | --- |
| Standalone symbol | PNG, 1024x1024 | Header/footer symbol, collapsed brand mark |
| Standalone dark | PNG, 1024x1024 | Dark-background brand source |
| Monochrome — Light mode | PNG, 1024x1024 | Light-background/report source |
| Monochrome — Dark mode | PNG, 1024x1024 | Dark-background/report source |
| Favicon | PNG, 1024x1024 | Browser icon source |
| Application icon 192 × 192 | PNG, 1024x1024 despite label | Manifest and Apple icon source |
| Maskable Icon | PNG, 1024x1024 despite label | Maskable PWA source |

The application already contains matching SVG/PNG derivatives under `apps/web/public/brand/`, including favicon, symbol, monochrome, application and maskable variants. The public source set did not contain a labelled horizontal lockup, so four approved SVG lockups were composed from the existing symbol and the requested brand typography:

- `horizontal-light.svg` — light theme, no tagline
- `horizontal-dark.svg` — dark theme, no tagline
- `horizontal-tagline-light.svg` — light theme, tagline
- `horizontal-tagline-dark.svg` — dark theme, tagline

The composed SVGs use transparent root canvases, explicit `Space Grotesk` 700/500 declarations, exact `CLASVIORA AI` spelling and exact `Build Intelligence. Not Code.` tagline. The wordmark and tagline use explicit SVG text fitting so they remain fully visible while the approved font is unavailable. Derived transparent symbol intermediates are `symbol-dark-transparent.png` and `symbol-gradient-transparent.png`; original Logo files were not modified.

Space Grotesk is not installed on the verification machine and no approved local font file/license was supplied. Therefore verified transparent PNG lockups were not generated; the SVG masters retain the explicit font declaration and PNG delivery is deferred until the font is supplied or otherwise approved.

## Illustrations

The supplied illustration directory contains labelled PNG artwork for authentication, processing states, downloads, errors and empty states. The application uses the optimized SVG counterparts already present under `apps/web/public/illustrations/`, with PNG fallbacks retained. The five architecture illustrations are present and mapped as follows:

| Architecture | Public asset |
| --- | --- |
| ResNet50 | `illustrations/Architectures/resnet50.svg` |
| EfficientNetV2-S | `illustrations/Architectures/efficientnetv2-s.svg` |
| MobileNetV3-Large | `illustrations/Architectures/mobilenetv3-large.svg` |
| ConvNeXt-Tiny | `illustrations/Architectures/convnext-tiny.svg` |
| Vision Transformer (ViT-B/16) | `illustrations/Architectures/advanced-visual-understanding.svg` |

Feature and workflow placement reuses AI analysis, dataset preparation, training, evaluation and download illustrations. Decorative illustrations use empty alternative text; content images would need descriptive alt text if their role changes.

## Gaps and verification notes

- No supplied horizontal logo, tagline lockup, social preview image or notification-specific monochrome asset was found; the four SVG lockups above are the completed composed masters.
- The horizontal logo gap is resolved for SVG delivery; PNG delivery remains blocked by the unavailable, unverified Space Grotesk font.
- The supplied technical icon files are 1024x1024 masters despite some filenames naming smaller delivery sizes. Manifest declarations use the approved 192px and maskable entries while retaining the high-resolution source files.
- No video source was supplied. The hero and separate demonstration area remain independent, empty black/reserved frames and make no request when `NEXT_PUBLIC_HERO_VIDEO_URL` and `NEXT_PUBLIC_DEMO_VIDEO_URL` are absent.
- The former public interactive/simulated guest demonstration and its exclusively related validation, form and style code were removed. The two reserved video sections remain.
