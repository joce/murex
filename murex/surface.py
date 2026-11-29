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

# cspell:ignore dryingshift openstax ISET ISOL

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from . import _flow
from . import matter as mt
from . import spectral as sp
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
#: laboratory paper; fibre_ratio is the ratio of the times). (Fibres at an
#: angle to the pixels are taken as their share along each axis: the cross
#: term of the diffusion is left out, exact for fibres along x or y.)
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
#: the share of its fibres that is full, or of it that water was laid on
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
#: edge, it runs off the sheet.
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
#: How long a step is. No step is rejected: what follows is what it is
#: sized by, and how far that holds.
#:
#: - It is no longer than STEP while water stands on the paper, STEP_DAMP
#:   once it has all gone into the fibres, s.
#: - While water stands, it is sized from the step before (the last that
#:   moved standing water, kept from one wait to the next, forgotten when
#:   water is laid or the air or the tilt changes): at most twice as long,
#:   and as long as would have taken MOVED of any pixel's water at its
#:   pace (of MOVED_DEPTH mm, if it held less: a film draining down a
#:   tilted board, a third of a wash deep or less, would otherwise hold
#:   every step to a second for hours). That is an aim, not a bound: a step
#:   takes more where the water speeds up (as an edge gives way: in the
#:   test's graded wash, up to 0.55 of a pixel's water). The first such step
#:   lets the water move COURANT pixels at the speed it has.
#: - The water's part of it is tried first; where the trial takes more
#:   than MOVED_MOST of any pixel's water, it is cut into as many equal
#:   sub-steps as would each take MOVED_MOST at the trial's pace. These
#:   are not tried again: as an edge gives way, a sub-step took up to 0.47,
#:   0.66 and 0.84 of a pixel's water at 2, 4 and 8 px/mm. (Trying each and
#:   cutting it again until none takes more than MOVED_MOST changes how much
#:   of a bead runs off a tilted board, 73 uL to 87 in the test's wash, the
#:   same at a bound of 0.1, 0.05 and 0.025: converged, at 33 times the
#:   sweeps of the water, 10742 against 321, for the drips' fronts; not
#:   taken.)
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
#: most on cold-pressed (``tests/test_flow.py``).
STEP = 10.0
STEP_DAMP = 20.0
COURANT = 1.0
MOVED = 0.25
MOVED_MOST = 0.1
MOVED_DEPTH = 0.05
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
#: Water reaches through the strata over one to it as exp(-V / SHIELD), V
#: their volume (units of a layer): through a film a tenth of a layer
#: thick, a third of it (an estimate). So what softens and what is lifted
#: are of every stratum, each in proportion.
SHIELD = 0.1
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
#: And what is left of a deposit joins the stratum it lies on, whatever it
#: is made of, as far as it is a negligible trace against it: wholly under
#: TRACE[0] of its volume, not at all past TRACE[1] (an estimate: a
#: thousandth of the layer it lies on is seen as nothing, and is no layer
#: of its own).
TRACE = (1e-3, 1e-2)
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
        self._flowed: tuple[float, float] | None = None
        self.air = Air() if air is None else air
        self.tilt = tilt
        H, W = self.height, self.width
        sequence = np.random.SeedSequence(seed)
        self._rng = np.random.default_rng(sequence)
        self.tooth = self.paper.tooth(H, W, self._rng, px_per_mm=self.px_per_mm)
        self.maps = self.paper.maps(H, W, self.px_per_mm, sequence)
        # (the water and the share laid on are held over the sheet padded
        # to whole tiles, which no water reaches: the flow's kernels work on
        # whole tiles; ``standing``, ``wet`` and ``laid`` are the sheet's
        # part of them)
        padded = (_whole(H), _whole(W))
        self._standing = np.zeros(padded)
        self._wet = np.zeros(padded)
        self._laid_share = np.zeros(padded)
        # (the share of each pixel's top stratum that the water standing on
        # it has softened: SOFTEN_TIME)
        self._soft = np.zeros(padded)
        # (and the share of its soluble part the running water alone has
        # lifted since it was last dry: RUN_LIFTS at most)
        self._washed = np.zeros(padded)
        self.standing = self._standing[:H, :W]
        self.wet = self._wet[:H, :W]
        #: The share of each pixel that water was laid on since it was last
        #: dry, 0..1: as wet as that to the water around it
        #: (:data:`OPEN_FROM`).
        self.laid = self._laid_share[:H, :W]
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
        self._paper_reads: _Statics | None = None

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
                layers.suspended_of(c)
        layers.place(tiles)
        places = layers.wet.slot[tiles[:, 0], tiles[:, 1]]
        here = (depth * gather(padded, tiles))[..., None]
        for c in range(len(mt.CLASSES)):
            if not carried[c].any():
                continue
            suspended = layers.suspended_of(c)
            before = suspended[places][..., mt.IV]
            after = suspended[places] + here * carried[c]
            suspended[places] = after
            self._pigment_laid += float(np.sum(after[..., mt.IV] - before))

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
        :data:`STEP`)."""
        seconds = float(seconds)
        if not (math.isfinite(seconds) and seconds >= 0.0):
            raise ValueError(f"seconds must be 0 or more, got {seconds!r}")
        _Run(self).until(seconds)
        self.time += seconds

    def dry(self) -> float:
        """Wait until no water is left (none deeper than :data:`DRY`).
        Returns the seconds waited. Raises ValueError if the air is
        saturated and water is left, which would then never dry."""
        if float(np.max(self.standing + self.wet)) <= DRY:
            return 0.0
        if self.air.rate <= 0.0:
            raise ValueError("the air is saturated: the water on the sheet never dries")
        seconds = _Run(self).until(math.inf)
        self.time += seconds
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
        in microlitres. (What a brush's water and the paper's swap as they
        mix is neither laid nor taken: only what it carries moves.)"""
        return self._taken / self.px_per_mm**2

    @property
    def water_soaked(self) -> float:
        """The water that has soaked into the fibres, in microlitres (what
        evaporated from them since included)."""
        return self._soaked / self.px_per_mm**2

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
        return self._pigment_in([self.layers.soaked, self.layers.stain])

    @property
    def pigment_strata(self) -> float:
        """The pigment in the strata on the paper, the buried included."""
        if self.layers is None:
            return 0.0
        layers = self.layers
        on = self._pigment_in([layers.strata])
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

    def relief(self, box: tuple[slice, slice] | None = None) -> np.ndarray:
        """The height of the paper's surface, mm (0 in its deepest valleys):
        its tooth times :data:`RELIEF` of its grain and depth. Over ``box``
        (rows, columns), or the whole sheet."""
        tooth = self.tooth if box is None else self.tooth[box]
        scale = RELIEF * self.paper.grain * self.paper.depth
        return tooth.astype(np.float64) * scale

    # -- seeing it -----------------------------------------------------------

    def reflectance(self) -> np.ndarray:
        """Reflectance spectrum of the surface, (H, W, N_BANDS) float32: the
        paper, under the stain in its fibres, under what is buried (baked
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
        swap: np.ndarray | None = None,
        give: np.ndarray | None = None,
        matter: np.ndarray | None = None,
        wets: np.ndarray | None = None,
    ) -> tuple[float, np.ndarray]:
        """What a tool does where it touches the sheet, at the pixels ``rows``
        and ``cols`` (each once), in this order. It loosens the share
        ``scrub`` of what lies settled there and still wet, and of what of
        the top stratum is soft (:data:`SOFTEN_TIME`), into the water
        standing there. It takes ``take`` mm of that water (no more than
        stands), and as large a share of what is suspended in it. Its own
        water takes the place of the share ``swap`` of the water left
        standing (they mix): of what that carried, which it takes, and
        carrying ``matter`` a mm, which it leaves; no water is laid or taken
        by it. It lays
        ``give`` mm of water carrying ``matter`` a mm ((3, WET_PACK), as
        :meth:`lay` has it, or None for clear water), opening the pixels to
        the water around as far as ``wets`` (a share of each pixel, as
        :meth:`lay`'s ``where``). Returns the water it took, in microlitres,
        and the matter, (3, WET_PACK) times mm2 (each class's pack, summed
        over what it took). Takes no time. (For the tools of the media:
        ``murex.aquarelle``'s brush.)"""
        carried = _check_matter(matter)
        self._check_give(rows, cols, take, give)
        layers = self.layers
        lays = (give is not None and give.any()) or (swap is not None and swap.any())
        if carried is not None and lays:
            layers = self._ensure_layers()
            for c in range(len(mt.CLASSES)):
                if carried[c].any():
                    layers.suspended_of(c)
        if layers is not None and not layers.wet_classes():
            layers = None
        if layers is not None:
            tiles = np.unique(np.stack([rows // TILE, cols // TILE], axis=1), axis=0)
            layers.place(tiles.astype(np.int64))
        if scrub is not None and layers is not None:
            self._loosen(layers, rows, cols, scrub)
        water, taken = 0.0, np.zeros((len(mt.CLASSES), mt.WET_PACK))
        if take is not None:
            water, taken = self._take_back(layers, rows, cols, take)
        if swap is not None and swap.any():
            taken += self._swap(layers, rows, cols, swap, carried)
        if give is not None and give.any():
            self._give(layers, rows, cols, give, carried, wets)
        self._flowed = None
        return water / self.px_per_mm**2, taken / self.px_per_mm**2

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

    def _loosen(self, layers: _Layers, rows, cols, scrub) -> None:
        """Loosen the share ``scrub`` of what lies settled at the pixels, and
        of what is soft of their top stratum, into the water standing
        there (none where none stands)."""
        at = layers.wet.at(rows, cols)
        loosen = np.where(self._standing[rows, cols] > 0.0, scrub, 0.0)
        for c in layers.wet_classes():
            M, D = layers.suspended[c], layers.settled[c]
            assert M is not None and D is not None
            moved = D[at] * loosen[:, None]
            D[at] -= moved
            M[at] += moved
        _lift_strata(self, layers, rows, cols, loosen)

    def _take_back(self, layers: _Layers | None, rows, cols, take):
        """Take ``take`` mm of the water standing at the pixels (no more than
        stands), and as large a share of what is suspended in it: the water,
        summed (mm over a pixel), and the matter, (3, WET_PACK)."""
        h = self._standing[rows, cols]
        took = np.minimum(np.maximum(take, 0.0), h)
        share = np.where(h > 0.0, took / np.where(h > 0.0, h, 1.0), 0.0)
        left = h - took
        left[share >= 1.0] = 0.0
        water = float(np.sum(h - left))
        self._standing[rows, cols] = left
        self._taken += water
        taken = np.zeros((len(mt.CLASSES), mt.WET_PACK))
        if layers is None:
            return water, taken
        at = layers.wet.at(rows, cols)
        for c in layers.wet_classes():
            M = layers.suspended[c]
            assert M is not None
            before = M[at]
            after = before * (1.0 - share)[:, None]
            after[share >= 1.0] = 0.0
            M[at] = after
            taken[c] = np.sum(before - after, axis=0)
            self._pigment_taken += float(taken[c, mt.IV])
        return water, taken

    def _swap(self, layers: _Layers | None, rows, cols, swap, carried):
        """A tool's water takes the place of the share ``swap`` of the water
        standing at the pixels: it takes what that carried, and leaves
        ``carried`` a mm in the same depth. Returns what it took,
        (3, WET_PACK)."""
        taken = np.zeros((len(mt.CLASSES), mt.WET_PACK))
        if layers is None:
            return taken
        h = self._standing[rows, cols]
        share = np.clip(swap, 0.0, 1.0) * (h > 0.0)
        at = layers.wet.at(rows, cols)
        for c in layers.wet_classes():
            M = layers.suspended[c]
            assert M is not None
            before = M[at]
            after = before * (1.0 - share)[:, None]
            if carried is not None and carried[c].any():
                after = after + (share * h)[:, None] * carried[c]
            M[at] = after
            gone = before * share[:, None]
            taken[c] = np.sum(gone, axis=0)
            self._pigment_taken += float(taken[c, mt.IV])
            if carried is not None and carried[c].any():
                came = (share * h)[:, None] * carried[c]
                self._pigment_laid += float(np.sum(came[:, mt.IV]))
        return taken

    def _give(self, layers: _Layers | None, rows, cols, give, carried, wets) -> None:
        """Lay ``give`` mm of water at the pixels, carrying ``carried`` a mm
        (or nothing), opening them as far as ``wets``."""
        h = self._standing[rows, cols]
        new = h + give
        self._standing[rows, cols] = new
        self._laid += float(np.sum(new - h))
        if wets is not None:
            laid = self._laid_share
            laid[rows, cols] = np.maximum(laid[rows, cols], wets)
        if carried is None or layers is None:
            return
        at = layers.wet.at(rows, cols)
        for c in range(len(mt.CLASSES)):
            if not carried[c].any():
                continue
            M = layers.suspended_of(c)
            before = M[at]
            after = before + give[:, None] * carried[c]
            M[at] = after
            self._pigment_laid += float(np.sum(after[:, mt.IV] - before[:, mt.IV]))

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


def gather(a: np.ndarray, tiles: np.ndarray) -> np.ndarray:
    """The tiles ``tiles`` (each its tile row and column) of the padded sheet
    array ``a``, as (n, TILE, TILE, ...): a copy."""
    return _tiles_view(a)[tiles[:, 0], :, tiles[:, 1]]


def scatter(a: np.ndarray, tiles: np.ndarray, values: np.ndarray) -> None:
    """Write ``values`` (n, TILE, TILE, ...) into the tiles ``tiles`` of the
    padded sheet array ``a``."""
    _tiles_view(a)[tiles[:, 0], :, tiles[:, 1]] = values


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
            made = np.zeros((places.size, *a.shape[1:]), a.dtype)
            fresh = self._fresh[name]
            if fresh is not None:
                fresh(made)
            a[places] = made
        tiles = self.tiles[places]
        self.slot[tiles[:, 0], tiles[:, 1]] = -1
        self.tiles[places] = -1
        self._free.extend(int(p) for p in sorted(places.tolist(), reverse=True))

    def _grow(self, needed: int) -> None:
        # (a quarter more than it needs, not twice: a sheet wet all over
        # holds its pool and, while it grows, a copy of it)
        size = max(needed, len(self.tiles) + len(self.tiles) // 4, 16)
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


def _lets_all_through(buried: np.ndarray) -> None:
    """Nothing buried: a film that lets all the light through."""
    buried[..., 2, :] = 1.0


class _Layers:
    """The matter on a sheet, held over the tiles of it (:data:`TILE` px
    square) that water has reached.

    The wet layer, float64 (it changes by small amounts at every step),
    over the tiles water is within reach of now (``wet``, a :class:`_Pool`
    whose places are given up as the tiles dry): for each class of particle
    (:data:`murex.matter.CLASSES`), the matter suspended in the water and
    what has settled on the paper and is still wet, each (places, TILE,
    TILE, WET_PACK) or None until that class is laid; and what the fibres
    have taken with the water of a pixel still wet (``soaked``).

    What stays, float32 (it changes once, when a pixel dries), over every
    tile water has ever reached (``held``): the strata on the paper,
    (places, TILE, TILE, STRATA, STRATUM_PACK), ``count`` of them at each
    pixel, from the paper up; the stain in the fibres, (places, TILE, TILE,
    STRATUM_PACK); and what is buried under the strata, baked into how it
    is seen: a film's reflectance from above and from below and its
    transmittance, (places, TILE, TILE, 3, N_BANDS), or None until a fourth
    stratum comes. ``buried_volume`` is the pigment baked, which is no
    longer kept per pixel. :meth:`sheet` gives any of them over the whole
    sheet."""

    def __init__(self, height: int, width: int):
        self.height, self.width = height, width
        rows, cols = _whole(height) // TILE, _whole(width) // TILE
        self.wet = _Pool(rows, cols, reuse=True)
        self.held = _Pool(rows, cols, reuse=False)
        self.buried_volume = 0.0
        self._classes = [False] * len(mt.CLASSES)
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

    def _wet_of(self, what: str, c: int) -> np.ndarray | None:
        return self.wet.arrays.get(f"{what}{c}") if self._classes[c] else None

    @property
    def strata(self) -> np.ndarray:
        return self.held.array("strata", (STRATA, mt.STRATUM_PACK), np.float32)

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

    def make_buried(self) -> np.ndarray:
        """What is buried, made if nothing was: letting all through."""
        self._has_buried = True
        return self.held.array("buried", (3, sp.N_BANDS), np.float32, _lets_all_through)

    def suspended_of(self, c: int) -> np.ndarray:
        """The suspended matter of class ``c``, made if there was none (with
        what settles of it, and what the fibres take)."""
        if not self._classes[c]:
            self._classes[c] = True
            for what in ("suspended", "settled"):
                self.wet.array(f"{what}{c}", (mt.WET_PACK,), np.float64)
            self.wet.array("soaked", (mt.WET_PACK,), np.float64)
        return self.wet.arrays[f"suspended{c}"]

    def wet_classes(self) -> list[int]:
        return [c for c in range(len(mt.CLASSES)) if self._classes[c]]

    # -- the tiles ---------------------------------------------------------

    def place(self, tiles: np.ndarray) -> None:
        """Hold the wet layer and the strata over ``tiles`` (n, 2)."""
        self.held.place(tiles)
        if self.wet_classes():
            self.wet.place(tiles)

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
            empty &= ~a[idle].reshape(idle.size, -1).any(axis=1)
        self.wet.free(idle[empty])

    def sheet(self, name: str) -> np.ndarray:
        """The array ``name`` (``"strata"``, ``"count"``, ``"stain"``,
        ``"buried"``, ``"soaked"``, ``"suspended0"``...) over the whole
        sheet, (height, width, ...): zeros (or, buried, letting all
        through) where nothing is held."""
        if name in ("strata", "count", "stain"):
            getattr(self, name)  # (made if it was not)
        if name == "buried" and self.buried is None:
            out = np.zeros((self.height, self.width, 3, sp.N_BANDS), np.float32)
            out[..., 2, :] = 1.0
            return out
        pool = self.held if name in self.held.arrays else self.wet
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
    """What the flow reads of a surface's paper, over the whole sheet padded
    to whole tiles, in float64: the water its fibres hold when full
    (``cap``, mm; 1 in the padding, which no water reaches), how fast water
    soaks into them (``soak_rate``: the square of what they hold grows by
    it a second, Lucas-Washburn slowed by the sizing), how fast the water
    in them wicks to the next pixel along x and along y (``wick_x``,
    ``wick_y``: the diffusivity where they are full over the square of a
    pixel, a second), and the paper's relief, mm (``relief``)."""

    def __init__(self, s: Surface):
        maps = s.maps
        H, W = s.height, s.width
        shape = (_whole(H), _whole(W))

        def padded(a, fill=0.0):
            out = np.full(shape, fill)
            out[:H, :W] = a
            return out

        self.cap = padded(maps.capacity.astype(np.float64), 1.0)
        sizing = maps.sizing.astype(np.float64)
        porosity = maps.porosity.astype(np.float64)
        # (Lucas-Washburn: the square of the coefficient, slowed by the
        # sizing; into the sheet the water fills its pores as it goes)
        lw = WICKING**2 * SIZED**sizing
        self.soak_rate = padded(porosity**2 * lw)
        angle = maps.fibre_angle.astype(np.float64)
        ratio = np.sqrt(maps.fibre_ratio.astype(np.float64))
        along_x = np.cos(angle) ** 2 * ratio + np.sin(angle) ** 2 / ratio
        along_y = np.sin(angle) ** 2 * ratio + np.cos(angle) ** 2 / ratio
        full = WICK_SHAPE * lw * s.px_per_mm**2
        self.wick_x = padded(full * along_x)
        self.wick_y = padded(full * along_y)
        self.relief = padded(s.relief())
        self._lying: tuple[float, np.ndarray] | None = None

    def lying(self, cos_tilt: float) -> np.ndarray:
        """What the water lies on: the relief, as high as it is across a
        board whose tilt has this cosine."""
        if self._lying is None or self._lying[0] != cos_tilt:
            self._lying = (cos_tilt, cos_tilt * self.relief)
        return self._lying[1]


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
        self.longest = int(
            max(
                (self.lines[:, 2] - self.lines[:, 1]).max(),
                (self.chunks[:, 3] - self.chunks[:, 2]).max(),
            )
        )
        # (the lines and columns that end at the sheet's edges, which water
        # runs off)
        L = self.lines
        self.left = L[L[:, 1] == 0, 0]
        self.right = L[L[:, 2] == width, 0]
        C = self.chunks
        self.top = _columns_of(C[C[:, 2] == 0])
        self.bottom = _columns_of(C[C[:, 3] == height])


def _runs(mask: np.ndarray):
    """The runs of set cells along each row of ``mask``: (row, first, past
    the last)."""
    padded = np.zeros((mask.shape[0], mask.shape[1] + 2), np.int8)
    padded[:, 1:-1] = mask
    d = np.diff(padded, axis=1)
    starts, stops = np.nonzero(d == 1), np.nonzero(d == -1)
    return zip(starts[0].tolist(), starts[1].tolist(), stops[1].tolist(), strict=True)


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
        #: no water goes further in a step (:func:`murex._flow.openness`).
        self.margin = max(self.reach, self.near) + 2
        # (the last step that moved standing water: how long it was, and the
        # largest share of any pixel's water it took; kept by the surface
        # from one wait to the next, so that how a wait is cut shows as
        # little as it can)
        self.last: tuple[float, float] | None = surface._flowed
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
        _flow.mark_reach(boxes, self.margin, rows, cols, s.height, s.width, active)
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
        self.room = s._scratch
        statics = self.statics = s._statics()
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
        self.layers = s.layers
        self.classes = [] if self.layers is None else self.layers.wet_classes()

    def gather(self, a: np.ndarray) -> np.ndarray:
        return gather(a, self.tiles)

    def scatter(self, a: np.ndarray, values: np.ndarray) -> None:
        scatter(a, self.tiles, values)

    def longest(self, rate: float) -> float:
        """How long the next step may be."""
        area, k = self.area, self.k
        h, w = self.h, self.w
        per_line = np.zeros(len(area.lines))
        longest = math.inf
        standing = bool((self.gather(h) > 0.0).any())
        if standing:
            # (how far water may go in this step: a square of ``margin``
            # about every wet pixel, the same wherever the tiles fall)
            along, reach = self.room("along", dtype=np.uint8), self.room(
                "reach", dtype=np.uint8
            )
            k.reach_rows(h, w, area.lines, self.run.margin, along)
            k.reach_columns(along, area.chunks, self.run.margin, reach)
            k.openness(
                w,
                self.statics.cap,
                self.laid,
                reach,
                OPEN_FROM,
                OPEN_FULL,
                self.tiles,
                self.op,
            )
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
                dt, share = last
                grown = 2.0 * dt
                if share > 0.0:
                    grown = min(grown, dt * MOVED / share)
                longest = min(longest, grown)
        st = self.statics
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
        if moving > 0.0:
            longest = min(longest, WICK_COURANT / moving)
        if rate > 0.0:
            longest = min(longest, STEP if standing else STEP_DAMP)
        self.standing = standing
        return longest

    def step(self, dt: float, rate: float) -> bool:
        """One step of ``dt`` seconds. Returns whether anything changed."""
        h, w = self.h, self.w
        before = (self.gather(h), self.gather(w))
        was_wet = (before[0] > 0) | (before[1] > 0)
        self._soak(dt)
        if self.standing and (self.gather(h) > 0.0).any():
            self._flow(dt)
            self._stir()
            self._disperse(dt)
        else:
            self.run.last = None
        if self.layers is not None and self.standing:
            self._soften(dt)
        if (self.gather(w) > 0.0).any():
            self._wick(dt)
        if rate > 0.0:
            self._evaporate(dt, rate)
        # the heavy pigment slides into the hollows; where a pixel dried,
        # what it held becomes a stratum and a stain
        after = (self.gather(h), self.gather(w))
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
            self.s._soft[rows, cols] = 0.0
            self.s._washed[rows, cols] = 0.0
            if self.layers is not None:
                _dry_out(self.layers, rows, cols, self.classes)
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
            layers.soaked,
        )
        assert suspended is not None and settled is not None and soaked is not None
        return suspended, settled, soaked

    def _soak(self, dt: float) -> None:
        """Soaking in; what goes into the fibres with the water, and what
        settles on the paper and lifts from it."""
        n = len(self.tiles)
        taken, gained = np.empty((n, TILE, TILE)), np.empty((n, TILE, TILE))
        st = self.statics
        self.k.soak(self.h, self.w, st.cap, st.soak_rate, dt, self.tiles, taken, gained)
        self.s._soaked += float(np.sum(gained))
        for c in self.classes:
            suspended, settled, soaked = self._matter(c)
            self.k.exchange(
                suspended,
                settled,
                soaked,
                self.tiles,
                taken,
                self.h,
                dt,
                ADSORB[c],
                LIFT[c],
                DRY,
                EMPTY,
            )

    def _flow(self, dt: float) -> None:
        """The standing water flows, and carries its pigment; what reaches
        the sheet's edge deep enough runs off it. The water's step is tried
        first on its own: where the trial takes MOVED_MOST of any pixel's
        water or less, it is the step; where it takes more (an edge giving
        way, its depths lagged at the start of a step grown long while the
        water was still), the step is cut into as many sub-steps as would
        keep each to MOVED_MOST at the trial's pace (``whole_ceil``). The
        sub-steps are not tried again: as an edge gives way, one takes more
        (see :data:`MOVED_MOST`)."""
        h = self.h
        before = self.gather(h)
        trial = self.room("trial")
        self.scatter(trial, before)
        fx, fy, across = self._water(trial, dt, "")
        tried = self.gather(trial)
        lost = np.maximum(before - tried, 0.0) / np.maximum(before, MOVED_DEPTH)
        cuts = max(whole_ceil(float(lost.max()) / MOVED_MOST), 1)
        if cuts == 1:
            self.scatter(h, tried)
            self._carried(fx, fy, across)
        else:
            area = self.area
            fx = self.room("all x", cols=1)
            fy = self.room("all y", rows=1)
            for i in range(cuts):
                more_x, more_y, across = self._water(h, dt / cuts, " cut")
                self._carried(more_x, more_y, across)
                if i == 0:
                    self.k.copy_rows(fx, more_x, area.lines)
                    self.k.copy_columns(fy, more_y, area.chunks)
                else:
                    self.k.add_rows(fx, more_x, area.lines)
                    self.k.add_columns(fy, more_y, area.chunks)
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
        # behind it)
        moved = np.maximum(before - after, 0.0) / np.maximum(before, MOVED_DEPTH)
        self.run.last = (dt, float(moved.max()))

    def _water(self, h, dt, name: str):
        """One step of the standing water ``h``, in place: along the rows,
        then the columns. Returns the fluxes across the faces along the
        rows and along the columns, and the depths between the two
        sweeps (arrays of the room called ``name``)."""
        area, s = self.area, self.s
        k = dt * mt.GRAVITY / (3.0 * mt.KINEMATIC_VISCOSITY * self.run.dx**2)
        fx = self.room("x" + name, cols=1)
        fy = self.room("y" + name, rows=1)
        n = area.longest + 1
        room = np.empty((len(area.lines), 7, n))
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
        room = np.empty((len(area.chunks), _flow.CHUNK, 11, n))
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
        edges = (
            fx[area.right, s.width],
            -fx[area.left, 0],
            fy[s.height, area.bottom],
            -fy[0, area.top],
        )
        s._run_off += sum(float(np.sum(e)) for e in edges)
        n = area.longest + 1
        sweeps = (
            (
                edges[:2],
                self.k.carry_rows,
                across,
                fx,
                area.lines,
                (len(area.lines), 4, n),
            ),
            (
                edges[2:],
                self.k.carry_columns,
                self.h,
                fy,
                area.chunks,
                (len(area.chunks), _flow.CHUNK, 5, n),
            ),
        )
        slot = self.layers.wet.slot if self.layers is not None else None
        for ends, carry, depth, faces, lines, room in sweeps:
            leaves = any(bool(e.any()) for e in ends)
            for c in self.classes:
                suspended = self._matter(c)[0]
                held = float(np.sum(suspended[..., mt.IV])) if leaves else 0.0
                carry(suspended, slot, depth, False, faces, lines, np.empty(room))
                if leaves:
                    gone = held - float(np.sum(suspended[..., mt.IV]))
                    s._pigment_run_off += gone

    def _disperse(self, dt: float) -> None:
        """What the water carries spreads in it (:data:`DISPERSE`)."""
        if self.layers is None:
            return
        area = self.area
        k = DISPERSE * dt / self.run.dx**2
        ramp = np.array([DISPERSE_FROM, DISPERSE_FULL])
        slot = self.layers.wet.slot
        n = area.longest + 1
        # (the heavy grains settle in seconds, in the hollows: what spreads
        # is the fine and the dissolved, which ride the water)
        for c in self.classes:
            if c == mt.HEAVY:
                continue
            M = self._matter(c)[0]
            self.k.disperse_rows(
                M, slot, self.h, ramp, k, area.lines, np.empty((len(area.lines), 4, n))
            )
            self.k.disperse_columns(
                M,
                slot,
                self.h,
                ramp,
                k,
                area.chunks,
                np.empty((len(area.chunks), _flow.CHUNK, 5, n)),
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
        stratum of a pixel softens (:data:`SOFTEN_TIME`)."""
        layers = self.layers
        assert layers is not None
        held = layers.held.slot[self.tiles[:, 0], self.tiles[:, 1]]
        count = layers.count[held]
        h = self.gather(self.h)
        k, y, x = np.nonzero((count > 0) & (h > 0.0))
        if k.size == 0:
            return
        top = layers.strata[held[k], y, x, count[k, y, x].astype(np.intp) - 1]
        # (the strata under the top one soften too, as far as water reaches)
        soluble = (top[:, mt.ISOL] > 0.0) | (count[k, y, x] > 1)
        under = np.clip(h[k, y, x] / FILL_DEPTH, 0.0, 1.0)
        target = np.where(soluble, under * under * (3.0 - 2.0 * under), 0.0)
        rows = self.tiles[k, 0] * TILE + y
        cols = self.tiles[k, 1] * TILE + x
        soft = self.s._soft[rows, cols]
        grown = soft + (target - soft) * -np.expm1(-dt / SOFTEN_TIME)
        self.s._soft[rows, cols] = np.maximum(soft, grown)

    def _wick(self, dt: float) -> None:
        """The water in the fibres wicks, along the rows, then the columns
        (Crank-Nicolson, the fibres' conductance as the water is at the start
        of each: see :data:`WICK_COURANT`)."""
        area, st = self.area, self.statics
        n = area.longest + 1
        rows, cols = np.empty((len(area.lines), 5, n)), np.empty(
            (len(area.chunks), _flow.CHUNK, 9, n)
        )
        self.k.wick_rows(self.w, st.cap, st.wick_x, dt, WICK_POWER, area.lines, rows)
        self.k.wick_columns(
            self.w, st.cap, st.wick_y, dt, WICK_POWER, area.chunks, cols
        )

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
        n = area.longest + 1
        self.k.carry_rows(
            D, slot, self.h, True, fx, area.lines, np.empty((len(area.lines), 4, n))
        )
        self.k.carry_columns(
            D,
            slot,
            self.h,
            True,
            fy,
            area.chunks,
            np.empty((len(area.chunks), _flow.CHUNK, 5, n)),
        )


def _dry_out(
    layers: _Layers, rows: np.ndarray, cols: np.ndarray, classes: list[int]
) -> None:
    """Where the pixels at ``rows`` and ``cols`` have dried: what settled
    there becomes a new stratum on top (the bottom one baked into what it is
    seen over if there were already :data:`STRATA`), and what went into its
    fibres joins its stain."""
    at = layers.wet.at(rows, cols)
    held = layers.held.at(rows, cols)
    new = np.zeros((rows.size, mt.SHARED_PACK))
    for c in classes:
        # (what was still suspended where the water went is laid there)
        for kept in (layers.settled[c], layers.suspended[c]):
            assert kept is not None
            new += kept[at][:, : mt.SHARED_PACK]
            kept[at] = 0.0
    if layers.soaked is not None:
        soaked = layers.soaked[at][:, : mt.SHARED_PACK]
        layers.soaked[at] = 0.0
        stain = layers.stain[held]
        stain[:, : mt.SHARED_PACK] += soaked.astype(np.float32)
        layers.stain[held] = stain
    has = new[:, mt.IV] > 0.0
    if not has.any():
        return
    _add_strata(layers, tuple(a[has] for a in held), new[has])


def _lift_strata(s: Surface, layers: _Layers, rows, cols, share) -> None:
    """Lift ``share`` of what is soft of the strata the water reaches at the
    pixels at ``rows`` and ``cols`` into the water standing there: each
    stratum as far as those above it let the water through to it
    (:data:`SHIELD`). What is soft is a share of their
    soluble part (their SOLUBLE volume), and what is lifted is taken from
    that part: the rest of a stratum, what is left of it, is the less
    soluble, and no more of it is ever lifted than was soluble. It goes
    into the fine class or the heavy by how fast its particles settle
    (:func:`murex.matter.heavy_shares`). What leaves a stratum (float32) is
    counted as it is stored, so that the books still balance."""
    soft = s._soft[rows, cols]
    held = layers.held.at(rows, cols)
    count = layers.count[held].astype(np.intp)
    on = (share * soft > 0.0) & (count > 0)
    if not on.any():
        return
    rows, cols, share, soft = rows[on], cols[on], share[on], soft[on]
    held = tuple(a[on] for a in held)
    count = count[on]
    moved = np.zeros((rows.size, mt.STRATUM_PACK))
    # (from the top down: each stratum as far as the water reaches through
    # the volume of those above it)
    above = np.zeros(rows.size)
    for level in range(1, STRATA + 1):
        at = count >= level
        if not at.any():
            break
        reach = np.exp(-above / SHIELD)
        under = (*(a[at] for a in held), count[at] - level)
        above[at] += layers.strata[under][:, mt.IV].astype(np.float64)
        where = under
        old = layers.strata[where].astype(np.float64)
        vol, soluble = old[:, mt.IV], old[:, mt.ISOL]
        lifted = np.minimum(share[at] * soft[at] * reach[at] * soluble, soluble)
        f = np.where(vol > 0.0, lifted / np.where(vol > 0.0, vol, 1.0), 0.0)
        new = old * (1.0 - f)[:, None]
        # (what is lifted was all soluble)
        new[:, mt.ISOL] = np.maximum(soluble - lifted, 0.0)
        stored = new.astype(np.float32)
        moved[at] += old - stored.astype(np.float64)
        layers.strata[where] = stored
    # (what is soft of the soluble part left)
    s._soft[rows, cols] = np.where(
        share * soft < 1.0,
        soft * (1.0 - share) / np.maximum(1.0 - share * soft, 1e-300),
        0.0,
    )
    lift = moved[:, mt.IV]
    speed = np.where(
        lift > 0.0, moved[:, mt.ISET] / np.where(lift > 0.0, lift, 1.0), 0.0
    )
    heavy = mt.heavy_shares(speed)
    packs = moved[:, : mt.WET_PACK]
    for c, part in ((mt.FINE, 1.0 - heavy), (mt.HEAVY, heavy)):
        if not (part > 0.0).any():
            continue
        M = layers.suspended_of(c)
        layers.wet.place(np.unique(np.stack([rows // TILE, cols // TILE], 1), axis=0))
        at = layers.wet.at(rows, cols)
        M[at] += packs * part[:, None]


def _add_strata(layers: _Layers, held, new: np.ndarray) -> None:
    """Lay ``new`` (n, SHARED_PACK) on the strata at the places ``held`` of
    the strata's pool. As far as it is made of what the strata there are
    made of (pigment water lifted from them, laid again: :data:`JOINS`),
    each part joins the stratum it is like; as far as it is a negligible
    trace against the top one (:data:`TRACE`), it joins that one; the rest
    is a stratum of its own on top. Ramps all: a wash's own pigment does not
    lie over it as a stratum to shield it, and a glaze of another paint,
    however pale, lies as a layer of its own."""
    count = layers.count[held].astype(np.intp)
    rest = np.ones(count.size)
    lies = count > 0
    if lies.any():
        at = tuple(a[lies] for a in held)
        stack = layers.strata[at[0], at[1], at[2]].astype(np.float64)
        shares = _joins(new[lies], stack, count[lies])
        for level in range(STRATA):
            share = shares[:, level]
            put = share > 0.0
            if not put.any():
                continue
            where = (*(a[put] for a in at), np.full(int(put.sum()), level))
            stratum = layers.strata[where].astype(np.float64)
            stratum[:, : mt.SHARED_PACK] += new[lies][put] * share[put][:, None]
            layers.strata[where] = stratum.astype(np.float32)
        rest[lies] = np.maximum(1.0 - shares.sum(axis=1), 0.0)
    left = rest > 0.0
    if not left.any():
        return
    held = tuple(a[left] for a in held)
    new = new[left] * rest[left][:, None]
    count = count[left]
    full = count >= STRATA
    if full.any():
        _bake(layers, tuple(a[full] for a in held))
        count[full] = STRATA - 1
    stratum = np.zeros((new.shape[0], mt.STRATUM_PACK), np.float32)
    stratum[:, : mt.SHARED_PACK] = new
    layers.strata[held[0], held[1], held[2], count] = stratum
    layers.count[held] = (count + 1).astype(np.uint8)


def _smooth(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _joins(new: np.ndarray, stack: np.ndarray, count: np.ndarray) -> np.ndarray:
    """How much of each deposit ``new`` (n, SHARED_PACK) joins each of the
    strata ``stack`` (n, STRATA, STRATUM_PACK), ``count`` of them, from the
    bottom: (n, STRATA) shares, summing to 1 at most. The deposit's
    absorption over the bands and scattering are taken as made of the
    strata's, each for its volume, in amounts not below 0 (least squares,
    over every set of the strata); as far as what is left over is small
    against it (:data:`JOINS`), each part joins its stratum, by its share
    of what is explained. And as far as what is left of it is a negligible
    trace against the top stratum (:data:`TRACE`), it joins that one."""
    n = new.shape[0]
    parts = [*range(sp.N_BANDS), mt.IS]
    x = new[:, parts]
    vols = stack[:, :, mt.IV]
    valid = (np.arange(STRATA)[None, :] < count[:, None]) & (vols > 0.0)
    C = stack[:, :, parts] / np.where(valid, vols, 1.0)[:, :, None]
    size = np.maximum(np.abs(x).sum(axis=1), 1e-300)
    best = size.copy()  # (nothing explained: all of it left over)
    amounts = np.zeros((n, STRATA))
    for mask in range(1, 2**STRATA):
        idx = [i for i in range(STRATA) if mask >> i & 1]
        ok = valid[:, idx].all(axis=1)
        if not ok.any():
            continue
        A = C[ok][:, idx, :]
        G = A @ A.transpose(0, 2, 1)
        G += (
            np.eye(len(idx))[None]
            * 1e-12
            * np.trace(G, axis1=1, axis2=2)[:, None, None]
        )
        a = np.linalg.solve(G, (A @ x[ok][:, :, None]))[:, :, 0]
        left = np.abs(x[ok] - (a[:, :, None] * A).sum(axis=1)).sum(axis=1)
        better = (a >= 0.0).all(axis=1) & (left < best[ok])
        if better.any():
            rows = np.flatnonzero(ok)[better]
            best[rows] = left[better]
            amounts[rows] = 0.0
            amounts[np.ix_(rows, idx)] = a[better]
    explained = _smooth((JOINS[1] - best / size) / (JOINS[1] - JOINS[0]))
    total = amounts.sum(axis=1)
    shares = np.where(
        total[:, None] > 0.0,
        explained[:, None] * amounts / np.where(total > 0.0, total, 1.0)[:, None],
        0.0,
    )
    # (what is left of it joins the top stratum as far as it is a
    # negligible trace against it: no stratum of next to nothing)
    top = np.maximum(count - 1, 0)
    base = np.maximum(vols[np.arange(n), top], 1e-300)
    rest = np.maximum(1.0 - shares.sum(axis=1), 0.0)
    trace = _smooth((TRACE[1] - rest * new[:, mt.IV] / base) / (TRACE[1] - TRACE[0]))
    shares[np.arange(n), top] += trace * rest
    return shares


def _bake(layers: _Layers, at) -> None:
    """Bake the bottom stratum of the pixels ``at`` (places in the strata's
    pool: place, row, column) into what is buried, and move the others down
    one."""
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
    layers.buried_volume += float(np.sum(bottom[:, mt.IV]))
    strata = layers.strata[at]
    strata[:, :-1] = strata[:, 1:]
    strata[:, -1] = 0.0
    layers.strata[at] = strata


def _size(name: str, value) -> int:
    """``value`` as a size in pixels: a whole number above 0."""
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise TypeError(f"{name} must be a whole number of pixels, got {value!r}")
    if value <= 0:
        raise ValueError(f"{name} must be above 0, got {value!r}")
    return int(value)
