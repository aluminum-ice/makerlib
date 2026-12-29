# Plastics in use

A build checks what bends and what carries a load, and its material report covers heat, cold, water and
sun. This page is for what they leave out: worked sums and plain rules, with where each comes from.
makerlib refuses nothing here.

## Heat in a closed box

Electronics in a sealed box warm the air inside until the walls lose heat as fast as it is made. How far
that is depends on the box's outside area and the watts turned into heat inside it, in still air and out of
the sun:

| Box, outside | 2 W | 5 W | 10 W |
| --- | --- | --- | --- |
| 80 x 60 x 30 mm | 27 °C over the room | 58 | 104 |
| 123 x 111 x 50 mm | 12 | 27 | 48 |
| 200 x 150 x 80 mm | 7 | 14 | 26 |

So a small sealed box suits a couple of watts at most. Add the air outside: 27 °C over a 35 °C afternoon is
62 °C inside, too hot for PLA and close to PETG's softening. Sun on the walls comes on top
(`r.service(environment="outdoors", colour=...)`).

**The watts are what stays in the box as heat.** A power supply that passes 40 W and is 88 % efficient leaves
about 5 W inside.

**The sum**, for another size: heat crosses two films of air, one inside and one outside, with the wall
between them. For a box on these scales

`degrees over the room = 0.27 x watts / outside area in m²`

comes within about a third of the full sum up to 100 W a square metre. The table is the full sum: Churchill
and Chu's still-air cooling of an upright wall (Lienhard and Lienhard, *A Heat Transfer Textbook*, 6th ed.,
eq. 8.13a), radiation from the outside at an emissivity of 0.9, and 2.4 mm of PETG at 0.21 W/m K. It
gives the book's own example (8.1) to the last digit. It takes the whole outside as upright walls in free air, so a box
standing on something, or packed tight inside, runs hotter. Put a thermometer in yours.

**When it is too hot:** let the hot air out through vents low and high in the walls. In a box that must stay sealed,
use a bigger box, less power, or shade.

## Chemicals

Two questions matter: does the liquid attack the plastic, and is the part bent or loaded while it's wet?

**Left in it for a week, unbent** (small printed blocks and filament):

| Liquid | Attacks | Leaves alone |
| --- | --- | --- |
| Acetone | PLA, ABS and ASA fall apart; PETG and PC soak it up and swell | the one nylon tested |
| Rubbing alcohol (isopropanol) | nothing tested | PLA, PETG, ABS, ASA, nylon, PC |
| Ethanol | ASA goes soft until it dries; nylon soaks it up | PLA, PETG, ABS, PC |
| Strong ammonia, 25 % | PLA and PC | PETG, ABS, ASA, nylon |
| Strong hydrochloric acid, 37 % | nylon | PLA, PETG, ABS, ASA, PC |
| Strong nitric or sulphuric acid | nearly every plastic | only polypropylene came through |

The filament makers' sheets agree on oil and grease: "good" for PLA, PETG, ABS, PC and nylon. They disagree elsewhere:
one rates PETG poor in strong acids, though a week in hydrochloric acid did nothing to it, and another says its ABS
doesn't stand up to some oils.

**Wet while bent is the real danger.** A liquid that does nothing to a resting part can crack one under strain. Moulded
bars held bent for a day, then hit:

- ABS kept under 30 % of its toughness after skin oil, rubbing alcohol, hand sanitiser, mayonnaise, sunscreen or insect repellent.
- PC shrugged off rubbing alcohol, hand sanitiser and sunscreen, and failed after skin oil, acetone and insect repellent.

Nobody has published that test for PLA or PETG. Until someone does:

- Design latches and clips that get cleaned to rest unbent. `held=True` marks the ones that don't.
- Try your own cleaner. Bend a printed strip over a jar, tape it there, wipe it every day for a week, and look for
  fine white cracks.
- Ordinary soap and water is the safe choice.

## Knocks and drops

makerlib doesn't predict whether a part survives a drop. Bayer's design guide calls impact figures "nearly impossible to apply
quantitatively with good accuracy", and says to test the part. They do rank things, though:

- **Which way it's hit matters most.** Across the layers a printed bar takes an eighth to a half of the blow it takes
  along them. In one maker's bars: ASA an eighth, ABS a fifth, PC a quarter, PETG a third, PLA half. Lay the part down so that a
  knock doesn't peel its layers.
- **Round the corners.** Doubling a notch's radius from 0.13 to 0.25 mm made moulded PC about five times as hard to break. A
  fillet costs nothing, and does more than a tougher plastic.
- **Let it give.** A part that flexes takes a blow better than a stiffer one. More ribs and thicker walls can make it worse.
- **By plastic, along the layers:** PLA is the brittle one. PETG is tough until it's notched. Then some makers'
  figures put it no better than PLA, so a sharp corner costs it most. ABS and ASA put up with notches best. Nylon does too once it has taken up water, and is
  brittle dry.
- **Don't compare numbers between makers.** PETG's notched figure runs from 2.6 to 7.9 kJ/m² for the same test.

Drop the part from the height you worry about, onto the floor it will meet, on each corner.

## Humidity

Nylon takes up water from the air after it is printed. It swells, and it changes character:

- **It grows.** A carbon-filled nylon that had taken up 2.4 % water in a room was 0.5 % longer and wider and 1.5 % taller: half a
  millimetre on 100 mm, and three times that upright. The fibres hold it back along the lines and not between the layers. No
  figure was found for nylon without fibres, which has nothing to hold it back.
- **It weakens.** One nylon fell from 78 to 34 MPa pulled along the layers, and from 46 to 14 across them. It took four times the
  blow. makerlib's nylon strengths are the wet ones, since that is how a part ends up.

So for a fit in nylon, let the print take up water before you measure it, and give it a looser fit than you would PLA. For a part
that must hold its size, use another plastic: PLA, PETG, ABS, ASA and PC take up well under 1 % (the water column in
[materials.md](materials.md)).

## Screws and inserts

What holds a screw in a print is the plastic round it, so give it plastic.

- **Six walls round an insert, or solid.** In pull tests of a heat-set insert (8 mm hole, a stiff wood-based plastic, 30 % infill), going
  from three walls (1.2 mm) to six (2.4 mm) raised the pull it took from 1.0 to 1.5 kN. Eight walls added nothing.
- **Then more infill.** With 3.2 mm of wall it held 1.5 kN at 30 % infill, 2.3 at 50 % and 3.5 at 70 %. A slicer's modifier block round
  the hole does it without filling the part.
- **Don't take those newtons for yours.** They are for one large insert in one plastic. Nobody has published them for PLA or
  PETG, or for M3. Take the pattern, and pull on a test piece for the number.
- **A screw pulls harder than it feels.** Its pull is roughly the torque over 0.2 times its diameter, so an M3 done up to half a
  newton metre pulls about 800 N. Under a bare M3 head that is around 55 MPa, more than most prints can bear for long. Use a
  washer, or stop when it's snug.
- **It goes slack.** A bolt clamping a printed part for a week lost 3 % of its torque on PLA and 12 % on PETG. Tighten it again
  after a week, or let it clamp metal: a screw into an insert, through a part that only sits between.
- **Pull along the layers, not across them.** An upright boss is pulled apart between its layers, its weakest way. Run the walls
  the way of the pull, or put a nut on the far side so the plastic is squeezed instead.

## Sources

- J. H. Lienhard IV and J. H. Lienhard V, [A Heat Transfer Textbook](https://ahtt.mit.edu/), 6th ed. (2024), section 8.3.
- Eastman, [Eastar copolyester 6763](https://irp.cdn-website.com/111de763/files/uploaded/Eastman+Eastar-6763-copolyester+TDS.pdf):
  PETG's conductivity, 0.21 W/m K.
- Heikkinen and others, [Chemical compatibility of fused filament fabrication-based 3-D printed
  components](https://doi.org/10.1016/j.addma.2018.07.015), Additive Manufacturing 23 (2018): a week's soak. The nylon is
  taulman's Alloy 910.
- Eastman, [The role of environmental stress
  cracking](https://www.eastman.com/content/dam/eastman/corporate/en/literature/s/spmbs7664.pdf) (2018): bars bent for a day.
  It was written to sell another plastic.
- Oil and acids: the Polymaker and Bambu Lab sheets in [materials.md](materials.md#sources).
- Bayer MaterialScience, [Part and Mold Design](https://kompozit.org.tr/wp-content/uploads/2021/11/A_Design_Guide_Part_and_Mold_Design_Engi.pdf)
  (2005), pages 76 to 78: notches, giving, and what impact figures are good for.
- Impact figures: the Bambu Lab, Prusament, Polymaker and UltiMaker sheets in [materials.md](materials.md#sources).
- Faust, Kelly, Jones and Roy-Mayhew, [Effects of Coefficient of Thermal Expansion and Moisture Absorption on the Dimensional
  Accuracy of Carbon-Reinforced 3D Printed Parts](https://doi.org/10.3390/polym13213637), Polymers 13, 3637 (2021): swelling.
- Polymaker, PolyMide CoPA's sheet in [materials.md](materials.md#sources): the same nylon dry and wet.
- Kästner and others, [Investigation of the Pull-Out Behaviour of Metal Threaded Inserts in Thermoplastic Fused-Layer Modelling
  Components](https://doi.org/10.3390/jmmp7010042), J. Manuf. Mater. Process. 7, 42 (2023): walls and infill, in a lignin-based plastic.
- Barrett, NASA, [Fastener Design Manual, RP-1228](https://ntrs.nasa.gov/citations/19900009424) (1990): torque and pull. The 0.2 is
  the usual guess, for metal; it varies with friction.
- Amza and others, [Accelerated Aging Effect on Mechanical Properties of Common 3D-Printing
  Polymers](https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/), Polymers (2021): a clamped bolt's torque after a week.
