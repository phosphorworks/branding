<!-- SPDX-FileCopyrightText: 2026 Phosphor Works Team -->
<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Phosphor Branding

This repository holds the canonical brand assets of the Phosphor library suite. These are the cyan, blue, purple and
rose gradient logos of [phosphor-works.org](https://phosphor-works.org), the mascots, the brand palette and the
matugen template.

## Contents

```
svg/                                brand icons, by shape then theme
├── square/                         rounded-square framed icons (the sources)
│   ├── dark/                       tuned for dark surfaces
│   │   ├── phosphor.svg            umbrella brand mark (Φ)
│   │   ├── lambent.svg             Lambent shell
│   │   ├── afterglow.svg           Afterglow terminal
│   │   ├── facet.svg               Facet settings manager
│   │   ├── limn.svg                Limn text editor
│   │   ├── glisten.svg             Glisten screen capture and recorder
│   │   ├── cresset.svg             Cresset file explorer
│   │   ├── illume.svg              Illume image viewer
│   │   ├── lanthorn.svg            Lanthorn greeter
│   │   ├── mullion.svg             Mullion layout editor
│   │   ├── stria.svg               Stria programming language
│   │   ├── plasmazones.svg         PlasmaZones app icon
│   │   ├── plasmazones-editor.svg  PlasmaZones layout editor
│   │   └── plasmazones-settings.svg PlasmaZones settings
│   └── light/                      the same set for light surfaces
├── circle/                         round-framed variants, generated
│   ├── dark/                       one per square/dark icon
│   └── light/                      one per square/light icon
├── mark/                           badge-free marks, no frame
    ├── dark/                       gradient, for dark or transparent backgrounds
    │   ├── phosphor.svg
    │   ├── lambent.svg
    │   ├── afterglow.svg
    │   ├── facet.svg
    │   ├── limn.svg
    │   ├── glisten.svg
    │   ├── cresset.svg
    │   ├── illume.svg
    │   ├── lanthorn.svg
    │   ├── mullion.svg
    │   └── stria.svg
    ├── light/                      deep gradient, for light backgrounds
    └── mono/                       single color via currentColor
├── mascot/                         the mascots, generated (see below)
│   ├── glim.svg                    standalone, transparent background
│   ├── wisp.svg
│   ├── nocti.svg
│   ├── avatar/                     the same inside the gradient ring, for bot avatars
│   └── banner/                     1200 × 480 Discord banners, framed on the right
└── cursor/                         canonical 24 × 24 cursor shapes, generated
    ├── dark/                       35 shapes for the Phosphor cursor theme
    └── light/                      35 shapes for the Phosphor-Light cursor theme

png/
└── mascot/                         the mascots as PNG images
    ├── phee/                       one folder for each mascot
    │   ├── avatar/
    │   │   ├── square/<pose>.png   1024 × 1024 profile pictures
    │   │   └── circle/<pose>.png   the same, cut to a circle on transparency
    │   ├── banner/phee_banner.png  1200 × 480 Discord profile banner
    │   └── emoji/phee_<sign>.png   128 × 128 reaction emojis, for a bot
    ├── aster/                      the same layout
    ├── tavi/
    ├── cande/
    ├── vesper/
    ├── rhea/
    ├── nocti/                      512 × 512 avatars, 1200 × 480 banner and 128 × 128 emojis
    ├── glim/                       512 × 512 avatars and 1200 × 480 banner
    └── wisp/                       512 × 512 avatars and 1200 × 480 banner

scripts/
├── variants.py                     glow fix for the framed icons + circle
│                                   variant generator (see below)
├── check.py                        accessibility, prose and generated SVG check,
│                                   run by CI
├── mascots.py                      generates svg/mascot and drawn mascot PNG avatars and banners
├── cursors.py                      generates svg/cursor and XCursor themes
├── test_cursors.py                 verifies XCursor binaries and aliases
└── build-release.sh                builds the release archive apps pin

cmake/
└── PhosphorBranding.cmake          phosphor_install_brand_icons() and
                                    phosphor_install_brand_cursors(), shipped
                                    in the release archive

palette/                            canonical brand palette
├── phosphor.toml                   static palette in matugen role vocabulary
├── preview.html                    self-contained swatch + role-grid preview
├── preview.css                     shared preview styles
├── preview.dark.css                dark-theme tokens
└── preview.light.css               light-theme tokens

matugen/                            wallpaper-reactive palette template
├── config.example.toml             example matugen config wiring
└── templates/
    └── phosphor-palette.toml       Phosphor-structured palette regenerated
                                    from any wallpaper via Material You
```

All framed icons have the same outer frame:

- A 1024 × 1024 SVG with `viewBox="96 96 832 832"`
- A border with a 4-stop gradient from cyan through blue and purple to rose
- An inner panel with a radial fill, navy (dark) or a pastel with a brand tint (light)
- Three soft accent glows

The inner content makes each icon different:

| Mark | Inner |
| --- | --- |
| `phosphor` | Φ, a stylized flux symbol, the umbrella brand |
| `plasmazones` | Five stroked zones, the core tiling motif |
| `plasmazones-editor` | The zone motif in a canvas mark |
| `plasmazones-settings` | The zone motif in a cog outline |
| `lambent` | A curved L that holds a small flame |
| `afterglow` | A curved dusk horizon and two fading twilight sky bands beneath a four-pointed evening star |
| `facet` | A brilliant-cut gem seen from above, with an octagonal table and eight star facets |
| `limn` | A slanted pen nib, split by its slit and vent, that draws a tapered stroke |
| `glisten` | A lens ring around a record dot, with a four-pointed glint of light on its rim |
| `cresset` | A beacon fire, with a three-tongued flame in a crescent bowl on a tapered pole |
| `illume` | An almond eye of two crescent lids, with a small sun of eight rays as its iris |
| `lanthorn` | A hand lantern with a ring to carry it, a cap and two curved panes, which holds a four-pointed glint of light |
| `mullion` | A round-arch window that a vertical mullion and a crossbar divide into three unequal panes |
| `stria` | Three parallel tapered ribbons that curve into an S |

## Use

To use the assets from another repository, pin a release archive, as
[Releases and installing icons](#releases-and-installing-icons) tells.

To download one file, use `curl` on the raw SVG:

```sh
curl -O https://raw.githubusercontent.com/phosphorworks/branding/main/svg/square/dark/phosphor.svg
curl -O https://raw.githubusercontent.com/phosphorworks/branding/main/svg/circle/dark/phosphor.svg
```

## Mascots

The project has two kinds of mascots. The drawn mascots are SVG files that a script makes. The illustrated mascots
are PNG images. The project uses the mascots in many places, the Discord bots included.

### Drawn mascots

Each drawn mascot uses the brand palette on a 512 × 512 canvas:

| Mascot | Character |
| --- | --- |
| `glim` | A firefly in flight. Its wing covers have rose edges and are open over its translucent wings. A cyan lantern tail gives it light. |
| `wisp` | A will o the wisp. It is a rose, purple, blue and cyan flame with a white hot core, a curling tail and drifting embers. |
| `nocti` | A bioluminescent jellyfish with the Phosphor mark that glows on the crown of its bell. |

A script calculates the bodies, tentacles, ribbons and rim lights. Thus edit `scripts/mascots.py`, not the SVGs, and
run the script again.

The avatar variants are in the same gradient ring as `svg/circle`. Their framing keeps the face easy to read at the
smallest sizes of Discord after the round crop. `FIT` in the script sets the framing of each avatar. `MARK_SCALE`
makes a standalone drawing smaller when its glow goes past the edge of the canvas.

The banner variants in `svg/mascot/banner/` use a 1200 × 480 canvas for Discord profiles. `BANNER_FIT` places each
mascot on the right side so the bottom-left Discord avatar does not overlap it.

The script also renders each avatar SVG to 512 × 512 square and circle PNGs under `png/mascot/<name>/avatar/` and
each banner SVG to `png/mascot/<name>/banner/<name>_banner.png`. To render a larger avatar on demand, run
`rsvg-convert -w 1024 svg/mascot/avatar/glim.svg -o glim.png`.

### Illustrated mascots

The illustrated mascots are in `png/mascot/<name>/`. No script makes them. They are the sources, so replace a file
to change it.

| Mascot | Character |
| --- | --- |
| `phee` | Phee (Pheobe), the Phosphor mascot girl. She has a messy violet bun with a braided band, the Phosphor mark as a hair clip, violet eyes and headphones around her neck. |
| `aster` | Aster, the Afterglow mascot. She has long, straight violet hair with rose ends, a star clip and long dark gloves. |
| `tavi` | Tavi (Octavia), the Facet mascot. She has a short silver bob with blue and violet ends, a gem clip, glasses and a white coat with crystal panels. |
| `cande` | Cande (Candela), the Lambent mascot. She has wavy violet and rose hair in a low tie, gold earrings and a cream cardigan. |
| `vesper` | Vesper (Vess), the Lanthorn mascot. She has honey-amber hair in a braided crown with violet tips, amber eyes, an indigo capelet and a Lanthorn pendant. |
| `rhea` | Rhea, the Stria mascot. She has midnight-teal hair in a high ponytail with cyan, blue and rose inner streaks, aqua-cyan eyes, a pearl-white asymmetric vest-coat with three gradient seams, a navy mock-neck and Stria S clasps. |
| `nocti` | The jellyfish of the drawn mascots. Its emojis are PNG sources, and `scripts/mascots.py` renders its 512 × 512 PNG avatars and 1200 × 480 PNG banner from SVG. |

`avatar/square/` holds the profile pictures, 1024 × 1024 with no transparency. `avatar/circle/` holds the same
pictures cut to a circle on a transparent background. The name of a file tells the pose, for example
`halo_smirk.png`. A file in `square/` and a file in `circle/` with the same name show the same picture.

`banner/` holds the 1200 × 480 Discord profile banner at `<name>_banner.png` with no transparency. Each banner
places the mascot on the right side so the bottom-left Discord avatar stays clear.

`emoji/` holds the six reaction emojis of a Discord bot, 128 × 128 on a transparent background. Each emoji shows the
face of the mascot and a sign in a white ring at the lower right. The sign holds the meaning at the 22 px of a
reaction. The name of a file is the name of the emoji on Discord, for example `phee_done.png`.

| Emoji | Meaning | Sign |
| --- | --- | --- |
| `<name>_eyes` | seen, on it | two eyes on navy |
| `<name>_done` | done | a check mark on cyan |
| `<name>_thumbsup` | agreed | a thumb up on blue |
| `<name>_no` | cannot | a cross on rose |
| `<name>_working` | working on it | an hourglass on violet |
| `<name>_unclear` | unclear | a question mark on amber |

Discord takes an emoji of 256 KB at most. Each emoji file is less than 33 KB, so you can upload it as it is.

## Cursors

The suite ships two matching XCursor themes: `Phosphor` for dark surfaces and `Phosphor-Light` for light surfaces.
Each theme holds 35 shapes on a 24 × 24 logical grid. Those shapes cover all 34 `wp_cursor_shape_v1` shapes plus
`dnd-ask`, together with 58 unique XCursor aliases.

Each cursor binary contains four nominal sizes: 24, 32, 48 and 64 px. The `progress` and `wait` shapes animate across
12 frames at a 60 ms frame delay.

`svg/cursor/{dark,light}/` holds the canonical 24 × 24 SVGs generated by `scripts/cursors.py`. Edit `scripts/cursors.py`,
never the generated SVGs.

```sh
python3 scripts/cursors.py --svg              # regenerate svg/cursor/{dark,light}
python3 scripts/cursors.py --check            # exit 1 if cursor SVGs are out of date
python3 scripts/cursors.py --build /tmp/out   # build Phosphor and Phosphor-Light XCursor themes
python3 scripts/test_cursors.py               # build and verify both XCursor themes
```

## Releases and installing icons

No app copies icons or adds this repository as a submodule. Apps and the website pin a branding release by version,
URL and SHA-256. Apps install their icons and cursor themes from the archive. The website serves its `svg/` tree and
reads its palette. A tag `vX.Y.Z` publishes `phosphor-branding-X.Y.Z.tar.gz`:

```
phosphor-branding-X.Y.Z/
├── hicolor/scalable/apps/<name>.svg       square/dark, for dark themes
├── hicolor/<N>x<N>/apps/<name>.png        16, 22, 24, 32, 48, 64, 128, 256, 512
├── hicolor-light/...                      the same from square/light
├── cursors/Phosphor/...                   dark XCursor theme (35 shapes, 58 aliases)
├── cursors/Phosphor-Light/...             light XCursor theme (35 shapes, 58 aliases)
├── svg/{square,circle,mark,mascot,cursor}/...  the source SVGs, as in this repo
├── palette/  matugen/templates/
├── cmake/PhosphorBranding.cmake
├── LICENSE  VERSION
```

The archive does not hold `png/`. Take a mascot PNG from this repository.

An app installs each icon under its own app ID. This ID is also its `.desktop` id and its AppStream id:

```cmake
include(${branding_SOURCE_DIR}/cmake/PhosphorBranding.cmake)
phosphor_install_brand_icons(org.phosphor_works.PlasmaZones plasmazones
                             org.phosphor_works.PlasmaZones.Editor plasmazones-editor)
```

To install both XCursor themes (`Phosphor` and `Phosphor-Light`) into the icon theme directory, call
`phosphor_install_brand_cursors()`. Pass theme names as arguments to install only a subset:

```cmake
include(${branding_SOURCE_DIR}/cmake/PhosphorBranding.cmake)
phosphor_install_brand_cursors()
```

`scripts/build-release.sh <version> <out dir>` builds the same archive locally. For a given librsvg, the archive is
reproducible. The script runs `scripts/check.py` first. That check requires each framed icon to have a `<title>` and a
`<desc>` in plain prose, because screen readers announce both.

## Circle variants and the glow fix

`svg/circle/{dark,light}/` holds a round-framed copy of each framed icon, for avatars, Discord and social cards.
The rounded square becomes a circle with the same 36-unit border (outer radius 416, panel radius 380). The artwork
does not change, with one exception. If the artwork has corners outside the circle, add `data-circle-scale` to its
group in the square icon, for example `data-circle-scale="0.86"`. The script then draws the group at that scale in the
circle. These files are generated. To change one, edit the square icon and run the script again.

The accent glows are circles larger than the panel. Browsers and librsvg cut them with a `clipPath`. QtSvg draws
icons for KDE and ignores `clipPath`, so the glows colored the transparent corners outside the frame. Thus the script
stores each glow as its exact intersection with the panel (square or circle). It keeps the source circle in
`data-glow="cx cy r"`. No renderer can then draw a glow outside the panel.

```sh
python3 scripts/variants.py           # fix glows in svg/square, regenerate svg/circle
python3 scripts/variants.py --check   # exit 1 if anything is out of date
```

Run the script after you add or edit a framed icon. A new icon can keep the plain glow `<circle>` elements from the
template. The script converts them.

## Color tokens

| Role | Dark | Light | Notes |
| --- | --- | --- | --- |
| Cyan | `#22D3EE` | `#0EA5E9` | Accent gradient stop 0 |
| Blue | `#3B82F6` | `#3B82F6` | Accent gradient stop 1, primary |
| Purple | `#A855F7` | `#7C3AED` | Accent gradient stop 2 |
| Rose | `#F43F5E` | `#E11D48` | Accent gradient stop 3 |
| Surface | `#0B1730` | `#E8EEFF` | Inner-square fill on the topbar logo |

The full palette and the Material You role map are at
[phosphor-works.org/palette/](https://phosphor-works.org/palette/). That page comes from the canonical
[`palette/phosphor.toml`](palette/phosphor.toml) in this repository.

## Palette

`palette/phosphor.toml` is the canonical static brand palette. It has the seven brand colors (`cyan`, `blue`,
`purple`, `rose`, `navy`, `abyss`, `void`) and the full Material You role map for the dark and light themes. It uses
the role vocabulary of [matugen](https://github.com/InioX/matugen), so apps that already use templates for matugen
output can read it directly.

To use it as a palette that does not change with the wallpaper, download it:

```sh
mkdir -p ~/.config/plasmazones
curl -L \
    https://raw.githubusercontent.com/phosphorworks/branding/main/palette/phosphor.toml \
    -o ~/.config/plasmazones/palette.toml
```

`palette/preview.html` is a self-contained preview of the swatches and the role grid. It opens directly in a browser.
[phosphor-works.org/palette/](https://phosphor-works.org/palette/) loads the same three preview CSS files
(`preview.css`, `preview.dark.css`, `preview.light.css`) at run time.

## Matugen template

`matugen/templates/phosphor-palette.toml` is the variant that changes with the wallpaper. It has the same role
structure as the static palette. The Material You engine of [matugen](https://github.com/InioX/matugen) makes it from
the dominant hues of a wallpaper. To install the template and connect it to matugen with the example config, run
these commands:

```sh
mkdir -p ~/.config/matugen/templates
curl -L \
    https://raw.githubusercontent.com/phosphorworks/branding/main/matugen/templates/phosphor-palette.toml \
    -o ~/.config/matugen/templates/phosphor-palette.toml
cat matugen/config.example.toml >> ~/.config/matugen/config.toml   # merge by hand
matugen image /path/to/wallpaper.png
```

The last command makes `~/.config/plasmazones/palette.toml` again from the wallpaper.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) tells how to propose a change, which licenses apply, and how to sign off your
commits.

## License

The brand assets are licensed under **CC-BY-SA 4.0**. Use them to refer to Phosphor. You can fork them to make a
derivative. If you distribute a changed version, use the same license. The code in the projects that use the assets
(phosphor-web and others) is GPL-3.0-or-later. This license boundary is intentional. It lets the brand assets go into
documentation, blog posts and release announcements without the copyleft. The license text is in `LICENSE`.
