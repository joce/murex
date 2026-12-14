"""A copy of John Singer Sargent's "Venice" (ca. 1903, watercolour, The
Metropolitan Museum of Art, 50.130.37), measured against the museum's scan
(``docs/aquarelle/references.md``, 30-sargent-venice-wall-gate-reflections).
Writes ``examples/aquarelle/output/sargent_venice.png`` (or into the folder
given)::

    uv run python examples/aquarelle/sargent_venice.py [FOLDER]

Two walls on a canal, seen square on: one in warm ochre washes with a tall
dark water gate, one in a granulating violet grey with teal shutters, and
the water under them in broad wet washes. It is laid as the scan shows
Sargent laid it, in four sittings, the sheet left to dry after each:

1. the walls' first washes, all wet together, so that each runs into its
   neighbours; the gate's stone jambs, the strip of light at the corner of
   the two houses and a few small lights are left as paper;
2. the quay, the landing and the water, wet together, darker drops laid
   into them;
3. the darks, on dry paper, their own edges hard: the gate, the windows
   and shutters, the door, the lamp;
4. the drawing, with a brush: mouldings, sills, the balustrade, what is
   dark in the water.

Every shape was read off the scan, which is at this sheet's scale (4 px to
a mm), and is given here in its pixels. A wash is not one colour: it is
laid in strokes, tall on the walls and level on the water, and the paint
of each stroke (:data:`PAINTS`) was fitted to the scan's colour there:
from a library of dried swatches of the palette's mixtures, the one
nearest in CIELAB, corrected by what a render missed. Nothing here reads
the scan: its numbers are written in.

The arch and door carry heavier charges of the original mixes (estimates
from reference 30). See ``docs/aquarelle/darks.md`` for the comparison. Sargent's
few opaque lights (gouache) are left out, there being no white paint, and
his brush drew far more than the fifty strokes of the last sitting.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

from murex import Air, Surface, filters, papers
from murex.aquarelle import HeldBrush, brushes, lay_wash, paint
from murex.aquarelle import palette as p

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "output"
#: The sheet, mm (the Met gives 25.1 by 35.1 cm), and its scale: the scan
#: kept in docs/aquarelle/references/photos is at the same 4 px/mm, so a
#: point of it is a point of this sheet.
WIDTH, HEIGHT, PX_PER_MM = 351.0, 252.75, 4
#: A cold-pressed paper of a finer grain than the preset: on the preset's
#: every pale wash mottles at the scale of its tooth (3 mm), whatever the
#: pigment; on this one only the heavy pigments granulate.
PAPER = papers.COLD_PRESSED.with_(grain=0.7, depth=0.8, name="cold-pressed, fine")
AIR = Air(humidity=0.35, temperature=26.0)

#: How far a wash runs into its neighbour, and a stroke of a dark into the
#: next, mm; and a drop into the wash it is laid in.
RUNS, RUNS_DARK, RUNS_DROP = 2.5, 2.5, 1.0
#: How far the strokes of a wash wander from the straight, against a
#: shape's own edge.
WANDERS = 6.0

#: What is left as paper under the first two sittings' washes (scan px, a
#: shape a line): lights in the orange panel, two balusters, lights on the
#: water and on the landing, the lamp, which is glazed later. (The gate's
#: jambs and the strip of light at the corner of the two houses are left by
#: no wash reaching them.)
LEFT = """
524,518 558,516 559,529 525,531
624,521 672,519 673,538 625,540
516,644 554,642 555,660 517,661
1029,586 1042,586 1043,660 1030,660
1136,588 1148,588 1148,652 1137,652
922,718 996,715 997,730 923,733
1008,701 1096,699 1096,708 1009,710
832,753 874,751 875,763 833,765
492,838 524,826 586,824 606,834 556,856 506,860
380,956 418,946 444,962 428,1000 386,998
725,932 749,931 749,941 726,942
1058,866 1088,865 1088,873 1059,874
1121,348 1136,347 1137,365 1122,366
1092,318 1120,308 1156,316 1162,356 1150,394 1112,398 1090,372
"""

#: The washes, in the order they are laid. A line: the sitting, the kind, a
#: name, the depth of its water (mm) and the size of the strokes its colour
#: varies over (scan px, wide by high; -: one colour): tall on the walls,
#: where a wash runs down, level on the water. Then its shape, read off the
#: scan (px). The washes of a sitting are wet together and run into one
#: another where they touch, as the strokes of one wash do; a drop is laid
#: into them, soft; a dark is laid on dry paper, its own edge hard; a glow
#: is laid on dry paper too, its edge soft.
SHAPES = """
0 wash wall_left 0.2 60x120
  0,10 432,6 432,208 402,300 402,333 354,333 350,262 322,205 285,180 245,172
  205,180 172,208 156,262 152,340 120,343 120,700 0,700

0 wash wall_grey 0.2 60x120
  432,6 772,22 772,238 700,246 560,236 520,214 432,208

0 wash wall_cream 0.2 90x80
  432,208 520,214 560,236 700,246 772,238 772,372 408,372 402,333 402,300

0 wash panel 0.2 85x90
  408,372 752,372 752,645 408,645

0 wash panel_low 0.2 115x80
  408,645 752,645 752,724 408,724

0 wash lintel 0.12 -
  152,306 350,314 352,338 152,344

0 wash right_top 0.2 60x120
  772,22 1090,16 1090,170 772,170

0 wash right_streak_top 0.2 60x120
  1090,16 1262,18 1262,170 1090,170

0 wash right_mid 0.2 60x120
  772,170 1090,170 1090,430 772,430

0 wash right_streak 0.2 60x120
  1090,170 1262,170 1262,430 1090,430

0 wash right_low 0.2 60x120
  778,430 1255,430 1255,700 778,700

0 wash right_edge 0.2 60x120
  1262,18 1404,20 1404,560 1262,560

0 wash right_edge_low 0.2 60x120
  1255,560 1404,560 1404,700 1255,700

1 wash quay 0.2 140x70
  0,700 408,700 410,768 0,772

1 wash sill 0.15 -
  410,724 790,724 790,742 410,742

1 wash green 0.2 110x54
  410,742 630,742 630,796 410,796

1 wash band_violet 0.2 140x50
  782,702 915,702 915,802 782,802

1 wash band_brown 0.2 170x50
  915,700 1255,700 1255,802 915,802

1 wash boat 0.2 150x72
  1255,700 1404,700 1404,772 1255,772

1 wash water_far_left 0.2 140x36
  0,772 112,770 112,1011 0,1011

1 wash water_olive 0.2 140x36
  112,772 410,768 410,845 112,848

1 wash water_dark 0.2 140x36
  112,848 410,845 400,1011 112,1011

1 wash water_light_top 0.2 140x36
  630,742 782,742 782,796 630,796

1 wash water_light 0.2 140x36
  410,796 782,796 782,882 410,882

1 wash water_ochre 0.2 140x36
  400,882 792,882 792,1011 400,1011

1 wash water_teal 0.2 140x36
  782,802 922,802 922,906 782,906

1 wash water_brown 0.2 140x36
  922,802 1262,802 1262,892 922,892

1 wash water_grey 0.2 140x36
  792,906 922,906 922,892 1132,892 1132,1011 792,1011

1 wash water_black 0.2 140x36
  1132,892 1262,892 1262,1011 1132,1011

1 wash water_edge 0.2 140x36
  1262,772 1404,772 1404,892 1262,892

1 wash water_pink 0.2 140x36
  1262,892 1404,892 1404,1011 1262,1011

1 drop blue_patch 0.12 -
  125,756 202,756 204,804 125,804

1 drop water_dark_1 0.1 -
  200,862 372,866 376,902 204,900

1 drop water_dark_2 0.1 -
  186,925 366,930 360,1000 190,1000

1 drop olive_dash 0.1 -
  412,800 520,798 590,812 470,842 412,838

2 dark gate_top 0.2 65x130
  158,300 160,262 175,212 207,184 245,176 285,184 320,208 346,262 349,308

2 dark gate_door 0.2 75x115
  152,346 302,345 310,640 300,686 238,682 160,662 152,500

2 dark gate_violet 0.2 55x115
  302,345 352,341 357,560 356,692 300,686 310,640

2 dark window_small 0.15 36x130
  440,224 506,220 512,352 442,350

2 dark hanging 0.12 60x60
  688,262 742,270 748,385 700,392 690,330

2 dark top_thing 0.12 -
  662,8 702,8 704,96 664,98

2 dark pot_teal 0.1 -
  428,8 472,6 474,52 432,50

2 dark pot_brown 0.1 -
  478,12 512,10 510,58 484,54

2 dark shutter_l 0.15 36x150
  783,220 815,196 852,222 854,366 780,366

2 dark shutter_m 0.15 34x160
  985,222 1035,196 1087,222 1085,376 985,376

2 dark window_m 0.1 -
  1010,232 1046,232 1048,356 1010,356

2 dark shutter_r 0.15 36x140
  1276,112 1340,108 1346,250 1274,250

2 dark window_r 0.15 80x70
  1274,404 1352,400 1354,542 1280,546

2 dark planter 0.1 -
  998,470 1082,466 1076,512 1004,512

2 dark door 0.2 52x150
  1150,395 1252,380 1256,692 1150,692

2 glow lamp 0.12 -
  1092,318 1120,308 1156,316 1162,356 1150,394 1112,398 1090,372

2 dark top_ellipse 0.1 -
  980,14 1062,12 1064,36 982,38

2 dark sill_l 0.08 -
  778,374 856,372 858,396 780,398

2 dark sill_m 0.08 -
  976,374 1092,372 1094,392 978,394

2 dark awning 0.08 -
  1100,280 1212,284 1180,300 1110,296
"""

#: The paint of each wash or stroke of a wash (a line: its key, its load,
#: then its mixture, paints of the palette and their parts), fitted to the
#: scan: see the top of this file.
# -- fitted: begin
PAINTS = """
wall_left/0.0 0.177 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
wall_left/1.0 0.124 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
wall_left/2.0 0.135 BURNT_SIENNA 0.5 CERULEAN 0.25 VIRIDIAN 0.25
wall_left/3.0 0.162 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
wall_left/4.0 0.135 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
wall_left/5.0 0.135 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
wall_left/6.0 0.135 BURNT_SIENNA 0.5 VIRIDIAN 0.5
wall_left/0.1 0.148 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
wall_left/1.1 0.103 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
wall_left/2.1 0.162 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_left/3.1 0.194 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
wall_left/4.1 0.162 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
wall_left/5.1 0.212 BURNT_SIENNA 0.5 VIRIDIAN 0.5
wall_left/6.1 0.135 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
wall_left/0.2 0.254 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
wall_left/1.2 0.254 BURNT_SIENNA 0.5 VIRIDIAN 0.5
wall_left/2.2 0.0551 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
wall_left/5.2 0.569 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
wall_left/6.2 0.124 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
wall_left/0.3 0.232 BURNT_SIENNA 0.5 VIRIDIAN 0.5
wall_left/1.3 0.254 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_left/2.3 0.0294 ULTRAMARINE 0.25 CERULEAN 0.75
wall_left/0.4 0.232 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_left/1.4 0.212 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_left/0.5 0.162 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_left/1.5 0.177 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
wall_left/2.5 0.0143 CERULEAN 1
wall_grey/0.0 0.162 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_grey/1.0 0.177 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
wall_grey/2.0 0.162 PHTHALO_BLUE 0.5 QUINACRIDONE 0.25 BURNT_SIENNA 0.25
wall_grey/3.0 0.212 PHTHALO_BLUE 0.25 QUINACRIDONE 0.5 VIRIDIAN 0.25
wall_grey/4.0 0.135 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
wall_grey/5.0 0.148 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
wall_grey/0.1 0.0659 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
wall_grey/1.1 0.162 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_grey/2.1 0.103 PHTHALO_BLUE 0.5 BURNT_SIENNA 0.5
wall_grey/3.1 0.124 ULTRAMARINE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
wall_grey/4.1 0.148 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
wall_grey/5.1 0.148 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
wall_cream/0.0 0.113 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
wall_cream/1.0 0.0551 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
wall_cream/2.0 0.0504 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
wall_cream/3.0 0.162 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
wall_cream/0.1 0.0863 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_cream/1.1 0.0789 BURNT_SIENNA 0.75 VIRIDIAN 0.25
wall_cream/2.1 0.0504 BURNT_SIENNA 0.75 CERULEAN 0.25
wall_cream/3.1 0.148 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
panel/0.0 0.332 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel/1.0 0.212 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel/2.0 0.177 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel/3.0 0.232 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel/0.1 0.277 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel/1.1 0.148 BURNT_SIENNA 0.75 VIRIDIAN 0.25
panel/2.1 0.148 BURNT_SIENNA 0.75 VIRIDIAN 0.25
panel/3.1 0.135 BURNT_SIENNA 1
panel/0.2 0.232 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel/1.2 0.113 BURNT_SIENNA 0.75 VIRIDIAN 0.25
panel/2.2 0.162 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel/3.2 0.212 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
panel_low/0.0 0.113 BURNT_SIENNA 0.75 VIRIDIAN 0.25
panel_low/1.0 0.0659 BURNT_SIENNA 0.75 VIRIDIAN 0.25
panel_low/2.0 0.113 BURNT_SIENNA 0.75 VIRIDIAN 0.25
lintel 0.254 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
right_top/0.0 0.254 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_top/1.0 0.363 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_top/2.0 0.475 PHTHALO_BLUE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_top/3.0 0.332 PHTHALO_GREEN 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_top/4.0 0.332 PHTHALO_GREEN 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
right_streak_top/0.0 0.475 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_streak_top/1.0 0.815 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_streak_top/2.0 0.475 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_mid/0.0 0.212 PHTHALO_BLUE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_mid/1.0 0.435 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_mid/2.0 0.475 PHTHALO_BLUE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_mid/3.0 0.397 PHTHALO_BLUE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_mid/4.0 0.303 ULTRAMARINE 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
right_mid/0.1 0.277 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_mid/1.1 0.332 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_mid/2.1 0.277 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_mid/3.1 0.475 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_mid/4.1 0.363 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_streak/0.0 0.435 PHTHALO_BLUE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_streak/1.0 0.815 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_streak/2.0 0.435 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_streak/0.1 1.4 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.5
right_streak/1.1 0.622 BURNT_SIENNA 0.75 CERULEAN 0.25
right_streak/2.1 0.303 ULTRAMARINE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_low/0.0 0.303 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_low/1.0 0.303 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
right_low/2.0 0.194 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_low/3.0 0.232 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_low/4.0 0.254 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_low/5.0 0.363 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_low/6.0 1.28 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
right_low/7.0 0.232 PHTHALO_BLUE 0.5 QUINACRIDONE 0.25 BURNT_SIENNA 0.25
right_low/0.1 0.363 BURNT_SIENNA 0.5 VIRIDIAN 0.5
right_low/1.1 0.277 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_low/2.1 0.332 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_low/3.1 0.303 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_low/4.1 0.162 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_low/5.1 0.177 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_low/6.1 0.124 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_low/7.1 1.83 PHTHALO_GREEN 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_edge/0.0 0.177 PHTHALO_BLUE 0.5 BURNT_SIENNA 0.5
right_edge/1.0 0.177 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_edge/0.1 0.277 PHTHALO_BLUE 0.5 QUINACRIDONE 0.25 BURNT_SIENNA 0.25
right_edge/1.1 0.212 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
right_edge/0.2 0.332 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
right_edge/1.2 0.254 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_edge/0.3 0.162 PHTHALO_BLUE 0.5 BURNT_SIENNA 0.5
right_edge/1.3 0.148 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
right_edge/0.4 0.148 PHTHALO_BLUE 0.25 QUINACRIDONE 0.5 VIRIDIAN 0.25
right_edge/1.4 0.135 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
right_edge_low/0.0 0.212 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
right_edge_low/1.0 0.194 QUINACRIDONE 0.25 BURNT_SIENNA 0.5 CERULEAN 0.25
quay/0.0 0.162 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
quay/1.0 0.162 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
quay/2.0 0.303 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25
sill 0.046 BURNT_SIENNA 1
green/0.0 1.07 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.25 CADMIUM_YELLOW 0.5
green/1.0 0.303 ULTRAMARINE 0.25 QUINACRIDONE 0.5 CADMIUM_YELLOW 0.25
band_violet/0.0 1.83 QUINACRIDONE 0.25 BURNT_SIENNA 0.75
band_violet/0.1 0.52 PHTHALO_BLUE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
band_brown/0.0 0.397 BURNT_SIENNA 0.75 CERULEAN 0.25
band_brown/1.0 0.745 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25 VIRIDIAN 0.25
band_brown/0.1 1.28 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25 VIRIDIAN 0.25
band_brown/1.1 1.17 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25 VIRIDIAN 0.25
boat/0.0 0.277 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
water_far_left/0.0 0.303 PHTHALO_BLUE 0.5 BURNT_SIENNA 0.5
water_far_left/0.1 0.363 PHTHALO_GREEN 0.5 BURNT_SIENNA 0.5
water_far_left/0.2 0.277 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_far_left/0.3 0.212 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
water_far_left/0.4 0.177 BURNT_SIENNA 0.75 CERULEAN 0.25
water_far_left/0.5 0.0944 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_far_left/0.6 0.113 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
water_olive/0.0 2 BURNT_SIENNA 0.25 CADMIUM_YELLOW 0.75
water_olive/1.0 2 QUINACRIDONE 0.75 BURNT_SIENNA 0.25
water_olive/0.1 1.28 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
water_olive/1.1 1.07 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25 VIRIDIAN 0.25
water_dark/0.0 0.277 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 CERULEAN 0.25
water_dark/1.0 0.135 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
water_dark/0.1 0.569 PHTHALO_BLUE 0.25 QUINACRIDONE 0.5 VIRIDIAN 0.25
water_dark/1.1 0.254 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.5 CERULEAN 0.25
water_dark/0.2 0.363 ULTRAMARINE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
water_dark/1.2 0.363 PHTHALO_GREEN 0.5 BURNT_SIENNA 0.5
water_dark/0.3 0.177 ULTRAMARINE 0.25 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5
water_dark/1.3 0.103 PHTHALO_BLUE 0.25 QUINACRIDONE 0.5 VIRIDIAN 0.25
water_dark/0.4 0.254 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 CERULEAN 0.5
water_dark/1.4 0.332 PHTHALO_GREEN 0.25 QUINACRIDONE 0.5 VIRIDIAN 0.25
water_light_top/0.0 0.397 PHTHALO_BLUE 0.25 QUINACRIDONE 0.5 CADMIUM_YELLOW 0.25
water_light_top/0.1 0.622 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
water_light/0.0 0.0385 QUINACRIDONE 0.5 BURNT_SIENNA 0.5
water_light/1.0 0.0659 PHTHALO_BLUE 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
water_light/2.0 0.435 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
water_light/0.1 0.0603 ULTRAMARINE 0.25 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5
water_light/1.1 0.135 BURNT_SIENNA 0.5 CERULEAN 0.25 VIRIDIAN 0.25
water_light/2.1 0.303 BURNT_SIENNA 0.5 CERULEAN 0.25 VIRIDIAN 0.25
water_ochre/0.0 0.212 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
water_ochre/1.0 0.162 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
water_ochre/2.0 0.232 PHTHALO_GREEN 0.5 BURNT_SIENNA 0.5
water_ochre/0.1 0.332 QUINACRIDONE 0.75 CADMIUM_YELLOW 0.25
water_ochre/1.1 0.162 BURNT_SIENNA 0.75 CERULEAN 0.25
water_ochre/2.1 0.148 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_ochre/0.2 0.232 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
water_ochre/1.2 0.162 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.75
water_ochre/2.2 0.135 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_ochre/0.3 0.148 QUINACRIDONE 0.25 BURNT_SIENNA 0.5 CERULEAN 0.25
water_ochre/1.3 0.135 PHTHALO_BLUE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
water_ochre/2.3 0.135 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_teal/0.0 0.363 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
water_teal/0.1 0.363 ULTRAMARINE 0.5 BURNT_SIENNA 0.5
water_teal/0.2 0.435 ULTRAMARINE 0.333 BURNT_SIENNA 0.333 VIRIDIAN 0.333
water_brown/0.0 0.475 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_brown/1.0 0.681 BURNT_SIENNA 0.5 VIRIDIAN 0.5
water_brown/0.1 0.332 BURNT_SIENNA 0.5 VIRIDIAN 0.5
water_brown/1.1 0.52 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
water_grey/0.0 0.332 PHTHALO_BLUE 0.333 BURNT_SIENNA 0.333 VIRIDIAN 0.333
water_grey/1.0 0.277 ULTRAMARINE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
water_grey/0.1 0.212 PHTHALO_BLUE 0.5 BURNT_SIENNA 0.5
water_grey/1.1 0.232 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
water_grey/0.2 0.212 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_grey/1.2 0.148 ULTRAMARINE 0.25 BURNT_SIENNA 0.75
water_black/0.0 0.435 ULTRAMARINE 0.25 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.5
water_black/0.1 0.815 PHTHALO_GREEN 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
water_black/0.2 0.975 PHTHALO_GREEN 0.333 BURNT_SIENNA 0.333 VIRIDIAN 0.333
water_edge/0.0 2 PHTHALO_BLUE 0.25 QUINACRIDONE 0.5 CADMIUM_YELLOW 0.25
water_edge/0.1 0.975 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.5 CERULEAN 0.25
water_edge/0.2 0.622 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.5 CERULEAN 0.25
water_pink/0.0 0.277 ULTRAMARINE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
water_pink/0.1 0.194 ULTRAMARINE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
water_pink/0.2 0.254 ULTRAMARINE 0.333 QUINACRIDONE 0.333 BURNT_SIENNA 0.333
blue_patch 0.975 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
water_dark_1 2 BURNT_SIENNA 0.25 CADMIUM_YELLOW 0.25 VIRIDIAN 0.5
water_dark_2 0.815 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 CERULEAN 0.25
olive_dash 0.397 BURNT_SIENNA 0.5 CERULEAN 0.25 VIRIDIAN 0.25
gate_top/0.0 6 PHTHALO_GREEN 0.5 QUINACRIDONE 0.5
gate_top/1.0 4 QUINACRIDONE 0.75 BURNT_SIENNA 0.25
gate_top/2.0 2 PHTHALO_GREEN 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
gate_door/0.0 6 PHTHALO_GREEN 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
gate_door/1.0 2.25 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CADMIUM_YELLOW 0.333
gate_door/0.1 6 PHTHALO_GREEN 0.5 QUINACRIDONE 0.5
gate_door/1.1 5 PHTHALO_GREEN 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
gate_door/0.2 4 PHTHALO_GREEN 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
gate_door/1.2 3.5 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.75
gate_violet/0.0 0.435 ULTRAMARINE 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
gate_violet/0.1 0.475 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CERULEAN 0.333
gate_violet/0.2 1.07 BURNT_SIENNA 0.5 VIRIDIAN 0.5
window_small/0.0 1.53 QUINACRIDONE 0.333 BURNT_SIENNA 0.333 CADMIUM_YELLOW 0.333
window_small/1.0 2 BURNT_SIENNA 0.75 CADMIUM_YELLOW 0.25
hanging/0.0 0.277 BURNT_SIENNA 0.75 VIRIDIAN 0.25
hanging/0.1 0.435 PHTHALO_BLUE 0.25 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25
top_thing 0.194 BURNT_SIENNA 0.5 VIRIDIAN 0.5
pot_teal 0.212 ULTRAMARINE 0.25 QUINACRIDONE 0.5 CADMIUM_YELLOW 0.25
pot_brown 0.891 BURNT_SIENNA 0.75 CERULEAN 0.25
shutter_l/0.0 0.622 ULTRAMARINE 0.25 BURNT_SIENNA 0.25 VIRIDIAN 0.5
shutter_l/1.0 0.435 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 VIRIDIAN 0.333
shutter_m/0.0 0.397 BURNT_SIENNA 0.25 CERULEAN 0.75
shutter_m/1.0 0.745 BURNT_SIENNA 0.5 VIRIDIAN 0.5
shutter_m/2.0 0.52 QUINACRIDONE 0.25 BURNT_SIENNA 0.25 CERULEAN 0.5
window_m 2 PHTHALO_GREEN 0.25 QUINACRIDONE 0.75
shutter_r/0.0 0.622 PHTHALO_GREEN 0.333 QUINACRIDONE 0.333 VIRIDIAN 0.333
shutter_r/1.0 0.435 QUINACRIDONE 0.25 CERULEAN 0.25 VIRIDIAN 0.5
window_r/0.0 0.975 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25 VIRIDIAN 0.25
window_r/0.1 0.277 PHTHALO_BLUE 0.25 PHTHALO_GREEN 0.25 BURNT_SIENNA 0.5
planter 2 QUINACRIDONE 0.75 BURNT_SIENNA 0.25
door/0.0 2 QUINACRIDONE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
door/1.0 0.52 ULTRAMARINE 0.25 QUINACRIDONE 0.5 BURNT_SIENNA 0.25
door/0.1 2 QUINACRIDONE 0.5 BURNT_SIENNA 0.25 VIRIDIAN 0.25
door/1.1 2 QUINACRIDONE 0.25 BURNT_SIENNA 0.5 VIRIDIAN 0.25
lamp 0.363 QUINACRIDONE 0.25 BURNT_SIENNA 0.5 CADMIUM_YELLOW 0.25
top_ellipse 1.53 QUINACRIDONE 0.5 CADMIUM_YELLOW 0.5
sill_l 0.475 ULTRAMARINE 0.25 QUINACRIDONE 0.25 BURNT_SIENNA 0.5
sill_m 0.52 BURNT_SIENNA 0.75 CADMIUM_YELLOW 0.25
awning 0.303 BURNT_SIENNA 0.75 VIRIDIAN 0.25
"""
# -- fitted: end

#: The paints of the drawing: an ochre for the mouldings, rust, a dark
#: brown, a violet for the shadowed wall, an olive, rose, teal, a blue-black
#: and ultramarine.
MIXES = {
    "OCHRE": [(p.BURNT_SIENNA, 0.75), (p.ULTRAMARINE, 0.25)],
    "RUST": p.BURNT_SIENNA,
    "UMBER": [(p.BURNT_SIENNA, 0.7), (p.ULTRAMARINE, 0.3)],
    "VIOLET": [(p.ULTRAMARINE, 0.5), (p.QUINACRIDONE, 0.25), (p.BURNT_SIENNA, 0.25)],
    "OLIVE": [(p.BURNT_SIENNA, 0.5), (p.VIRIDIAN, 0.25), (p.CADMIUM_YELLOW, 0.25)],
    "ROSE": [(p.QUINACRIDONE, 0.6), (p.BURNT_SIENNA, 0.4)],
    "TEAL": [(p.VIRIDIAN, 0.5), (p.ULTRAMARINE, 0.25), (p.CERULEAN, 0.25)],
    "INK": [(p.ULTRAMARINE, 0.5), (p.BURNT_SIENNA, 0.3), (p.PHTHALO_BLUE, 0.2)],
    "BLUE": p.ULTRAMARINE,
}
#: The drawing, laid last with a brush on dry paper. A line: the brush, the
#: paint, its load, how hard it is pressed along the stroke; then the
#: stroke's way (scan px). In order: the mouldings over the gate and the
#: wall's stains; the shadowed wall's sills, balustrade and darks; the
#: landing and the boat by it; what is dark in the water, drawn level.
STROKES = """
mid OCHRE 0.45 0.7,0.5,0.3 | 216,92 214,40 218,16
mid OCHRE 0.45 0.7,0.5,0.3 | 238,92 240,44 236,12
mid OCHRE 0.5 0.4,0.9,0.4 | 288,118 310,132 326,146
mid OLIVE 0.25 0.3,0.6,0.6,0.3 | 352,152 372,210 378,270 374,326
mid OCHRE 0.25 0.3,0.6,0.6,0.3 | 196,150 160,196 140,262 136,326
big OCHRE 0.18 0.5,0.8,0.5 | 108,70 112,200 104,330
big OCHRE 0.16 0.5,0.8,0.5 | 40,300 56,420 50,560
small RUST 1.1 0.4,0.8,0.4 | 32,650 62,656 92,650
small RUST 1.1 0.6,0.7,0.3 | 64,630 66,660 60,680
small RUST 1 0.5,0.9,0.5 | 102,612 114,624 124,628
small RUST 0.8 0.5,0.8 | 398,366 430,372
mid OCHRE 0.4 0.3,0.6,0.2 | 412,392 416,470 410,540
small ROSE 0.25 0.3,0.7,0.3 | 530,304 600,308
small ROSE 0.25 0.3,0.7,0.3 | 606,326 700,332
small RUST 0.5 0.4,0.7,0.3 | 432,660 470,662
small RUST 0.6 0.3,0.7,0.3 | 424,705 470,708 500,704
small RUST 0.5 0.3,0.7,0.3 | 600,702 650,706
small UMBER 1.6 0.5,0.9,0.5 | 782,384 820,388 856,384
small UMBER 1.6 0.5,0.9,0.5 | 980,384 1040,382 1092,380
small UMBER 1.2 0.5,0.9,0.3 | 1104,288 1160,292 1208,286
rigger OLIVE 0.9 0.8 | 962,592 1000,586 1030,590
rigger OLIVE 0.9 0.8 | 1052,584 1090,588 1104,584
rigger OLIVE 0.8 0.3,0.9,0.3 | 984,604 982,660
rigger OLIVE 0.8 0.3,0.9,0.3 | 1010,602 1008,652
rigger OLIVE 0.8 0.3,0.9,0.3 | 1066,600 1065,656
rigger OLIVE 0.8 0.3,0.9,0.3 | 1086,598 1088,660
rigger OLIVE 0.8 0.3,0.9,0.3 | 1106,600 1104,650
mid VIOLET 0.7 0.5,0.7,0.6 | 1100,560 1104,620 1098,690
mid UMBER 1.5 0.4,0.9,0.4 | 790,716 850,722 905,714
mid INK 1.2 0.5,0.9,0.5 | 800,770 860,776 912,768
small INK 1.4 0.5,0.6,0.4 | 1158,718 1210,720 1262,718
rigger INK 1.4 0.9 | 1236,728 1237,750
rigger INK 1.4 0.9 | 1272,732 1273,752
small UMBER 0.8 0.3,0.6,0.3 | 1150,762 1250,766 1330,760
mid INK 1.2 0.6,0.9,0.5 | 132,778 166,782 198,776
mid UMBER 1.2 0.4,0.8,0.3 | 210,812 300,806 400,800
small UMBER 1.4 0.3,0.7,0.3 | 240,790 330,786 384,790
mid OLIVE 0.8 0.8,0.6,0.1 | 416,818 470,824 560,808
small TEAL 0.5 0.2,0.5,0.2 | 520,806 640,810 770,804
mid INK 0.9 0.5,0.9,0.5 | 214,880 290,886 366,882
mid INK 0.9 0.5,0.9,0.5 | 200,960 280,970 350,962
small BLUE 1.2 0.5,0.8,0.4 | 116,884 140,888 164,884
small UMBER 0.9 0.4,0.7,0.3 | 420,890 450,892 480,888
small UMBER 0.7 0.3,0.6,0.3 | 800,886 850,890 900,884
mid TEAL 0.6 0.5,0.8,0.4 | 790,850 840,856 896,848
mid INK 1 0.5,0.9,0.5 | 1140,930 1190,940 1250,932
mid INK 0.9 0.5,0.9,0.5 | 1150,980 1200,986 1246,980
small ROSE 0.45 0.3,0.6,0.4 | 1156,908 1280,912 1400,906
small ROSE 0.45 0.3,0.6,0.4 | 1220,952 1310,958 1400,950
small OLIVE 0.6 0.3,0.6,0.3 | 930,838 1040,842 1150,834
"""


def points(text: str) -> list:
    """``"x,y x,y ..."`` as points."""
    return [tuple(float(v) for v in q.split(",")) for q in text.split()]


def shapes() -> list:
    """:data:`SHAPES` read: (sitting, kind, name, shape, depth, stroke)."""
    out = []
    for block in SHAPES.strip().split("\n\n"):
        head, *rest = block.strip().splitlines()
        when, kind, name, depth, size = head.split()
        wide, _, high = size.partition("x")
        size = None if size == "-" else (float(wide), float(high))
        out.append((int(when), kind, name, points(" ".join(rest)), float(depth), size))
    return out


def paints() -> dict:
    """:data:`PAINTS` read: for each piece, its mixture and its load."""
    out = {}
    for line in PAINTS.strip().splitlines():
        key, load, *mix = line.split()
        mixture = [
            (getattr(p, n), float(w)) for n, w in zip(mix[::2], mix[1::2], strict=True)
        ]
        out[key] = (mixture, float(load))
    return out


def pieces() -> list:
    """Every wash as it is laid: (sitting, kind, key, shape, stroke or
    None, depth), the stroke a box in scan px. A shape whose colour varies
    is cut into strokes of about its size, evenly over the shape's own
    box."""
    out = []
    for when, kind, name, shape, depth, size in shapes():
        if size is None:
            out.append((when, kind, name, shape, None, depth))
            continue
        xs, ys = [q[0] for q in shape], [q[1] for q in shape]
        x0, y0, wide, high = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
        nx, ny = max(round(wide / size[0]), 1), max(round(high / size[1]), 1)
        for j in range(ny):
            for i in range(nx):
                a, b, c, d = (
                    x0 + wide * i / nx,
                    y0 + high * j / ny,
                    wide / nx,
                    high / ny,
                )
                box = [(a, b), (a + c, b), (a + c, b + d), (a, b + d)]
                out.append((when, kind, f"{name}/{i}.{j}", shape, box, depth))
    return out


def drawn(shape, wander: float = 1.0, every: float = 12.0) -> np.ndarray:
    """A shape read off the scan (px) as a hand draws it: its sides cut
    every ``every`` px and bent by a slow wander of the hand (``wander``
    times 1.5 px or so), which is the same for every shape, so that two
    shapes that share a side still do."""
    pts = np.asarray(shape, dtype=float)
    out = []
    for a, b in zip(pts, np.roll(pts, -1, axis=0), strict=True):
        n = max(int(np.hypot(*(b - a)) / every), 1)
        out.extend(a + (b - a) * k / n for k in range(n))
    out = np.array(out)
    x, y = out[:, 0], out[:, 1]
    k = 1.0 / wander**0.5
    dx = np.sin(0.031 * k * y + 1.3 * wander) + 0.6 * np.sin(
        0.011 * x + 0.047 * k * y + 2.1
    )
    dy = np.sin(0.029 * k * x + 0.4 * wander) + 0.6 * np.sin(
        0.043 * k * x - 0.013 * y + 5.0
    )
    return out + wander * np.stack([dx, dy], axis=1)


def under(surface, polygon):
    """The share of each pixel inside ``polygon`` (px of the sheet): the
    rows and columns it covers, and the shares there."""
    pts = np.asarray(polygon, dtype=float)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    x0, y0 = (max(int(v), 0) for v in np.floor(lo))
    x1, y1 = min(int(hi[0]) + 2, surface.width), min(int(hi[1]) + 2, surface.height)
    if x1 <= x0 or y1 <= y0:
        return (slice(0, 0), slice(0, 0)), np.zeros((0, 0))
    rows, cols = np.mgrid[y0:y1, x0:x1]
    share = np.zeros(rows.shape)
    for oy in (0.25, 0.75):
        for ox in (0.25, 0.75):
            x, y = cols + ox, rows + oy
            within = np.zeros(rows.shape, dtype=bool)
            for (ax, ay), (bx, by) in zip(pts, np.roll(pts, -1, axis=0), strict=True):
                if ay != by:
                    crosses = (ay <= y) != (by <= y)
                    within ^= crosses & (x < ax + (y - ay) * (bx - ax) / (by - ay))
            share += within
    return (slice(y0, y1), slice(x0, x1)), share / 4.0


def whole(surface, shape, box=None) -> np.ndarray:
    """The share of each pixel of the sheet inside ``shape`` as a hand
    draws it, and inside the stroke ``box`` if given."""
    out = np.zeros((surface.height, surface.width))
    where, share = under(surface, drawn(shape))
    out[where] = share
    if box is not None:
        where, share = under(surface, drawn(box, WANDERS))
        cut = np.zeros_like(out)
        cut[where] = share
        out *= cut
    return out


def soft(share: np.ndarray, mm: float) -> np.ndarray:
    """A shape with its edge faded out over ``mm`` or so each way."""
    r = max(int(mm * PX_PER_MM), 1)
    return np.clip(filters.box_blur(filters.box_blur(share, r), r), 0.0, 1.0)


def run(surface, shape, box, mm: float):
    """A stroke of a wash (``shape`` within ``box``), run ``mm`` into what
    lies about it: the rows and columns it reaches, and its share there
    (:func:`whole` then :func:`soft`, over no more of the sheet than
    need be)."""
    reach = 2 * max(int(mm * PX_PER_MM), 1) + 2
    hull = np.asarray(
        drawn(shape if box is None else box, 1.0 if box is None else WANDERS)
    )
    x0, y0 = (max(int(v) - reach, 0) for v in hull.min(axis=0))
    x1 = min(int(hull[:, 0].max()) + reach + 2, surface.width)
    y1 = min(int(hull[:, 1].max()) + reach + 2, surface.height)
    part = (slice(y0, y1), slice(x0, x1))
    return part, soft(whole(surface, shape, box)[part], mm)


def left(surface) -> np.ndarray:
    """The share of each pixel a wash of the first two sittings may be laid
    on: none of what is left as paper (:data:`LEFT`)."""
    spare = np.ones((surface.height, surface.width))
    for line in LEFT.strip().splitlines():
        spare *= 1.0 - whole(surface, points(line))
    return spare


def lay(surface, mixes: dict, key: str, depth: float, where: np.ndarray) -> None:
    """Lay the wash ``key`` with its fitted paint, over ``where``."""
    if key in mixes and where.any():
        mixture, load = mixes[key]
        lay_wash(surface, mixture, depth, load, where)


def together(surface, mixes: dict, group, runs: float, spare=None) -> None:
    """Lay washes that are wet together (pieces: key, shape, box, depth):
    each runs ``runs`` mm into its neighbours, and all of them end, hard,
    where the last of them ends."""
    runs_ = [run(surface, shape, box, runs) for _, shape, box, _ in group]
    total = np.zeros((surface.height, surface.width))
    for part, share in runs_:
        total[part] += share
    edge = np.zeros_like(total)
    for shape in {id(g[1]): g[1] for g in group}.values():
        np.maximum(edge, whole(surface, shape), out=edge)
    # (a hair of paper between two shapes that share a side is closed)
    edge = np.maximum(edge, np.clip(3.0 * filters.box_blur(edge, 1) - 1.2, 0.0, 1.0))
    if spare is not None:
        edge = edge * spare
    for (key, _, _, depth), (part, share) in zip(group, runs_, strict=True):
        where = np.zeros_like(total)
        where[part] = edge[part] * share / np.maximum(total[part], 1e-6)
        lay(surface, mixes, key, depth, where)


def sitting(surface, which: int) -> None:
    """Lay the washes of a sitting (:func:`pieces`)."""
    mine = [q for q in pieces() if q[0] == which]
    mixes = paints()
    spare = left(surface) if which < 2 else 1.0
    washes = [q[2:] for q in mine if q[1] == "wash"]
    if washes:
        together(surface, mixes, washes, RUNS, spare)
    for _, kind, key, shape, _, depth in mine:
        if kind in ("drop", "glow"):
            where = soft(whole(surface, shape), RUNS_DROP if kind == "drop" else RUNS)
            lay(surface, mixes, key, depth, where * spare)
    for name in dict.fromkeys(q[2].split("/")[0] for q in mine if q[1] == "dark"):
        group = [q[2:] for q in mine if q[2].split("/")[0] == name]
        together(surface, mixes, group, RUNS_DARK)


def walls(surface) -> None:
    sitting(surface, 0)


def water(surface) -> None:
    sitting(surface, 1)


def darks(surface) -> None:
    sitting(surface, 2)


def curve(way: list, n: int = 16) -> list[tuple[float, float]]:
    """A stroke's way through its points (scan px) as a hand draws it, in
    mm: a Bezier curve, the points between its ends pulling it."""
    pts = np.asarray(way, dtype=float) / PX_PER_MM
    t = np.linspace(0.0, 1.0, n)[:, None, None]
    level = np.broadcast_to(pts, (n, *pts.shape))
    while level.shape[1] > 1:
        level = level[:, :-1] * (1.0 - t) + level[:, 1:] * t
    return [(float(x), float(y)) for x, y in level[:, 0]]


def drawing(surface) -> None:
    """The drawing (:data:`STROKES`), each stroke with its brush, cut in
    steps of a sixth of the brush's mark (2 px at least)."""
    held = {
        "big": HeldBrush(brushes.ROUND_12, seed=3),
        "mid": HeldBrush(brushes.ROUND_8, seed=4),
        "small": HeldBrush(brushes.ROUND_4, seed=5),
        "rigger": HeldBrush(brushes.RIGGER, seed=6),
    }
    for line in STROKES.strip().splitlines():
        head, _, way = line.partition("|")
        brush, mix, load, pressure = head.split()
        pressure = [float(v) for v in pressure.split(",")]
        held[brush].dip(MIXES[mix], float(load))
        mark = held[brush].brush.mark(max(pressure)) * PX_PER_MM
        step = min(max(mark / 6.0, 2.0), 12.0)
        paint(surface, held[brush], curve(points(way)), pressure, 90.0, 0.3, step)


#: The sittings: what is laid in each, the sheet left to dry after it.
SITTINGS = (walls, water, darks, drawing)


def main() -> None:
    began = time.perf_counter()
    surface = Surface(
        int(WIDTH * PX_PER_MM),
        int(HEIGHT * PX_PER_MM),
        paper=PAPER,
        px_per_mm=PX_PER_MM,
        seed=11,
        air=AIR,
    )
    for part in SITTINGS:
        part(surface)
        surface.dry()
        print(f"{part.__name__}: {time.perf_counter() - began:.0f} s", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    surface.save(str(OUT / "sargent_venice.png"))
    print(f"wrote sargent_venice.png in {time.perf_counter() - began:.0f} s")


if __name__ == "__main__":
    main()
