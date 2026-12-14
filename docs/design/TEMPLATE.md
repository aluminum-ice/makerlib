# NNNN: Short title, saying what changes

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

<!-- Copy to NNNN-short-title.md with the next number, add its row to README.md, and delete
these comments. Leave out a section that has nothing to say, except Output and Testing. -->

## 1. Problem

What is wrong or missing, in one or two paragraphs. Numbers where there are numbers.

## 2. Evidence

Which designs or rebuilds ran into it, and what they had to do instead (a workaround, an override).
A rebuild may be named as an example, with its designer and licence (0016); never include its files.

## 3. Design

The change: signatures, parameters and their defaults, units, what is refused and with what message.
Show a short example of a design using it.

## 4. Output

Whether it keeps every STL identical (geometry fingerprints unchanged) or changes some. If it
changes them: which blocks and parts, by how much (volume, the largest distance), and why that is
right. Name the off switch if the old construction stays reachable for a release (0005).

## 5. Strain and fit

For a part that flexes or mates: the model, the limit it is checked against, and the numbers for the
designs it was tried on.

## 6. Alternatives

What else was considered, and why not.

## 7. Non-goals

What this deliberately does not do.

## 8. Testing

The tests that pin it: sizes and volumes, fits that pass at their clearance and collide without it,
strains, refusals, and a render of every design it touches.

## 9. Migration

What a design pinned to the previous release must change, if anything.
