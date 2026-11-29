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

# cspell:ignore dryingshift openstax ISET

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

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
#: Boxes of fewer pixels than this are worked on one core: waking the
#: threads would cost more than they save (the kernels are the same, and so
#: are the bits).
PARALLEL_FROM = 200 * 200
#: The box the layers are held over grows, on each side it must grow, by
#: its size over LAYERS_SLACK and 8 pixels more than it must
#: (:meth:`_Layers.reach`). The flow works on the box of what is wet, not
#: on the layers', so this changes no result.
LAYERS_SLACK = 4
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
    held over the box of the sheet that has been wet (:class:`_Layers`),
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
        self.standing = np.zeros((H, W))
        self.wet = np.zeros((H, W))
        #: The share of each pixel that water was laid on since it was last
        #: dry, 0..1: as wet as that to the water around it
        #: (:data:`OPEN_FROM`).
        self.laid = np.zeros((H, W))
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
        self._pigment_laid = 0.0
        self._pigment_run_off = 0.0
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
        joins what stands there; laying it takes no time. (A stand-in for a
        wet brush, which comes with the next step.) Raises ValueError if a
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
        box = _box_of(share > 0, 0, self.height, self.width)
        if box is None:
            return
        layers = self._layers_over(box)
        y0, x0 = layers.origin
        sub = (slice(box[0] - y0, box[2] - y0), slice(box[1] - x0, box[3] - x0))
        here = (depth * share[box[0] : box[2], box[1] : box[3]])[..., None]
        for c in range(len(mt.CLASSES)):
            if not carried[c].any():
                continue
            suspended = layers.suspended_of(c)
            before = suspended[sub][..., mt.IV].copy()
            suspended[sub] += here * carried[c]
            after = suspended[sub][..., mt.IV]
            self._pigment_laid += float(np.sum(after - before))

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
        microlitres. With what has evaporated and run off, it is what was
        laid, to rounding."""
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
    def pigment_on_sheet(self) -> float:
        """All the pigment on the sheet. With what ran off, it is what was
        laid, to rounding."""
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

    def _layers_over(self, box: tuple[int, int, int, int]) -> _Layers:
        """The layers, reaching over ``box`` (y0, x0, y1, x1) at least."""
        if self.layers is None:
            self.layers = _Layers(box)
        else:
            self.layers.reach(box, self.height, self.width)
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


def _box_of(mask: np.ndarray, margin: int, height: int, width: int):
    """The rows and columns where ``mask`` is set, grown by ``margin`` and
    kept on the sheet: (y0, x0, y1, x1), or None."""
    rows, cols = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    if rows.size == 0:
        return None
    return (
        max(int(rows[0]) - margin, 0),
        max(int(cols[0]) - margin, 0),
        min(int(rows[-1]) + 1 + margin, height),
        min(int(cols[-1]) + 1 + margin, width),
    )


class _Layers:
    """The matter on part of a sheet: the box of it (``origin``, ``shape``)
    that has been wet with something in the water, which grows as more is
    laid elsewhere.

    The wet layer, float64 (it changes by small amounts at every step):
    for each class of particle (:data:`murex.matter.CLASSES`), the matter
    suspended in the water and what has settled on the paper and is still
    wet, each (h, w, WET_PACK) or None until that class is laid; and what
    the fibres have taken with the water of a pixel still wet (``soaked``).

    What stays, float32 (it changes once, when a pixel dries): the strata on
    the paper, (h, w, STRATA, STRATUM_PACK), ``count`` of them at each pixel,
    from the paper up; the stain in the fibres, (h, w, STRATUM_PACK); and
    what is buried under the strata, baked into how it is seen: a film's
    reflectance from above and from below and its transmittance, (h, w, 3,
    N_BANDS), or None until a fourth stratum comes. ``buried_volume`` is the
    pigment baked, which is no longer kept per pixel."""

    def __init__(self, box: tuple[int, int, int, int]):
        y0, x0, y1, x1 = box
        self.origin = (y0, x0)
        self.shape = (y1 - y0, x1 - x0)
        n = len(mt.CLASSES)
        self.suspended: list[np.ndarray | None] = [None] * n
        self.settled: list[np.ndarray | None] = [None] * n
        self.soaked: np.ndarray | None = None
        h, w = self.shape
        self.strata = np.zeros((h, w, STRATA, mt.STRATUM_PACK), np.float32)
        self.count = np.zeros((h, w), np.uint8)
        self.stain = np.zeros((h, w, mt.STRATUM_PACK), np.float32)
        self.buried: np.ndarray | None = None
        self.buried_volume = 0.0

    @property
    def box(self) -> tuple[int, int, int, int]:
        y0, x0 = self.origin
        return y0, x0, y0 + self.shape[0], x0 + self.shape[1]

    def suspended_of(self, c: int) -> np.ndarray:
        """The suspended matter of class ``c``, made if there was none (with
        what settles of it)."""
        if self.suspended[c] is None:
            self.suspended[c] = np.zeros((*self.shape, mt.WET_PACK))
            self.settled[c] = np.zeros((*self.shape, mt.WET_PACK))
        if self.soaked is None:
            self.soaked = np.zeros((*self.shape, mt.WET_PACK))
        out = self.suspended[c]
        assert out is not None
        return out

    def reach(self, box: tuple[int, int, int, int], height: int, width: int) -> None:
        """Grow to reach over ``box`` too (y0, x0, y1, x1), on a sheet
        ``height`` by ``width``: on each side it must grow, further than it
        must (:data:`LAYERS_SLACK`), so that water spreading a pixel at a
        time does not copy every layer at every step."""
        y0, x0, y1, x1 = self.box
        if box[0] >= y0 and box[1] >= x0 and box[2] <= y1 and box[3] <= x1:
            return
        dy = (y1 - y0) // LAYERS_SLACK + 8
        dx = (x1 - x0) // LAYERS_SLACK + 8
        new = (
            max(box[0] - dy, 0) if box[0] < y0 else y0,
            max(box[1] - dx, 0) if box[1] < x0 else x0,
            min(box[2] + dy, height) if box[2] > y1 else y1,
            min(box[3] + dx, width) if box[3] > x1 else x1,
        )
        at = (slice(y0 - new[0], y1 - new[0]), slice(x0 - new[1], x1 - new[1]))
        shape = (new[2] - new[0], new[3] - new[1])

        def moved(a: np.ndarray | None, buried: bool = False) -> np.ndarray | None:
            if a is None:
                return None
            out = np.zeros((*shape, *a.shape[2:]), a.dtype)
            if buried:
                out[:, :, 2] = 1.0  # (nothing buried there: it lets all through)
            out[at] = a
            return out

        self.suspended = [moved(a) for a in self.suspended]
        self.settled = [moved(a) for a in self.settled]
        self.soaked = moved(self.soaked)
        strata, count, stain = moved(self.strata), moved(self.count), moved(self.stain)
        assert strata is not None and count is not None and stain is not None
        self.strata, self.count, self.stain = strata, count, stain
        self.buried = moved(self.buried, buried=True)
        self.origin, self.shape = (new[0], new[1]), shape

    def wet_classes(self) -> list[int]:
        return [c for c in range(len(mt.CLASSES)) if self.suspended[c] is not None]


class _Statics:
    """What the flow reads of a surface's paper, over the whole sheet, in
    float64: the water its fibres hold when full (``cap``, mm), how fast
    water soaks into them (``soak_rate``: the square of what they hold grows
    by it a second, Lucas-Washburn slowed by the sizing), and how fast the
    water in them wicks to the next pixel along x and along y
    (``wick_x``, ``wick_y``: the diffusivity where they are full over the
    square of a pixel, a second)."""

    def __init__(self, s: Surface):
        maps = s.maps
        self.cap = np.ascontiguousarray(maps.capacity, dtype=np.float64)
        sizing = maps.sizing.astype(np.float64)
        porosity = maps.porosity.astype(np.float64)
        # (Lucas-Washburn: the square of the coefficient, slowed by the
        # sizing; into the sheet the water fills its pores as it goes)
        lw = WICKING**2 * SIZED**sizing
        self.soak_rate = np.ascontiguousarray(porosity**2 * lw)
        angle = maps.fibre_angle.astype(np.float64)
        ratio = np.sqrt(maps.fibre_ratio.astype(np.float64))
        along_x = np.cos(angle) ** 2 * ratio + np.sin(angle) ** 2 / ratio
        along_y = np.sin(angle) ** 2 * ratio + np.cos(angle) ** 2 / ratio
        full = WICK_SHAPE * lw * s.px_per_mm**2
        self.wick_x = np.ascontiguousarray(full * along_x)
        self.wick_y = np.ascontiguousarray(full * along_y)


#: Whether the flow's kernels have been checked against the band count.
_CHECKED = []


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
        self.margin = max(self.reach, self.near) + 2
        # (the last step that moved standing water: how long it was, and the
        # largest share of any pixel's water it took; kept by the surface
        # from one wait to the next, so that how a wait is cut shows as
        # little as it can)
        self.last: tuple[float, float] | None = surface._flowed

    # -- the box worked on ---------------------------------------------------

    def _box(self) -> tuple[slice, slice] | None:
        s = self.s
        box = _box_of((s.standing > 0) | (s.wet > 0), self.margin, s.height, s.width)
        if box is None:
            return None
        if s.layers is not None:
            s.layers.reach(box, s.height, s.width)
        return slice(box[0], box[2]), slice(box[1], box[3])

    def until(self, seconds: float) -> float:
        """Run for ``seconds`` (``math.inf``: until the sheet is dry).
        Returns the seconds run."""
        s = self.s
        done = 0.0
        while seconds - done > 0.0:
            box = self._box()
            if box is None:
                return seconds if math.isfinite(seconds) else done
            work = _Work(self, box)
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
                work = _Work(self, box)
                work.longest(rate)
                work.step(seconds - done, rate)
                return seconds
        return done


class _Kernels:
    """The flow's kernels (``murex._flow``), each parallel or, for a small
    box, its twin on one core."""

    def __init__(self, serial: bool):
        self.serial = serial

    def __getattr__(self, name: str):
        kernel = getattr(_flow, name)
        return kernel.serial if self.serial else kernel


class _Work:
    """One step over a box: what it reads of the surface, and room to work."""

    def __init__(self, run: _Run, box: tuple[slice, slice]):
        self.run = run
        s = self.s = run.s
        self.box = box
        rows, cols = box
        self.h = s.standing[box]
        self.w = s.wet[box]
        self.k = _Kernels(self.h.size < PARALLEL_FROM)
        statics = s._statics()
        self.cap = statics.cap[box]
        self.soak_rate = statics.soak_rate[box]
        self.wick_x = statics.wick_x[box]
        self.wick_y = statics.wick_y[box]
        tilt = math.radians(s.tilt)
        self.cos_tilt = math.cos(tilt)
        # (what the water lies on: the relief, as high as it is across the
        # board; and how far the board falls from a row to the next)
        self.b = np.ascontiguousarray(self.cos_tilt * s.relief(box))
        self.drop = math.sin(tilt) * run.dx
        self.op = np.empty(self.h.shape)
        self.laid = s.laid[box]
        self.pin = np.array([PIN_FROM, PIN_FULL, INERTIA_DEPTH])
        # (whether the box's ends are the sheet's edges, which water runs
        # off: along the rows, along the columns)
        self.ends_x = (int(cols.start == 0), int(cols.stop == s.width))
        self.ends_y = (int(rows.start == 0), int(rows.stop == s.height))
        self.flowed: tuple[np.ndarray, np.ndarray] | None = None
        self.layers = s.layers
        self.classes = [] if self.layers is None else self.layers.wet_classes()
        self.sub = box
        if self.layers is not None:
            y0, x0 = self.layers.origin
            self.sub = (
                slice(rows.start - y0, rows.stop - y0),
                slice(cols.start - x0, cols.stop - x0),
            )

    def longest(self, rate: float) -> float:
        """How long the next step may be."""
        h, w = self.h, self.w
        per_row = np.zeros(h.shape[0])
        longest = math.inf
        standing = bool(h.any())
        if standing:
            self.k.openness(w, self.cap, self.laid, OPEN_FROM, OPEN_FULL, self.op)
            last = self.run.last
            if last is None:
                # (the first step: as far as the water would move at the
                # speed it has now, which overstates it where the levelling
                # is fast, as the implicit step damps it)
                g_nu = mt.GRAVITY / (3.0 * mt.KINEMATIC_VISCOSITY)
                self.k.flow_rates(
                    h,
                    self.b,
                    self.drop,
                    self.op,
                    self.pin,
                    self.cos_tilt,
                    g_nu,
                    self.run.dx,
                    per_row,
                )
                fastest = float(per_row.max())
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
        self.k.wick_rates(w, self.cap, self.wick_x, self.wick_y, WICK_POWER, per_row)
        moving = float(per_row.max())
        if moving > 0.0:
            longest = min(longest, WICK_COURANT / moving)
        if rate > 0.0:
            longest = min(longest, STEP if standing else STEP_DAMP)
        self.standing = standing
        return longest

    def step(self, dt: float, rate: float) -> bool:
        """One step of ``dt`` seconds. Returns whether anything changed."""
        h, w = self.h, self.w
        before = (h.copy(), w.copy()) if rate <= 0.0 else None
        was_wet = (h > 0) | (w > 0)
        self._soak(dt)
        if self.standing and h.any():
            self._flow(dt)
        else:
            self.run.last = None
        if w.any():
            self._wick(dt)
        if rate > 0.0:
            self._evaporate(dt, rate)
        # the heavy pigment slides into the hollows; where a pixel dried,
        # what it held becomes a stratum and a stain
        if self.layers is not None and mt.HEAVY in self.classes and h.any():
            self._slide(dt)
        dried = was_wet & ~((h > 0) | (w > 0))
        if dried.any():
            self.laid[dried] = 0.0
            if self.layers is not None:
                _dry_out(self.layers, self.sub, dried, self.classes)
        if before is None:
            return True
        return not (np.array_equal(before[0], h) and np.array_equal(before[1], w))

    def _matter(self, c: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The matter of class ``c`` over the box: suspended, settled, and
        what the fibres took (views)."""
        layers = self.layers
        assert layers is not None
        suspended, settled, soaked = (
            layers.suspended[c],
            layers.settled[c],
            layers.soaked,
        )
        assert suspended is not None and settled is not None and soaked is not None
        return suspended[self.sub], settled[self.sub], soaked[self.sub]

    def _soak(self, dt: float) -> None:
        """Soaking in; what goes into the fibres with the water, and what
        settles on the paper and lifts from it."""
        h, w = self.h, self.w
        taken = np.zeros(h.shape)
        held_before = float(np.sum(w))
        self.k.soak(h, w, self.cap, self.soak_rate, dt, taken)
        self.s._soaked += float(np.sum(w)) - held_before
        for c in self.classes:
            suspended, settled, soaked = self._matter(c)
            self.k.exchange(
                suspended, settled, soaked, taken, h, dt, ADSORB[c], LIFT[c], DRY, EMPTY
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
        before = h.copy()
        trial = h.copy()
        fx, fy, across = self._water(trial, dt)
        lost = np.maximum(before - trial, 0.0) / np.maximum(before, MOVED_DEPTH)
        cuts = max(whole_ceil(float(lost.max()) / MOVED_MOST), 1)
        if cuts == 1:
            h[...] = trial
            self._carried(fx, fy, across)
        else:
            fx[...] = 0.0
            fy[...] = 0.0
            for _ in range(cuts):
                more_x, more_y, across = self._water(h, dt / cuts)
                self._carried(more_x, more_y, across)
                fx += more_x
                fy += more_y
        # (what crossed each face over the whole step, for the rolling)
        self.flowed = (fx, fy)
        # (water standing as deep as a front holds has wet the paper under
        # it through: as wet as if it had been laid there, in proportion)
        np.maximum(self.laid, np.minimum(h / PIN_FROM, 1.0), out=self.laid)
        # (how much the step took from any pixel's water, as a share of it:
        # not what crossed its faces, which the sweeps along rows and along
        # columns can pass back and forth; and not what it gave, which is
        # what others lost, as fast as a drip's front fills from the bead
        # behind it)
        moved = np.maximum(before - h, 0.0) / np.maximum(before, MOVED_DEPTH)
        self.run.last = (dt, float(moved.max()))

    def _water(self, h, dt):
        """One step of the standing water ``h``, in place: along the rows,
        then the columns. Returns the fluxes across the faces along the
        rows and along the columns, and the depths between the two sweeps."""
        bh, bw = h.shape
        k = dt * mt.GRAVITY / (3.0 * mt.KINEMATIC_VISCOSITY * self.run.dx**2)
        fx, fy = np.zeros((bh, bw + 1)), np.zeros((bh + 1, bw))
        room = np.empty((bh, 7, bw + 1))
        self.k.water_rows(
            h, self.b, self.op, self.pin, self.ends_x, self.cos_tilt, k, fx, room
        )
        across = h.copy()
        room = np.empty((bw, 11, bh + 1))
        self.k.water_columns(
            h,
            self.b,
            self.drop,
            self.op,
            self.pin,
            self.ends_y,
            self.cos_tilt,
            k,
            fy,
            room,
        )
        return fx, fy, across

    def _carried(self, fx, fy, across) -> None:
        """Carry each class's suspended matter with the fluxes of a step of
        the water (``fx`` with the depths ``across`` it left along the
        rows, then ``fy`` with the depths it ended with), and count what
        leaves by the sheet's edges: the water, and the matter where the
        faces at the box's ends have any flux."""
        h = self.h
        bh, bw = h.shape
        off = float(np.sum(fx[:, -1]) - np.sum(fx[:, 0]))
        off += float(np.sum(fy[-1]) - np.sum(fy[0]))
        self.s._run_off += off
        sweeps = (
            (fx[:, 0], fx[:, -1], self.k.carry_rows, across, fx, (bh, 3, bw)),
            (fy[0], fy[-1], self.k.carry_columns, h, fy, (bw, 5, bh + 1)),
        )
        for first, last, carry, depth, faces, room in sweeps:
            leaves = bool(first.any() or last.any())
            for c in self.classes:
                suspended = self._matter(c)[0]
                held = float(np.sum(suspended[..., mt.IV])) if leaves else 0.0
                carry(suspended, depth, faces, np.empty(room))
                if leaves:
                    gone = held - float(np.sum(suspended[..., mt.IV]))
                    self.s._pigment_run_off += gone

    def _wick(self, dt: float) -> None:
        """The water in the fibres wicks, along the rows, then the columns
        (Crank-Nicolson, the fibres' conductance as the water is at the start
        of each: see :data:`WICK_COURANT`)."""
        w = self.w
        bh, bw = w.shape
        rows, cols = np.empty((bh, 5, bw + 1)), np.empty((bw, 9, bh + 1))
        self.k.wick_rows(w, w, self.cap, self.wick_x * dt, WICK_POWER, rows)
        self.k.wick_columns(w, w, self.cap, self.wick_y * dt, WICK_POWER, cols)

    def _evaporate(self, dt: float, rate: float) -> None:
        """The water evaporates, the edge of the wet area the faster."""
        h, w = self.h, self.w
        counts, boost, lost = np.empty(h.shape), np.empty(h.shape), np.empty(h.shape)
        near = np.empty(h.shape)
        self.k.vapour_rows(h, w, DRY, self.run.reach, counts)
        self.k.vapour_columns(counts, self.run.reach, EDGE_GAIN, boost)
        self.k.vapour_rows(h, w, DRY, self.run.near, counts)
        self.k.vapour_columns(counts, self.run.near, EDGE_NEAR_GAIN, near)
        boost += near - 1.0
        self.k.evaporate(h, w, boost, rate * dt, DRY, lost)
        self.s._evaporated += float(np.sum(lost))

    def _slide(self, dt: float) -> None:
        """The heavy pigment settled on the paper slides down the slopes
        under the water, into the hollows of the tooth: it granulates
        (``murex._flow.slide_rows``); and the water flowing over it rolls
        it along (:data:`ROLL_DENSITY`). (Fine particles are held where they
        land by their own motion and the paper's pull, against which their
        weight is nothing: they neither slide nor roll.)"""
        layers, h = self.layers, self.h
        assert layers is not None
        settled = layers.settled[mt.HEAVY]
        assert settled is not None
        D = settled[self.sub]
        bh, bw = h.shape
        with np.errstate(divide="ignore", invalid="ignore"):
            vol = D[..., mt.IV]
            speed = np.where(vol > 0.0, D[..., mt.ISET] / vol, 0.0)
        fx, fy = np.empty((bh, bw + 1)), np.empty((bh + 1, bw))
        sliding = np.minimum(speed, ROLL_MOST)
        dx = self.run.dx
        self.k.slide_rows(sliding, h, self.b, FILL_DEPTH, GRIP, dx, dt, fx)
        self.k.slide_columns(sliding, h, self.b, FILL_DEPTH, GRIP, dx, dt, fy)
        if self.flowed is not None:
            # (a grain's size, mm, from how fast it settles: Stokes, worked
            # back at ROLL_DENSITY)
            excess = (ROLL_DENSITY - mt.WATER_DENSITY) * 1e-3 * mt.GRAVITY
            size = np.sqrt(18.0 * mt.WATER_VISCOSITY * 1e-3 * speed / excess)
            held = ROLL_GRIP * speed * dt / dx
            fx += _rolled(self.flowed[0], h, size, held, axis=1)
            fy += _rolled(self.flowed[1], h, size, held, axis=0)
        ones = np.ones((bh, bw))
        self.k.carry_rows(D, ones, fx, np.empty((bh, 3, bw)))
        self.k.carry_columns(D, ones, fy, np.empty((bw, 5, bh + 1)))


def _rolled(faces, h, size, held, axis: int):
    """The share of the settled grains of the pixel upwind of each face that
    the water crossing it (``faces``, a share of a pixel's water) rolls
    across: 3 d / h of the water's (Poiseuille, at the grain's height), no
    more than all of it, less what their grip holds (``held``: the share
    GRIP of their weight would move in the step, as for sliding: the drag
    must beat it, and the heavier a grain the more it takes)."""
    out = np.zeros(faces.shape)
    inner = [slice(None), slice(None)]
    inner[axis] = slice(1, -1)
    inner = tuple(inner)
    f = faces[inner]
    lo = [slice(None), slice(None)]
    hi = [slice(None), slice(None)]
    lo[axis] = slice(None, -1)
    hi[axis] = slice(1, None)
    up_h = np.where(f > 0.0, h[tuple(lo)], h[tuple(hi)])
    up_d = np.where(f > 0.0, size[tuple(lo)], size[tuple(hi)])
    up_held = np.where(f > 0.0, held[tuple(lo)], held[tuple(hi)])
    deep = np.maximum(up_h, FILL_DEPTH)
    share = np.minimum(3.0 * up_d / deep, 1.0)
    rolled = np.maximum(share * np.abs(f) / deep - up_held, 0.0)
    out[inner] = np.where(up_h > DRY, np.sign(f) * rolled, 0.0)
    return out


def _dry_out(layers: _Layers, sub, dried: np.ndarray, classes: list[int]) -> None:
    """Where a pixel has dried: what settled there becomes a new stratum on
    top (the bottom one baked into what it is seen over if there were
    already :data:`STRATA`), and what went into its fibres joins its
    stain."""
    where = np.nonzero(dried)
    rows = where[0] + sub[0].start
    cols = where[1] + sub[1].start
    at = (rows, cols)
    new = np.zeros((rows.size, mt.SHARED_PACK))
    for c in classes:
        # (what was still suspended where the water went is laid there)
        for held in (layers.settled[c], layers.suspended[c]):
            assert held is not None
            new += held[at][:, : mt.SHARED_PACK]
            held[at] = 0.0
    if layers.soaked is not None:
        soaked = layers.soaked[at][:, : mt.SHARED_PACK]
        layers.soaked[at] = 0.0
        stain = layers.stain[at]
        stain[:, : mt.SHARED_PACK] += soaked.astype(np.float32)
        layers.stain[at] = stain
    has = new[:, mt.IV] > 0.0
    if not has.any():
        return
    at = (rows[has], cols[has])
    new = new[has]
    count = layers.count[at].astype(np.intp)
    full = count >= STRATA
    if full.any():
        _bake(layers, (at[0][full], at[1][full]))
        count[full] = STRATA - 1
    stratum = np.zeros((new.shape[0], mt.STRATUM_PACK), np.float32)
    stratum[:, : mt.SHARED_PACK] = new
    layers.strata[at[0], at[1], count] = stratum
    layers.count[at] = (count + 1).astype(np.uint8)


def _bake(layers: _Layers, at) -> None:
    """Bake the bottom stratum of the pixels ``at`` into what is buried, and
    move the others down one."""
    if layers.buried is None:
        h, w = layers.shape
        layers.buried = np.zeros((h, w, 3, sp.N_BANDS), np.float32)
        layers.buried[:, :, 2] = 1.0  # (nothing buried: it lets all through)
    bottom = layers.strata[at[0], at[1], 0].astype(np.float64)
    R_f, T_f = sp.km_film(bottom[:, : sp.N_BANDS], bottom[:, mt.IS])
    old = layers.buried[at].astype(np.float64)
    up, down, through = old[:, 0], old[:, 1], old[:, 2]
    # (the film over what was buried, by the adding method)
    lies = 1.0 - R_f * up
    new = np.empty_like(old)
    new[:, 0] = R_f + T_f * T_f * up / lies
    new[:, 1] = down + through * through * R_f / (1.0 - up * R_f)
    new[:, 2] = T_f * through / lies
    layers.buried[at] = new.astype(np.float32)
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
