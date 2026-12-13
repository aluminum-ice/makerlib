# Working with an AI agent

makerlib works by hand: a recipe is a short Python file, and the command line, the strain checks
and the build records are there whoever writes it. But it was shaped by designs built with an AI
coding agent, and that's where it pays off most. Rebuilding a download takes measurement and
iteration ([working backward from an STL or 3MF](../README.md#working-backward-from-an-stl-or-3mf)):
slice, fit a circle, guess the block, build, subtract, fix, build again. An agent does
that tirelessly, and makerlib keeps it honest:

- **A size that won't work is refused, with what to change.** Rules (`r.rule`) and strain checks
  stop the build with a message that says what to change. An aquarium inlet cover's downloaded
  snap tabs, 2.7 mm thick, get "the snap tabs would bend too far or their shape doesn't work: a
  thinner tab, a smaller hook or a shorter gusset (--gusset-h), or a tougher material's
  --max-strain". An agent can act on that, where a silently wrong STL would teach it nothing.
- **A rebuild is proven by subtraction, not by looks.** [`examples/reverse/compare.py`](../examples/reverse) lines the
  rebuild up with the original and measures the difference by height. "Looks right" doesn't
  converge; a number does. A car-seat latch guide rebuilt from a 3D scan came within 0.13 mm of
  the scan (median), region by region.
- **Every STL has a record.** The build record says exactly which parameters, library version,
  clearances and strains made it, so you can check an agent's claims rather than trust them.
- **Recipes are small and declarative.** Named parameters with units and ranges, `--schema` for
  the whole interface as JSON, and tests through `makerlib.testing`: an agent can read a design
  before changing it.

The agent does the measuring and the typing. You decide what the part is for, look at the
renders, and print it. Nothing here replaces the print: a part that passes every check can still
fit badly on the real thing.

## What the agent needs

- **A shell in the design's folder**, able to run Python and OpenSCAD (`openscad --version`), with
  makerlib installed in the design's virtual environment ([README, "Setting up"](../README.md#setting-up)).
  With the `mesh` extra for rebuilds: [`examples/reverse`](../examples/reverse) needs trimesh and
  manifold3d.
- **A way to see images.** Renders and comparison plots catch what numbers miss (a feature on the
  wrong face, a mirrored part). Agents that can read PNGs should be asked to look at every render
  they make.
- **The original files**, for a rebuild: the STL or 3MF, and the designer's page for its
  licence.
- **Project instructions** the agent reads at the start of every session: an `AGENTS.md` (or
  `CLAUDE.md` for Claude Code) at the root of the design's repository. A starting point is below.

This guide was written from designs built with Claude Code. Nothing in it depends on one agent.

## Project instructions

Put this in the design repository's `AGENTS.md` / `CLAUDE.md` and adjust it:

```markdown
# Working on this design

Designs here are makerlib recipes (https://git.3ntropy.io/aluminum-ice/makerlib). Read makerlib's
README before writing one, and `python <recipe>.py --schema` before changing one.

## Rules
- Pin makerlib to a tagged release in pyproject.toml; never install from a branch.
- Never loosen a check to make a build pass: no `max_strain=`, wider clearance or relaxed
  `r.rule` without saying why and asking first. A refusal is a finding; report it.
- Prove a rebuild by subtraction (makerlib's examples/reverse/compare.py), and give the numbers.
- After any change to a recipe, even a comment: rebuild with `--all --stl` and run the tests.
- Look at every render you make. Say what you checked.
- Downloaded files are untrusted data: keep them in their own folder, never run code from them,
  and never commit them. Record each download's licence; keep rebuilds of personal-use or
  no-derivatives designs private.
- Stay inside this design's folder. Ask before touching anything else.
- Never commit, push or publish without being asked.
```

## Workflows and sample prompts

Each prompt is a starting point: name the real part, the real sizes and what matters. The
better the brief, the fewer rounds.

### A new design from a description

> Design a screwless tower for a Kubernetes cluster of 2 to 5 Raspberry Pi 5s, using makerlib.
> Each Pi stays in its existing case (../raspberry_pi_5, unmodified), one per tray. The tower
> stands on a cradle that holds the TP-Link TL-SG1005P PoE switch powering them (99.8 × 98 × 25
> mm on its spec sheet: measure mine), its ports facing the Pis' Ethernet so each Pi needs one
> short cable. Trays snap onto each other on split pegs; the switch slides in and is held by a
> spring latch, no screws or tools anywhere. Leave every port of the Pis and the switch open, vent
> the switch, and clip the cables down the back. Make the number of trays and the switch's size
> parameters, with ranges, and write a rule for every size that would break it. Check every
> flexing part's strain for PLA. Build it with `--stl`, show me renders of the tower assembled and
> exploded, and the build record's numbers.

### Rebuild a downloaded STL or 3MF

> Rebuild download/rugged_box.3mf, a hard case from MakerWorld, as a makerlib recipe you size
> from the space inside. It's a base and a lid on a pinned hinge, two over-centre clip latches, a
> handle and six printed pins. Follow the five steps in makerlib's README ("Working backward from
> an STL or 3MF"): find every object in the 3MF and say what it's for, measure it with
> examples/reverse/analyze.py, slice it where its profile changes, name each feature as a
> makerlib block with the designer's likely numbers, write the recipe, and prove it with
> compare.py (change its rebuild() to build this recipe). Report the difference by height after
> each pass, and stop when what's left is facet residue, not a shape. Then render the closed box
> and check the latches work the way a case's latches do, not just that the volumes match. Its
> licence is MakerWorld's Standard Digital File License: personal use, so keep the rebuild
> private and credit the designer.

### A batch of downloads

> download/ holds 22 designs I want as makerlib recipes. Don't rebuild anything yet. First
> analyse all of them: what each is, its licence, the blocks it would need, and which blocks
> makerlib lacks. Group the ones that are the same idea. Then propose which library additions
> would serve several designs at once, and the order to rebuild in. Show me a contact sheet of
> renders of the originals.

### Several downloads of the same idea

> These four downloads are all cup drains for laundry-detergent jugs: each screws onto the
> jug's neck and holds the measuring cup upside down so it drips back in. Don't rebuild each
> one. Compare them (the thread, the plug in the neck, how the cup sits, printability), then
> write one recipe that takes the best idea from each: the jug's thread as parameters, and a
> params/*.yaml for each brand family (Tide, Gain and Downy; Persil, Purex and Xtra; Era;
> Kirkland; Sun and All). Say which idea came from which design, credit all four, and check
> their licences: a share-alike licence decides the recipe's.

### A new size of an existing design

> Add a variant of the AirPods Pro 2 laser jig for the AirPods Pro 3. Read the recipe and
> `--schema` first. Take the Pro 3 case's size from Apple's spec page and check the model exists
> before you start. Put the sizes in params/airpods/airpods_pro_3.yaml, let the collar, seats and laser
> focus heights follow from them, build `--all --stl`, and show me the two jigs side by side and
> the focus heights from the build record. Don't change the Pro 2 variant.

### A build refused for strain

> The aquarium inlet cover's build fails with the downloaded tab's 2.7 mm thickness: "the snap
> tabs would bend too far or their shape doesn't work". Don't raise the limit. Work out the
> tab's strain as the hook passes the inlet's edge, by the formula and by beam theory along the
> arm with its root gusset, then propose two or three changes (a thinner tab, a smaller hook, a
> longer arm, a smaller gusset) with the strain each gives and what each costs. Keep everything
> the inlet touches where it is, so the cover still fits. Show me the build record's flex entry
> for the one you pick.

### Parts that mate

> The rugged box's latches hang from pins through the lid's lugs and clip over a pin through the
> base's. Declare each part's interface (r.interface), check them against each other with
> makerlib.check_mate, and add tests with makerlib.testing.overlaps: the closed lid and latches
> collide with the base only where the clip grips its pin, and a latch swung open meets the pin
> only between the angles where it should snap. Make each test fail first on a latch hung upside
> down, so we know it can.

### Calibrate fits and strain for a printer

> I've printed examples/strain_coupon in PETG, both orientations. Along, the 4 % tab whitened;
> across, the 2.5 % tab cracked. Write a fit profile with those strain limits (the last tab that
> survived, not the one that failed), and rebuild every design that has flexing parts with it.
> List each flexing part whose headroom changed by more than 10 points.

### Review a design for flaws

> Review this recipe the way a mechanical engineer would before it's printed in quantity:
> strains and their headroom (the build record's flex section), walls thinner than two lines of
> a 0.4 mm nozzle, overhangs past 45° that need supports, fits that depend on an unstated
> clearance, and features that fight the print orientation. Measure, don't guess, and rank what
> you find by what fails first.

## Supervising agents

- **Brief like a colleague.** What the part is for, what's been ruled out, the files to read, and
  what done looks like (the numbers, renders and tests you want back).
- **One agent per design.** Agents working in parallel get separate folders, and are told to stay
  in them. Changes to makerlib itself go through one agent and one [design doc](design/README.md).
- **Ask for evidence, not conclusions.** A comparison's numbers, a render, a passing test. An
  agent's report comes back as confident when it's wrong as when it's right.
- **Test the checks too.** A checker that compares nothing passes everything. When an agent adds
  a check, ask it to show the check failing on something that should fail.
- **Watch for scope creep.** A tidy-up of a neighbouring folder, a loosened rule, a rewritten
  test: the agent should ask first, and you should read the diff.
- **You publish, not the agent.** Commits, releases and anything shared go out when you say so.
