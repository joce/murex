"""The surface: what lies on a paper, whichever medium laid it, and its clock.

This is the shared state of ``docs/aquarelle/design.md`` (layer 4). It holds
a paper (its tooth and its maps, at the surface's scale), the water on it,
standing on the paper and held in its fibres, and the matter the water
carries (:mod:`murex.matter`): suspended in it, settled on the paper but
still wet, and taken into the fibres. As the clock runs (:meth:`Surface.wait`,
:meth:`Surface.dry`) the water flows down the paper's relief and the board,
held to where the paper is wet; it soaks into the fibres and wicks along
them; it evaporates, faster at the edge of the wet area, so that the water
flowing out to the edge carries pigment there; and the pigment settles,
granulates and stains. Where a pixel dries, what settled there becomes a
stratum on the paper, and what went into the fibres a stain in them. A
surface renders all of it from the paper up (:meth:`Surface.reflectance`,
:meth:`Surface.render`).

The flow is ``murex/_flow.py``'s kernels, the only ones in murex that run in
parallel; this module says what they work on and for how long a step.

Sizes are in millimetres, times in seconds; a depth of water is in
millimetres (of water over the pixel), a volume of water in microlitres
(mm3). An amount of pigment is in units of the pigment's own layer (one unit
over a pixel looks as :attr:`murex.Pigment.color` says) times the area it
lies on, in mm2.

The numbers here come from the references in ``docs/aquarelle/references.md``,
each named by its key; the rest are estimates, and say so.
"""

# cspell:ignore dryingshift openstax eclecticlight alsatian IGRAIN ISET ISOL IBODY

from __future__ import annotations

import math
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import numpy as np

from . import _drawing, _flow
from . import matter as mt
from . import spectral as sp
from ._drawing import Drawing
from ._rounding import whole_ceil, whole_floor
from .paper import PX_PER_MM, Paper
from .png import write_png

__all__ = ["DEFAULT_LIGHT", "STRATA", "Air", "Surface"]

#: Standard atmospheric pressure, kPa: the pressure the humidity ratio of the
#: air is worked out at (the standard atmosphere).
ATMOSPHERE = 101.325
#: The ratio of the molar masses of water and of dry air (18.015 / 28.965):
#: a humidity ratio (kg of water per kg of dry air) from a vapour pressure.
WATER_IN_AIR = 0.622
#: The saturation vapour pressure of water over a liquid surface, the Magnus
#: form: MAGNUS_P * exp(MAGNUS_A * T / (T + MAGNUS_B)), kPa, T in degrees C.
#: (alduchov1996, Table II: of its fits over water, the one nearest the
#: three standard formulations from -40 to 50 C; 6.1094 hPa, 17.625,
#: 243.04 C. With it, etoolbox_evap's worked example comes out within 0.6%
#: in its humidity ratios, 0.014662
#: for 0.014659 at 20 C and 0.009858 for 0.0098 at 25 C and 50%, and within
#: 1.4% in its rate, 0.1657 kg/(m2 h) for 0.168: a test checks.)
MAGNUS_P = 0.61094
MAGNUS_A = 17.625
MAGNUS_B = 243.04
#: How fast water evaporates from a free surface, per unit of the humidity
#: ratio it lacks: (EVAPORATION_STILL + EVAPORATION_WIND * v) kg/(m2 h), v
#: the speed of the air over it in m/s (etoolbox_evap, Eq. 1; an empirical
#: formula for a pool: an estimate for a film on paper). A kilogram over a
#: square metre is a millimetre of water (its density taken as 1000 kg/m3;
#: 998 at 25 C, iapws_water). The fibres lose their water at this rate too,
#: to the last of it (an estimate: a real paper dries more slowly as it
#: dries, its falling-rate stage).
EVAPORATION_STILL = 25.0
EVAPORATION_WIND = 19.0
#: Over a patch of wet paper the vapour escapes sideways too, over the dry
#: paper beside it, and a wet edge evaporates faster than the middle: in
#: still air the flux at a pinned edge goes as (R - r)**-1/2 (deegan1997,
#: deegan2000 Eq. 5). Here a pixel evaporates at the air's rate times 1 plus
#: EDGE_GAIN times the share of the paper within EDGE_REACH mm of it (a
#: square) that gives off no vapour: twice as fast at a straight edge, half
#: of whose neighbourhood is dry. (Estimates: the profile is Deegan's in
#: kind, not fitted to it; a sheet wet all over evaporates at the air's
#: rate.) It is what makes a wash's rim dark: the water flowing out to
#: replace what the edge loses carries pigment there.
EDGE_GAIN = 2.0
EDGE_REACH = 2.0
#: Deegan's flux is far steeper than that close to the edge: a pixel also
#: evaporates EDGE_NEAR_GAIN times the share of the paper within
#: EDGE_NEAR mm of it that is dry, faster again (estimates: four times the
#: air's rate at the very edge of a straight one, against Deegan's
#: singular profile; nothing changes further in).
EDGE_NEAR_GAIN = 4.0
EDGE_NEAR = 0.5
#: The Lucas-Washburn coefficient of water into an unsized paper, mm/s**0.5:
#: the front of the water is this far in at 1 s, and goes as the square root
#: of the time (das2019: 0.38 cm/s**0.5, Whatman grade 1 filter paper; the
#: law as walji2016 Eq. 1 and krainer2018 Eqn 1 have it). Taken for every
#: paper (an estimate: their pores are alike, 2.6 to 4.9 um in krainer2018),
#: into the sheet and along it.
WICKING = 3.8
#: Sizing acts through the contact angle (krainer2018). In Lucas-Washburn
#: the square of the distance goes as its cosine (walji2016 Eq. 1), so the
#: square of the coefficient is multiplied by the cosine of an apparent
#: angle: 1 on an unsized paper, SIZED on one sized through, and
#: SIZED ** sizing between. No coefficient for a sized paper was found
#: (references.md), only two observations: handprint_dryingshift's swatches
#: on Arches cold-pressed were "still glistening moist (about 30 to 60
#: seconds after application)", a lower bound on how long a wash stands;
#: and gonzalez2019's 50 uL drop on dry Fabriano evaporated as a drop over
#: some 2500 s, leaving a ring: the paper drinks it far more slowly than
#: the air takes it. SIZED is set between the two: a wash 0.1 mm deep
#: stands about four minutes on COLD_PRESSED (an estimate, as is the ramp
#: in the logarithm). With it, the fibres of the presets fill (water
#: standing over them) in: HOT_PRESSED 7000 s, COLD_PRESSED 2800 s, ROUGH
#: 3900 s, the default paper 1.6 s, XUAN 0.44 ms.
SIZED = 2e-6
#: The water in the fibres wicks from pixel to pixel as a diffusion whose
#: coefficient goes as how full they are, to WICK_POWER (the fuller fibres
#: carry water far more readily, so that the front is sharp, as it is in
#: paper), and is WICK_SHAPE times the square of the paper's Lucas-Washburn
#: coefficient (WICKING, slowed by its sizing as above) where they are
#: full. WICK_SHAPE is worked out so that the front fed from a line of
#: water (where the fibres are half full) goes as that coefficient times the
#: square root of the time, as Lucas-Washburn has it: the similarity
#: solution of this diffusion puts that point at 0.773 sqrt(D t) (worked out
#: numerically, my arithmetic), so WICK_SHAPE is 1 / 0.773**2
#: (``tests/test_flow.py`` measures the front). Along the
#: fibres the coefficient is sqrt(fibre_ratio) times as large, across them
#: as much smaller (walji2016: 30% faster along the machine direction of a
#: laboratory paper; fibre_ratio is the ratio of the times). For oblique
#: fibres the cross term goes along the corresponding diagonal.
WICK_POWER = 3.0
WICK_SHAPE = 1.67
#: The relief the water lies on: the paper's tooth (0 in its valleys, 1 on
#: its peaks) times RELIEF of its grain and its depth, in mm. (An estimate,
#: and half the height fusain lights the tooth with, its TOOTH_HEIGHT of
#: 0.12, which is set by eye: a cold-pressed watercolour paper is about a
#: tenth of a millimetre from its hollows to its bumps, rough paper twice
#: that. It gives 0.1 mm from valley to peak on COLD_PRESSED, 0.2 on ROUGH
#: and 0.01 on HOT_PRESSED.)
RELIEF = 0.06
#: How readily standing water goes onto a pixel: a ramp over its wetness,
#: from OPEN_FROM (shut) to OPEN_FULL (open), not a switch. Its wetness is
#: the share of its fibres wet at the face, or of it that water was laid on
#: (``Surface.laid``), whichever is more: water does not run onto dry paper
#: (a hard edge), and runs onto damp paper the further the damper (a soft
#: one); water that has run on opens it further only as far as it stands
#: deep against PIN_FROM, a drip's front, so that a thin film does not
#: spread itself. (Estimates;
#: gonzalez2019 saw the three stages of a wet paper, a drop spreading
#: softly on the wetter.)
OPEN_FROM = 0.25
OPEN_FULL = 0.75
#: An edge of water on paper it is not let onto holds, by its surface
#: tension, until the water behind it is about as deep as water's capillary
#: length, sqrt(sigma / (rho g)) = 2.73 mm (iapws_water: 72.74 mN/m at 20
#: C; a puddle on a surface it does not wet stands 2 l sin(theta / 2) deep,
#: l at a contact angle of 60 degrees, an estimate for a sized paper).
#: Then it gives way, a ramp from half that depth (PIN_FROM) to six tenths
#: of it (PIN_FULL: narrow, so that how far a bead's first water runs
#: varies little with the scale), and runs on as a drip; at the sheet's
#: edge, it runs off the sheet. The depth that counts is the water's at
#: the edge: its surface level, as a bead's at rest is, the pixel's depth
#: less what the paper and the board rise from its middle to the edge
#: (``murex._flow._at_face``), so that on a slope a bead gives way at the
#: same depth at its edge whatever the size of its pixels.
CAPILLARY = math.sqrt(72.74e-3 / (998.2 * 9.80665)) * 1e3
PIN_FROM = 0.5 * CAPILLARY
PIN_FULL = 0.6 * CAPILLARY
#: The thin-film flow holds while the paper's drag outweighs the water's
#: inertia: its Reynolds number, g h3 sin(a) / (3 nu2), is about 10 at a
#: depth of 0.25 mm on a board at 15 degrees. Water deeper than
#: INERTIA_DEPTH moves no faster than water that deep (an estimate: past
#: it the film law would have a bead 1.3 mm deep run off at metres a
#: second).
INERTIA_DEPTH = 0.25
#: How long a step is, and how far one may go.
#:
#: - It is no longer than STEP while water stands on the paper, STEP_DAMP
#:   once it has all gone into the fibres, s.
#: - While water stands, it is sized from the step before (the last that
#:   moved standing water, kept from one wait to the next, forgotten when
#:   a fresh wash is laid or the air or the tilt changes): at most twice as long,
#:   and as long as would have taken MOVED of any pixel's water at its
#:   pace (of MOVED_DEPTH mm, if it held less: a film draining down a
#:   tilted board, a third of a wash deep or less, would otherwise hold
#:   every step to a second for hours), the pace in a fast region (below)
#:   taken as FAST_PACE times slower, and no longer than the water of a
#:   fast region took to reach the edge of the step's reach, which it may
#:   not cross. The first such step lets the water move COURANT pixels at
#:   the speed it has. The water goes no further in a step than a square
#:   of the margin about any water (:attr:`_Run.margin`); after a step with
#:   a fast region, twice that, as a drip runs further in a step than a
#:   wash levels: held at the edge of the step's reach, a drip stood there
#:   until the step ended, and ran off late. (FAST_PACE
#:   is an estimate, of cost. With the reach of one margin, the under-wash
#:   of ``tools/aquarelle/invariants.py``'s scrub on a board at 30 degrees,
#:   36 by 26 mm, ran off 41 to 47 uL in its first 40 s, against 57.4 to
#:   59.0 with every step limit quartered, over three seeds; with two, 58.8
#:   to 60.2.)
#: - The water's part of it is tried first; where the trial takes more
#:   than MOVED_MOST of any pixel's water, it is cut into as many equal
#:   sub-steps as would each take MOVED_MOST at the trial's pace. The trial
#:   also counts how much of the first MOVED_DEPTH of standing
#:   water a pixel receives. The mobility of a face uses its depth at the
#:   start of the sweep: the front that has just reached a bare pixel
#:   cannot pass its water on until another sweep (murex-cjx.20).
#: - The bound. No step of the standing water, and no sub-step, takes more
#:   than MOVED_BOUND of any pixel's water (of MOVED_DEPTH, if it held
#:   less), or opens a face onto dry paper by more than OPENING: the rise
#:   of its give-way, watched from OPENING_BELOW mm under its foot (a ramp
#:   from PIN_FROM less that to PIN_FULL, of the depths at the face), times
#:   the share of the paper either side that water has not stood on (1
#:   less the lesser ``laid`` of its two pixels). (A bead that comes to
#:   rest just under the foot must not be carried over it by steps that
#:   overfill it: watched from the foot alone, the scrub's under-wash on a
#:   board at 30 degrees ran off at the steps as they are, and nowhere
#:   with them halved.) Each sub-step is tried: where it
#:   keeps to the bound, it is taken as it is. Where it does not (an edge
#:   giving way, a drip running), it stands everywhere but within
#:   FAST_AROUND px of those pixels (a square), the region grown down the
#:   water's way until no pixel outside was given more across its edge
#:   than it holds, and there it is taken again from its start in
#:   sub-steps of its own, each tried and cut as finely as would keep to
#:   the bound at its pace, the next aiming at FAST_AIM of it
#:   (``murex._flow.fast_water``; each part of the region that touches no
#:   other in sub-steps of its own). There the water wets the paper as it
#:   goes, and the region takes in the still pixels it runs onto. A
#:   sub-step a FINEST share of its step long is taken whatever it does:
#:   none was, in the tests and the benchmarks (``tests/test_flow.py``
#:   holds every step to the bound). Where a fast region ran, the tiles
#:   the next step works on reach three times as far (``_Run._area``), so
#:   that its water, which may go twice as far, and what is read about it
#:   after lie in the tiles however they fall. MOVED_BOUND is the aim,
#:   MOVED, held; OPENING, OPENING_BELOW, FAST_AROUND, FINEST and FAST_AIM
#:   are estimates (an aim of 1 took 10% more sub-steps; on the test's
#:   graded wash at 4 px/mm, OPENING 0.1, 0.05, 0.025 and 0.0125, watched
#:   from the foot alone, ran off 102, 110, 111 and 114 uL; watched from
#:   0.27 mm under it, as from 0.1, cost 1.2 times as much).
#: - An edge that gives way onto paper water has stood on is not held to
#:   OPENING, nor an edge at the sheet's: a bead's first break onto dry
#:   paper, and a drip's front opening each pixel it reaches, decide where
#:   and when its water runs on, but an edge that opens and shuts again
#:   over wet paper (a drip pulsing, the last row before the sheet's edge)
#:   passes on what comes to it however its pulses fall. How far an edge
#:   shuts again within a step is not held either: what a step shuts it
#:   late lets through is what it is given (MOVED_BOUND holds how much of
#:   a pixel's water that is).
#: - It moves the water in the fibres no more than WICK_COURANT of a pixel
#:   at the rate it moves at the start. (At 36 s the front in the test's
#:   paper is 5.4% short of das2019's at 4 px/mm; at a fifth of it, 3.2%,
#:   the pixels' own error; at 0.15, 4.6%, for 1.3 times the steps, which
#:   the wicking sets on xuan.)
#:
#: Every part of a step is exact or implicit (``murex/_flow.py``): these are
#: for accuracy, not stability. How long the steps are shows a little in
#: what a wash leaves, and so how a wait is cut does (each step being no
#: longer than a wait): with every limit here halved three times over, at
#: 8 times the steps, a flat wash of ultramarine dried on cold-pressed
#: paper is 0.6% denser over the hollows of the tooth, on rough 3%, and a
#: phthalo's rim on hot-pressed 1.2% darker; a wash left a minute in 100
#: waits instead of one differs from it by 0.7% of its deepest pigment at
#: most on cold-pressed (``tests/test_flow.py``). How much of a bead runs
#: off a tilted board hangs little on the steps: the test's graded wash
#: (160 uL laid, a minute on a board at 15 degrees) runs off 116, 121 and
#: 121 uL at 2, 4 and 8 px/mm, three seeds each, where it ran 71, 71 and
#: 57 while the bound was an aim; with every limit here halved, 117 and
#: 122 at 2 and 4 px/mm, quartered 118 and 122: the steps as they are
#: leave it about 1% short. Where it runs off, a wash costs 1.2 to 3.6
#: times the processor time it did (the test's graded wash at 4 px/mm 2.4,
#: at 30 degrees 1.8, at 8 px/mm 3.6), more on several threads, as the
#: fast regions are worked on one.
STEP = 10.0
STEP_DAMP = 20.0
COURANT = 1.0
MOVED = 0.25
MOVED_MOST = 0.1
MOVED_BOUND = 0.25
OPENING = 0.025
OPENING_BELOW = 0.1
FAST_AROUND = 2
FINEST = 2.0**-20
MOVED_DEPTH = 0.05
#: Water per unit layer of solids at which a paste stops levelling,
#: in mm. Estimate a full brush's film (eclecticlight2015). Flat,
#: sharp-edged fields in 25-alsatian-textile-design-flat-gouache.jpg.
PASTE_DEPTH = 0.05
FAST_PACE = 2.0
FAST_AIM = 0.8
#: How far a fast region may grow in a step: to four times its pixels and
#: GROW_ROOM more (an estimate: a drip runs some tens of pixels in a step;
#: water that would take a region further stops as at the edge of the
#: step's reach, and the next step is shorter).
GROW_ROOM = 4096
WICK_COURANT = 0.25
#: How settled pigment of each class (dissolved, fine, heavy) sticks to the
#: paper besides falling on it, mm/s, and how much of it lifts back into
#: the water standing over it, a second. Estimates, with no reference:
#: dissolved dye stays in the water until it goes into the fibres with it;
#: fine pigment lands slowly, so that through a wash about 0.15 mm deep it
#: takes about the wash's drying; heavy pigment only falls, and nothing
#: lifts but a little of the fine (a brush lifts more: step 3).
ADSORB = (0.0, 1e-4, 0.0)
LIFT = (0.0, 1e-4, 0.0)
#: Under standing water a dried stratum softens again, as far as it is
#: soluble (its SOLUBLE volume: the gum of a watercolour redissolves; an
#: ink's shellac would not): the share of its soluble part that is soft
#: grows towards all of it, as far as the water stands FILL_DEPTH deep
#: over it, with a time constant of SOFTEN_TIME s
#: (handprint-key's staining test wipes a swatch "five times with a wet
#: cotton swab", its blossom test wets a dried layer again: both find it soft
#: at once; an estimate). What is soft stays where it is until something
#: moves it: the water running over it (LIFT_RUN, RUN_LIFTS), or a tool.
#: What is lifted of a stratum is its soluble part, so that no more of it
#: is ever lifted than was soluble. Strata lower down, and the stain in
#: the fibres, do not soften.
SOFTEN_TIME = 2.0
#: The water running over pigment settled and still wet, or over a soft
#: stratum, lifts the fine particles back into it, the share 1 - exp(-d /
#: LIFT_RUN) of them once it has run d mm over them (an estimate, no
#: reference: what lets a wetter brush in a half-dry wash push its pigment
#: out ahead of it, the backrun's pale centre and dark edge). The heavy
#: grains are rolled instead (ROLL_DENSITY).
LIFT_RUN = 2.0
#: Of the soluble part of a dried stratum, the water running over it alone
#: lifts no more than this share between two times it dries, by the same law: a
#: dried wash's gum holds its grains to the paper against the water's drag,
#: and what lifts it is a brush working it. (An estimate: clear water 0.2
#: mm deep run down a board at 15 degrees over a dried wash moves up to 5%
#: of the paints that lift most, under half a percent of phthalo, and
#: flat, under half a percent: ``tests/aquarelle/test_brush.py``.)
RUN_LIFTS = 0.05
#: Water working a dried wash reaches into it as exp(-V / L), V the volume
#: over (units of a layer) and L = SHIELD grain / SHIELD_GRAIN, grain the
#: diameter of its grains (um): a scrub works the top grains of a wash, and
#: as many grains are a larger volume of coarse ones. So what is lifted is
#: of every stratum, each in proportion, a stratum giving up as much as the
#: same pigment in strata laid one over another; and the coarse paints lift
#: the more readily, as handprint's staining ratings have them (both
#: numbers estimates: tests/aquarelle/test_brush.py compares the lifts
#: with the ratings).
SHIELD = 0.5
SHIELD_GRAIN = 3.0
#: A deposit drying on the strata joins them, rather than lying as a
#: stratum of its own, as far as it is made of what they are made of: taken
#: as made of the strata's pigment (least squares, in amounts not below 0),
#: each part joins its stratum wholly where what is left over is less than
#: JOINS[0] of it (summed over the bands), not at all past JOINS[1], a
#: smooth ramp between. So pigment water lifted from the strata goes back
#: to them. Layers of one mixture are seen as
#: one layer as thick (Kubelka-Munk), so joining them changes nothing
#: seen, and the trace of the strata's own pigment that water lifted and
#: laid again does not lie over them as a stratum of its own, to shield
#: them. A glaze of another paint, however pale, lies as a layer of its own
#: (behaviour 7). (Estimates.)
JOINS = (0.05, 0.25)
#: A deposit lies on the top stratum: it reaches one under it, to join it,
#: only through strata over that one that are a veil on it, a scatter of
#: grains between which what dries lands on it: wholly where they hold
#: less than VEIL[0] of its volume, not at all past VEIL[1], a smooth ramp
#: between (an estimate). So pigment lifted from a stratum through a veil
#: of another paint goes back to it, and no deposit sinks under a stratum
#: of another paint.
VEIL = (0.02, 0.1)
#: And what is left of a deposit joins the stratum it lies on, whatever it
#: is made of, as far as it is no more than rounding against the strata:
#: wholly under TRACE[0] of their volume, not at all past TRACE[1]. What is
#: more is a stratum of its own, a veil if it is thin: a veil does not
#: shield what lies under it (SHIELD), and what dries on it later reaches
#: through it (VEIL). (An estimate: rounding is a hundred-thousandth.)
#: Where a pixel holds STRATA and another comes, the bottom one is baked
#: into what it is seen over (_bake), which changes nothing seen, unless
#: the newcomer joins the top one (TRACE_FULL, VEIL_FULL).
TRACE = (1e-5, 1e-4)
#: Where a pixel holds STRATA already, what is left joins the top one as
#: far as it is a trace against them, under TRACE_FULL[0] of their volume
#: wholly, not past TRACE_FULL[1] (an estimate: a thousandth of the layers
#: it lies on is seen as nothing), rather than make room for a stratum of
#: its own.
TRACE_FULL = (1e-3, 1e-2)
#: And it joins the top one as far as the two together are a veil on the
#: stratum under them, under VEIL_FULL[0] of its volume wholly, not past
#: VEIL_FULL[1], a smooth ramp; what is left of it after that joins as far
#: as it is a trace (TRACE_FULL). So the thin strata pigment lifted and
#: laid again leaves (what a scrub lifts through a glaze, laid on it: on a
#: board at 15 degrees, round after round, the newcomer and the veil it
#: lands on are a fiftieth of the glaze under them, a seventh at most) do
#: not fill a pixel and bake the washes under them out of reach of the
#: water: kept as strata of their own they baked the wash under the glaze
#: in 59 to 77% of the pixels scrubbed six times. Seen, a veil joined to
#: the one it lies on is the two mixed, not laid one over the other: a
#: Delta E of 0.01 on average there against the veils kept apart, 0.025 at
#: most where a pale glaze lies on another and a third comes. A glaze on a
#: wash or a glaze is no veil, and bakes the bottom stratum as before.
#: (Estimates.)
VEIL_FULL = (0.1, 0.3)
#: What the water carries spreads in it (the fine and the dissolved: the
#: heavy settle in seconds), as the difference of its concentration, with a
#: diffusivity of DISPERSE mm2/s where it stands DISPERSE_FULL mm deep or
#: more, and less by a ramp down to none where it
#: stands DISPERSE_FROM mm deep (the water's own stirring, in a wash wet
#: enough to shine): the colour of a brush touched into a wet wash blooms
#: out, the further the wetter the wash, and the less the longer it has
#: dried. A wash drying, its water thinning, is soon still: the rim its
#: outward flow lays stays, and so does what follows the tooth.
#: (Estimates, no physical reference: the Brownian diffusion of pigment is
#: a thousand times too slow to show. handprint-key rates "diffusion" from
#: 0, "imperceptible movement", to 4, an inch or more beyond the brush
#: mark: ``tests/aquarelle/test_brush.py`` measures how far.)
DISPERSE = 0.3
DISPERSE_FROM = 0.15
DISPERSE_FULL = 0.3
#: Settled heavy pigment is rolled along the paper by the water flowing
#: over it, at the speed the water has a grain's height above the paper:
#: in a film h deep, 3 d / h of its mean speed (Poiseuille), d the grain's
#: size, worked back from how fast it settles (Stokes, openstax_stokes)
#: at ROLL_DENSITY g/cm3 (an estimate). It counts where the water is thin
#: and moving: at a wet edge it is drawn to, so that a heavy pigment rings
#: too, if less than a fine one (gonzalez2019: every pigment rings).
ROLL_DENSITY = 3.0
#: A grain rolls only as far as the drag on it beats ROLL_GRIP of its weight
#: (less than the GRIP it slides against: a ball rolls far more readily
#: than it slides; an estimate: at 0.005, cerulean on cold-pressed paper
#: dried no darker at its rim than in its middle, 0.997 over three seeds,
#: where gonzalez2019 has every pigment ring).
ROLL_GRIP = 0.002
#: Settled heavy pigment slides down the slopes of the tooth under the
#: water at its settling speed times the slope's sine (openstax_stokes: the
#: share of its weight along the slope, against the same drag), less GRIP:
#: the paper's fibres hold a grain on a slope gentler than that, and
#: sliding is a ramp above it. (An estimate, with no reference: it keeps
#: the grains still in the faint hollows of a hot-pressed paper, where its
#: slopes' sines are below 0.02, and lets them gather in a cold-pressed
#: one's, from 0.02 to 0.06. Granulation's strength has no reference: its
#: order across the palette does, ``tests/aquarelle/test_washes.py``.)
#: And no grain rolls faster than ROLL_MOST mm/s, ultramarine's coarse
#: grains' settling speed (an estimate: a grain much larger lodges among
#: the paper's fibres, some 20 um across, rather than roll on; held by
#: nothing, a cerulean's grains gather in channels and leave the paper white
#: between them over the minutes a wash stands).
GRIP = 0.03
ROLL_MOST = 0.01
#: Steps over fewer pixels than this are worked on one core: waking the
#: threads would cost more than they save (the kernels are the same, and so
#: are the bits).
PARALLEL_FROM = 200 * 200
#: The flow works on the sheet in square tiles of TILE px: on those within
#: reach of water, and the wet layer is held over them alone
#: (``murex/_flow.py``). Where the tiles fall changes no result.
TILE = _flow.TILE
#: Less pigment suspended over a pixel than this (units of a layer) is none
#: worth carrying: it settles where it is. Far below anything laid (a wash
#: lays tenths of a unit) or seen.
EMPTY = 1e-9
#: No more water than this, in mm, is no water: far below any depth laid
#: (a wash is tenths of a millimetre) and far above what rounding leaves.
DRY = 1e-9
#: How much the scattering of pigment in the wet layer is lowered by water
#: between its grains: fully where water stands this deep over it, mm, and
#: as much as its fibres are full where none stands (an estimate: a wash a
#: few micrometres thick fills its gaps).
FILL_DEPTH = 0.005
#: The deepest water a pixel may hold, mm: a metre, far deeper than any
#: wash, and shallow enough that it dries in a number of steps that ends.
DEEPEST = 1000.0
#: The strata on the paper: when a fourth comes, the bottom one is baked
#: into what it is seen over (``docs/aquarelle/design.md``, "Strata").
STRATA = 3
#: The lamp a surface is rendered under by default (x, y, z; y points down
#: the image), and the share of the light from all around: fusain's.
DEFAULT_LIGHT = (-0.6, -0.8, 2.4)
AMBIENT = 0.3
#: Water mirrors the lamp: at normal incidence (n - 1)2 / (n + 1)2 of it,
#: n its index (iapws_water). How narrow its light is, as a power of how
#: squarely it faces halfway between the lamp and the eye (an estimate: a
#: smooth film, but on a bumpy paper).
WATER_SHININESS = 200.0
#: Water this deep, mm, shines fully; less, as far as it is (an estimate:
#: a film of water a few hundredths of a millimetre deep smooths the
#: paper's fibres under it).
GLOSS_DEPTH = 0.02


@dataclass(frozen=True)
class Air:
    """The air over a surface: how fast water evaporates from it.

    Parameters
    ----------
    humidity:
        Relative humidity, 0..1.
    temperature:
        Of the air, and of the water, in degrees C (0 to 50). (The water is
        taken to be as warm as the air: an estimate; evaporation cools it.)
    speed:
        Of the air over the sheet, m/s: 0 in a still room, a few under a
        hair dryer.
    """

    humidity: float = 0.5
    temperature: float = 20.0
    speed: float = 0.0

    def __post_init__(self):
        if not 0.0 <= self.humidity <= 1.0:
            raise ValueError(f"humidity must be between 0 and 1, got {self.humidity!r}")
        if not 0.0 <= self.temperature <= 50.0:
            raise ValueError(
                f"temperature must be between 0 and 50 C, got {self.temperature!r}"
            )
        if not (math.isfinite(self.speed) and self.speed >= 0.0):
            raise ValueError(f"speed must be 0 or more, got {self.speed!r}")

    @property
    def rate(self) -> float:
        """How fast water evaporates from a wet surface, mm/s."""
        return evaporation(
            self.temperature, self.temperature, self.humidity, self.speed
        )


def humidity_ratio(temperature: float, humidity: float = 1.0) -> float:
    """kg of water per kg of dry air, at ``temperature`` (C) and relative
    ``humidity``: by default saturated."""
    p = (
        humidity
        * MAGNUS_P
        * math.exp(MAGNUS_A * temperature / (temperature + MAGNUS_B))
    )
    return WATER_IN_AIR * p / (ATMOSPHERE - p)


def evaporation(water: float, air: float, humidity: float, speed: float) -> float:
    """How fast water at ``water`` C evaporates into air at ``air`` C of
    relative ``humidity``, moving at ``speed`` m/s, in mm/s (etoolbox_evap,
    Eq. 1). None, rather than condensation, where the air holds more."""
    lacks = humidity_ratio(water) - humidity_ratio(air, humidity)
    per_hour = (EVAPORATION_STILL + EVAPORATION_WIND * speed) * max(lacks, 0.0)
    return per_hour / 3600.0


def steps(seconds: float, longest: float = STEP) -> int:
    """How many steps of ``longest`` at most a wait of ``seconds`` is cut
    into: one at least. A ratio, so it does not hang on the last bit of
    ``seconds`` (``whole_ceil``)."""
    return max(whole_ceil(seconds / longest), 1)


class Surface:
    """A sheet of paper, the water on it, and what the water carries.

    Parameters
    ----------
    width, height:
        Size in pixels.
    paper:
        A :class:`murex.Paper`, e.g. ``papers.COLD_PRESSED``. Default: a
        drawing paper.
    px_per_mm:
        The scale: pixels to a millimetre (4: a 1200 by 800 surface is 30 by
        20 cm). The paper's sizes, given in millimetres, are drawn at it.
    seed:
        Random seed of the paper's tooth (``np.random.default_rng(seed)``, as
        fusain's ``Sheet`` draws it) and of its varying maps, which draw from
        a generator of their own (:func:`murex.paper.maps_rng`).
    air:
        The :class:`Air` over the sheet (``surface.air`` may be changed
        between waits). Default: a still room at 20 C and 50%.
    tilt:
        How far the board is tilted, in degrees (0: flat), its top raised:
        the water runs down the picture (towards larger y), as it does when a
        graded wash is laid. ``surface.tilt`` may be changed between waits.

    Per pixel it holds the paper's ``tooth`` (0 valley to 1 peak) and
    ``maps`` (:class:`murex.paper.PaperMaps`), and two depths of water, in
    mm: ``standing`` on the paper and ``wet``, in its fibres. They are
    float64, unlike the rest: a short wait evaporates less than a float32
    depth can tell, and the water would stall there while the books said it
    had gone. The matter the water carries, and the strata it leaves, are
    held over the tiles of the sheet water has reached (:class:`_Layers`),
    from the first time it is laid. Its clock, ``time``, is in seconds.
    """

    def __init__(
        self,
        width: int,
        height: int,
        paper: Paper | None = None,
        px_per_mm: float = PX_PER_MM,
        seed: int | None = None,
        air: Air | None = None,
        tilt: float = 0.0,
    ):
        self.width, self.height = _size("width", width), _size("height", height)
        if not (math.isfinite(px_per_mm) and px_per_mm > 0):
            raise ValueError(f"px_per_mm must be a number above 0, got {px_per_mm!r}")
        self.paper = Paper() if paper is None else paper
        self.px_per_mm = float(px_per_mm)
        # (the last step that moved standing water, how long it was and how
        # much it changed any pixel's water, for the next wait to go on
        # from: forgotten when water is laid, or the air or the board's
        # tilt is changed, which it was sized under)
        self._flowed: tuple[float, float, float, bool] | None = None
        # A tool laying a thin line may need finer steps as the film
        # vanishes. Keep its fraction of STEP until no water stands.
        self._step_share = 1.0
        # (how far the steps have kept to their bounds: the most any took of
        # a pixel's water, and opened a face onto dry paper; how many went
        # past a bound at the shortest sub-step; how many sub-steps of the
        # water's fast regions were taken. And water a fast region owed the
        # pixels about it and could not give: none, as the books show)
        self._bound: list[float] = [0.0, 0.0, 0, 0]
        self._short = 0.0
        self.air = Air() if air is None else air
        self.tilt = tilt
        H, W = self.height, self.width
        sequence = np.random.SeedSequence(seed)
        self._rng = np.random.default_rng(sequence)
        self.tooth = self.paper.tooth(H, W, self._rng, px_per_mm=self.px_per_mm)
        self.maps = self.paper.maps(H, W, self.px_per_mm, sequence)
        #: Dry layers and pressure marks, made by the first drawing view.
        self.drawing: Drawing | None = None
        # (the water and the share laid on are held over the sheet padded
        # to whole tiles, which no water reaches: the flow's kernels work on
        # whole tiles; ``standing``, ``wet`` and ``laid`` are the sheet's
        # part of them)
        padded = (_whole(H), _whole(W))
        self._standing = np.zeros(padded)
        self._wet = np.zeros(padded)
        self._laid_share = np.zeros(padded)
        # A resist seals the face and the fibres. Allocate it only when
        # needed, at the size of the sheet (no padding).
        self._mask: np.ndarray | None = None
        self._closed: np.ndarray | None = None
        self._changed = False
        # Where the fibres first got wet from the side, the share of that
        # wetness kept from the face by the sizing (see _Work.step).
        self._sheltered = np.zeros(padded, np.float32)
        # (the share of each pixel's top stratum that the water standing on
        # it has softened: SOFTEN_TIME)
        self._soft = np.zeros(padded)
        # (and the share of its soluble part the running water alone has
        # lifted since it was last dry: RUN_LIFTS at most)
        self._washed = np.zeros(padded)
        self._scratch = _Scratch(H, W)
        self.time = 0.0
        #: The matter on the sheet and the strata, from the first time any
        #: is laid (:class:`_Layers`).
        self.layers: _Layers | None = None
        # (the water laid, evaporated, run off the sheet and soaked into the
        # fibres, summed over the pixels in mm, and the pigment laid and run
        # off: each counted from the change in what is stored)
        self._laid = 0.0
        self._evaporated = 0.0
        self._run_off = 0.0
        self._soaked = 0.0
        self._taken = 0.0
        self._pigment_laid = 0.0
        self._pigment_run_off = 0.0
        self._pigment_taken = 0.0
        self._alcohol_laid = 0.0
        self._alcohol_taken = 0.0
        self._alcohol_evaporated = 0.0
        self._paper_reads: _Statics | None = None
        # (the time, s, of the wait to come that each pixel has soaked
        # already, or None: _soak_to)
        self._ahead: np.ndarray | None = None
        # (a stroke's books, per pixel, while it is laid: _book)
        self._ledger: _Pool | None = None

    @property
    def air(self) -> Air:
        """The :class:`Air` over the sheet."""
        return self._air

    @air.setter
    def air(self, air: Air) -> None:
        if not isinstance(air, Air):
            raise TypeError(f"air must be an Air, got {air!r}")
        if getattr(self, "_air", None) != air:
            self._flowed = None
        self._air = air

    @property
    def tilt(self) -> float:
        """How far the board is tilted, degrees, its top raised."""
        return self._tilt

    @tilt.setter
    def tilt(self, degrees: float) -> None:
        degrees = float(degrees)
        if not (math.isfinite(degrees) and 0.0 <= degrees <= 90.0):
            raise ValueError(f"tilt must be 0 to 90 degrees, got {degrees!r}")
        if getattr(self, "_tilt", None) != degrees:
            self._flowed = None
        self._tilt = degrees

    # -- water and what it carries -----------------------------------------

    def lay_water(self, depth: float, where: np.ndarray | None = None) -> None:
        """Lay ``depth`` mm of clear water: see :meth:`lay`."""
        self.lay(depth, where)

    def lay(
        self,
        depth: float,
        where: np.ndarray | None = None,
        matter: np.ndarray | None = None,
    ) -> None:
        """Lay ``depth`` mm of water on the paper, over the whole sheet or
        under ``where``, an (H, W) mask from 0 to 1 (a share of the depth at
        each pixel; a boolean mask too), carrying ``matter``: what each mm of
        it holds, a (3, :data:`murex.matter.WET_PACK`) array of a pack for
        each class of particle (:mod:`murex.matter`; a wet medium makes it,
        as ``murex.aquarelle.lay_wash`` does), or None for clear water. It
        joins what stands there; laying it takes no time (a wash under a
        mask; ``murex.aquarelle``'s brush lays water stroke by stroke, in
        time). Raises ValueError if a
        pixel would then hold more than :data:`DEEPEST` mm."""
        depth = float(depth)
        if not (math.isfinite(depth) and depth >= 0.0):
            raise ValueError(f"depth must be a depth of water in mm, got {depth!r}")
        share = self._share(where)
        if self._resist is not None:
            share = np.where(self._resist, 0.0, share)
        carried = _check_matter(matter)
        old = self.standing
        new = old + depth * share
        if not (np.isfinite(new).all() and (new + self.wet).max() <= DEEPEST):
            raise ValueError(
                f"{depth!r} mm of water more would be deeper than {DEEPEST} mm"
            )
        self._laid += float(np.sum(new - old))
        self.standing[...] = new
        if depth > 0.0:
            np.maximum(self.laid, share, out=self.laid)
            self._flowed = None
        if carried is None or depth == 0.0:
            return
        padded = np.zeros(self._standing.shape)
        padded[: self.height, : self.width] = share
        on = _tiles_view(padded > 0.0).any(axis=(1, 3))
        if not on.any():
            return
        tiles = np.stack(np.nonzero(on), axis=1).astype(np.int64)
        layers = self._ensure_layers()
        for c in range(len(mt.CLASSES)):
            if carried[c].any():
                layers.suspended_of(c, carried[c])
        layers.place(tiles)
        for first in range(0, len(tiles), _COPIED):
            some = tiles[first : first + _COPIED]
            places = layers.wet.slot[some[:, 0], some[:, 1]]
            here = (depth * gather(padded, some))[..., None]
            for c in range(len(mt.CLASSES)):
                if not carried[c].any():
                    continue
                suspended = layers.suspended_of(c)
                before = suspended[places]
                after = before + here * carried[c]
                suspended[places] = after
                laid = after[..., mt.IV] - before[..., mt.IV]
                self._pigment_laid += float(np.sum(laid))

    def wait(self, seconds: float) -> None:
        """Let ``seconds`` pass. The water standing on the paper flows down
        its relief and the board's tilt, onto the paper only as far as it is
        wet; it soaks into the fibres as fast as the sizing lets it and
        until they are full, and wicks along them, faster along the grain;
        it evaporates at the rate the air sets (:attr:`Air.rate`), faster at
        the edge of the wet area, from what stands on the paper first, then
        from the fibres. The pigment it carries moves with it, settles (the
        heavy in the hollows of the tooth), goes into the fibres with the
        water (the fine), and where a pixel dries becomes a stratum and a
        stain. Cut into steps as long as the water's movement allows (see
        :data:`STEP`). Alcohol spreads and dries over the same interval."""
        seconds = float(seconds)
        if not (math.isfinite(seconds) and seconds >= 0.0):
            raise ValueError(f"seconds must be 0 or more, got {seconds!r}")
        _Run(self).until(seconds)
        self._dry_alcohol(seconds)
        self.time += seconds
        # (what a stroke brought on was of this wait alone)
        self._ahead = None

    def dry(self) -> float:
        """Wait for both solvents to dry (water no deeper than :data:`DRY`).
        Returns the seconds waited. Raises ValueError if the air is
        saturated and water is left, which would then never dry."""
        water = float(np.max(self.standing + self.wet)) > DRY
        if water and self.air.rate <= 0.0:
            raise ValueError("the air is saturated: the water on the sheet never dries")
        seconds = _Run(self).until(math.inf) if water else 0.0
        seconds = max(seconds, self._dry_alcohol(math.inf))
        self.time += seconds
        self._ahead = None
        return seconds

    # -- totals, in microlitres ---------------------------------------------

    @property
    def water_laid(self) -> float:
        """The water laid on the sheet, in microlitres."""
        return self._laid / self.px_per_mm**2

    @property
    def water_evaporated(self) -> float:
        """The water that has evaporated from the sheet, in microlitres."""
        return self._evaporated / self.px_per_mm**2

    @property
    def water_run_off(self) -> float:
        """The water that has run off the sheet's edges, in microlitres."""
        return self._run_off / self.px_per_mm**2

    @property
    def water_taken(self) -> float:
        """The water tools have taken back from the sheet (a thirsty brush),
        in microlitres. (What a brush's water and the paper's change places
        as they mix is neither laid nor taken: only what it carries moves.)"""
        return self._taken / self.px_per_mm**2

    @property
    def water_soaked(self) -> float:
        """The water that has soaked into the fibres, in microlitres (what
        evaporated from them since included)."""
        return self._soaked / self.px_per_mm**2

    # (the sheet's part of the arrays padded to whole tiles, taken afresh at
    # each read: a view kept as an attribute would be copied apart from what
    # it views by copy.deepcopy or pickle, and the copy's flow would no
    # longer see it)
    @property
    def standing(self) -> np.ndarray:
        """The water standing on each pixel, mm."""
        return self._standing[: self.height, : self.width]

    @property
    def wet(self) -> np.ndarray:
        """The water held in the fibres under each pixel, mm."""
        return self._wet[: self.height, : self.width]

    @property
    def laid(self) -> np.ndarray:
        """The share of each pixel that water was laid on since it was last
        dry, 0..1: as wet as that to the water around it
        (:data:`OPEN_FROM`)."""
        return self._laid_share[: self.height, : self.width]

    @property
    def water_standing(self) -> float:
        """The water standing on the paper, in microlitres."""
        return float(np.sum(self.standing, dtype=np.float64)) / self.px_per_mm**2

    @property
    def water_held(self) -> float:
        """The water in the paper's fibres, in microlitres."""
        return float(np.sum(self.wet, dtype=np.float64)) / self.px_per_mm**2

    @property
    def water_on_sheet(self) -> float:
        """The water on the sheet, standing and in the fibres, in
        microlitres. With what has evaporated, run off and been taken back,
        it is what was laid, to rounding."""
        return self.water_standing + self.water_held

    # -- the second solvent, in mm and microlitres ---------------------------

    def _dry_alcohol(self, seconds: float) -> float:
        if self.layers is None or self.layers.spirit is None:
            return 0.0
        from ._solvent import advance

        return advance(self, self.layers.spirit, seconds)

    @property
    def alcohol(self) -> np.ndarray:
        """A snapshot of the depth of alcohol on the surface, in mm."""
        if self.layers is None or self.layers.spirit is None:
            return np.zeros((self.height, self.width))
        return self.layers.sheet("alcohol")

    @property
    def alcohol_wet(self) -> np.ndarray:
        """A snapshot of alcohol held in the fibres, in mm."""
        if self.layers is None or self.layers.spirit is None:
            return np.zeros((self.height, self.width))
        return self.layers.sheet("alcohol_wet")

    @property
    def alcohol_on_sheet(self) -> float:
        """Alcohol on the sheet, including its fibres, in uL."""
        if self.layers is None or self.layers.spirit is None:
            return 0.0
        fields = self.layers.spirit.arrays
        return (
            float(fields["alcohol"].sum() + fields["alcohol_wet"].sum())
            / self.px_per_mm**2
        )

    @property
    def alcohol_laid(self) -> float:
        """Alcohol put on the sheet, in uL."""
        return self._alcohol_laid / self.px_per_mm**2

    @property
    def alcohol_taken(self) -> float:
        """Alcohol taken back into tools, in uL."""
        return self._alcohol_taken / self.px_per_mm**2

    @property
    def alcohol_evaporated(self) -> float:
        """Alcohol lost to the air, in uL."""
        return self._alcohol_evaporated / self.px_per_mm**2

    # -- totals of pigment, in units of a layer times mm2 --------------------

    @property
    def pigment_laid(self) -> float:
        """The pigment laid on the sheet (its volume, in units of a layer
        over a mm2)."""
        return self._pigment_laid / self.px_per_mm**2

    def _pigment_in(self, arrays) -> float:
        total = 0.0
        for a in arrays:
            if a is not None:
                total += float(np.sum(a[..., mt.IV], dtype=np.float64))
        return total / self.px_per_mm**2

    @property
    def pigment_suspended(self) -> float:
        """The pigment suspended in the water standing on the sheet."""
        return 0.0 if self.layers is None else self._pigment_in(self.layers.suspended)

    @property
    def pigment_settled(self) -> float:
        """The pigment settled on the paper and still wet."""
        return 0.0 if self.layers is None else self._pigment_in(self.layers.settled)

    @property
    def pigment_stain(self) -> float:
        """The pigment in the paper's fibres: its stain, and what went in
        with the water of a pixel still wet."""
        if self.layers is None:
            return 0.0
        packs = [*self.layers.fibre_packs(), self.layers.stain]
        if self.layers.spirit is not None:
            packs.append(self.layers.spirit.arrays["alcohol_dye"])
        return self._pigment_in(packs)

    @property
    def pigment_strata(self) -> float:
        """The pigment in the strata on the paper, the buried included."""
        if self.layers is None:
            return 0.0
        layers = self.layers
        on = self._pigment_in(layers.strata.levels())
        return on + layers.buried_volume / self.px_per_mm**2

    @property
    def pigment_run_off(self) -> float:
        """The pigment carried off the sheet's edges by water running off."""
        return self._pigment_run_off / self.px_per_mm**2

    @property
    def pigment_taken(self) -> float:
        """The pigment tools have taken back from the sheet with its water."""
        return self._pigment_taken / self.px_per_mm**2

    @property
    def pigment_on_sheet(self) -> float:
        """All the pigment on the sheet. With what ran off and what tools
        took back, it is what was laid, to rounding."""
        return (
            self.pigment_suspended
            + self.pigment_settled
            + self.pigment_stain
            + self.pigment_strata
        )

    # -- the paper as the water sees it --------------------------------------

    def relief(self, box: tuple[Any, Any] | None = None) -> np.ndarray:
        """The height of the paper's surface, mm (0 in its deepest valleys):
        its tooth times :data:`RELIEF` of its grain and depth. Over ``box``
        (rows and columns: slices, or the pixels' own), or the whole
        sheet."""
        tooth = self.tooth if box is None else self.tooth[box]
        scale = RELIEF * self.paper.grain * self.paper.depth
        height = tooth.astype(np.float64) * scale
        drawing = self.drawing
        if drawing is not None:
            at = ... if box is None else box
            # A crushed tooth is lower. Use the stylus floor in depths of
            # unit tooth, the same convention as the drawing's relief.
            height *= 1.0 - drawing.crush[at].astype(np.float64)
            floor = scale - RELIEF * self.paper.grain * drawing.dent[at].astype(
                np.float64
            )
            height = np.minimum(height, floor)
        return height

    def _sizing(self, rows, cols):
        """A blade exposes absorbent fibres in proportion to the cut
        (estimate). Keep the original paper maps immutable."""
        sizing = self.maps.sizing[rows, cols].astype(np.float64)
        if self.drawing is not None:
            sizing *= 1.0 - self.drawing.rough[rows, cols]
        return sizing

    # -- seeing it -----------------------------------------------------------

    def reflectance(self) -> np.ndarray:
        """Reflectance spectrum of the surface, (H, W, N_BANDS) float32: the
        paper (darker where damp or under a water film), under the stain
        in its fibres, under what is buried (baked
        into how it is seen), under each stratum by Kubelka-Munk, under the
        wet layer: the pigment settled and suspended in the water, which
        scatters less where water fills the gaps between its grains."""
        from ._surface_render import reflectance

        return reflectance(self)

    def render(
        self,
        lighting: bool = True,
        light: Sequence[float] | None = DEFAULT_LIGHT,
        gloss: float = 1.0,
    ) -> np.ndarray:
        """Render to an sRGB float image (H, W, 3) in 0..1. ``lighting``
        shades the paper's relief under a lamp in the direction ``light``
        (x, y, z; y points down the image), and water standing on the paper
        mirrors it, as much as ``gloss`` says (0: matte, as a scanner sees
        it). Raises ValueError unless ``light`` is three finite numbers with
        z > 0 and ``gloss`` is finite and not negative."""
        from ._surface_render import render

        if self.drawing is not None:
            return self.drawing.view(self).render(lighting, light, gloss=gloss)
        return render(self, lighting, light, gloss)

    def save(self, path: str, **render_options) -> None:
        """Render (:meth:`render`, with ``render_options``) and save as PNG."""
        image = self.render(**render_options)
        write_png(path, np.round(image * 255).astype(np.uint8))

    # -- internals ----------------------------------------------------------

    def _touch(
        self,
        rows: np.ndarray,
        cols: np.ndarray,
        *,
        scrub: np.ndarray | None = None,
        take: np.ndarray | None = None,
        give: np.ndarray | None = None,
        matter: np.ndarray | None = None,
        wets: np.ndarray | None = None,
        mix: np.ndarray | None = None,
        over: float | None = None,
        drag: tuple[np.ndarray, np.ndarray] | None = None,
    ) -> tuple[float, np.ndarray]:
        """What a tool does where it touches the sheet, at the pixels ``rows``
        and ``cols`` (each once), in this order. It loosens the share
        ``scrub`` of what lies settled there and still wet, and of what of
        the top stratum is soft (:data:`SOFTEN_TIME`), into the water
        standing there. It takes ``take`` mm of that water (no more than
        stands), and as large a share of what is suspended in it. It lays
        ``give`` mm of water carrying ``matter`` a mm ((3, WET_PACK), as
        :meth:`lay` has it, or None for clear water), opening the pixels to
        the water around as far as ``wets`` (a share of each pixel, as
        :meth:`lay`'s ``where``). Returns the water it took, in microlitres,
        and the matter, (3, WET_PACK) times mm2 (each class's pack, summed
        over what it took). Takes no time; or, given ``over`` (s), the touch
        lasts that long (a step of a stroke), and the tool does all it does
        at even rates over it, ``mix`` mm of its water changing places with
        the paper's while water stands there (:meth:`_touch_over`): what it
        took is then net of what its water left. A moving tool can also
        stir the suspension. Its ``drag`` gives the signed lateral offset
        and forward travel at each pixel, both in pixels, for the
        closed currents in :func:`_flow.circulation`."""
        carried = _check_matter(matter)
        self._check_give(rows, cols, take, give)
        layers = self.layers
        released = self._from_drawing(rows, cols, over, scrub, give)
        if released is not None:
            layers = self._ensure_layers()
            layers.suspended_of(mt.FINE)
            self._pigment_laid += float(released[:, mt.IV].sum())
        lays = (give is not None and give.any()) or (mix is not None and mix.any())
        if carried is not None and lays:
            layers = self._ensure_layers()
            for c in range(len(mt.CLASSES)):
                if carried[c].any():
                    layers.suspended_of(c, carried[c])
        if layers is not None and not layers.wet_classes():
            layers = None
        if layers is not None:
            tiles = tiles_of(rows, cols)
            layers.place(tiles.astype(np.int64))
            layers.hold(tiles.astype(np.int64))
        if over is not None:
            # Keep the measured implicit pace inside an open pool. A
            # restart from the instantaneous slope at every slice greatly
            # overestimates how far a small hump under the brush travels.
            # A new front still restarts. _Work._flow checks the actual
            # movement and face opening against the same bounds either way.
            if drag is None or (self._laid_share[rows, cols] < 1.0).any():
                self._flowed = None
            return self._touch_over(
                layers,
                rows,
                cols,
                scrub,
                take,
                give,
                carried,
                wets,
                mix,
                over,
                drag,
                released,
            )
        if scrub is not None and layers is not None:
            self._loosen(layers, rows, cols, scrub)
        water, taken = 0.0, np.zeros((len(mt.CLASSES), mt.WET_PACK))
        # (what it does at each pixel, water and pigment, all told: what it
        # takes, what its water and the paper's change places, what it
        # gives, netted together and booked once: _book)
        books = np.zeros((2, rows.size))
        if take is not None:
            water, taken = self._take_back(layers, rows, cols, take, books)
        if give is not None and give.any():
            self._give(layers, rows, cols, give, carried, wets, books)
        self._book(rows, cols, books[0], books[1])
        self._flowed = None
        return water / self.px_per_mm**2, taken / self.px_per_mm**2

    def _from_drawing(self, rows, cols, over, scrub, give):
        """The brush works dry material into the same suspension as a
        reactivated glaze, even on the first pass with clear water."""
        if self.drawing is None or over is None or scrub is None:
            return None
        wet = self._standing[rows, cols] > 0.0
        if give is not None:
            wet |= give > 0.0
        return self.drawing.release(rows, cols, scrub * wet)

    def _check_give(self, rows, cols, take, give) -> None:
        """Refuse what a tool would lay that the sheet cannot hold, before
        it changes anything."""
        if give is None:
            return
        if not (np.isfinite(give).all() and give.min() >= 0.0):
            raise ValueError("give must be depths of water, 0 or more")
        h = self._standing[rows, cols]
        if take is not None:
            h = h - np.minimum(np.maximum(take, 0.0), h)
        if give.any() and (h + give + self._wet[rows, cols]).max() > DEEPEST:
            raise ValueError(f"the water would be deeper than {DEEPEST} mm")

    def _loosen(self, layers: _Layers, rows, cols, scrub, into=None) -> None:
        """Loosen the share ``scrub`` of what lies settled at the pixels, and
        of what is soft of their top stratum, into the water standing
        there (none where none stands); or, given ``into`` ((n, CLASSES,
        WET_PACK)), into that, for a touch to let into the water over its
        time (:meth:`_touch_over`)."""
        at = layers.wet.at(rows, cols)
        loosen = np.where(self._standing[rows, cols] > DRY, scrub, 0.0)
        for c in layers.wet_classes():
            M, D = layers.suspended[c], layers.settled[c]
            assert M is not None and D is not None
            moved = D[at] * loosen[:, None]
            D[at] -= moved
            if into is None:
                M[at] += moved
            else:
                into[:, c] += moved
        _lift_strata(self, layers, rows, cols, loosen, into=into)

    def _take_back(self, layers: _Layers | None, rows, cols, take, books):
        """Take ``take`` mm of the water standing at the pixels (no more than
        stands), and as large a share of what is suspended in it: the water,
        summed (mm over a pixel), and the matter, (3, WET_PACK). What it
        changes at each pixel goes into ``books`` (water, pigment)."""
        h = self._standing[rows, cols]
        took = np.minimum(np.maximum(take, 0.0), h)
        share = np.where(h > 0.0, took / np.where(h > 0.0, h, 1.0), 0.0)
        left = h - took
        left[share >= 1.0] = 0.0
        water = float(np.sum(h - left))
        self._standing[rows, cols] = left
        pigment = np.zeros(rows.size)
        taken = np.zeros((len(mt.CLASSES), mt.WET_PACK))
        if layers is not None:
            at = layers.wet.at(rows, cols)
            for c in layers.wet_classes():
                M = layers.suspended[c]
                assert M is not None
                before = M[at]
                after = before * (1.0 - share)[:, None]
                after[share >= 1.0] = 0.0
                M[at] = after
                taken[c] = np.sum(before - after, axis=0)
                pigment -= before[:, mt.IV] - after[:, mt.IV]
        books[0] += left - h
        books[1] += pigment
        return water, taken

    def _give(
        self, layers: _Layers | None, rows, cols, give, carried, wets, books
    ) -> None:
        """Lay ``give`` mm of water at the pixels, carrying ``carried`` a mm
        (or nothing), opening them as far as ``wets``; what it changes at
        each pixel goes into ``books``."""
        h = self._standing[rows, cols]
        new = h + give
        self._standing[rows, cols] = new
        if wets is not None:
            laid = self._laid_share
            laid[rows, cols] = np.maximum(laid[rows, cols], wets)
        pigment = np.zeros(rows.size)
        if carried is not None and layers is not None:
            at = layers.wet.at(rows, cols)
            for c in range(len(mt.CLASSES)):
                if not carried[c].any():
                    continue
                M = layers.suspended_of(c)
                before = M[at]
                after = before + give[:, None] * carried[c]
                M[at] = after
                pigment += after[:, mt.IV] - before[:, mt.IV]
        books[0] += new - h
        books[1] += pigment

    def _released(self, layers, rows, cols, over, scrub, give, released):
        """All the colour coming off the paper over one contact."""
        loosened = np.zeros((rows.size, len(mt.CLASSES), mt.WET_PACK))
        if layers is not None:
            # The other half of the softening follows the exchange.
            self._soften_under(layers, rows, cols, self._standing[rows, cols], over / 2)
            if scrub is not None:
                self._loosen(layers, rows, cols, scrub, into=loosened)
            _redissolve(layers, rows, cols, give, loosened)
            if released is not None:
                loosened[:, mt.FINE] += released
        return loosened

    def _touch_over(
        self,
        layers,
        rows,
        cols,
        scrub,
        take,
        give,
        carried,
        wets,
        mix,
        over,
        drag,
        released=None,
    ) -> tuple[float, np.ndarray]:
        """:meth:`_touch` over ``over`` s: a step of a stroke. What the tool
        does it does at even rates over the touch, all at once: ``give`` mm
        of water carrying ``carried`` a mm comes onto the pixels, ``take``
        mm is taken from what stands there (no more than stands), the water
        standing there and what comes soaking in as the flow's soaking has
        it (``_flow.soak_fed_pixels``); while water stands, what the tool
        loosens (``scrub``) comes into it, and ``mix`` mm of the tool's
        water change places with it. Where the fibres drink what comes as
        fast as it comes, no water stands: what it carries goes in with it
        as far as it is small, and the rest stays on the paper, as where a
        pixel's water runs dry. Where water stands, what is suspended in it
        settles, goes into the fibres with the water, goes to the tool with
        what it takes and as the waters mix, each at a rate over the depth
        (``_flow.fed_matter_pixels``). So that how finely a stroke is cut, in steps
        or in slices, shows little in what it leaves."""
        n = rows.size
        give = np.zeros(n) if give is None else give
        take = np.zeros(n) if take is None else take
        mix = np.zeros(n) if mix is None else mix
        books = np.zeros((2, n))
        loosened = self._released(layers, rows, cols, over, scrub, give, released)
        st = self._statics()
        st.cover(tiles_of(rows, cols))
        lasts = np.full(n, float(over))
        parts = self._feed_parts(rows, cols, give, take, mix, over, drag)
        path = np.empty((n, parts, 4))
        before = self._wet[rows, cols]
        _flow.soak_fed_pixels(
            self._standing,
            self._wet,
            st.cap,
            st.soak_rate,
            rows,
            cols,
            lasts,
            give,
            np.maximum(take, 0.0),
            path,
        )
        # (what is left standing no deeper than DRY goes in with the rest,
        # as in _soak_to)
        left = self._standing[rows, cols]
        film = (left > 0.0) & (left <= DRY)
        if film.any():
            self._wet[rows[film], cols[film]] += left[film]
            self._standing[rows[film], cols[film]] = 0.0
        # (what soaked into the fibres over the touch, as stored)
        self._soaked += float(np.sum(self._wet[rows, cols] - before))
        h1 = self._standing[rows, cols]
        if self._ahead is not None:
            self._ahead[rows, cols] += over
        if wets is not None:
            laid = self._laid_share
            laid[rows, cols] = np.maximum(laid[rows, cols], wets)
        took = path[:, :, 3].sum(axis=1)
        books[0] += give - took
        matter = np.zeros((len(mt.CLASSES), mt.WET_PACK))
        if layers is not None:
            current = None if drag is None else _flow.circulation(rows, cols, h1, *drag)
            for c in range(len(mt.CLASSES)):
                if loosened[:, c, mt.IV].any() or (
                    carried is not None and carried[c].any()
                ):
                    layers.suspended_of(c, loosened[:, c])
                    if carried is not None:
                        layers.suspended_of(c, carried[c])
            at = layers.wet.at(rows, cols)
            for c in layers.wet_classes():
                M, D = layers.suspended[c], layers.settled[c]
                assert M is not None and D is not None
                brings = np.zeros(mt.WET_PACK) if carried is None else carried[c]
                held = np.ascontiguousarray(M[at])
                settled = np.zeros_like(held)
                into = np.zeros_like(held)
                net = np.zeros_like(held)
                _flow.fed_matter_pixels(
                    held,
                    settled,
                    into,
                    net,
                    path,
                    lasts,
                    give,
                    mix,
                    np.ascontiguousarray(brings, dtype=np.float64),
                    np.ascontiguousarray(loosened[:, c]),
                    ADSORB[c],
                    DRY,
                )
                if current is not None:
                    _flow.circulate(held, *current)
                M[at] = held
                D[at] = D[at] + settled
                if into.any():
                    fibres = layers.fibres_of(c)
                    fibres[at] = fibres[at] + into
                matter[c] = np.sum(net, axis=0)
                books[1] += give * brings[mt.IV] - net[:, mt.IV]
            # (and the top stratum under what stands softens over the second
            # half of the touch)
            self._soften_under(layers, rows, cols, h1, over / 2)
        self._book(rows, cols, books[0], books[1])
        return float(np.sum(took)) / self.px_per_mm**2, matter / self.px_per_mm**2

    def _feed_parts(self, rows, cols, give, take, mix, over, drag):
        """The short contact of a moving tool in a pool. Two halves
        suffice when the film cannot run dry and changes little. Bound
        uptake by what initially empty fibres would drink (Lucas-Washburn).
        The time and turnover limits are accuracy estimates for #92."""
        if drag is None:
            return _flow.FED_STEPS
        uptake = np.sqrt(self._statics().soak_rate[rows, cols] * over)
        h = self._standing[rows, cols]
        if over <= 0.025 and np.all(uptake + take + give + mix < 0.25 * h):
            return 2
        return _flow.FED_STEPS

    def _soften_under(self, layers: _Layers, rows, cols, h, dt: float) -> None:
        """The top stratum at the pixels, under ``h`` mm of water, softens
        for ``dt`` s (where water stands and a stratum lies)."""
        held = layers.held.slot[rows // TILE, cols // TILE]
        under = (held >= 0) & (h > 0.0)
        if not under.any():
            return
        lies = layers.count[layers.held.at(rows[under], cols[under])] > 0
        if lies.any():
            r, c = rows[under][lies], cols[under][lies]
            _soften(self, layers, r, c, h[under][lies], np.full(r.size, dt))

    def _soaks_to(self, rows, cols, give, take, over: float):
        """The water standing at the pixels and in their fibres once a touch
        of ``over`` s that takes ``take`` mm and gives ``give`` would end
        (:meth:`_touch_over`), changing nothing: (standing, in the
        fibres)."""
        n = rows.size
        st = self._statics()
        st.cover(tiles_of(rows, cols))
        h = self._standing[rows, cols]
        stand = (h - np.minimum(np.maximum(take, 0.0), h))[None, :].copy()
        held = self._wet[rows, cols][None, :].copy()
        cap = st.cap[rows, cols][None, :].copy()
        rate = st.soak_rate[rows, cols][None, :].copy()
        out = np.empty((n, _flow.FED_STEPS, 4))
        _flow.soak_fed_pixels(
            stand,
            held,
            cap,
            rate,
            np.zeros(n, np.int64),
            np.arange(n, dtype=np.int64),
            np.full(n, float(over)),
            give,
            np.zeros(n),
            out,
        )
        return stand[0], held[0]

    def _soak_to(self, rows: np.ndarray, cols: np.ndarray, t: float) -> None:
        """While a tool lays a stroke in slices (a wait after each), bring
        the pixels at ``rows`` and ``cols`` (each once) to ``t`` s into the
        wait to come before it touches them: the water standing there soaks
        into the fibres for the time since they were last brought to it, as
        the flow's soaking does (Lucas-Washburn, whose times add), with the
        pigment small enough to go in, and what it carries settles as it
        would over that time; the wait then soaks and settles them for the
        rest of its time only. So that how a stroke is cut in slices shows
        little in what the paper takes of the water it gives (its soaking is
        quick against a slice), and the brush meets the paper as it is
        then."""
        if self._ahead is None:
            self._ahead = np.zeros(self._standing.shape)
        ahead = self._ahead
        dt = np.maximum(t - ahead[rows, cols], 0.0)
        ahead[rows, cols] = np.maximum(ahead[rows, cols], t)
        h = self._standing[rows, cols]
        on = (h > 0.0) & (dt > 0.0)
        if not on.any():
            return
        rows, cols, dt = rows[on], cols[on], dt[on]
        st = self._statics()
        st.cover(tiles_of(rows, cols))
        taken, gained = np.empty(rows.size), np.empty(rows.size)
        _flow.soak_pixels(
            self._standing,
            self._wet,
            st.cap,
            st.soak_rate,
            rows,
            cols,
            dt,
            taken,
            gained,
        )
        # (what is left standing no deeper than DRY, a rounding of what the
        # fibres took, goes in with the rest, as the flow's own steps have
        # it gone: no film of next to nothing stands to hold pigment)
        left = self._standing[rows, cols]
        film = (left > 0.0) & (left <= DRY)
        if film.any():
            self._wet[rows[film], cols[film]] += left[film]
            self._standing[rows[film], cols[film]] = 0.0
            gained[film] += left[film]
            taken[film] = 1.0
        self._soaked += float(np.sum(gained))
        layers = self.layers
        if layers is None:
            return
        # (and the top stratum under what still stands softens for that time)
        held = layers.held.slot[rows // TILE, cols // TILE]
        left = self._standing[rows, cols]
        under = (held >= 0) & (left > 0.0)
        if under.any():
            at = layers.held.at(rows[under], cols[under])
            lies = layers.count[at] > 0
            if lies.any():
                r, c = rows[under][lies], cols[under][lies]
                _soften(self, layers, r, c, left[under][lies], dt[under][lies])
        if not layers.wet_classes():
            return
        places = layers.wet.slot[rows // TILE, cols // TILE]
        placed = places >= 0
        rows, cols = rows[placed], cols[placed]
        args = (places[placed], rows % TILE, cols % TILE, rows, cols)
        for c in layers.wet_classes():
            suspended, settled = layers.suspended[c], layers.settled[c]
            assert suspended is not None and settled is not None
            _flow.exchange_pixels(
                suspended,
                settled,
                layers.fibres_of(c),
                *args,
                taken[placed],
                self._standing,
                dt[placed],
                ADSORB[c],
                LIFT[c],
                DRY,
                EMPTY,
            )

    def _book(self, rows, cols, water, pigment) -> None:
        """Count what a tool laid (above 0) and took back (below 0) at the
        pixels, water (mm) and pigment, what it did at each all told: in a
        touch, or, while a stroke is laid (:meth:`_stroke`), in the whole
        stroke. So that the books do not count again what changes places
        and comes back, however finely the stroke is cut: a dry brush that
        takes back, as its water and the paper's mix, some of what it laid
        a step before, and lays it again further on."""
        ledger = self._ledger
        if ledger is None:
            self._settle(water, pigment)
            return
        ledger.place(tiles_of(rows, cols))
        net = ledger.array("net", (2,), np.float64)
        net[ledger.at(rows, cols)] += np.stack([water, pigment], axis=1)

    def _settle(self, water, pigment) -> None:
        self._laid += float(np.sum(np.maximum(water, 0.0)))
        self._taken += float(np.sum(np.maximum(-water, 0.0)))
        self._pigment_laid += float(np.sum(np.maximum(pigment, 0.0)))
        self._pigment_taken += float(np.sum(np.maximum(-pigment, 0.0)))

    @contextmanager
    def _stroke(self) -> Generator[None, None, None]:
        """While a tool lays a stroke: its books are kept per pixel, and
        counted once it is laid (:meth:`_book`)."""
        rows, cols = _whole(self.height) // TILE, _whole(self.width) // TILE
        self._ledger = _Pool(rows, cols, reuse=False)
        try:
            yield
        finally:
            ledger, self._ledger = self._ledger, None
            if "net" in ledger.arrays:
                net = ledger.arrays["net"][: ledger.used]
                self._settle(net[..., 0], net[..., 1])

    @property
    def _resist(self) -> np.ndarray | None:
        """Closed faces, recomputed once after drawing, never per stroke
        of a dry tip or per time step."""
        if self._changed:
            self._closed = self._mask
            if self.drawing is not None:
                wax = self.drawing.wax()
                if wax.any():
                    self._closed = wax if self._mask is None else wax | self._mask
            self._changed = False
        return self._closed

    def _scrape(self, cut, load, capacity) -> None:
        """A blade removes the same fraction of the dried wash and its
        stain as of the paper surface. Leave baked glazes below the cut.
        Count what actually came off after rounding, in pixel units."""
        layers = self.layers
        if layers is None:
            return
        rows, cols = np.nonzero((cut > 0) & (self.standing == 0) & (self.wet == 0))
        where = layers.held.at(rows, cols)
        painted = where[0] >= 0
        if not painted.any():
            return
        at = tuple(x[painted] for x in where)
        share = cut[rows[painted], cols[painted]].astype(np.float64)
        pigment = [layers.stain, *layers.strata.levels()]
        offered = sum(float(np.sum(a[at][:, mt.IV] * share)) for a in pigment)
        if offered <= 0.0:
            return
        # The dry load stores K, S, volume and sheen. It takes matte
        # flakes, in the space left after lifting any drawing or pen ink.
        share *= np.clip((capacity - load[_drawing.IV]) / offered, 0.0, 1.0)
        keep = 1.0 - share[:, None]
        for a in pigment:
            before = a[at].astype(np.float64)
            a[at] = before * keep
            taken = (before - a[at]).sum(axis=0)
            load[: mt.IS + 1] += taken[: mt.IS + 1]
            load[_drawing.IV] += taken[mt.IV]
            self._pigment_taken += taken[mt.IV]
        for parts in layers.parts:
            for a in parts.levels():
                a[at] = a[at] * keep
        layers.count[tuple(x[share == 1.0] for x in at)] = 0

    def _paper_changed(self) -> None:
        self._changed = True
        self._paper_reads = None
        self._flowed = None

    def _reserve(self, where: np.ndarray) -> None:
        """Change the closed faces. Rebuild the wick coefficients when
        next needed, including faces of adjacent tiles."""
        self._mask = where if where.any() else None
        self._paper_changed()

    def _statics(self) -> _Statics:
        """What the flow reads of the paper, worked out once."""
        if self._paper_reads is None:
            self._paper_reads = _Statics(self)
        return self._paper_reads

    def _share(self, where: np.ndarray | None) -> np.ndarray:
        """``where`` as a share of the sheet, (H, W) float64 from 0 to 1."""
        if where is None:
            return np.ones((self.height, self.width))
        share = np.asarray(where, dtype=np.float64)
        if share.shape != (self.height, self.width):
            raise ValueError(
                f"where must be ({self.height}, {self.width}), the sheet's "
                f"size, not {share.shape}"
            )
        if not (np.isfinite(share).all() and share.min() >= 0 and share.max() <= 1):
            raise ValueError("where must be a share of each pixel, from 0 to 1")
        return share

    def _ensure_layers(self) -> _Layers:
        """The layers, made if there were none."""
        if self.layers is None:
            self.layers = _Layers(self.height, self.width)
        return self.layers


def _check_matter(matter) -> np.ndarray | None:
    if matter is None:
        return None
    carried = np.asarray(matter, dtype=np.float64)
    if carried.shape != (len(mt.CLASSES), mt.WET_PACK):
        raise ValueError(
            f"matter must be ({len(mt.CLASSES)}, {mt.WET_PACK}): a pack per "
            f"class of particle, not {carried.shape}"
        )
    if not (np.isfinite(carried).all() and carried.min() >= 0.0):
        raise ValueError("matter must be finite and not below 0")
    return carried


def _whole(n: int) -> int:
    """``n`` pixels rounded up to whole tiles."""
    return -(-n // TILE) * TILE


def _tiles_view(a: np.ndarray) -> np.ndarray:
    """A padded (rows, cols, ...) array of the sheet as (tile rows, TILE,
    tile cols, TILE, ...): a view, through which tiles are read and
    written."""
    rows, cols = a.shape[0] // TILE, a.shape[1] // TILE
    return a.reshape(rows, TILE, cols, TILE, *a.shape[2:])


def tiles_of(rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """The tiles (n, 2: tile row, tile column, in order) the pixels at
    ``rows`` and ``cols`` lie in, each once."""
    ty, tx = np.asarray(rows) // TILE, np.asarray(cols) // TILE
    if ty.size == 0:
        return np.zeros((0, 2), np.int64)
    span = int(tx.max()) + 1
    ids = np.unique(ty.astype(np.int64) * span + tx)
    return np.stack([ids // span, ids % span], axis=1)


def gather(a: np.ndarray, tiles: np.ndarray) -> np.ndarray:
    """The tiles ``tiles`` (each its tile row and column) of the padded sheet
    array ``a``, as (n, TILE, TILE, ...): a copy."""
    return _tiles_view(a)[tiles[:, 0], :, tiles[:, 1]]


def scatter(a: np.ndarray, tiles: np.ndarray, values: np.ndarray) -> None:
    """Write ``values`` (n, TILE, TILE, ...) into the tiles ``tiles`` of the
    padded sheet array ``a``."""
    _tiles_view(a)[tiles[:, 0], :, tiles[:, 1]] = values


#: A pool that tiles are given up from is made smaller, to the tiles it
#: holds, once they fill less than this share of it (so that a sheet
#: drying gives up the room its wet layer took as the strata take theirs).
SPARE = 0.75
#: And only once it would give up the room of more than this many tiles
#: (a pool smaller than that holds little, and is not copied for it).
ROOMY = 256
#: Tiles a pool copies at a time (bounds the memory a copy takes).
_COPIED = 256


class _Pool:
    """Tiles of the sheet, each given a place in arrays of (places, TILE,
    TILE, ...): ``slot`` maps each tile of the sheet to its place, -1 where
    it has none, and ``tiles`` each place to its tile (-1 where the place
    is free). Arrays are added with :meth:`array` and grow together; a new
    or freed place of each is zeros, or as its ``fresh`` makes it."""

    def __init__(self, rows: int, cols: int, reuse: bool):
        self.slot = np.full((rows, cols), -1, np.int64)
        self.tiles = np.full((0, 2), -1, np.int64)
        self.arrays: dict[str, np.ndarray] = {}
        self._fresh: dict[str, Callable[[np.ndarray], None] | None] = {}
        self._free: list[int] = []
        self._reuse = reuse
        self.used = 0

    def array(self, name: str, tail: tuple[int, ...], dtype, fresh=None) -> np.ndarray:
        """The pool's array ``name``, (places, TILE, TILE, *tail): made if
        there was none, each place zeros then given to ``fresh``."""
        if name not in self.arrays:
            a = np.zeros((len(self.tiles), TILE, TILE, *tail), dtype)
            if fresh is not None:
                fresh(a)
            self.arrays[name] = a
            self._fresh[name] = fresh
        return self.arrays[name]

    def place(self, tiles: np.ndarray) -> None:
        """Give each of ``tiles`` (n, 2) a place, if it has none."""
        if tiles.size == 0:
            return
        new = tiles[self.slot[tiles[:, 0], tiles[:, 1]] < 0]
        if new.size == 0:
            return
        places = []
        while self._free and len(places) < len(new):
            places.append(self._free.pop())
        more = len(new) - len(places)
        if self.used + more > len(self.tiles):
            self._grow(self.used + more)
        places += list(range(self.used, self.used + more))
        self.used += more
        at = np.asarray(places, np.int64)
        self.slot[new[:, 0], new[:, 1]] = at
        self.tiles[at] = new

    def free(self, places: np.ndarray) -> None:
        """Give up ``places``, made fresh."""
        if not self._reuse or places.size == 0:
            return
        for name, a in self.arrays.items():
            fresh = self._fresh[name]
            for first in range(0, places.size, _COPIED):
                at = places[first : first + _COPIED]
                if fresh is None:
                    a[at] = 0
                else:
                    made = np.zeros((at.size, *a.shape[1:]), a.dtype)
                    fresh(made)
                    a[at] = made
        tiles = self.tiles[places]
        self.slot[tiles[:, 0], tiles[:, 1]] = -1
        self.tiles[places] = -1
        self._free.extend(int(p) for p in sorted(places.tolist(), reverse=True))
        live = self.used - len(self._free)
        if live < SPARE * len(self.tiles) and len(self.tiles) - live > ROOMY:
            self._compact()

    def _compact(self) -> None:
        """Move the places in use to the front, keeping their order, and give
        up the room past a quarter more than them (so that a pool whose
        tiles come and go is not made smaller and larger again at every
        step): array by array, so that no more than one is ever held
        twice."""
        live = np.flatnonzero(self.tiles[: self.used, 0] >= 0)
        n = live.size
        size = max(n + n // 4, 16)
        for name in list(self.arrays):
            a = self.arrays[name]
            out = np.zeros((size, *a.shape[1:]), a.dtype)
            for first in range(0, n, _COPIED):
                some = live[first : first + _COPIED]
                out[first : first + some.size] = a[some]
            fresh = self._fresh[name]
            if fresh is not None:
                fresh(out[n:])
            self.arrays[name] = out
            del a
        tiles = np.full((size, 2), -1, np.int64)
        tiles[:n] = self.tiles[live]
        self.slot[tiles[:n, 0], tiles[:n, 1]] = np.arange(n)
        self.tiles = tiles
        self.used = n
        self._free = []

    def _grow(self, needed: int) -> None:
        # (a quarter more than it holds, not twice: a sheet wet all over
        # holds its pool and, while it grows, a copy of it; and no fewer
        # than 32 tiles more, so that a small pool does not grow at every
        # step of a stroke)
        size = max(needed, len(self.tiles) + max(len(self.tiles) // 4, 32))
        tiles = np.full((size, 2), -1, np.int64)
        tiles[: len(self.tiles)] = self.tiles
        old = len(self.tiles)
        self.tiles = tiles
        for name, a in self.arrays.items():
            out = np.zeros((size, *a.shape[1:]), a.dtype)
            out[:old] = a
            fresh = self._fresh[name]
            if fresh is not None:
                rest = out[old:]
                fresh(rest)
            self.arrays[name] = out

    def at(self, rows: np.ndarray, cols: np.ndarray):
        """The places in the pool of the pixels at sheet ``rows`` and
        ``cols`` (every one of which must lie in a tile with a place):
        (place, row in the tile, column in the tile)."""
        places = self.slot[rows // TILE, cols // TILE]
        return places, rows % TILE, cols % TILE


#: The classes of particle whose part of each stratum is held (the fine is
#: the rest).
_PARTS = (mt.DISSOLVED, mt.HEAVY)


def _lets_all_through(buried: np.ndarray) -> None:
    """Nothing buried: a film that lets all the light through."""
    buried[..., 2, :] = 1.0


class _Levels:
    """An array of the strata's pool kept a level of the strata at a time:
    as if (places, TILE, TILE, STRATA, size), float32, each level made when
    something is first stored at it (most of a sheet holds one stratum, or
    two). Indexed by (place, row, column), the levels of each, (n, STRATA,
    size); and by (place, row, column, level), (n, size)."""

    def __init__(self, pool: _Pool, name: str, size: int):
        self.pool, self.name, self.size = pool, name, size

    def level(self, k: int, make: bool = False) -> np.ndarray | None:
        name = f"{self.name}{k}"
        if make or name in self.pool.arrays:
            return self.pool.array(name, (self.size,), np.float32)
        return None

    def levels(self) -> list[np.ndarray]:
        """The levels made."""
        out = [self.level(k) for k in range(STRATA)]
        return [a for a in out if a is not None]

    def __getitem__(self, index) -> np.ndarray:
        p, r, c = index[:3]
        if len(index) == 4:
            k = np.broadcast_to(np.asarray(index[3]), np.shape(p))
            out = np.zeros((np.size(p), self.size), np.float32)
            for level in range(STRATA):
                a = self.level(level)
                at = k == level
                if a is not None and at.any():
                    out[at] = a[p[at], r[at], c[at]]
            return out
        out = np.zeros((np.size(p), STRATA, self.size), np.float32)
        for level in range(STRATA):
            a = self.level(level)
            if a is not None:
                out[:, level] = a[p, r, c]
        return out

    def __setitem__(self, index, values) -> None:
        p, r, c = index[:3]
        values = np.asarray(values)
        if len(index) == 4:
            k = np.broadcast_to(np.asarray(index[3]), np.shape(p))
            for level in range(STRATA):
                at = k == level
                if not at.any():
                    continue
                a = self.level(level, make=bool(values[at].any()))
                if a is not None:
                    a[p[at], r[at], c[at]] = values[at]
            return
        for level in range(STRATA):
            a = self.level(level, make=bool(values[:, level].any()))
            if a is not None:
                a[p, r, c] = values[:, level]

    def tiles(self, places: np.ndarray) -> np.ndarray:
        """The levels over the tiles at ``places`` of the pool (-1: none, all
        zeros): (n, TILE, TILE, STRATA, size)."""
        out = np.zeros((places.size, TILE, TILE, STRATA, self.size), np.float32)
        on = places >= 0
        for level in range(STRATA):
            a = self.level(level)
            if a is not None:
                out[on, :, :, level] = a[places[on]]
        return out


class _Layers:
    """The matter on a sheet, held over the tiles of it (:data:`TILE` px
    square) that water has reached.

    The wet layer, float64 (it changes by small amounts at every step),
    over the tiles water is within reach of now (``wet``, a :class:`_Pool`
    whose places are given up as the tiles dry): for each class of particle
    (:data:`murex.matter.CLASSES`), the matter suspended in the water and
    what has settled on the paper and is still wet, each (places, TILE,
    TILE, WET_PACK) or None until that class is laid; and what the fibres
    have taken with the water of a pixel still wet (``soaked``, and for the
    classes that run in it, ``running``: see :attr:`running`).

    What stays, float32 (it changes once, when a pixel dries), over every
    tile where matter has dried or a tool has touched (``held``): the
    strata on the paper, as if (places, TILE, TILE, STRATA, STRATUM_PACK),
    and the part of each that is of the dissolved class and of the heavy
    (``parts``; the fine is the rest), each kept a level at a time, made
    when anything first lies at that level (:class:`_Levels`); ``count``
    of them at each pixel, from the paper up; the stain in the fibres,
    (places, TILE, TILE, STRATUM_PACK); and what is buried under the
    strata, baked into how it is seen: a film's reflectance from above and
    from below and its transmittance, (places, TILE, TILE, 3, N_BANDS), or
    None until it is first needed. ``buried_volume`` is the pigment baked,
    which is no longer kept per pixel. :meth:`sheet` gives any of them over
    the whole
    sheet."""

    def __init__(self, height: int, width: int):
        self.height, self.width = height, width
        rows, cols = _whole(height) // TILE, _whole(width) // TILE
        self.wet = _Pool(rows, cols, reuse=True)
        self.held = _Pool(rows, cols, reuse=False)
        # A soluble stain separate from the permanent one. Its solvent
        # evaporates, but a later touch can still dissolve the dye.
        self.spirit: _Pool | None = None
        self.washable = False
        self.thickens = False
        self._strata = _Levels(self.held, "strata", mt.STRATUM_PACK)
        self._parts = [_Levels(self.held, f"part{c}", mt.WET_PACK) for c in _PARTS]
        self.buried_volume = 0.0
        self._classes = [False] * len(mt.CLASSES)
        self._runs = [False] * len(mt.CLASSES)
        self._has_buried = False

    # -- the arrays --------------------------------------------------------

    @property
    def suspended(self) -> list[np.ndarray | None]:
        return [self._wet_of("suspended", c) for c in range(len(mt.CLASSES))]

    @property
    def settled(self) -> list[np.ndarray | None]:
        return [self._wet_of("settled", c) for c in range(len(mt.CLASSES))]

    @property
    def soaked(self) -> np.ndarray | None:
        return self.wet.arrays.get("soaked")

    @property
    def running(self) -> list[np.ndarray | None]:
        """What the fibres' water holds of each class that runs in it (matter
        with RUN), carried as it wicks, or None where no such matter was
        laid: what goes into the fibres of that class goes here, not into
        ``soaked``."""
        return [
            self.wet.arrays.get(f"running{c}") if self._runs[c] else None
            for c in range(len(mt.CLASSES))
        ]

    def fibres_of(self, c: int) -> np.ndarray:
        """Where what class ``c`` gives the fibres goes: its running pack, or
        ``soaked``."""
        a = self.running[c]
        if a is None:
            a = self.soaked
        assert a is not None
        return a

    def fibre_packs(self) -> list[np.ndarray]:
        """``soaked`` and every running pack: what the fibres' water holds."""
        return [a for a in [self.soaked, *self.running] if a is not None]

    def _wet_of(self, what: str, c: int) -> np.ndarray | None:
        return self.wet.arrays.get(f"{what}{c}") if self._classes[c] else None

    @property
    def strata(self) -> _Levels:
        return self._strata

    @property
    def parts(self) -> list[_Levels]:
        """The strata's parts of the dissolved and the heavy class."""
        return self._parts

    def parts_at(self, where) -> np.ndarray:
        """The dissolved and heavy parts of the strata at ``where``, (n, 2,
        WET_PACK), float64."""
        return np.stack([part[where].astype(np.float64) for part in self._parts], 1)

    def set_parts(self, where, parts: np.ndarray) -> None:
        """Store the dissolved and heavy parts ``parts`` (n, 2, WET_PACK) of
        the strata at ``where``."""
        for i, part in enumerate(self._parts):
            part[where] = parts[:, i]

    @property
    def count(self) -> np.ndarray:
        return self.held.array("count", (), np.uint8)

    @property
    def stain(self) -> np.ndarray:
        return self.held.array("stain", (mt.STRATUM_PACK,), np.float32)

    @property
    def buried(self) -> np.ndarray | None:
        if not self._has_buried:
            return None
        return self.held.arrays["buried"]

    @property
    def buried_skin(self) -> np.ndarray | None:
        """The skin of what is buried, as ``murex._surface_render._skins``
        has the strata baked into it from the top down: per pixel, the share
        of it under a skin, that share times the skin's index, and the share
        they leave open as 1 less it (zeros where nothing is baked), or None
        until the first is baked."""
        if not self._has_buried:
            return None
        return self.held.arrays["buried_skin"]

    def make_buried(self) -> np.ndarray:
        """What is buried, made if nothing was: letting all through."""
        self._has_buried = True
        return self.held.array("buried", (3, sp.N_BANDS), np.float32, _lets_all_through)

    def suspended_of(self, c: int, comes: np.ndarray | None = None) -> np.ndarray:
        """The suspended matter of class ``c``, made if there was none (with
        what settles of it, and what the fibres take); and, if what
        ``comes`` (packs of class ``c``) holds matter that runs in the
        fibres' water, its running pack."""
        if not self._classes[c]:
            self._classes[c] = True
            for what in ("suspended", "settled"):
                self.wet.array(f"{what}{c}", (mt.WET_PACK,), np.float64)
            self.wet.array("soaked", (mt.WET_PACK,), np.float64)
        if comes is not None:
            if not self._runs[c] and (np.asarray(comes)[..., mt.IRUN] > 0.0).any():
                self._runs[c] = True
                self.wet.array(f"running{c}", (mt.WET_PACK,), np.float64)
            if not self.thickens and (np.asarray(comes)[..., mt.IBODY] > 0.0).any():
                self.thickens = True
        return self.wet.arrays[f"suspended{c}"]

    def wet_classes(self) -> list[int]:
        return [c for c in range(len(mt.CLASSES)) if self._classes[c]]

    # -- the tiles ---------------------------------------------------------

    def place(self, tiles: np.ndarray) -> None:
        """Hold the wet layer over ``tiles`` (n, 2)."""
        if self.wet_classes():
            self.wet.place(tiles)

    def hold(self, tiles: np.ndarray) -> None:
        """Hold the strata over ``tiles`` (n, 2)."""
        self.held.place(tiles)

    def keep_only(self, active: np.ndarray) -> None:
        """Give up the wet layer's places of the tiles not marked in
        ``active`` (tile rows, tile cols), where nothing is left in it."""
        tiles = self.wet.tiles[: self.wet.used]
        placed = tiles[:, 0] >= 0
        idle = np.flatnonzero(placed & ~active[tiles[:, 0], np.maximum(tiles[:, 1], 0)])
        if idle.size == 0:
            return
        empty = np.ones(idle.size, bool)
        for a in self.wet.arrays.values():
            for first in range(0, idle.size, _COPIED):
                some = slice(first, first + _COPIED)
                at = idle[some]
                empty[some] &= ~a[at].reshape(at.size, -1).any(axis=1)
        self.wet.free(idle[empty])

    def sheet(self, name: str) -> np.ndarray:
        """The array ``name`` (``"strata"``, ``"count"``, ``"stain"``,
        ``"buried"``, ``"soaked"``, ``"suspended0"``...) over the whole
        sheet, (height, width, ...): zeros (or, buried, letting all
        through) where nothing is held."""
        if name in ("count", "stain"):
            getattr(self, name)  # (made if it was not)
        if name == "strata" or name in (f"part{c}" for c in _PARTS):
            levels = (
                self._strata
                if name == "strata"
                else self._parts[_PARTS.index(int(name[4:]))]
            )
            rows, cols = self.held.slot.shape
            out = np.zeros((rows * TILE, cols * TILE, STRATA, levels.size), np.float32)
            used = np.flatnonzero(self.held.tiles[: self.held.used, 0] >= 0)
            if used.size:
                scatter(out, self.held.tiles[used], levels.tiles(used))
            return out[: self.height, : self.width]
        if name == "buried" and self.buried is None:
            out = np.zeros((self.height, self.width, 3, sp.N_BANDS), np.float32)
            out[..., 2, :] = 1.0
            return out
        pool = self.held if name in self.held.arrays else self.wet
        if self.spirit is not None and name in self.spirit.arrays:
            pool = self.spirit
        a = pool.arrays[name]
        rows, cols = pool.slot.shape
        out = np.zeros((rows * TILE, cols * TILE, *a.shape[3:]), a.dtype)
        if name == "buried":
            out[..., 2, :] = 1.0
        used = np.flatnonzero(pool.tiles[: pool.used, 0] >= 0)
        if used.size:
            scatter(out, pool.tiles[used], a[used])
        return out[: self.height, : self.width]


class _Statics:
    """What the flow reads of a surface's paper, over the sheet padded to
    whole tiles, in float64, worked out for each tile the first time the
    flow or a tool comes within reach of it (:meth:`cover`), and zero
    elsewhere (``cap`` too: read none of them over a tile before it is
    covered): the arrays are the sheet's size, but only the tiles covered
    take memory. The water its fibres hold when full (``cap``, mm; 1 in the
    padding of a covered tile, which no water reaches), how fast water
    soaks into them (``soak_rate``: the square of what they hold grows by
    it a second, Lucas-Washburn slowed by the sizing), how fast the water
    in them wicks to the next pixel along x and along y (``wick_x``,
    ``wick_y``: the diffusivity where they are full over the square of a
    pixel, a second), and the paper's relief, mm (``relief``)."""

    def __init__(self, s: Surface):
        self.s = s
        shape = (_whole(s.height), _whole(s.width))
        # (np.zeros: the pages of a tile no one covers are never touched)
        self.cap = np.zeros(shape)
        self.soak_rate = np.zeros(shape)
        self.wick_x = np.zeros(shape)
        self.wick_y = np.zeros(shape)
        # One extra conductance per diagonal in use, keyed by the column
        # step going down the sheet. Ordinary papers need neither.
        self.diagonal: dict[int, np.ndarray] = {}
        self.relief = np.zeros(shape)
        self.closed = None if s._resist is None else np.zeros(shape, bool)
        self.cut = None if s.drawing is None else np.zeros(shape, bool)
        self._lying = np.zeros(shape)
        self._cos: float | None = None
        self.ready = np.zeros((shape[0] // TILE, shape[1] // TILE), bool)

    def cover(self, tiles: np.ndarray) -> None:
        """Work out the tiles ``tiles`` (n, 2: tile row, tile column) and
        the tiles about each, where they are not yet."""
        rows, cols = self.ready.shape
        near = np.concatenate(
            [tiles + np.array([dy, dx]) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        )
        inside = (
            (near[:, 0] >= 0)
            & (near[:, 0] < rows)
            & (near[:, 1] >= 0)
            & (near[:, 1] < cols)
        )
        near = near[inside]
        new = near[~self.ready[near[:, 0], near[:, 1]]]
        if new.size == 0:
            return
        new = np.unique(new, axis=0)
        for first in range(0, len(new), _COPIED):
            self._work_out(new[first : first + _COPIED])
        self.ready[new[:, 0], new[:, 1]] = True

    def _work_out(self, tiles: np.ndarray) -> None:
        s = self.s
        maps, H, W = s.maps, s.height, s.width
        y, x = np.mgrid[0:TILE, 0:TILE]
        r = tiles[:, 0, None, None] * TILE + y
        c = tiles[:, 1, None, None] * TILE + x
        on = (r < H) & (c < W)
        r, c = np.minimum(r, H - 1), np.minimum(c, W - 1)

        def read(a):
            return np.asarray(a[r, c], dtype=np.float64)

        def put(out, values, fill=0.0):
            scatter(out, tiles, np.where(on, values, fill))

        def wick(out, values, dr, dc):
            # A coefficient belongs to a face. Close it from either end,
            # also along an oblique fibre crossing a tile boundary.
            mask = s._resist
            if mask is not None:
                other = mask[np.minimum(r + dr, H - 1), np.clip(c + dc, 0, W - 1)]
                values = np.where(mask[r, c] | other, 0.0, values)
            put(out, values)

        put(self.cap, read(maps.capacity), 1.0)
        if self.closed is not None and s._resist is not None:
            put(self.closed, s._resist[r, c], False)
        if self.cut is not None and s.drawing is not None:
            put(self.cut, s.drawing.rough[r, c] > 0.0, False)
        sizing = read(maps.sizing)
        porosity = read(maps.porosity)
        # (Lucas-Washburn: the square of the coefficient, slowed by the
        # sizing; into the sheet the water fills its pores as it goes)
        lw = WICKING**2 * SIZED**sizing
        # Scraping breaks the size at the face. Water that enters still
        # wicks along sized fibres deeper in the sheet (estimate). Using
        # the exposed face for a whole lateral bond would also make the
        # result depend on which end of that bond was cut.
        entry = lw if s.drawing is None else WICKING**2 * SIZED ** s._sizing(r, c)
        put(self.soak_rate, porosity**2 * entry)
        angle = read(maps.fibre_angle)
        ratio = np.sqrt(read(maps.fibre_ratio))
        cos, sin = np.cos(angle), np.sin(angle)
        along_x = cos**2 * ratio + sin**2 / ratio
        along_y = sin**2 * ratio + cos**2 / ratio
        full = WICK_SHAPE * lw * s.px_per_mm**2
        if angle.any():
            # In units of one pixel a step (dc, 1) contributes its
            # conductance to both axial entries and dc times that much to
            # the mixed entry. Allow for rounding of axes in the float32 map.
            cross = (ratio - 1 / ratio) * cos * sin
            cross[np.abs(cos * sin) <= np.finfo(np.float32).eps] = 0.0
            # For extreme ratios the nearest neighbours cannot represent
            # the tensor with positive weights. Add just enough isotropic
            # diffusion to keep the axis and avoid a negative conductance.
            share = np.minimum(np.abs(cross), np.minimum(along_x, along_y))
            along_x = np.where(ratio == 1, 1.0, along_x - share)
            along_y = np.where(ratio == 1, 1.0, along_y - share)
            for dc in (1, -1):
                part = np.maximum(dc * cross, 0.0)
                if part.any():
                    if dc not in self.diagonal:
                        self.diagonal[dc] = np.zeros_like(self.wick_x)
                    wick(self.diagonal[dc], full * part, 1, dc)
        wick(self.wick_x, full * along_x, 0, 1)
        wick(self.wick_y, full * along_y, 1, 0)
        put(self.relief, s.relief((r, c)))
        if self._cos is not None:
            scatter(self._lying, tiles, self._cos * gather(self.relief, tiles))

    def lying(self, cos_tilt: float) -> np.ndarray:
        """What the water lies on: the relief, as high as it is across a
        board whose tilt has this cosine (over the tiles covered)."""
        if self._cos != cos_tilt:
            self._cos = cos_tilt
            ty, tx = np.nonzero(self.ready)
            tiles = np.stack([ty, tx], axis=1).astype(np.int64)
            for first in range(0, len(tiles), _COPIED):
                some = tiles[first : first + _COPIED]
                scatter(self._lying, some, cos_tilt * gather(self.relief, some))
        return self._lying


#: Whether the flow's kernels have been checked against the band count.
_CHECKED = []


class _Area:
    """The tiles a step works on, and their runs along the rows and down
    the columns: ``tiles`` (n, 3: tile row, tile column, place in the wet
    layer or -1), ``lines`` (row, first column, past the last) and
    ``chunks`` (first column, past the last, first row, past the last), on
    a sheet ``height`` by ``width`` px."""

    def __init__(self, active: np.ndarray, places: np.ndarray, height: int, width: int):
        ty, tx = np.nonzero(active)
        self.map = active
        self.tiles = np.stack([ty, tx, places[ty, tx]], axis=1).astype(np.int64)
        self.pixels = len(ty) * TILE * TILE
        # the runs of tiles along each row of tiles, and down each column
        lines, chunks = [], []
        for t_row, a, b in _runs(active):
            r0, r1 = t_row * TILE, min((t_row + 1) * TILE, height)
            c0, c1 = a * TILE, min(b * TILE, width)
            rows = np.arange(r0, r1)
            lines.append(
                np.stack([rows, np.full_like(rows, c0), np.full_like(rows, c1)], 1)
            )
        for t_col, a, b in _runs(active.T):
            r0, r1 = a * TILE, min(b * TILE, height)
            first, end = t_col * TILE, min((t_col + 1) * TILE, width)
            cut = range(first, end, _flow.CHUNK)
            chunks.extend((c, min(c + _flow.CHUNK, end), r0, r1) for c in cut)
        self.lines = np.concatenate(lines).astype(np.int64)
        self.chunks = np.asarray(chunks, np.int64)
        # (the lines and columns that end at the sheet's edges, which water
        # runs off)
        L = self.lines
        self.left = L[L[:, 1] == 0, 0]
        self.right = L[L[:, 2] == width, 0]
        C = self.chunks
        self.top = _columns_of(C[C[:, 2] == 0])
        self.bottom = _columns_of(C[C[:, 3] == height])


class _Edge:
    """The faces between a :class:`_Region` and the pixels about it: for
    each, the region's pixel (its index) and the row and column of the one
    outside (``pixels``), the water the trial moved across it into the
    region (``flux``, mm over a pixel, less than none where it left), and
    where it is in the faces' arrays (``axis``: 0 along the rows, 1 down the
    columns; ``fr``, ``fc``) with its flux there (``signed``)."""

    def __init__(self, pixels, flux, axis, fr, fc, signed):
        self.pixels, self.flux = pixels, flux
        self.axis, self.fr, self.fc, self.signed = axis, fr, fc, signed


class _Region:
    """The pixels where a step of the water moves fast: every pixel within
    FAST_AROUND px (a square) of those given (``rows``, ``cols``), on a
    sheet ``height`` by ``width`` px: set by the pixels, so that the same
    wash moved by whole pixels, or tiled otherwise, has the same region.
    Its ``n`` pixels, ``rows`` and ``cols``, in the order of the sheet, in
    arrays with room for ``room`` (the region grows as its water runs on)."""

    def __init__(self, rows, cols, height: int, width: int, room: int):
        self.height, self.width, self.room = height, width, room
        self._take(np.zeros(0, np.int64), np.zeros(0, np.int64), rows, cols)

    def _take(self, rows, cols, more_rows, more_cols) -> None:
        """The pixels ``rows``, ``cols`` and those within FAST_AROUND px of
        ``more_rows``, ``more_cols``."""
        d, H, W = FAST_AROUND, self.height, self.width
        every_r = np.concatenate([rows, more_rows])
        every_c = np.concatenate([cols, more_cols])
        r0, c0 = max(int(every_r.min()) - d, 0), max(int(every_c.min()) - d, 0)
        r1 = min(int(every_r.max()) + d + 1, H)
        c1 = min(int(every_c.max()) + d + 1, W)
        seed = np.zeros((r1 - r0 + 2 * d, c1 - c0 + 2 * d), bool)
        seed[more_rows - r0 + d, more_cols - c0 + d] = True
        # (a square about each: along the rows, then down the columns)
        wide = np.zeros_like(seed)
        for step in range(-d, d + 1):
            wide[:, d:-d] |= seed[:, d + step : seed.shape[1] - d + step]
        grown = np.zeros_like(seed)
        for step in range(-d, d + 1):
            grown[d:-d] |= wide[d + step : seed.shape[0] - d + step]
        grown = grown[d:-d, d:-d]
        grown[rows - r0, cols - c0] = True
        self.box, self.mask = (r0, c0), grown
        iy, ix = np.nonzero(grown)
        self.n = iy.size
        room = max(self.room, self.n)
        self.rows = np.zeros(room, np.int64)
        self.cols = np.zeros(room, np.int64)
        self.rows[: self.n] = iy + r0
        self.cols[: self.n] = ix + c0

    def edge_for(self, fx, fy, h) -> _Edge:
        """The faces of the region's edge (:meth:`edge`), the region first
        grown down the water's way until no pixel outside it was given more
        water across its edge in the trial (``fx``, ``fy``) than it holds
        after it (``h``): what the region owes it, it can always give back."""
        while True:
            edge = self.edge(fx, fy)
            out = edge.flux < 0.0
            if not out.any():
                return edge
            where = edge.pixels[out, 1] * self.width + edge.pixels[out, 2]
            places, at = np.unique(where, return_inverse=True)
            given = np.zeros(places.size)
            np.add.at(given, at, -edge.flux[out])
            pr, pc = places // self.width, places % self.width
            over = given > h[pr, pc]
            if not over.any():
                return edge
            n = self.n
            self._take(self.rows[:n], self.cols[:n], pr[over], pc[over])

    def _faces(self):
        """Each pixel's faces, as (axis, row and column in the faces'
        arrays, the neighbour's row and column, and the sign that makes a
        flux there one into the pixel)."""
        r, c = self.rows[: self.n], self.cols[: self.n]
        yield 0, r, c, r, c - 1, 1.0
        yield 0, r, c + 1, r, c + 1, -1.0
        yield 1, r, c, r - 1, c, 1.0
        yield 1, r + 1, c, r + 1, c, -1.0

    def edge(self, fx, fy) -> _Edge:
        """The faces between the region and the pixels about it on the
        sheet across which the trial moved water (``fx``, ``fy``)."""
        H, W = self.height, self.width
        (r0, c0), mine = self.box, self.mask
        parts = []
        for axis, fr, fc, qr, qc, sign in self._faces():
            on = (qr >= 0) & (qr < H) & (qc >= 0) & (qc < W)
            y, x = qr[on] - r0, qc[on] - c0
            inside = (y >= 0) & (y < mine.shape[0]) & (x >= 0) & (x < mine.shape[1])
            ours = np.zeros(y.size, bool)
            ours[inside] = mine[y[inside], x[inside]]
            on[on] = ~ours
            flux = (fx if axis == 0 else fy)[fr, fc]
            on &= flux != 0.0
            index = np.flatnonzero(on)
            parts.append(
                (
                    np.stack([index, qr[on], qc[on]], axis=1),
                    sign * flux[on],
                    np.full(index.size, axis),
                    fr[on],
                    fc[on],
                    flux[on],
                )
            )
        joined = [np.concatenate([p[i] for p in parts]) for i in range(6)]
        return _Edge(joined[0].astype(np.int64), *joined[1:])

    def close(self, fx, fy) -> None:
        """No water crosses any face of the region in ``fx`` and ``fy`` (the
        sheet's edge from it among them)."""
        for axis, fr, fc, _, _, _ in self._faces():
            (fx if axis == 0 else fy)[fr, fc] = 0.0

    def open(self, fx, fy, edge: _Edge) -> None:
        """Put back the trial's fluxes across the region's edge."""
        for axis, faces in ((0, fx), (1, fy)):
            on = edge.axis == axis
            faces[edge.fr[on], edge.fc[on]] = edge.signed[on]


def _runs(mask: np.ndarray):
    """The runs of set cells along each row of ``mask``: (row, first, past
    the last)."""
    padded = np.zeros((mask.shape[0], mask.shape[1] + 2), np.int8)
    padded[:, 1:-1] = mask
    d = np.diff(padded, axis=1)
    starts, stops = np.nonzero(d == 1), np.nonzero(d == -1)
    return zip(starts[0].tolist(), starts[1].tolist(), stops[1].tolist(), strict=True)


def _one_by_one(chunks: np.ndarray) -> np.ndarray:
    """``chunks``, a column each."""
    if chunks.size == 0:
        return chunks.reshape(0, 4)
    cols = _columns_of(chunks)
    width = chunks[:, 1] - chunks[:, 0]
    rows = np.repeat(chunks[:, 2:], width, axis=0)
    return np.stack([cols, cols + 1, rows[:, 0], rows[:, 1]], axis=1)


def _columns_of(chunks: np.ndarray) -> np.ndarray:
    """The columns of ``chunks``."""
    if chunks.size == 0:
        return np.zeros(0, np.int64)
    return np.concatenate([np.arange(c0, c1) for c0, c1, _, _ in chunks])


class _Run:
    """The steps of a wait on a surface."""

    def __init__(self, surface: Surface):
        if not _CHECKED:
            mt.check_compiled()
            _CHECKED.append(True)
        self.s = surface
        self.dx = 1.0 / surface.px_per_mm
        # (how far the vapour's window reaches, in pixels: a count from a
        # length, kept from hanging on its last bit)
        self.reach = max(whole_floor(EDGE_REACH * surface.px_per_mm), 1)
        self.near = max(whole_floor(EDGE_NEAR * surface.px_per_mm), 1)
        #: How far, px, the step's work reaches past any water (a square):
        #: no water goes further in a step (:func:`murex._flow.openness`;
        #: twice as far after a step with a fast region).
        self.margin = max(self.reach, self.near) + 2
        # (the last step that moved standing water: how long it was, the
        # largest share of any pixel's water it took, how long water of a
        # fast region took to reach the edge of its reach and whether it had
        # one; kept by the surface from one wait to the next, so that how a
        # wait is cut shows as little as it can)
        self.last: tuple[float, float, float, bool] | None = surface._flowed
        #: Whether the last step had a fast region: then the tiles worked on
        #: reach three times as far (:meth:`_area`), and the step's reach
        #: moves on with the water at each of its cuts (:meth:`_Work._flow`).
        self.fast = self.last is not None and self.last[3]
        # (the tiles the last step worked on: water does not leave them)
        self.active: np.ndarray | None = None

    # -- the tiles worked on -------------------------------------------------

    def _area(self) -> _Area | None:
        """The tiles within reach of water now (:attr:`margin`), or None if
        the sheet is dry: found over the whole sheet at the start of a wait
        (water may have been laid), then over the last step's tiles."""
        s = self.s
        rows, cols = s._scratch.tile_shape
        if self.active is None:
            ty, tx = np.mgrid[0:rows, 0:cols]
            candidates = np.stack([ty.ravel(), tx.ravel()], axis=1).astype(np.int64)
        else:
            candidates = self.active
        boxes = np.empty((len(candidates), 4), np.int64)
        kernels = _Kernels(len(candidates) * TILE * TILE < PARALLEL_FROM)
        kernels.tile_boxes(s._standing, s._wet, candidates, boxes)
        if not (boxes[:, 0] >= 0).any():
            return None
        active = np.zeros((rows, cols), bool)
        # (where a fast region ran, three times as far: its water may run
        # twice as far as elsewhere in the next step (:meth:`_Work.longest`),
        # and what the step reads about it after, evaporation's window and
        # the wicking, must lie in the tiles however they fall; elsewhere
        # the water moves a pixel or two)
        margin = self.margin * (3 if self.fast else 1)
        # A map with both diagonal directions can reach one pixel further
        # than a single diagonal after the row and column sweeps.
        if any(s.maps.fibre_angle.strides):
            margin += 1
        _flow.mark_reach(boxes, margin, rows, cols, s.height, s.width, active)
        ty, tx = np.nonzero(active)
        self.active = np.stack([ty, tx], axis=1).astype(np.int64)
        layers = s.layers
        places = np.full((rows, cols), -1, np.int64)
        if layers is not None:
            layers.place(self.active)
            layers.keep_only(active)
            places = layers.wet.slot
        return _Area(active, places, s.height, s.width)

    def until(self, seconds: float) -> float:
        """Run for ``seconds`` (``math.inf``: until the sheet is dry).
        Returns the seconds run."""
        s = self.s
        done = 0.0
        while seconds - done > 0.0:
            area = self._area()
            if area is None:
                return seconds if math.isfinite(seconds) else done
            work = _Work(self, area)
            rate = s.air.rate
            longest = work.longest(rate)
            if not math.isfinite(seconds):
                remaining = longest if longest < math.inf else STEP_DAMP
            else:
                remaining = seconds - done
            count = 1 if longest >= remaining else steps(remaining, longest)
            dt = remaining if count == 1 else remaining / count
            changed = work.step(dt, rate)
            s._flowed = self.last
            done = seconds if (count == 1 and math.isfinite(seconds)) else done + dt
            if not changed and seconds - done > 0.0:
                # (in saturated air, nothing moved: the water stays as it is,
                # and the rest of the wait is one step, for what settles)
                work = _Work(self, area)
                work.longest(rate)
                work.step(seconds - done, rate)
                return seconds
        return done


class _Kernels:
    """The flow's kernels (``murex._flow``), each parallel or, for a small
    area, its twin on one core."""

    def __init__(self, serial: bool):
        self.serial = serial

    def __getattr__(self, name: str):
        kernel = getattr(_flow, name)
        return kernel.serial if self.serial else kernel


class _Scratch:
    """Room the flow works in over a sheet, padded to whole tiles, kept from
    one step to the next: each array is written over the tiles a step works
    on before it is read there, and nowhere else."""

    def __init__(self, height: int, width: int):
        self.shape = (_whole(height), _whole(width))
        self.tile_shape = (self.shape[0] // TILE, self.shape[1] // TILE)
        self._arrays: dict[tuple[str, tuple[int, int]], np.ndarray] = {}

    def __call__(
        self, name: str, rows: int = 0, cols: int = 0, dtype: Any = np.float64
    ):
        """The array ``name``, the padded sheet's size plus ``rows`` and
        ``cols``."""
        key = (name, (rows, cols))
        if key not in self._arrays:
            shape = (self.shape[0] + rows, self.shape[1] + cols)
            self._arrays[key] = np.zeros(shape, dtype)
        return self._arrays[key]


class _Work:
    """One step over the tiles within reach of water: what it reads of the
    surface, and room to work."""

    def __init__(self, run: _Run, area: _Area):
        self.run = run
        s = self.s = run.s
        self.area = area
        self.tiles = area.tiles
        self.h = s._standing
        self.w = s._wet
        self.k = _Kernels(area.pixels < PARALLEL_FROM)
        self.diagonals: dict[int, np.ndarray] = {}
        self.room = s._scratch
        statics = self.statics = s._statics()
        statics.cover(self.tiles[:, :2])
        tilt = math.radians(s.tilt)
        self.cos_tilt = math.cos(tilt)
        # (what the water lies on, as high as it is across the board; and how
        # far the board falls from a row to the next)
        self.b = statics.lying(self.cos_tilt)
        self.drop = math.sin(tilt) * run.dx
        self.op = self.room("open")
        self.laid = s._laid_share
        self.pin = np.array([PIN_FROM, PIN_FULL, INERTIA_DEPTH])
        self.flowed: tuple[np.ndarray, np.ndarray] | None = None
        # (how long water of a fast region took to reach the edge of the
        # step's reach, s: none did)
        self.reached = math.inf
        self.layers = s.layers
        self.classes = [] if self.layers is None else self.layers.wet_classes()

    def gather(self, a: np.ndarray) -> np.ndarray:
        return gather(a, self.tiles)

    def scatter(self, a: np.ndarray, values: np.ndarray) -> None:
        scatter(a, self.tiles, values)

    def _marks(self, reach, h) -> None:
        if self.statics.closed is not None:
            # Only visit the wax and masking fluid in active tiles.
            values = self.gather(reach)
            values[self.gather(self.statics.closed)] = 2
            self.scatter(reach, values)
        # Resolve the thin film that feeds the exposed fibres along
        # a cut. Halve the evaporation step until it is gone (estimate).
        cut = self.statics.cut
        if cut is not None and (self.gather(cut) & (self.gather(h) > 0)).any():
            self.s._step_share = min(self.s._step_share, 0.5)

    def longest(self, rate: float) -> float:
        """How long the next step may be."""
        area, k = self.area, self.k
        h, w = self.h, self.w
        per_line = np.zeros(len(area.lines))
        longest = math.inf
        standing = bool((self.gather(h) > 0.0).any())
        if standing:
            # (how far water may go in this step: a square of ``margin``
            # about every wet pixel, the same wherever the tiles fall; twice
            # that after a step with a fast region, whose drips run)
            along = self.room("along", dtype=np.uint8)
            reach = self.room("reach", dtype=np.uint8)
            go = self.run.margin * (2 if self.run.fast else 1)
            k.reach_rows(h, w, area.lines, go, along)
            k.reach_columns(along, area.chunks, go, reach)
            self._marks(reach, h)
            self._openness()
            last = self.run.last
            if last is None:
                # (the first step: as far as the water would move at the
                # speed it has now, which overstates it where the levelling
                # is fast, as the implicit step damps it)
                g_nu = mt.GRAVITY / (3.0 * mt.KINEMATIC_VISCOSITY)
                k.flow_rates(
                    h,
                    self.b,
                    self.drop,
                    self.op,
                    self.pin,
                    self.cos_tilt,
                    g_nu,
                    self.run.dx,
                    self.s.height,
                    area.lines,
                    per_line,
                )
                fastest = float(per_line.max())
                if fastest > 0.0:
                    longest = min(longest, COURANT / fastest)
            else:
                # (after: as far as the last step moved it, at most twice as
                # long as that one)
                dt, share, reached, _ = last
                grown = 2.0 * dt
                if share > 0.0:
                    grown = min(grown, dt * MOVED / share)
                # (and no longer than water of a fast region took to reach
                # the edge of the step's reach, which it may not cross)
                longest = min(longest, grown, reached)
        st = self.statics
        if standing and self.run.last is None and not self.gather(w).any():
            # On dry paper the first wick follows a soak. Estimate its
            # rate with the water that could enter during the proposed
            # step. Otherwise the first step can cross a sharp front on
            # unsized paper before the wicking limit ever sees it.
            w = self.room("first wet")
            fills = np.sqrt(self.gather(st.soak_rate) * min(longest, STEP))
            self.scatter(
                w, np.minimum(fills, np.minimum(self.gather(h), self.gather(st.cap)))
            )
        k.wick_rates(
            w,
            st.cap,
            st.wick_x,
            st.wick_y,
            WICK_POWER,
            self.s.height,
            area.lines,
            per_line,
        )
        moving = float(per_line.max())
        for dc in (1, -1):
            if dc in st.diagonal:
                runs = _flow.diagonals(
                    area.lines,
                    area.map,
                    self.s.height,
                    self.s.width,
                    dc,
                    len(self.tiles),
                )
                if len(runs):
                    self.diagonals[dc] = runs
                    rates = np.empty(len(runs))
                    k.diagonal_rates(
                        w, st.cap, st.diagonal[dc], WICK_POWER, runs, dc, rates
                    )
                    moving = max(moving, float(rates.max()))
        if w is not self.w:
            # wick_rates reads one row beyond the last line of a tile.
            self.scatter(w, np.array(0.0))
        if moving > 0.0:
            longest = min(longest, WICK_COURANT / moving)
        if rate > 0.0:
            longest = min(longest, STEP * self.s._step_share if standing else STEP_DAMP)
        self.standing = standing
        return longest

    def _paste(self) -> tuple[np.ndarray, ...]:
        """All pools carrying binder, with the same slots as the water."""
        return tuple(self._matter(c)[i] for i in (0, 1) for c in self.classes)

    def _openness(self):
        """Compute on fresh paper openness so a second cut never applies
        the previous cut's thickening twice."""
        self.k.openness(
            self.w,
            self.statics.cap,
            self.s._sheltered,
            self.laid,
            self.room("reach", dtype=np.uint8),
            OPEN_FROM,
            OPEN_FULL,
            self.tiles,
            self.op,
        )
        layers = self.layers
        if layers is not None and layers.thickens:
            _flow.thicken(
                self.h, self.op, self.tiles, self._paste(), layers.wet.slot, PASTE_DEPTH
            )

    def step(self, dt: float, rate: float) -> bool:
        """One step of ``dt`` seconds. Returns whether anything changed."""
        h, w = self.h, self.w
        before = (self.gather(h), self.gather(w))
        started_wet = (before[0] > 0) | (before[1] > 0)
        was_wet = started_wet
        self._soak(dt, before[0])
        if self.standing and (self.gather(h) > 0.0).any():
            self._flow(dt)
            self._stir()
            self._disperse(dt)
        else:
            self.run.last = None
            self.run.fast = False
        if self.layers is not None and self.standing:
            self._soften(dt)
        if (self.gather(w) > 0.0).any():
            self._wick(dt)
            if self.layers is not None and any(
                a is not None for a in self.layers.running
            ):
                # (what the wicking carried onto paper that dries again in
                # the step is laid there as it dries)
                was_wet = was_wet | (self.gather(w) > 0.0)
        if rate > 0.0:
            self._evaporate(dt, rate)
        # the heavy pigment slides into the hollows; where a pixel dried,
        # what it held becomes a stratum and a stain
        after = (self.gather(h), self.gather(w))
        if self.s._step_share < 1.0 and not after[0].any():
            self.s._step_share = 1.0
        # A wash can wick under a dry face without unpinning its edge.
        # Where water first arrived through the fibres, estimate the share
        # reaching the face by the paper's Lucas-Washburn coefficient
        # relative to unsized paper (krainer2018, SIZED). A brush or a
        # bead over the edge still opens the face directly via laid.
        wicked = ~started_wet & (after[1] > 0)
        if wicked.any():
            k, y, x = np.nonzero(wicked)
            rows = self.tiles[k, 0] * TILE + y
            cols = self.tiles[k, 1] * TILE + x
            sizing = self.s._sizing(rows, cols)
            self.s._sheltered[rows, cols] = 1.0 - SIZED ** (sizing / 2)
        if (
            self.layers is not None
            and mt.HEAVY in self.classes
            and (after[0] > 0).any()
        ):
            self._slide(dt)
        dried = was_wet & ~((after[0] > 0) | (after[1] > 0))
        if self.layers is not None:
            # (a softened stratum lifted may have brought a class in)
            self.classes = self.layers.wet_classes()
        if dried.any():
            k, y, x = np.nonzero(dried)
            rows = self.tiles[k, 0] * TILE + y
            cols = self.tiles[k, 1] * TILE + x
            self.laid[rows, cols] = 0.0
            self.s._sheltered[rows, cols] = 0.0
            self.s._soft[rows, cols] = 0.0
            self.s._washed[rows, cols] = 0.0
            if self.layers is not None:
                _dry_out(self.layers, rows, cols, self.classes, self.s.drawing)
        if rate > 0.0:
            return True
        return not (
            np.array_equal(before[0], after[0]) and np.array_equal(before[1], after[1])
        )

    def _matter(self, c: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The matter of class ``c``: suspended, settled, and what the fibres
        took (the wet layer's pools)."""
        layers = self.layers
        assert layers is not None
        suspended, settled, soaked = (
            layers.suspended[c],
            layers.settled[c],
            layers.fibres_of(c),
        )
        assert suspended is not None and settled is not None and soaked is not None
        return suspended, settled, soaked

    def _soak(self, dt: float, standing: np.ndarray) -> None:
        """Soaking in; what goes into the fibres with the water, and what
        settles on the paper and lifts from it."""
        if self.layers is not None and self.layers.washable:
            k, y, x = np.nonzero(standing > DRY)
            _redissolve(
                self.layers, self.tiles[k, 0] * TILE + y, self.tiles[k, 1] * TILE + x
            )
        n = len(self.tiles)
        taken, gained = np.empty((n, TILE, TILE)), np.empty((n, TILE, TILE))
        spent = np.empty((n, TILE, TILE))
        st = self.statics
        ahead = self.s._ahead
        credit = ahead is not None
        if ahead is None:
            ahead = np.zeros((1, 1))
        self.k.soak(
            self.h,
            self.w,
            st.cap,
            st.soak_rate,
            dt,
            ahead,
            credit,
            self.tiles,
            taken,
            gained,
            spent,
        )
        self.s._soaked += float(np.sum(gained))
        # (what each pixel's water was left of the step, once what a stroke
        # brought on was done: for its softening, _soften)
        self.spent = spent
        for c in self.classes:
            suspended, settled, soaked = self._matter(c)
            self.k.exchange(
                suspended,
                settled,
                soaked,
                self.tiles,
                taken,
                self.h,
                spent,
                ADSORB[c],
                LIFT[c],
                DRY,
                EMPTY,
            )

    def _flow(self, dt: float) -> None:
        """The standing water flows, and carries its pigment; what reaches
        the sheet's edge deep enough runs off it. The water's step is tried
        first on its own: its cuts follow both what any pixel gives and the
        film arriving on open paper. Each is held to the bounds
        (:meth:`_held`)."""
        h = self.h
        before = self.gather(h)
        trial = self.room("trial")
        self.scatter(trial, before)
        fx, fy, across = self._water(trial, dt, "")
        tried = self.gather(trial)
        lost = np.maximum(before - tried, 0.0) / np.maximum(before, MOVED_DEPTH)
        # A previously thin pixel can receive a whole film while every
        # donor loses little. Its measured gain already reflects how
        # readily the sheet lets water on. Count that gain up to the first
        # MOVED_DEPTH of film. Both shares are then at most one.
        filled = (np.minimum(tried, MOVED_DEPTH) - before) / MOVED_DEPTH
        moved = max(float(lost.max()), float(filled.max()))
        cuts = max(whole_ceil(moved / MOVED_MOST), 1)
        if cuts == 1:
            calm = self._held(dt, before, tried, fx, fy, across)
        else:
            area = self.area
            calm = np.ones(tried.shape, bool)
            total_x = self.room("all x", cols=1)
            total_y = self.room("all y", rows=1)
            for i in range(cuts):
                if i and self.layers is not None and self.layers.thickens:
                    self._openness()
                start = self.gather(h)
                self.scatter(trial, start)
                fx, fy, across = self._water(trial, dt / cuts, " cut")
                calm &= self._held(dt / cuts, start, self.gather(trial), fx, fy, across)
                if i == 0:
                    self.k.copy_rows(total_x, fx, area.lines)
                    self.k.copy_columns(total_y, fy, area.chunks)
                else:
                    self.k.add_rows(total_x, fx, area.lines)
                    self.k.add_columns(total_y, fy, area.chunks)
            fx, fy = total_x, total_y
        # (what crossed each face over the whole step, for the rolling)
        self.flowed = (fx, fy)
        # (water standing as deep as a front holds has wet the paper under
        # it through: as wet as if it had been laid there, in proportion)
        after = self.gather(h)
        laid = np.maximum(self.gather(self.laid), np.minimum(after / PIN_FROM, 1.0))
        self.scatter(self.laid, laid)
        # (how much the step took from any pixel's water, as a share of it:
        # not what crossed its faces, which the sweeps along rows and along
        # columns can pass back and forth; and not what it gave, which is
        # what others lost, as fast as a drip's front fills from the bead
        # behind it; in a fast region, as if FAST_PACE times slower)
        moved = np.maximum(before - after, 0.0) / np.maximum(before, MOVED_DEPTH)
        share = float(moved.max())
        self.run.fast = not calm.all()
        if self.run.fast:
            share = max(float(moved[calm].max(initial=0.0)), share / FAST_PACE)
        self.run.last = (dt, share, self.reached, self.run.fast)

    def _held(self, dt, start, tried, fx, fy, across) -> np.ndarray:
        """A step (or sub-step) of the water of ``dt`` s, tried (from the
        depths ``start`` to ``tried``, over the step's tiles; its fluxes
        ``fx``, ``fy`` and the depths ``across`` between its sweeps), held
        to the bounds: where it takes MOVED_BOUND of any pixel's water or
        less (of MOVED_DEPTH, if it held less) and opens no face onto dry
        paper by more than OPENING (``murex._flow.opening_rows``), it is
        taken as it is; where it does more (an edge giving way, a drip
        running), it stands everywhere but about those pixels, and there it
        is taken again from its start in sub-steps (:meth:`_fast`). Returns
        where it stood (over the step's tiles)."""
        lost = np.maximum(start - tried, 0.0) / np.maximum(start, MOVED_DEPTH)
        worst = lost / MOVED_BOUND
        opened = None
        # (a face opens only where its depth at the trial reaches the ramp
        # watched, from OPENING_BELOW under PIN_FROM; and the depth at a
        # face is at most twice the pixel's beside it (``_flow._at_face``),
        # whatever the bed and the tilt: below half of that, there is
        # nothing to watch)
        if 2.0 * float(tried.max()) >= PIN_FROM - OPENING_BELOW:
            opened = self._opening(self.room("trial"), tried)
            worst = np.maximum(worst, opened / OPENING)
        fast = worst > 1.0
        if fast.any():
            calm = self._fast(dt, fast, worst, tried, fx, fy, across)
        else:
            self.scatter(self.h, tried)
            self._carried(fx, fy, across)
            calm = np.ones(tried.shape, bool)
        bound = self.s._bound
        bound[0] = max(bound[0], float(lost[calm].max(initial=0.0)))
        if opened is not None:
            bound[1] = max(bound[1], float(opened[calm].max(initial=0.0)))
        return calm

    def _opening(self, trial: np.ndarray, tried=None) -> np.ndarray:
        """How far the trial ``trial`` opened each pixel's faces onto dry
        paper (``murex._flow.opening_rows``), over the step's tiles. Given
        its depths over them (``tried``), only about the tiles deep enough
        for a face to open, as above, with the tiles beside them: nowhere
        else does one."""
        area, out = self.area, self.room("opened")
        h, laid, b = self.h, self.laid, self.b
        pin = np.array([PIN_FROM - OPENING_BELOW, PIN_FULL])
        lines, chunks = area.lines, area.chunks
        if tried is not None:
            deep = 2.0 * tried.max(axis=(1, 2)) >= pin[0]
            if not deep.all():
                self.scatter(out, np.zeros(tried.shape))
                near = np.zeros((area.map.shape[0] + 2, area.map.shape[1] + 2), bool)
                ty, tx = self.tiles[deep, 0], self.tiles[deep, 1]
                for dy in range(3):
                    for dx in range(3):
                        near[ty + dy, tx + dx] = True
                near = near[1:-1, 1:-1] & area.map
                some = _Area(
                    near, np.zeros(near.shape, np.int64), self.s.height, self.s.width
                )
                lines, chunks = some.lines, some.chunks
        self.k.opening_rows(h, trial, laid, b, pin, lines, out)
        self.k.opening_columns(h, trial, laid, b, self.drop, pin, chunks, out)
        return self.gather(out)

    def _water(self, h, dt, name: str):
        """One step of the standing water ``h``, in place: along the rows,
        then the columns. Returns the fluxes across the faces along the
        rows and along the columns, and the depths between the two
        sweeps (arrays of the room called ``name``)."""
        area, s = self.area, self.s
        k = dt * mt.GRAVITY / (3.0 * mt.KINEMATIC_VISCOSITY * self.run.dx**2)
        fx = self.room("x" + name, cols=1)
        fy = self.room("y" + name, rows=1)
        room = 7
        self.k.water_rows(
            h,
            self.b,
            self.op,
            self.pin,
            s.width,
            self.cos_tilt,
            k,
            fx,
            area.lines,
            room,
        )
        across = self.room("across" + name)
        self.scatter(across, self.gather(h))
        room = 11
        self.k.water_columns(
            h,
            self.b,
            self.drop,
            self.op,
            self.pin,
            s.height,
            self.cos_tilt,
            k,
            fy,
            area.chunks,
            room,
        )
        return fx, fy, across

    def _carried(self, fx, fy, across) -> None:
        """Carry each class's suspended matter with the fluxes of a step of
        the water (``fx`` with the depths ``across`` it left along the
        rows, then ``fy`` with the depths it ended with), and count what
        leaves by the sheet's edges: the water, and the matter where the
        faces at the sheet's edges have any flux."""
        area, s = self.area, self.s
        L, C = area.lines, area.chunks
        edges = (
            fx[area.right, s.width],
            -fx[area.left, 0],
            fy[s.height, area.bottom],
            -fy[0, area.top],
        )
        # (summed exactly, so that the sum does not hang on how the tiles,
        # and so the lines, fall)
        s._run_off += math.fsum(np.concatenate(edges))
        # (the lines and columns the matter can leave by: those at the
        # sheet's edges with water crossing them; along the others it is
        # conserved)
        rows_out = L[
            ((L[:, 1] == 0) & (fx[L[:, 0], 0] != 0.0))
            | ((L[:, 2] == s.width) & (fx[L[:, 0], s.width] != 0.0))
        ]
        # (each column by its own face at the edge: a column whose water
        # stays carries its matter about with rounding, which would be
        # counted where it shares a chunk with one that does not)
        columns = _one_by_one(C)
        at_top, at_bottom = columns[:, 2] == 0, columns[:, 3] == s.height
        columns_out = columns[
            (at_top & (fy[0, columns[:, 0]] != 0.0))
            | (at_bottom & (fy[s.height, columns[:, 0]] != 0.0))
        ]
        sweeps = (
            (rows_out, _flow.volume_rows, self.k.carry_rows, across, fx, L, 4),
            (columns_out, _flow.volume_columns, self.k.carry_columns, self.h, fy, C, 5),
        )
        slot = self.layers.wet.slot if self.layers is not None else None
        for out, volume, carry, depth, faces, lines, room in sweeps:
            for c in self.classes:
                suspended = self._matter(c)[0]
                held, left = np.empty(len(out)), np.empty(len(out))
                if out.size:
                    volume(suspended, slot, out, held)
                carry(suspended, slot, depth, False, faces, lines, room)
                if out.size:
                    volume(suspended, slot, out, left)
                    s._pigment_run_off += math.fsum(held - left)

    def _fast(self, dt, fast, worst, tried, fx, fy, across) -> np.ndarray:
        """The step of the water where it moves fast: the trial (``tried``,
        its fluxes ``fx``, ``fy`` and ``across``) stands everywhere but
        within FAST_AROUND px of the pixels ``fast`` (a square: set by the
        pixels, so that the same wash moved by whole pixels, or tiled
        otherwise, has the same region), carrying the matter there, and in
        that region the step is taken again from its start in sub-steps
        (``murex._flow.fast_water``), the first ``worst`` times shorter.
        Leaves the fluxes over the whole step in ``fx`` and ``fy``; returns
        where the trial stands (over the step's tiles)."""
        s, h, tiles = self.s, self.h, self.tiles
        at, y, x = np.nonzero(fast)
        region = _Region(
            tiles[at, 0] * TILE + y,
            tiles[at, 1] * TILE + x,
            s.height,
            s.width,
            0,
        )
        edge = region.edge_for(fx, fy, self.room("trial"))
        rows, cols, n = region.rows, region.cols, region.n
        still = self.room("still", dtype=np.uint8)
        self.k.still(fx, fy, tiles, still)
        inside = self.room("inside", dtype=np.int64)
        inside[rows[:n], cols[:n]] = np.arange(1, n + 1)
        start = h[rows[:n], cols[:n]].copy()
        self.scatter(h, tried)
        h[rows[:n], cols[:n]] = start
        # (the trial carries the matter outside the region: none crosses its
        # faces, and what crosses its edge is the region's to carry)
        region.close(fx, fy)
        self._carried(fx, fy, across)
        layers = self.layers
        if layers is None or not self.classes:
            pools = (np.zeros((1, 1, 1, mt.WET_PACK)),)
            slot = np.full((1, 1), -1, np.int64)
        else:
            pools = tuple(self._matter(c)[0] for c in self.classes)
            slot = layers.wet.slot
        st = self.statics
        k = dt * mt.GRAVITY / (3.0 * mt.KINEMATIC_VISCOSITY * self.run.dx**2)
        params = np.array(
            [
                k,
                dt,
                self.cos_tilt,
                self.drop,
                MOVED_BOUND,
                OPENING,
                MOVED_DEPTH,
                FINEST,
                OPEN_FROM,
                OPEN_FULL,
                PIN_FROM,
                FAST_AIM,
                OPENING_BELOW,
            ]
        )
        sx, sy = self.room("x sub", cols=1), self.room("y sub", rows=1)
        # (each part of the region that touches no other is taken in
        # sub-steps of its own, one after the other in the order of the
        # sheet: what crosses between them is the trial's)
        label = np.empty(n, np.int64)
        size = (s.width, s.height)
        count = _flow.parts(inside, rows, cols, n, size, label)
        worst_map = self.room("worst")
        self.scatter(worst_map, worst)
        local = np.empty(n, np.int64)
        whose = label[edge.pixels[:, 0]]
        bound = s._bound
        out = np.zeros(9)
        grown = []
        paste = (
            (PASTE_DEPTH, self._paste())
            if layers is not None and layers.thickens
            else (0.0, pools)
        )
        for part in range(count):
            mine = np.flatnonzero(label == part)
            local[mine] = np.arange(mine.size)
            # (room to grow: as far as a drip runs in a step, and no
            # further than the step's area)
            room = min(self.area.pixels, 4 * mine.size + GROW_ROOM)
            part_rows, part_cols = np.zeros(room, np.int64), np.zeros(room, np.int64)
            part_rows[: mine.size], part_cols[: mine.size] = rows[mine], cols[mine]
            edges = edge.pixels[whose == part].copy()
            edges[:, 0] = local[edges[:, 0]]
            pieces = whole_ceil(float(worst_map[rows[mine], cols[mine]].max()))
            _flow.fast_water(
                (h, self.b, self.op, self.laid),
                (self.w, st.cap, self.s._sheltered, self.room("reach", dtype=np.uint8)),
                self.area.map,
                still,
                inside,
                part_rows,
                part_cols,
                mine.size,
                edges,
                edge.flux[whose == part],
                pools,
                len(self.classes) if layers is not None else 0,
                slot,
                self.pin,
                params,
                size,
                max(pieces, 2),
                (self.room("sub start"), self.room("sub"), self.room("sub across")),
                (sx, sy, fx, fy),
                paste,
                out,
            )
            m = int(out[7])
            grown.append((part_rows[:m], part_cols[:m]))
            s._run_off += float(out[0])
            s._pigment_run_off += float(out[1])
            bound[0] = max(bound[0], float(out[3]))
            bound[1] = max(bound[1], float(out[4]))
            bound[2] += int(out[5])
            bound[3] += int(out[2])
            s._short += float(out[8])
            if out[6] < 1.0:
                self.reached = min(self.reached, float(out[6]) * dt)
        calm = self.gather(inside) == 0
        for part_rows, part_cols in grown:
            inside[part_rows, part_cols] = 0
        region.open(fx, fy, edge)
        return calm

    def _disperse(self, dt: float) -> None:
        """What the water carries spreads in it (:data:`DISPERSE`)."""
        if self.layers is None:
            return
        area = self.area
        k = DISPERSE * dt / self.run.dx**2
        ramp = np.array([DISPERSE_FROM, DISPERSE_FULL])
        slot = self.layers.wet.slot
        # (the heavy grains settle in seconds, in the hollows: what spreads
        # is the fine and the dissolved, which ride the water)
        for c in self.classes:
            if c == mt.HEAVY:
                continue
            M = self._matter(c)[0]
            self.k.disperse_rows(M, slot, self.h, ramp, k, area.lines, 4)
            self.k.disperse_columns(
                M,
                slot,
                self.h,
                ramp,
                k,
                area.chunks,
                5,
            )

    def _stir(self) -> None:
        """The water that ran over pigment settled and still wet, or over a
        soft stratum, lifts some of it back into the water
        (:data:`LIFT_RUN`): the fine particles, and what is soft of the top
        stratum. (The heavy are rolled: :meth:`_slide`.)"""
        layers, flowed = self.layers, self.flowed
        if layers is None or flowed is None:
            return
        far = np.empty((len(self.tiles), TILE, TILE))
        self.k.travel(flowed[0], flowed[1], self.h, FILL_DEPTH, self.tiles, far)
        share = -np.expm1(-far * self.run.dx / LIFT_RUN)
        if mt.FINE in self.classes:
            M, D = layers.suspended[mt.FINE], layers.settled[mt.FINE]
            self.k.stir(M, D, self.tiles, share)
        soft = self.gather(self.s._soft)
        k, y, x = np.nonzero((soft > 0.0) & (share > 0.0))
        if k.size:
            rows = self.tiles[k, 0] * TILE + y
            cols = self.tiles[k, 1] * TILE + x
            # (no more, since the pixel was last dry, than RUN_LIFTS of the
            # soluble part, and only of what is soft)
            washed = self.s._washed[rows, cols]
            soft = soft[k, y, x]
            lifts = np.minimum((RUN_LIFTS - washed).clip(0.0) * share[k, y, x], soft)
            self.s._washed[rows, cols] = washed + lifts
            _lift_strata(self.s, layers, rows, cols, lifts / soft)

    def _soften(self, dt: float) -> None:
        """Under the water standing on it, the soluble part of the top
        stratum of a pixel softens (:data:`SOFTEN_TIME`), for the time of
        the step a stroke has not brought it on already (_soak_to)."""
        layers = self.layers
        assert layers is not None
        held = layers.held.slot[self.tiles[:, 0], self.tiles[:, 1]]
        if not (held >= 0).any():
            return
        count = np.where(held[:, None, None] >= 0, layers.count[np.maximum(held, 0)], 0)
        h = self.gather(self.h)
        k, y, x = np.nonzero((count > 0) & (h > 0.0))
        if k.size == 0:
            return
        rows = self.tiles[k, 0] * TILE + y
        cols = self.tiles[k, 1] * TILE + x
        # (with no stroke bringing pixels on, every pixel's water was left
        # the whole step: given as one number, whose expm1 NumPy rounds as it
        # did before strokes brought pixels on, not as an array's)
        spent = dt if self.s._ahead is None else self.spent[k, y, x]
        _soften(self.s, layers, rows, cols, h[k, y, x], spent)

    def _wick(self, dt: float) -> None:
        """The water in the fibres wicks along rows, columns and any diagonals
        (Crank-Nicolson, the fibres' conductance as the water is at the start
        of each: see :data:`WICK_COURANT`)."""
        area, st = self.area, self.statics
        rows, cols = 5, 9
        running = [] if self.layers is None else self.layers.running
        running = [a for a in running if a is not None]
        before = self.room("wicked") if running else self.w
        if running:
            self.scatter(before, self.gather(self.w))
        # Keep the supply at the start of wicking for all directions.
        # Only a pixel whose fibres filled can be fed at the wet edge.
        supply = self.h
        if self.standing:
            supply = self.room("supply")
            full = self.gather(self.w) == self.gather(st.cap)
            self.scatter(supply, np.where(full, self.gather(self.h), 0.0))
        self.k.wick_rows(
            self.w, supply, st.cap, st.wick_x, dt, WICK_POWER, area.lines, rows
        )
        if running:
            self._carry_in_fibres(running, before, "rows")
            self.scatter(before, self.gather(self.w))
        self.k.wick_columns(
            self.w, supply, st.cap, st.wick_y, dt, WICK_POWER, area.chunks, cols
        )
        if running:
            self._carry_in_fibres(running, before, "columns")
        for dc, runs in self.diagonals.items():
            diff = st.diagonal[dc]
            if running:
                self.scatter(before, self.gather(self.w))
            self.k.wick_diagonals(
                self.w, supply, st.cap, diff, dt, WICK_POWER, runs, dc
            )
            if self.layers is not None:
                for pack in running:
                    self.k.fibre_diagonals(
                        pack, self.layers.wet.slot, before, self.w, diff, runs, dc
                    )

    def _carry_in_fibres(self, running, before, along: str) -> None:
        """What the fibres' water holds of the classes that run in it goes
        with the water a sweep of the wicking moved (``before`` it), each
        pixel's at its share that runs (``murex._flow.fibre_rows``)."""
        area, layers = self.area, self.layers
        assert layers is not None
        slot = layers.wet.slot
        if along == "rows":
            faces = self.room("wick x", cols=1)
            self.k.wick_faces_rows(before, self.w, area.lines, faces)
            for M in running:
                self.k.fibre_rows(M, slot, self.w, faces, area.lines, 4)
        else:
            faces = self.room("wick y", rows=1)
            self.k.wick_faces_columns(before, self.w, area.chunks, faces)
            for M in running:
                self.k.fibre_columns(M, slot, self.w, faces, area.chunks, 5)

    def _evaporate(self, dt: float, rate: float) -> None:
        """The water evaporates, the edge of the wet area the faster."""
        area, h, w = self.area, self.h, self.w
        counts, boost = self.room("counts"), self.room("boost")
        width = self.s.width
        self.k.vapour_rows(h, w, DRY, self.run.reach, area.lines, counts)
        self.k.vapour_columns(
            counts, self.run.reach, EDGE_GAIN, width, False, area.chunks, boost
        )
        self.k.vapour_rows(h, w, DRY, self.run.near, area.lines, counts)
        self.k.vapour_columns(
            counts, self.run.near, EDGE_NEAR_GAIN, width, True, area.chunks, boost
        )
        lost = np.empty((len(self.tiles), TILE, TILE))
        self.k.evaporate(h, w, boost, rate * dt, DRY, self.tiles, lost)
        self.s._evaporated += float(np.sum(lost))

    def _slide(self, dt: float) -> None:
        """The heavy pigment settled on the paper slides down the slopes
        under the water, into the hollows of the tooth: it granulates
        (``murex._flow.slide_rows``); and the water flowing over it rolls
        it along (:data:`ROLL_DENSITY`). (Fine particles are held where they
        land by their own motion and the paper's pull, against which their
        weight is nothing: they neither slide nor roll.)"""
        layers, area = self.layers, self.area
        assert layers is not None
        D = layers.settled[mt.HEAVY]
        assert D is not None
        slot = layers.wet.slot
        fx, fy = self.room("slide x", cols=1), self.room("slide y", rows=1)
        flowed = self.flowed
        # (a grain's size, mm, from how fast it settles: Stokes, worked back
        # at ROLL_DENSITY: d2 = speed / roll[0])
        excess = (ROLL_DENSITY - mt.WATER_DENSITY) * 1e-3 * mt.GRAVITY
        roll = np.array(
            [excess / (18.0 * mt.WATER_VISCOSITY * 1e-3), ROLL_GRIP, FILL_DEPTH, DRY]
        )
        if flowed is None:
            roll[0] = 0.0
            flowed = (fx, fy)
        dx = self.run.dx
        args = (self.h, self.b, ROLL_MOST, FILL_DEPTH, GRIP, dx, dt)
        self.k.slide_rows(D, slot, *args, flowed[0], roll, area.lines, fx)
        self.k.slide_columns(D, slot, *args, flowed[1], roll, area.chunks, fy)
        self.k.carry_rows(D, slot, self.h, True, fx, area.lines, 4)
        self.k.carry_columns(
            D,
            slot,
            self.h,
            True,
            fy,
            area.chunks,
            5,
        )


#: Pixels dried, lifted or laid on the strata at a time (bounds the memory
#: a wash drying all at once takes: what is done of each pixel is its own).
BATCH = 1 << 13


def _dry_out(
    layers: _Layers,
    rows: np.ndarray,
    cols: np.ndarray,
    classes: list[int],
    drawing: Drawing | None = None,
) -> None:
    """Where the pixels at ``rows`` and ``cols`` have dried: what settled
    there becomes a new stratum on top (the bottom one baked into what it is
    seen over if there were already :data:`STRATA`), each class of particle
    kept as it was, and what went into its fibres joins its stain."""
    for first in range(0, rows.size, BATCH):
        r, c = rows[first : first + BATCH], cols[first : first + BATCH]
        layers.hold(tiles_of(r, c))
        _dry_batch(layers, r, c, classes, drawing)


def _dry_batch(
    layers: _Layers, rows, cols, classes: list[int], drawing: Drawing | None = None
) -> None:
    at = layers.wet.at(rows, cols)
    held = layers.held.at(rows, cols)
    new = np.zeros((rows.size, len(mt.CLASSES), mt.SHARED_PACK))
    for c in classes:
        # (what was still suspended where the water went is laid there)
        for kept in (layers.settled[c], layers.suspended[c]):
            assert kept is not None
            new[:, c] += kept[at][:, : mt.SHARED_PACK]
            kept[at] = 0.0
    deposited = new[:, :, mt.IV].sum(axis=1)
    has = deposited > 0.0
    for fibres in layers.fibre_packs():
        soaked = fibres[at][:, : mt.SHARED_PACK]
        if drawing is not None:
            deposited += soaked[:, mt.IV]
        fibres[at] = 0.0
        stain = layers.stain[held]
        stain[:, : mt.SHARED_PACK] += soaked.astype(np.float32)
        layers.stain[held] = stain
    if drawing is not None:
        drawing.seal(rows, cols, deposited)
    if not has.any():
        return
    _add_strata(layers, tuple(a[has] for a in held), new[has])


def _redissolve(layers: _Layers, rows, cols, give=None, into=None):
    """A fresh film of water dissolves exposed washable dye immediately
    (estimate, platinum-faq). Only a wholly soluble dye with no shielding
    grain comes off this way. The stain in the fibres stays there."""
    if not layers.washable:
        return
    held = layers.held.at(rows, cols)
    on = held[0] >= 0
    if not on.any():
        return
    held = tuple(a[on] for a in held)
    count = layers.count[held].astype(np.intp)
    top = (*held, np.maximum(count - 1, 0))
    old = layers.strata[top]
    here = (
        (count > 0)
        & (old[:, mt.IV] > 0)
        & (old[:, mt.ISOL] == old[:, mt.IV])
        & (old[:, mt.IGRAIN] == 0)
        & (old[:, mt.IS] == 0)
    )
    if not here.any():
        return
    top = tuple(a[here] for a in top)
    whole = old[here]
    parts = layers.parts_at(top)
    # When a tool feeds water gradually, release the dye over that
    # contact too. Use a film filling the grains as the e-folding depth
    # (estimate). Repeated doses multiply the fractions remaining.
    keep = (
        np.zeros((len(whole), 1))
        if give is None
        else np.exp(-give[on][here, None] / FILL_DEPTH)
    )
    left = (whole * keep).astype(np.float32)
    rest = (parts * keep[:, None]).astype(np.float32)
    layers.strata[top] = left
    layers.set_parts(top, rest)
    layers.count[top[:3]] -= (left[:, mt.IV] == 0).astype(np.uint8)
    whole = whole[:, : mt.WET_PACK].astype(np.float64) - left[:, : mt.WET_PACK]
    parts -= rest
    dissolved = np.minimum(whole, parts[:, 0])
    indices = np.flatnonzero(on)[here]
    at = layers.wet.at(rows[indices], cols[indices])
    for c, portion in ((mt.DISSOLVED, dissolved), (mt.FINE, whole - dissolved)):
        if into is not None:
            into[indices, c] += portion
        elif portion.any():
            layers.suspended_of(c, portion)[at] += portion


def _reaches(stratum: np.ndarray, above: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How far water reaches into strata (n, STRATUM_PACK) whose tops lie
    ``above`` deep under the top of all (in lengths it reaches, SHIELD of
    its grains): the mean over each of exp(-depth), so that a stratum gives
    up as much as the strata it could be cut into would (:data:`SHIELD`);
    and how deep its bottom lies."""
    volume = stratum[:, mt.IV]
    grain = np.where(
        volume > 0.0, stratum[:, mt.IGRAIN] / np.where(volume > 0.0, volume, 1.0), 0.0
    )
    length = SHIELD * np.maximum(grain, 0.0) / SHIELD_GRAIN
    deep = np.where(length > 0.0, volume / np.where(length > 0.0, length, 1.0), np.inf)
    thin = deep <= 1e-12
    d = np.where(thin, 1.0, deep)
    mean = np.where(thin, 1.0, np.where(np.isinf(d), 0.0, -np.expm1(-d) / d))
    return np.exp(-above) * mean, above + deep


def _soften(s: Surface, layers: _Layers, rows, cols, h, dt: float | np.ndarray) -> None:
    """The soluble part of the top stratum at the pixels at ``rows`` and
    ``cols`` (each holding one), under ``h`` mm of water, softens for
    ``dt`` s (:data:`SOFTEN_TIME`): towards all of it as far as the water
    stands FILL_DEPTH deep."""
    at = layers.held.at(rows, cols)
    count = layers.count[at].astype(np.intp)
    top = layers.strata[*at, count - 1]
    # (the strata under the top one soften too, as far as water reaches)
    soluble = (top[:, mt.ISOL] > 0.0) | (count > 1)
    under = np.clip(h / FILL_DEPTH, 0.0, 1.0)
    target = np.where(soluble, under * under * (3.0 - 2.0 * under), 0.0)
    soft = s._soft[rows, cols]
    grown = soft + (target - soft) * -np.expm1(-dt / SOFTEN_TIME)
    s._soft[rows, cols] = np.maximum(soft, grown)


def _lift_strata(s: Surface, layers: _Layers, rows, cols, share, into=None) -> None:
    """Lift ``share`` of what is soft of the strata the water reaches at the
    pixels at ``rows`` and ``cols`` into the water standing there: each
    stratum as far as the water reaches into it through the volume over it
    and its own (:func:`_reaches`, :data:`SHIELD`), so that a stratum gives
    up as much as the same pigment would in strata laid one over another.
    What is soft is a share of their soluble part (their SOLUBLE volume),
    and what is lifted is taken from that part: the rest of a stratum, what
    is left of it, is the less soluble, and no more of it is ever lifted
    than was soluble. Each class of particle goes back into the water as
    the class it was laid in. What leaves a stratum (float32) is counted as
    it is stored, so that the books still balance. Given ``into``, what is
    lifted is added to it (each pixel's row of it) instead of the water."""
    for first in range(0, rows.size, BATCH):
        part = slice(first, first + BATCH)
        put = None if into is None else into[part]
        _lift_batch(s, layers, rows[part], cols[part], share[part], put)


def _lift_batch(s: Surface, layers: _Layers, rows, cols, share, into=None) -> None:
    soft = s._soft[rows, cols]
    places = layers.held.slot[rows // TILE, cols // TILE]
    index = np.arange(rows.size)
    on = (share * soft > 0.0) & (places >= 0)
    if not on.any():
        return
    rows, cols, share, soft, index = rows[on], cols[on], share[on], soft[on], index[on]
    held = layers.held.at(rows, cols)
    count = layers.count[held].astype(np.intp)
    on = count > 0
    if not on.any():
        return
    rows, cols, share, soft, index = rows[on], cols[on], share[on], soft[on], index[on]
    held = tuple(a[on] for a in held)
    count = count[on]
    moved = np.zeros((rows.size, len(mt.CLASSES), mt.WET_PACK))
    # (the pixels by how many strata they hold, so that each level is read
    # and written only where it lies; each pixel's from the top down, each
    # stratum as far as the water reaches into it)
    for n in range(1, STRATA + 1):
        group = np.flatnonzero(count == n)
        if group.size:
            moved[group] = _lift_levels(
                layers, tuple(a[group] for a in held), n, share[group] * soft[group]
            )
    # (what is soft of the soluble part left)
    s._soft[rows, cols] = np.where(
        share * soft < 1.0,
        soft * (1.0 - share) / np.maximum(1.0 - share * soft, 1e-300),
        0.0,
    )
    # (what is lifted is soluble again once it dries)
    moved[:, :, mt.ISOL] = np.maximum(moved[:, :, mt.IV], 0.0)
    if into is not None:
        into[index] += moved
        return
    tiles = tiles_of(rows, cols)
    for c in range(len(mt.CLASSES)):
        if not (moved[:, c, mt.IV] > 0.0).any():
            continue
        layers.suspended_of(c, moved[:, c])
        layers.wet.place(tiles)
        M = layers.suspended[c]
        assert M is not None
        at = layers.wet.at(rows, cols)
        M[at] += moved[:, c]


def _lift_levels(layers: _Layers, held, n: int, soft: np.ndarray) -> np.ndarray:
    """Lift ``soft`` of the soluble part of the ``n`` strata at each of the
    places ``held``, from the top down, each as far as the water reaches
    into it (:func:`_reaches`): stores what is left, and returns what left
    them, (pixels, CLASSES, WET_PACK)."""
    moved = np.zeros((soft.size, len(mt.CLASSES), mt.WET_PACK))
    above = np.zeros(soft.size)
    p, r, c = held
    for k in range(n - 1, -1, -1):
        level = layers.strata.level(k)
        assert level is not None
        old = level[p, r, c].astype(np.float64)
        own = [part.level(k) for part in layers.parts]
        old_parts = np.stack(
            [
                a[p, r, c] if a is not None else np.zeros((soft.size, mt.WET_PACK))
                for a in own
            ],
            axis=1,
        ).astype(np.float64)
        vol, soluble = old[:, mt.IV], old[:, mt.ISOL]
        reach, above = _reaches(old, above)
        lifted = np.minimum(soft * reach * soluble, soluble)
        f = np.where(vol > 0.0, lifted / np.where(vol > 0.0, vol, 1.0), 0.0)
        new = old * (1.0 - f)[:, None]
        # (what is lifted was all soluble)
        new[:, mt.ISOL] = np.maximum(soluble - lifted, 0.0)
        stored = new.astype(np.float32)
        stored_parts = (old_parts * (1.0 - f)[:, None, None]).astype(np.float32)
        whole = old[:, : mt.WET_PACK] - stored[:, : mt.WET_PACK].astype(np.float64)
        gone = old_parts - stored_parts.astype(np.float64)
        # (each class as it was; the fine what is left of the whole, so that
        # the classes sum to what left the stratum. Where the stratum and its
        # parts, each stored as float32, round apart, the parts can seem to
        # have given more than the whole: there they give the whole between
        # them, each in proportion to what it gave, and the fine nothing, so
        # that no class gives back less than nothing (each lost no less: a
        # stored value is no larger than it was))
        fine = whole - gone[:, 0] - gone[:, 1]
        over = fine < 0.0
        gave = gone[:, 0] + gone[:, 1]
        scale = np.where(over, whole / np.where(over, gave, 1.0), 1.0)
        moved[:, mt.DISSOLVED] += gone[:, 0] * scale
        moved[:, mt.HEAVY] += gone[:, 1] * scale
        moved[:, mt.FINE] += np.where(over, 0.0, fine)
        level[p, r, c] = stored
        for i, part in enumerate(layers.parts):
            a = part.level(k, make=bool(stored_parts[:, i].any()))
            if a is not None:
                a[p, r, c] = stored_parts[:, i]
    return moved


def _add_strata(layers: _Layers, held, new: np.ndarray) -> None:
    """Lay ``new`` (n, CLASSES, SHARED_PACK), what dried of each class, on the
    strata at the places ``held`` of the strata's pool. As far as it is made
    of what the strata there are made of (pigment water lifted from them,
    laid again: :func:`_joined_parts`), each stratum takes back its own
    part and its share of what it holds besides, as far as the water
    reaches it; as far as what is left is a negligible
    trace against the top one (:data:`TRACE`), it joins that one; the rest
    is a stratum of its own on top. Ramps all: a wash's own pigment does not
    lie over it as a stratum to shield it, a glaze of another paint lies as
    a layer of its own as far as its colour is another, and no deposit goes
    under a stratum further than water reaches through it."""
    total = new.sum(axis=1)
    rest = new.copy()
    count = layers.count[held].astype(np.intp)
    lies = count > 0
    trace = np.zeros(count.size)
    if lies.any():
        trace[lies] = _join(
            layers, tuple(a[lies] for a in held), new, total, rest, lies, count
        )
    rest = rest * (1.0 - trace)[:, None, None]
    left = rest[:, :, mt.IV].sum(axis=1) > 0.0
    if not left.any():
        return
    held = tuple(a[left] for a in held)
    rest = rest[left]
    count = count[left]
    full = count >= STRATA
    if full.any():
        # (a pixel full: its bottom stratum is baked, which changes nothing
        # seen, to make room)
        _bake(layers, tuple(a[full] for a in held))
        count[full] = STRATA - 1
    stratum = np.zeros((rest.shape[0], mt.STRATUM_PACK), np.float32)
    stratum[:, : mt.SHARED_PACK] = rest.sum(axis=1)
    where = (held[0], held[1], held[2], count)
    layers.strata[where] = stratum
    layers.set_parts(where, rest[:, list(_PARTS)])
    layers.count[held] = (count + 1).astype(np.uint8)


def _give_stratum(layers: _Layers, where, classes: np.ndarray) -> None:
    """Add ``classes`` (n, CLASSES, SHARED_PACK) to the strata at ``where``."""
    stratum = layers.strata[where].astype(np.float64)
    stratum[:, : mt.SHARED_PACK] += classes.sum(axis=1)
    layers.strata[where] = stratum.astype(np.float32)
    layers.set_parts(where, layers.parts_at(where) + classes[:, list(_PARTS)])


def _join(layers: _Layers, at, new, total, rest, lies, count) -> np.ndarray:
    """What of the deposits ``new`` at ``lies`` (on strata, at the places
    ``at``) joins them (see :func:`_add_strata`), taken from ``rest``:
    returns the share of what is left that joins the top one, a trace."""
    count = count[lies]
    stack = layers.strata[at[0], at[1], at[2]].astype(np.float64)
    whole = total[lies]
    parts = _joined_parts(whole, stack, count)
    m = whole.shape[0]
    # (each class's share of each part of the deposit)
    split = np.where(
        whole[:, None, :] > 0.0,
        new[lies] / np.where(whole > 0.0, whole, 1.0)[:, None, :],
        0.0,
    )
    gave = np.zeros((m, len(mt.CLASSES), mt.SHARED_PACK))
    for level in range(STRATA):
        part = parts[:, level]
        put = part[:, mt.IV] > 0.0
        if not put.any():
            continue
        classes = part[put][:, None, :] * split[put]
        _give_stratum(
            layers, (*(a[put] for a in at), np.full(int(put.sum()), level)), classes
        )
        gave[put] += classes
    left = np.maximum(new[lies] - gave, 0.0)
    rest[lies] = left
    # (what is left joins the top stratum as far as it is a negligible
    # trace against the strata: no stratum of next to nothing)
    # (or, where there is no room for another, as far as it is a trace,
    # TRACE_FULL)
    held = stack[:, :, mt.IV].sum(axis=1)
    volume = left[:, :, mt.IV].sum(axis=1)
    ratio = volume / np.maximum(held, 1e-300)
    full = count >= STRATA
    trace = np.where(
        full,
        _smooth((TRACE_FULL[1] - ratio) / (TRACE_FULL[1] - TRACE_FULL[0])),
        _smooth((TRACE[1] - ratio) / (TRACE[1] - TRACE[0])),
    )
    # (and, where there is no room, as far as it and the top stratum are a
    # veil on the one under them, VEIL_FULL: veils do not take the room of
    # the strata under them)
    if full.any():
        rows = np.flatnonzero(full)
        top = stack[rows, count[rows] - 1, mt.IV]
        under = stack[rows, count[rows] - 2, mt.IV]
        veil = (top + volume[rows]) / np.maximum(under, 1e-300)
        merged = _smooth((VEIL_FULL[1] - veil) / (VEIL_FULL[1] - VEIL_FULL[0]))
        # (and what is left of it after that, as far as it is a trace)
        residue = (1.0 - merged) * ratio[rows]
        residue = (TRACE_FULL[1] - residue) / (TRACE_FULL[1] - TRACE_FULL[0])
        trace[rows] = merged + (1.0 - merged) * _smooth(residue)
    joins = (trace > 0.0) & (volume > 0.0)
    if joins.any():
        where = (*(a[joins] for a in at), count[joins] - 1)
        _give_stratum(layers, where, left[joins] * trace[joins][:, None, None])
    return trace


def _smooth(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


#: The parts of a deposit and of the strata the deposit is taken as made
#: of: absorption over the bands and scattering.
_SEEN = np.array([*range(sp.N_BANDS), mt.IS])
#: A deposit joins strata as far as its grains are as large as theirs:
#: wholly where they are within a factor GRAINS[1] of each other, not at
#: all past GRAINS[2], each counted GRAINS[0] um larger (an estimate: as
#: much as a paint's sizes vary as its grains sort in the water; below
#: GRAINS[0] um the grains of dyes and the finest pigments are told apart
#: no longer).
GRAINS = (0.1, 2.0, 4.0)
#: And as much more for a stratum the deposit does not reach (so that of
#: two strata alike, one under a stratum of another paint and one it
#: reaches, the part of it like them goes to the one it reaches). (A
#: numerical weight, not a property of paint or paper: any much larger
#: than 1 sends the part to the stratum reached.)
UNREACHED = 1e4
#: The least squares the deposit is taken by are damped by this share of
#: the strata's own sum of squares (so that the solution is unique, and
#: strata of alike paints share a deposit smoothly). (Numerical, not a
#: property of paint or paper: small enough not to move a fit of strata
#: apart, large enough to make it unique.)
DAMP = 1e-9


def _made_of(
    x: np.ndarray, C: np.ndarray, valid: np.ndarray, damp: np.ndarray | None = None
) -> np.ndarray:
    """The amounts (n, STRATA), not below 0, of the parts ``C`` (n, STRATA,
    parts; those ``valid`` only) that ``x`` (n, parts) is best taken as made
    of: non-negative least squares, damped by :data:`DAMP` times ``damp``
    (n, STRATA; 1 by default) for each part (so that the solution is
    unique, and moves smoothly with ``x`` even where parts are alike, and
    of parts alike goes to the least damped), found as the least costly of
    the solutions over each set of the parts that are all of them
    non-negative (the solution's own set is among them, and no other costs
    less)."""
    n = x.shape[0]
    scale = DAMP * np.einsum("nkj,nkj->n", C, C)
    weights = np.ones((n, STRATA)) if damp is None else damp
    damping = scale[:, None] * weights
    best = np.einsum("nj,nj->n", x, x)  # (none of it taken: all left over)
    amounts = np.zeros((n, STRATA))
    for mask in range(1, 2**STRATA):
        idx = [i for i in range(STRATA) if mask >> i & 1]
        ok = valid[:, idx].all(axis=1)
        if not ok.any():
            continue
        A = C[ok][:, idx, :]
        d = damping[ok][:, idx]
        G = A @ A.transpose(0, 2, 1) + np.eye(len(idx))[None] * d[:, :, None]
        a = np.linalg.solve(G, (A @ x[ok][:, :, None]))[:, :, 0]
        r = x[ok] - (a[:, :, None] * A).sum(axis=1)
        cost = np.einsum("nj,nj->n", r, r) + np.einsum("nk,nk->n", d * a, a)
        better = (a >= 0.0).all(axis=1) & (cost < best[ok])
        if better.any():
            rows = np.flatnonzero(ok)[better]
            best[rows] = cost[better]
            amounts[rows] = 0.0
            amounts[np.ix_(rows, np.asarray(idx))] = a[better]
    return amounts


def _joins(new: np.ndarray, stack: np.ndarray, count: np.ndarray) -> np.ndarray:
    """How much of each deposit ``new`` (n, SHARED_PACK) goes back to each of
    the strata ``stack`` (n, STRATA, STRATUM_PACK), ``count`` of them, from
    the bottom: (n, STRATA), shares of its volume, summing to 1 at most
    (:func:`_joining`)."""
    fit, joined = _joining(new, stack, count)
    # (each takes its part of the deposit's volume: :func:`_joined_parts`)
    total = fit.sum(axis=1)
    return np.where(
        total[:, None] > 0.0,
        joined / np.where(total > 0.0, total, 1.0)[:, None],
        0.0,
    )


def _joined_parts(new: np.ndarray, stack: np.ndarray, count: np.ndarray):
    """What of each deposit ``new`` (n, SHARED_PACK) joins each of the strata
    ``stack``: (n, STRATA, SHARED_PACK). Each stratum takes back its own
    part as it is made (its composition, times the volume of it the
    deposit is taken as, :func:`_joining`), and its share, as large as that
    part against all the deposit was taken as, of what the deposit holds
    besides (so that a deposit wholly joined to one stratum gives it all
    it holds, as it is: a paint glazed over itself is one stratum of both,
    whatever its particles, and none of it is left as a stratum of what the
    two did not share). None below 0."""
    fit, joined = _joining(new, stack, count)
    vols = stack[:, :, mt.IV]
    own = stack[:, :, : mt.SHARED_PACK] / np.where(vols > 0.0, vols, 1.0)[:, :, None]
    own = np.where((vols > 0.0)[:, :, None], own, 0.0)
    besides = new - np.einsum("nk,nkj->nj", fit, own)
    total = fit.sum(axis=1)
    share = np.where(
        total[:, None] > 0.0, joined / np.where(total > 0.0, total, 1.0)[:, None], 0.0
    )
    parts = joined[:, :, None] * own + share[:, :, None] * besides[:, None, :]
    return np.maximum(parts, 0.0)


def _joining(new: np.ndarray, stack: np.ndarray, count: np.ndarray):
    """How much of each deposit ``new`` (n, SHARED_PACK), in volume, is taken
    as made of each of the strata ``stack`` (n, STRATA, STRATUM_PACK),
    ``count`` of them, from the bottom (``fit``), and how much of that goes
    back to each (``joined``): each (n, STRATA). The deposit's absorption
    over the bands and scattering are taken as made of the strata's, each
    for its volume (:func:`_made_of`). As far as what that leaves over is
    small against it (:data:`JOINS`, summed over the bands), and its grains
    are as large as theirs (:data:`GRAINS`), each stratum takes its part,
    so that a deposit joins as far as its colour is the strata's: but it
    lies on the top one, and reaches one under it only through what is a
    veil over that one (:data:`VEIL`, over the volume over it), never
    through a stratum of another paint."""
    x = new[:, _SEEN]
    vols = stack[:, :, mt.IV]
    valid = (np.arange(STRATA)[None, :] < count[:, None]) & (vols > 0.0)
    C = stack[:, :, _SEEN] / np.where(valid, vols, 1.0)[:, :, None]
    C = np.where(valid[:, :, None], C, 0.0)
    # (it lies on the top one: it reaches one under it only through what
    # is a veil over that one, VEIL; of strata alike, what it is made of is
    # taken from the one it reaches, UNREACHED)
    lying = np.where(valid, vols, 0.0)
    over = np.maximum(np.cumsum(lying[:, ::-1], axis=1)[:, ::-1] - lying, 0.0)
    ratio = over / np.where(valid, vols, 1.0)
    reach = _smooth((VEIL[1] - ratio) / (VEIL[1] - VEIL[0]))
    amounts = _made_of(x, C, valid, 1.0 + UNREACHED * (1.0 - reach))
    size = np.maximum(np.abs(x).sum(axis=1), 1e-300)
    left = np.abs(x - np.einsum("nk,nkj->nj", amounts, C)).sum(axis=1)
    explained = _smooth((JOINS[1] - left / size) / (JOINS[1] - JOINS[0]))
    # (and as far as its grains are as large as those of the strata it is
    # taken as made of: a paint as coloured as a stratum but of other
    # particles is another paint, GRAINS)
    grains = np.where(valid, stack[:, :, mt.IGRAIN] / np.where(valid, vols, 1.0), 0.0)
    taken = np.maximum(amounts.sum(axis=1), 1e-300)
    fitted = np.einsum("nk,nk->n", amounts, grains) / taken
    volume = np.maximum(new[:, mt.IV], 1e-300)
    apart = np.abs(
        np.log((new[:, mt.IGRAIN] / volume + GRAINS[0]) / (fitted + GRAINS[0]))
    )
    low, high = math.log(GRAINS[1]), math.log(GRAINS[2])
    explained = explained * _smooth((high - apart) / (high - low))
    return amounts, amounts * (explained[:, None] * reach)


def _bake(layers: _Layers, at) -> None:
    """Bake the bottom stratum of the pixels ``at`` (places in the strata's
    pool: place, row, column) into what is buried, and move the others down
    one. What is buried keeps both what the stratum does to the light that
    passes it (its film, by the adding method) and its part of the skin the
    surface dries to (``_Layers.buried_skin``): so a pixel is seen as it was
    with the stratum kept, to float32 rounding (a Delta E of 1e-5 at most
    after a fourth glaze, ``tests/aquarelle/test_brush.py``)."""
    buried = layers.make_buried()
    bottom = layers.strata[at[0], at[1], at[2], 0].astype(np.float64)
    R_f, T_f = sp.km_film(bottom[:, : sp.N_BANDS], bottom[:, mt.IS])
    old = buried[at].astype(np.float64)
    up, down, through = old[:, 0], old[:, 1], old[:, 2]
    # (the film over what was buried, by the adding method)
    lies = 1.0 - R_f * up
    new = np.empty_like(old)
    new[:, 0] = R_f + T_f * T_f * up / lies
    new[:, 1] = down + through * through * R_f / (1.0 - up * R_f)
    new[:, 2] = T_f * through / lies
    buried[at] = new.astype(np.float32)
    # (and its skin, over that of those baked before, as far as it leaves
    # them open: as the render's chain has it)
    from ._surface_render import _skins

    skin = np.zeros(len(bottom))
    index = np.zeros(len(bottom))
    open_ = _skins([bottom[:, : mt.SHARED_PACK]], skin, index, np.ones(len(bottom)))
    kept = layers.held.array("buried_skin", (3,), np.float32)
    below = kept[at].astype(np.float64)
    below[:, 0] = skin + open_ * below[:, 0]
    below[:, 1] = index + open_ * below[:, 1]
    below[:, 2] = 1.0 - open_ * (1.0 - below[:, 2])
    kept[at] = below.astype(np.float32)
    layers.buried_volume += float(np.sum(bottom[:, mt.IV]))
    for a in (layers.strata, *layers.parts):
        strata = a[at]
        strata[:, :-1] = strata[:, 1:]
        strata[:, -1] = 0.0
        a[at] = strata


def _size(name: str, value) -> int:
    """``value`` as a size in pixels: a whole number above 0."""
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise TypeError(f"{name} must be a whole number of pixels, got {value!r}")
    if value <= 0:
        raise ValueError(f"{name} must be above 0, got {value!r}")
    return int(value)
