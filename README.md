# murex

[![CI](https://github.com/joce/murex/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/joce/murex/actions/workflows/ci.yml)
[![Coverage](https://codecov.io/gh/joce/murex/graph/badge.svg)](https://codecov.io/gh/joce/murex)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![GitHub License](https://img.shields.io/github/license/joce/murex)](https://github.com/joce/murex/blob/main/LICENSE)

Simulations of artists' media: you describe marks (a path, a tool, a
pressure) and murex works out what the medium does with them. Pencils wear
and crush the tooth of the paper, charcoal leaves dust a stump can drag,
wax resists what goes over it; oil paint is laid, dragged, mixed and lifted
by brushes and knives, and a lamp lights the relief. Colours mix as
pigments do, so blue and yellow give green, not grey.

The murex is the sea snail Tyrian purple was made from: this is where the
media get their colour. Each family of media is a part of it, named after
one of its own:

- [`murex.fusain`](docs/fusain/README.md): dry media on a paper with tooth.
  Graphite and coloured pencils, charcoal, soft, hard and oil pastels,
  pastel pencils, Conté crayons, wax crayons and ballpoint pens; stumps,
  fingers, erasers, a knife, fixative.
- [`murex.huile`](docs/huile/README.md): oil paint on a canvas, a panel or
  glass. Brushes of every shape, painting knives, rags; wet-into-wet mixing,
  glazes over dried layers, impasto lit by a lamp.
- [`murex.aquarelle`](docs/aquarelle/README.md) simulates watercolour,
  gouache, liquid inks, pens and markers. A brush can wash the colour out
  of [a drawing in soluble pencil](docs/aquarelle/README.md#drawing-and-painting-together).
  See the [watercolour study](#watercolour-study) for a painting in progress.

Each gallery caption links to the script that made the picture. In the
Aquarelle gallery, the scripts guide brushes, pens and markers across the
paper. Murex determines where their colour lands and how it spreads. Each
Aquarelle picture is the dry render from a single sheet.

<table>
<tr>
<th colspan="2">Drawn with <code>murex.fusain</code></th>
</tr>
<tr>
<td colspan="2"><img src="examples/fusain/output/lake.png" alt="Morning mist on a mountain lake, in graphite"></td>
</tr>
<tr>
<td colspan="2"><em>Morning mist on a mountain lake, in <a href="examples/fusain/lake.py">graphite</a>.</em></td>
</tr>
<tr>
<td width="50%"><img src="examples/fusain/output/stilllife.png" alt="A still life in blue, black and red ballpoint"></td>
<td width="50%"><img src="examples/fusain/output/farm.png" alt="A farm on a hill in wax crayon"></td>
</tr>
<tr>
<td><em>A still life in <a href="examples/fusain/stilllife.py">three ballpoints</a>. The ink bronzes where it is heavy.</em></td>
<td><em>A farm on a hill in <a href="examples/fusain/farm.py">wax crayon</a>, as naive art has it.</em></td>
</tr>
<tr>
<td><img src="examples/fusain/output/macaw.png" alt="A great green macaw in coloured pencil"></td>
<td><img src="examples/fusain/output/deco.png" alt="An art deco tower in charcoal"></td>
</tr>
<tr>
<td><em>A great green macaw in <a href="examples/fusain/macaw.py">coloured pencil</a>, from a solid model of the bird.</em></td>
<td><em>An imagined art deco tower in <a href="examples/fusain/deco.py">charcoal</a>, seen from the street so that it towers.</em></td>
</tr>
<tr>
<td><img src="examples/fusain/output/broadway.png" alt="Broadway in SoHo in soft pastel"></td>
<td><img src="examples/fusain/output/conte.png" alt="A climber seen from behind, in sanguine, black and white Conté on brown paper"></td>
</tr>
<tr>
<td><em>Broadway in SoHo on an autumn afternoon, in <a href="examples/fusain/broadway.py">soft pastel</a> on toned paper.</em></td>
<td><em>La grimpeuse</em>, aux trois crayons<em>, in sanguine, black and white <a href="examples/fusain/conte.py">Conté</a> on brown rag paper.</em></td>
</tr>
<tr>
<th colspan="2">Painted with <code>murex.huile</code></th>
</tr>
<tr>
<td colspan="2"><img src="examples/huile/output/bruegel_winter.png" alt="A winter village in the manner of Bruegel, in oils"></td>
</tr>
<tr>
<td colspan="2"><em>A <a href="examples/huile/bruegel_winter.py">winter village</a> in the manner of Bruegel, thin paint on an oak panel, each layer left to dry.</em></td>
</tr>
<tr>
<td><img src="examples/huile/output/rembrandt_self_portrait.png" alt="A study after Rembrandt's Self-Portrait of 1659"></td>
<td><img src="examples/huile/output/whistler_rocket.png" alt="After Whistler's Nocturne in Black and Gold: The Falling Rocket"></td>
</tr>
<tr>
<td><em>After Rembrandt's</em> <a href="examples/huile/rembrandt_self_portrait.py">Self-Portrait</a> <em>of 1659, painted from a photograph of it, each stroke following the form.</em></td>
<td><em>After Whistler's</em> <a href="examples/huile/whistler_rocket.py">Falling Rocket</a><em>, with thin washes of night and the sparks spattered on.</em></td>
</tr>
<tr>
<td><img src="examples/huile/output/seurat_grande_jatte.png" alt="After Seurat's Gray Weather, Grande Jatte"></td>
<td><img src="examples/huile/output/kandinsky_glass.png" alt="A reverse glass painting in the manner of Kandinsky"></td>
</tr>
<tr>
<td><em>After Seurat's</em> <a href="examples/huile/seurat_grande_jatte.py">Gray Weather, Grande Jatte</a><em>, stippled with over a hundred thousand dots.</em></td>
<td><em><a href="examples/huile/kandinsky_glass.py">Behind glass</a>, in the manner of Kandinsky's Murnau years. Painted in reverse, seen through the front.</em></td>
</tr>
<tr>
<td colspan="2"><img src="examples/huile/output/towering_peaks.png" alt="After Bob Ross's Towering Peaks"></td>
</tr>
<tr>
<td colspan="2"><em>After Bob Ross's</em> <a href="examples/huile/towering_peaks.py">Towering Peaks</a><em>, painted step by step the way he paints it on the show.</em></td>
</tr>
<tr>
<th colspan="2">Painted and drawn with <code>murex.aquarelle</code></th>
</tr>
<tr>
<td colspan="2"><img src="examples/aquarelle/output/water_based_marker.png" alt="Scarlet macaw in profile with a pale hooked bill and blue and gold wing feathers"></td>
</tr>
<tr>
<td colspan="2"><em><a href="examples/aquarelle/water_based_marker.py">Water-based marker</a> strokes blend on the wet crown. Violet deepens the shadows across dry feathers.</em></td>
</tr>
<tr>
<td><img src="examples/aquarelle/output/sumi.png" alt="A grey heron watches the water beside two seed heads"></td>
<td><img src="examples/aquarelle/output/dye_ink.png" alt="A red and blue fighting fish spreads its long, ruffled fins"></td>
</tr>
<tr>
<td><em><a href="examples/aquarelle/sumi.py">Sumi</a> spreads softly at the shoulder. A drier brush picks out the wing feathers.</em></td>
<td><em><a href="examples/aquarelle/dye_ink.py">Dye ink</a> separates on absorbent paper as blue travels beyond the red.</em></td>
</tr>
<tr>
<td><img src="examples/aquarelle/output/india_ink.png" alt="A steam train crosses a high steel bridge above a river"></td>
<td><img src="examples/aquarelle/output/acrylic_ink.png" alt="Two boats with burnt-orange sails off a sunlit Mediterranean town"></td>
</tr>
<tr>
<td><em><a href="examples/aquarelle/india_ink.py">India ink</a> holds its edge under a pale wash that crosses the bridge and train.</em></td>
<td><em><a href="examples/aquarelle/acrylic_ink.py">Acrylic ink</a> lets the town show through the sails, then hides the water under the dark hulls.</em></td>
</tr>
<tr>
<td><img src="examples/aquarelle/output/brush_pen.png" alt="A tiger with amber eyes, black stripes and a white muzzle"></td>
<td><img src="examples/aquarelle/output/technical_pen.png" alt="A bee approaches a poppy above its curved stem and unopened bud"></td>
</tr>
<tr>
<td><em><a href="examples/aquarelle/brush_pen.py">Brush pen</a> strokes swell into stripes and taper away at the cheeks.</em></td>
<td><em><a href="examples/aquarelle/technical_pen.py">Fineliner and technical pen</a> give the petals a firm outline and fine, closely hatched shadows.</em></td>
</tr>
<tr>
<td><img src="examples/aquarelle/output/fountain_pen.png" alt="Two walkers approach a Tuscan church between tall cypresses"></td>
<td><img src="examples/aquarelle/output/dip_pen.png" alt="A humpback breaches above turquoise waves in front of a red sun"></td>
</tr>
<tr>
<td><em><a href="examples/aquarelle/fountain_pen.py">Fountain pen</a> lines darken as the nib slows at each turn.</em></td>
<td><em><a href="examples/aquarelle/dip_pen.py">Dip pen</a> tines part under pressure. Fine lines along the throat give way to broad strokes on the flippers.</em></td>
</tr>
<tr>
<td><img src="examples/aquarelle/output/gouache.png" alt="A steam ferry crosses a mountain lake at dusk, its lit windows reflected in the water"></td>
<td><img src="examples/aquarelle/output/gel_pen.png" alt="Three luminous jellyfish trailing long filaments through deep blue water"></td>
</tr>
<tr>
<td><em><a href="examples/aquarelle/gouache.py">White gouache</a> breaks into flecks of foam at the bow. Thinner strokes let the blue lake show through the reflections.</em></td>
<td><em><a href="examples/aquarelle/gel_pen.py">Gel pen</a> lines stay bright across the changing blues of the water.</em></td>
</tr>
<tr>
<td colspan="2"><img src="examples/aquarelle/output/alcohol_marker.png" alt="A red number 17 racing coupe with wire wheels and a streak of light on the front wing"></td>
</tr>
<tr>
<td colspan="2"><em><a href="examples/aquarelle/alcohol_marker.py">Alcohol marker</a> colours blend on the bodywork. A clear blender pushes dye aside along the front wing.</em></td>
</tr>
</table>

## Installing

Python 3.11 or newer, with numpy and numba. The release on PyPI (0.2.0)
predates the media and holds the colour science and paths only; until the
next release, install from GitHub:

```bash
pip install "murex[pil] @ git+https://github.com/joce/murex"
```

The `pil` extra brings Pillow for reference images, `Canvas.to_pil()` and
the masks in the watercolour study. The engines are compiled, and the
result is cached. The first stroke of a medium after installing waits
for the compiler (about a minute for huile, a quarter of that for fusain),
once per install and per machine. `import murex` alone loads no medium
and compiles nothing.

## Drawing: `murex.fusain`

```python
from murex.fusain import Sheet, charcoal, papers, pencils, tools

sheet = Sheet(600, 400, paper=papers.CARTRIDGE, seed=1)

# A stroke is a path, a medium and a pressure: a 2B line, firmer as it goes.
sheet.stroke(
    [(40, 60), (200, 30), (360, 70), (560, 40)], pencils.B2, lambda u: 0.2 + 0.7 * u
)

# A tone is shaded in strokes, as a hand lays them; a second layer goes across.
sheet.shade((40, 100, 280, 230), pencils.HB, pressure=0.5)
sheet.shade((40, 100, 280, 230), pencils.HB, pressure=0.5, angle=-40)

# Charcoal leaves dust: a stump drags it out, an eraser lifts a light out of it.
sheet.shade((320, 100, 560, 230), charcoal.VINE, pressure=0.6, width=14)
sheet.smudge([(340, 130), (590, 140)], tools.STUMP, pressure=0.7)
sheet.erase([(330, 200), (550, 190)], tools.KNEADED, pressure=0.7)

# Coloured pencils are waxy and translucent: blue over yellow reads green.
sheet.shade((40, 270, 330, 370), pencils.coloured("#f2c40f"), pressure=0.6)
sheet.shade((230, 270, 560, 370), pencils.coloured("#2456a6"), pressure=0.6)

sheet.save("drawing.png")
```

![What the code above draws](examples/fusain/output/quickstart.png)

Tone depends on the pressure and on how many layers are laid, as on real
paper, and the tooth of the paper shows through. What the sheet holds is
physical: a hard pencil pressed hard crushes the tooth and a stylus indents
a groove, and what is shaded over either skips it; charcoal and pastel lie
as dust a stump drags and an eraser lifts, until fixative sets it; coloured
pencil and crayon leave a film of wax that a blender burnishes, an eraser
slides on and charcoal will not take over (wax resist); ballpoint ink is a
stain in the paper that only a knife scrapes out.

<table>
<tr>
<td width="50%"><img src="examples/fusain/output/pencils.png" alt="Graphite pencils from 4H to 8B"></td>
<td width="50%"><img src="examples/fusain/output/charcoal.png" alt="Charcoal, a stump and erasers"></td>
</tr>
<tr>
<td><em>Graphite from 4H to 8B, layers, a pencil on its side, hatching; below, lines indented with a stylus and tooth crushed by a hard pencil.</em></td>
<td><em>Vine and compressed charcoal and a 4B, each dragged with a stump, rubbed with a finger, and lifted with a kneaded and a vinyl eraser.</em></td>
</tr>
<tr>
<td><img src="examples/fusain/output/colour.png" alt="Coloured pencils and soft pastels"></td>
<td><img src="examples/fusain/output/crayons.png" alt="Wax crayons and oil pastels"></td>
</tr>
<tr>
<td><em>Coloured pencils laid over one another, burnished, scratched with a knife; soft pastels on grey paper, blended with a finger.</em></td>
<td><em>Wax crayons and oil pastels; below, charcoal shaded over lines of crayon, which it skips.</em></td>
</tr>
</table>

The whole of it, medium by medium and tool by tool, is in
[`docs/fusain/README.md`](docs/fusain/README.md); the model behind it in
[`docs/fusain/design.md`](docs/fusain/design.md).

## Painting: `murex.huile`

```python
from murex.huile import Canvas, Paint

canvas = Canvas(600, 400, seed=1)

blue = Paint("#23399b", opacity=0.5)  # a semi-transparent ultramarine
yellow = Paint("#f7c600")  # an opaque cadmium yellow

# A stroke is a spline through your points, a paint and an amount of paint.
canvas.stroke([(60, 140), (250, 100), (540, 170)], paint=blue, amount=12, width=50)

# Crossing it while it is still wet: pressure decides how much they churn together.
canvas.stroke(
    [(200, 30), (230, 200), (190, 370)], paint=yellow, amount=10, width=40, pressure=0.2
)
canvas.stroke(
    [(400, 30), (430, 200), (390, 370)], paint=yellow, amount=10, width=40, pressure=0.9
)

# A stroke with no paint is a clean brush: it drags and blends the wet paint.
canvas.stroke([(80, 300), (560, 300)], width=40, pressure=0.6)

canvas.save("painting.png")
```

![What the code above paints](examples/huile/output/quickstart.png)

Paint has a body and a thickness. A brush holds a load that runs out and
picks up what it crosses; a knife lays a slab whose thickness the pressure
sets; a rag lifts. Wet paint churns into what it crosses, while paint left
to dry (`canvas.dry()`) is glazed over and shows through. Stiff paint holds
the marks of the tool, and the renderer lights them with a lamp of some size:
soft shadows in the grooves, sharp highlights on the wet crests. A
`Reference` image tells a script, at the scale of the brush in hand, what
colour to mix and which way the forms run.

<table>
<tr>
<td width="50%"><img src="examples/huile/output/brush_uses.png" alt="What each brush is for"></td>
<td width="50%"><img src="examples/huile/output/knives.png" alt="Painting knives"></td>
</tr>
<tr>
<td><em>Calligraphy with a flat, filbert leaves, fan grass, deer-foot stippling, a mop blending, knife slabs, rigger branches.</em></td>
<td><em>A palette knife from a light to a hard pressure, knives of every shape, a comb and a scraper through wet paint.</em></td>
</tr>
<tr>
<td><img src="examples/huile/output/impasto.png" alt="Impasto"></td>
<td><img src="examples/huile/output/glazing.png" alt="Glazes over a dried value study"></td>
</tr>
<tr>
<td><em>Impasto: the same colour with more and more paint, an overloaded brush pressed harder, paint thinned and stiffened.</em></td>
<td><em>Transparent glazes over a dried value study, and opaque paints that hide it.</em></td>
</tr>
</table>

Brushes, knives, surfaces, loading a brush with several paints, dabbing and
spatter, and how the engine works are in
[`docs/huile/README.md`](docs/huile/README.md).

## Watercolour study

<!-- cspell:ignore ponte Fondamenta Nuove -->

**Work in progress. We’re not satisfied with this result yet.** Look at
the reflection under the gondola. In John Singer Sargent’s
[*Ponte Panada, Fondamenta Nuove, Venice*](https://www.nga.gov/artworks/184332-ponte-panada-fondamenta-nuove-venice),
some edges break up against the paper and others disappear into the next
wash. In our study the ripples have hard, smooth outlines and the grain
looks much the same across broad areas of colour.

![Study after Sargent in murex.aquarelle, with a gondola passing a stone bridge in Venice](examples/aquarelle/output/ponte_panada.png)

The [script](examples/aquarelle/ponte_panada.py) lays the first washes
through hand-drawn masks, then makes 361 brush passes with curved paths
and varying pressure. It reads no image. We’re keeping the study here so
we can judge future changes to the brushwork and the way paper takes up
paint against the same subject.

## What the media share

Colour is spectral: a colour becomes a smooth reflectance spectrum over 24
bands, and a pigment the Kubelka-Munk absorption and scattering that give
that colour at a normal thickness over white. Mixing adds them by volume, so
mixtures darken and go subtractive as real ones do, and a layer has a
thickness through which what is under it shows.

```python
from murex import Pigment, mix_colors

mix_colors(["#1b3fa0", "#f5d000"])  # '#418340': a green (averaging the RGB gives '#888850', a grey)

blue, white = Pigment("#1b3fa0"), Pigment("#f4f1ea")
Pigment.mix((blue, 1), (white, 3)).hex  # '#75abe0': a tint, not a wash

glaze = Pigment("#8e1b2c", opacity=0.3)  # a transparent crimson
glaze.appearance(thickness=0.25, over="#f2c80f")  # a warm red over yellow (#d43923)
glaze.appearance(thickness=0.25, over="#ffffff")  # a pink over white (#e64382)
```

![Paint mixing against RGB averaging](examples/huile/output/mixing_chart.png)

*In each pair of rows, the top row is mixed as pigments, the bottom one
averaged in RGB.*

The rest of what the media share is there to be used too:

- `murex.spectral`: the conversions between sRGB, spectra and CIELAB, and
  `km_layer`, which works out a batch of Kubelka-Munk layers in compiled
  code, each over one ground or a ground of its own.
- `Bezier`, `CatmullRom`, `Polyline`: stroke paths resampled by arc length,
  and values that vary along a stroke.
- `murex.noise`: textures (paper, weaves, wood grain).
- `Paper` and `murex.papers`: papers, their tooth, colour and what they do
  with water (sizing, the water their fibres hold, the way the fibres run),
  sizes in millimetres; every property a per-pixel map. fusain draws on them.
- `Surface` holds water and pigment on paper and in its fibres. Water
  flows, soaks in and evaporates as time passes (`wait`, `dry`), leaving
  pigment on the sheet.
- `Reference`: a reference image, asked for its colour, value, direction and
  detail at the scale of the tool in hand, and for a stroke path that follows
  its forms.
- `write_png` and `murex.filters`: output and small image filters.

```python
from murex import CatmullRom

path = CatmullRom([(10, 10), (60, 40), (120, 20)])
points, tangents, u, knot = path.sample(0.5)  # every half pixel along it
path.length  # in pixels: about 122.8
```

Fusain and huile check their pictures byte for byte. A change to the shared
calculations that alters a picture is a breaking change, recorded in the
[changelog](CHANGELOG.md).

## The examples

The scripts in [fusain](examples/fusain), [huile](examples/huile) and
[aquarelle](examples/aquarelle) write pictures to the `output/` folder
beside them. Run them from the root of the repository. Some Aquarelle
examples use Pillow for wash masks and stencils. It's included in the
development dependencies.

```bash
python examples/fusain/quickstart.py      # the drawing above
python examples/fusain/lake.py            # the lake: 37,000 strokes, in about three minutes
python examples/huile/quickstart.py       # the painting above
python examples/huile/demo.py             # huile's figures of brushes, knives, surfaces and the rest
python examples/huile/bruegel_winter.py   # the winter village: 21,000 strokes, in about two minutes
uv run python examples/aquarelle/ponte_panada.py  # the watercolour study above
uv run python examples/aquarelle/water_based_marker.py  # the scarlet macaw
```

## What comes next

Fusain and aquarelle now share a `Surface`. A pencil can leave a light
line over dried ink and a knife can scratch through a wash. Oil still
has its own `Canvas`. Bringing it onto the same surface would let a
painter start in charcoal and finish in oil.

## Development

Find current work in [GitHub Issues](https://github.com/joce/murex/issues).
The [issue history](docs/issue-history.md) links earlier IDs to their
GitHub tickets and records work closed before the move.

```bash
git lfs install                # once per machine, before cloning: the images are in Git LFS
uv sync --group dev --frozen   # install the package and the development tools
uv run pytest -n auto          # the tests on every core (the first run compiles the kernels)
uv run pytest tests/fusain     # one medium's tests only
make pre-push                  # lint, types, the tests under coverage, spelling
make tox                       # every Python version and the built wheel, as CI runs them
```

Each medium has its own tools to tell whether a change moved its picture:
`tools/fusain/fingerprint.py` hashes a suite of drawings, and
`tools/huile/bench.py --save DIR` then `--compare DIR` compares sixteen
painted scenes byte for byte. [`AGENTS.md`](AGENTS.md) has the layout of the
package and its conventions.

## License

[MIT](LICENSE)
