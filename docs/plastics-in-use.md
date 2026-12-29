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

## Sources

- J. H. Lienhard IV and J. H. Lienhard V, [A Heat Transfer Textbook](https://ahtt.mit.edu/), 6th ed. (2024), section 8.3.
- Eastman, [Eastar copolyester 6763](https://irp.cdn-website.com/111de763/files/uploaded/Eastman+Eastar-6763-copolyester+TDS.pdf):
  PETG's conductivity, 0.21 W/m K.
