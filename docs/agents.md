# Working with an AI agent

This guide shows how to use makerlib with an AI coding agent: what to set up, what to ask for, and
how to check what comes back, for eight jobs: rebuilding a download, adapting it, improving it
and choosing its plastic, making parts that mate, making sizes parametric, designing something new, supervising an agent,
and running several at once.

Each section gives the steps, a sample prompt and what to ask for back. The examples are real
designs built on makerlib with Claude Code; nothing here depends on one agent.

makerlib also works without an agent. Its parts that matter most here are the ones that let you
check an agent's work: rules and strain checks that refuse a bad size with the reason, a
comparison by subtraction, tests that intersect parts, and a build record next to every STL.

## Before you start

### What the agent needs

- **A shell in the design's folder**, able to run Python and OpenSCAD (`openscad --version`), with
  makerlib installed in the design's virtual environment ([README, "Setting up"](../README.md#setting-up)).
  For rebuilds, the `mesh` extra: [`examples/reverse`](../examples/reverse) needs trimesh and
  manifold3d.
- **A way to see images.** Renders catch what numbers miss: a feature on the wrong face, a
  mirrored part. If the agent can read PNGs, ask it to look at every render it makes.
- **The original files**, for a rebuild: the STL or 3MF, and the designer's page for its licence.
- **Project instructions** it reads at the start of every session: an `AGENTS.md` (or `CLAUDE.md`
  for Claude Code) at the root of the design's repository.

### Project instructions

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
  and never commit them. Record each download's licence; never publish the recipe or STLs of a
  rebuild of a personal-use or no-derivatives design.
- Stay inside this design's folder. Ask before touching anything else.
- Never commit, push or publish without being asked.
```

## 1. Rebuild a downloaded 3MF or STL

A download is a finished object: triangles, with no dimensions and no intent. A rebuild turns it
into a recipe, with every size a parameter, checked against the original. A 3MF is the better
start: it keeps each object separate, where an STL is one mesh.

The steps, as the README's ["Working backward from an STL or
3MF"](../README.md#working-backward-from-an-stl-or-3mf) describes them:

1. **Open it and find the parts.** `examples/reverse/parts.py` lists what is in a 3MF or an STL
   and draws every part, whole and cut open, on one sheet. Say what each part is. Many files hold
   empty slivers from the export; a part's real body is its biggest.
2. **Measure.** `examples/reverse/analyze.py` gives the size, the cross-section area by height
   (where the profile is steady, changing or steps) and the outlines at any slice, named: circle,
   rectangle, rounded rectangle, teardrop.
3. **Name the blocks.** Each feature as a makerlib block, with the numbers the designer probably
   typed: 12 mm, not 11.97.
4. **Write the recipe.** Parameters with units and ranges, rules for sizes that can't work.
   `--stl` writes the parts and their build record.
5. **Subtract.** `examples/reverse/compare.py` lines the rebuild up with the original and
   measures what's only in each, by height. Fix the band with the most, and repeat. Stop when
   what's left is a few mm³ spread evenly: that's facets, not a shape.
6. **Check it works.** Matching volumes isn't the same as working. Render it, and test the parts
   against each other (section 4): a lid that swings, a latch that snaps.

**Sample prompt.**

> Rebuild download/rugged_box.3mf, a hard case from MakerWorld, as a makerlib recipe you size
> from the space inside. Follow makerlib's README, "Working backward from an STL or 3MF": list
> every object in the 3MF and say what it's for, measure each with examples/reverse/analyze.py,
> name each feature as a makerlib block with the designer's likely numbers, write the recipe, and
> prove it with compare.py (change its rebuild() to build this recipe). Report the difference by
> height after each pass, and stop when what's left is facet residue. Then render the box open
> and closed, and test that the lid swings and the latches snap over their pins. Its licence is
> MakerWorld's Standard Digital File License, personal use only: keep the rebuild private and
> credit the designer.

**Ask for back:** the list of objects and what each is; the difference after each pass, with the
table by height; renders; the build record; the fit tests. A rugged case from MakerWorld came
back in 45 minutes as a recipe whose base differs from the original by 0.96 % of its volume and
whose lid by 3.1 %: a bigger padlock tab, and no logo on the lid.

## 2. Modify a rebuild for something it wasn't made for

Once a design is a recipe, adapting it is a change to its inputs, not to a mesh. A laser
engraver jig that holds an AirPods Pro 2 case became one for the AirPods Pro 3:

1. **Read the interface first:** `python <recipe>.py --schema` lists every parameter with its
   unit, default and range. The jig's pocket, collar and laser focus heights all follow from one
   input, the case's size.
2. **Add the new thing as sourced data**, not as numbers in the code: one entry in the recipe's
   table of cases, with where the size came from (Apple's spec page).
3. **Add a preset**, a `params/*.yaml` that names the case. The old presets stay as they were.
4. **Build everything** (`--all --stl`) and compare the build records: what moved, and by how
   much. Here, the three focus heights.

**Sample prompt.**

> Add a variant of the AirPods Pro 2 laser jig for the AirPods Pro 3. Read the recipe and
> `--schema` first. Take the Pro 3 case's size from Apple's spec page, check the model exists,
> and add it to the recipe's table of cases with its source. Put the preset in
> params/airpods/airpods_pro_3.yaml and let the collar, pocket and focus heights follow from it.
> Build `--all --stl`, show me the two jigs side by side, and the focus heights from both build
> records. Don't change the Pro 2 preset.

**Ask for back:** the source of every new number, both jigs rendered together, and the build
records' differences.

## 3. Improve a design: weak spots and wasted plastic

A rebuild is a chance to fix what the original got wrong. Two kinds of improvement go well with an
agent: finding parts that will break, and doing the same job with less.

### Find the weak spots

Every flexing part makerlib builds (snap tabs, latches, clips, springs, living hinges) has its
bending strain worked out and checked against its material's limit. The build record's `flex`
section lists each one with its headroom. Read it before anything else: the parts that run
closest to their limit are where a print fails first.

When a size would bend a part past its limit, the build is refused with what to change. That
message is a finding, not an obstacle: don't let the agent raise the limit to get past it.

**Sample prompt.**

> The aquarium inlet cover's build fails with the downloaded tab's 2.7 mm thickness: "the snap
> tabs would bend too far". Don't raise the limit. Work out the tab's strain as the hook passes the
> inlet's edge, then propose two or three changes (a thinner tab, a smaller hook, a longer arm, a
> smaller gusset) with the strain each gives and what each costs. Keep everything the inlet
> touches where it is, so the cover still fits. Show me the build record's flex entry for the one
> you pick.

To review a design that builds, ask for the flex section ranked by headroom, walls thinner than
two lines of the nozzle, overhangs past 45° and fits that depend on an unstated clearance, ranked
by what fails first. A check that's missing counts too: a part that flexes but has no `flex`
entry hasn't been checked at all.

Limits come from your printer and filament. Print [`examples/strain_coupon`](../examples/strain_coupon)
both ways round, and write the last tab that survived into a fit profile (README,
["Fit profiles"](../README.md#fit-profiles)); then rebuild with `--fit-profile` and see which
parts' headroom changed.

### Choose the plastic

Every build writes a material report beside each STL (`stl/<name>.materials.md`). It checks each
flexing feature in every printed plastic, flags each plastic for where the part is used, and ends
in a recommendation. Every value in it cites its source ([docs/materials.md](materials.md)).

1. **Say where the part is used**, in the recipe: `r.service(environment="aquarium")`, or with
   `part=` for one part. The environments are indoors, car interior, outdoors, bathroom,
   dishwasher, aquarium, printer chamber and freezer; each has a sourced maximum and minimum
   temperature, and whether it's wet or in sun.
2. **Rebuild with `--all --stl` and read the recommendation.** It names the plastics with nothing
   against them. When there are none, it names the least bad: those with only a caution (cold, or
   heat close to softening), fewest first. Only when every plastic fails something does it give the
   nearest.
3. **Check what the report can't see.** It covers the flexing features makerlib checks and where
   the part is used. A load is checked only where the recipe declares one (`flex.check_load`).
   Impact, chemicals, and whether a plastic is safe for fish aren't modelled. A part that flexes without a `flex` entry hasn't been checked at all.

The example is a return nozzle for an aquarium, rebuilt from Cleven's Turbulent Flow Nozzle for
Loc-Line hose (CC BY-NC-ND 4.0; the rebuild's recipe and STLs aren't published). It sits in the
tank's return flow, under water, at up to 30 °C. Every printed plastic passes except nylon, which
takes up water. The same check on a mount for a Starlink Mini, outdoors in sun and frost, flags every
plastic: ASA and PC only for cold, so they are the least bad. And the report shows what it missed:
the nozzle snaps onto the hose's last ball past three small nubs, but makerlib checks only the
socket's shape, not how far the nubs bend, so the nozzle has no `flex` entry. Print one and try it
on the hose.

**Sample prompt.**

> This nozzle sits in my aquarium's return flow, under water all the time. Declare where it's used
> in the recipe, rebuild everything, and tell me what to print it in from its material report: the
> recommendation, each plastic's flags, and what the report doesn't cover. If none of makerlib's
> environments fits, say so rather than picking the nearest one. List any part that flexes but has
> no `flex` entry.

Ask for the recommendation word for word, the environment's values with their sources, and the
flexing features the report doesn't check.

### Use less plastic, cover more cases

Several downloads of one idea are a chance to write one recipe from the best of each, rather
than one rebuild each. Four cup drains for laundry-detergent jugs became one recipe: the jug's
thread as parameters, a preset per brand family, a collar that prints without supports, and a
holder of 40.1 cm³ where the original's was 74.2.

**Sample prompt.**

> These four downloads are all cup drains for laundry-detergent jugs. Don't rebuild each one.
> Compare them (the thread, the plug in the neck, how the cup sits, printability, how much plastic
> each uses), then write one recipe that takes the best idea from each: the jug's thread as
> parameters, and a params/*.yaml for each brand family. Say which idea came from which design,
> credit all four, and check their licences: a share-alike licence decides the recipe's.

## 4. Make parts that mate

Parts that go together are where a design most often fails on the first print. makerlib makes both
sides of a joint from one definition, records each part's interface, and tests the fit by
intersecting the parts.

- **One definition, both sides.** A `Thread` makes the rod and the hole it screws into, the fit's
  clearance added to the hole: `t.rod()` and `t.bore()` always match. Bayonet locks, hinges, latches,
  seals and sliding keys work the same way.
- **Interfaces.** `r.interface(...)` records what a part offers another: a thread's diameter,
  pitch, starts and the angles a cap comes to rest at (with `Thread(stop=)`, always the same one); a
  hinge's knuckles; a case's inside. They go in the build record, and `makerlib.check_mate` checks
  that two parts' records agree, and says so when they share nothing it can compare.
- **Intersection tests.** `makerlib.testing.overlaps` renders an assembly and returns the volume
  each pair of parts shares. Zero where they shouldn't touch; more than zero where they should
  (a screw gripping its hole, a latch passing its pin).
- **Make each test fail once.** A test that can't fail proves nothing. Turn the cap 15° off its
  stop, or build the thread with no clearance, and the same test must report a collision.

A twist container's six-start thread shares 0 mm³ at each of its six rest angles, 489 mm³ turned
15° off, and 2 mm³ with no clearance. A Flipper Zero case's latch, swung 5°, rides over the base's
screw by 4.4 mm³ (the snap) and is free by 15°.

**Sample prompt.**

> The case's latches hang on screws through the lid's lugs and clip over a screw through the
> base's. Declare each part's interface (r.interface), and add tests with makerlib.testing.overlaps:
> closed, the lid, latches and screws share nothing except where the screws grip their holes; the
> lid open 90° and 180° touches nothing; a latch swung 5° touches only the base's screw, and at
> 15° nothing. Make each test fail first on a latch hung upside down, so we know it can.

**Ask for back:** the tests, each shown failing once, and renders of the parts together, cut in
half where the joint is hidden.

## 5. Make sizes parametric

A recipe is worth most when it makes the next size without new work. Size it from what goes
inside, and let everything else follow.

1. **Choose the inputs a user knows**: the space inside, the device it holds, the number of
   trays. Everything else (walls, ribs, hinge positions, how many latches) is worked out from
   them.
2. **Give each parameter a unit, a default and a range.** They become the `--help`, the
   `--schema` and the build record.
3. **Write a rule for every size that can't work**, with the reason and what to change:
   `r.rule(test, message)`. The test may simply build a makerlib block: if the block refuses its
   numbers, its reason follows the message. An agent can act on "each half must be at least 16 mm tall outside",
   where a broken STL teaches it nothing.
4. **Ship presets** (`params/*.yaml`) for the common sizes, and test a few extremes.

A rugged case from one recipe: 100 × 60, 170 × 85 and 220 × 120 mm inside, with one hinge and
latch on the small box and two on the larger ones. A Raspberry Pi 5 tower: 2 to 5 trays, each
holding one Pi, on the PoE switch that powers them.

**Sample prompt.**

> Make the rugged box's size its inside: width, length, and the base's and lid's depths, with a
> unit, default and range for each. Work out everything else from them, including how many
> hinges and latches it needs by width. Write a rule, with the reason and what to change, for
> every size that would break it (a half too shallow for the latch lugs, stations too close
> together). Add presets for small, the original's size and large, build them with `--all --stl`,
> and show me the three rendered side by side to scale.

## 6. Design something new

A rebuild starts from someone else's mesh. A new design starts from a problem described in words,
and the agent has two things to draw on: makerlib's blocks and checks, and every design it has
already rebuilt or written. Those are recipes it can read, with measured parts, tested joints and
strains that have been checked.

A Raspberry Pi 5 rack began as a description: a screwless tower for a cluster of Pi 5s, in the
cases from another project in the same repository, one per tray. Nothing was downloaded. What it
drew on:

- **The designs beside it.** The tests read the Pi 5 case's port and screw positions from that
  case's own project, so a change to the case fails the rack's tests rather than its print. A
  later level for two Pi 4s takes its sizes from an older case's STLs, assembled and measured.
- **makerlib's blocks:** `RoundClip` for the cable clips and `FlexStrip` for the latch that holds
  the switch. One block was missing: the split snap peg the trays stand on. It went into makerlib
  as `SnapPeg`, because a peg and its socket are an interface other designs need too.
- **The checks, as design input.** The first cable clip bent 8.2 %, against PLA's 2 %, and was
  redesigned to 1.8 %. When makerlib began measuring the pegs' bend at the barb, they came out at
  2.3 %, and were lengthened from 9 to 12 mm to bring them down to 1.15 %.
- **The description, revised.** The first tower stood on a base. Then the real need came out: move
  the whole cluster as one. The base became a cradle that holds the PoE switch powering the Pis.
  With it came rules: more Pis than PoE ports is refused, and so is a tower that would tip under
  20°, worked out from measured weights (32° with four Pis).

The steps:

1. **Describe the problem, not the shape:** what it holds, where it goes, how it's used, moved and
   printed, and what you already have (a switch's model, measured weights).
2. **Ask what already exists before anything is drawn:** which designs in the repository solve
   part of it (a case it holds, a joint, a clip), which makerlib blocks fit, and what's missing.
3. **Get a plan back before code:** the parts, how they join, what flexes and how far, the rules
   and the tests.
4. **Build it like any recipe:** render, test and read the `flex` section. A refusal is the
   design pushing back, so change the design, not the limit.
5. **Change the description when use shows what it should have said**, and let the plan follow.
6. **Add a block to makerlib only** when existing blocks can't make it in a few lines, at least
   three other designs would use it (or it's a standard interface), and it gets something right
   that is easy to get wrong. Otherwise it stays in the recipe.

**Sample prompt.**

> I want a screwless tower for a cluster of four Raspberry Pi 5s, in the cases from
> ../raspberry_pi_5 (assembled, unmodified), standing on the TP-Link TL-SG1005P PoE switch that
> powers them, so the cluster moves as one. Don't write anything yet. Read makerlib's README and
> blocks, and the designs in this repository, and tell me which of them already solve a piece of
> this (the case, joints, clips, latches) and what makerlib lacks. Then propose the parts, how
> they join, what flexes and its strain, the rules and the tests, and wait for my go-ahead. Take
> the case's port and screw positions from its project, not from a new measurement. A Pi in its
> case weighs 0.12 kg and the switch 0.28 kg: check the tower can't tip over.

**Ask for back:** what it reused and from where; the plan, before any code; the `flex` section;
every rule with its message; tests that keep a path clear out of every port; renders of the
tower, assembled and exploded.

## 7. Supervise an agent

An agent's report comes back as confident when it's wrong as when it's right. Supervising one is
less about reading what it says than about checking what it built.

- **Brief like a colleague.** What the part is for, what's been ruled out, the files to read, and
  what done looks like: the numbers, renders and tests you want back.
- **Ask for evidence, not conclusions**: the comparison's table, the render, the passing test,
  the build record. The record says which library and parameters built each STL, the fits and
  strains assumed, and a geometry fingerprint that shows whether a later change moved it.
- **Read what's missing.** A part that flexes with no `flex` entry, a joint with no fit test, a
  size with no rule.
- **Test the checks.** A checker that compares nothing passes, or fails, everything. When a result
  looks too good or too bad, run a case you already know the answer to.
- **Watch the scope.** A tidy-up of a neighbouring folder, a loosened rule, a rewritten test: the
  agent should ask first, and you should read the diff.
- **You publish, not the agent.** Commits, releases and anything shared go out when you say so.

What caught the mistakes in one large batch of rebuilds was never the agent's own report: a
repository check that flagged a file in the wrong folder, a second measurement that corrected an
analysis, a control run that exposed a checker comparing nothing, a permission rule that stopped
a commit nobody had asked for, and CI.

## 8. Rebuild many designs in parallel

A folder of downloads is faster to rebuild with several agents, but only with a team's
scaffolding: a brief per agent, separate files, and one review before anything is committed.

1. **Analyse everything before rebuilding anything.** One agent per family of designs, read-only.
   Each reports the measurements with their evidence (which section each number came from, or
   "guess"), the designer's intent, and the blocks makerlib lacks. Read together, the reports
   show what designs share: four boxes with one sliding shutter, three MOLLE parts with one strap
   slot.
2. **Grow the library once, and little.** A feature becomes a block only when existing
   blocks can't make it, at least three other designs would use it (or it's a standard interface),
   and it holds a rule that is easy to get wrong, such as a fit or a strain. Have each candidate
   rendered with a number and a name, and approve them one by one. Finding none is a good result.
   [`docs/new-blocks.md`](new-blocks.md) is the method, with a brief to paste for each agent.
   Agents working on makerlib each own separate modules, in their own
   git worktree; one party integrates the shared files. Existing blocks must give identical
   output with their defaults: rebuild earlier designs and check their fingerprints before
   releasing.
3. **Rebuild on that release**, one agent per project, all from one written brief: the project
   layout, tests, credits, and comparison with the original by subtraction. Each stays in its own
   folder.
4. **Review before committing.** Rerun the tests, comparisons and lint yourself (or have one
   agent do it); don't take a hand-back's word for them.
5. **Collect what the library lacked.** Rebuild agents report where makerlib fell short; that
   list is the next release.

**Sample prompts.**

> download/ holds 22 designs I want as makerlib recipes. Don't rebuild anything yet. Group them
> into families and analyse each family separately: what each design is, its licence, its
> measurements with the evidence for each, and the blocks makerlib lacks. Look for those by
> makerlib's docs/new-blocks.md, and be conservative: show me each candidate on a numbered render
> before adding any. Then propose the order to rebuild in.

> Rebuild the storage family as one project in storage/, on the makerlib release we just made.
> Follow the shared brief: one recipe per design, presets for the originals' sizes, tests,
> credits with licences, every part compared with its original by subtraction with the numbers in
> the README. Never copy the originals into the repository. Don't commit: hand back the
> comparison table, renders, the test run, and anything makerlib couldn't do.
