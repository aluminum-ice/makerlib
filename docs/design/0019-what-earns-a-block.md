# 0019: What earns a block, and how to look for one

- **Status:** Implemented
- **Implemented:** v0.33.0
- **Supersedes:** –

## 1. Problem

The README and the agent guide said a feature becomes a block "when a second design needs it, or
when it's a standard interface". That counts uses. It doesn't ask whether the blocks already here
can make the feature, so a library grown by it fills with shapes that are a few lines of other
blocks, and each one is more to learn, test and keep. Nothing said how to look for new blocks in a
set of downloaded models either, so each session made up its own way.

## 2. Evidence

On 2026-12-28 about 40 downloaded designs, in five groups, were analysed for what they could teach
makerlib. The session first wrote its own mesh loader, slicer and renderer beside the ones already
here, and needed a written test before several agents could judge alike. Nearly every
feature turned out to be made from existing blocks: one group proposed nothing, and the other four
one idea each.

## 3. Design

1. **makerlib is a basis.** It is meant to be small and to span many designs, as eigenvectors span
   a space. A feature that existing blocks can make isn't a block, however often it is used.
2. **A new block passes all four:**
   - **Irreducible.** No block, option or short composition (about 15 lines) gives it, shown by
     trying, not by guessing.
   - **Generative.** At least three different designs would use it, named, besides the one that
     prompted it. A standard interface (a part you can buy, a published size) counts as this.
   - **It holds knowledge.** It gets right a relation between dimensions that is easy to get wrong:
     a mating condition, a strain check, a tooth law, a print-in-place gap. A shape alone doesn't.
   - **Small interface.** One job, a handful of parameters.
3. **An option before a block.** What an existing block nearly does is an option on it, which must
   still be generative and hold knowledge.
4. **The owner sees it first.** Every candidate (a block, an option on one, a pattern) is rendered
   before it is added: on one sheet, each with a number and a short name, and approved one by one.
   Until then its prototype stays outside `src/`, with no design doc and no library code. Finding
   nothing to add is a good result.
5. **Tools follow the same rule.** Look in `makerlib.testing`, `examples/reverse/` and `tools/`
   before writing one. A tool that was really missing goes there, not in a scratch folder.
6. **[docs/new-blocks.md](../new-blocks.md) is the method**, with the brief to give agents. It is
   kept up to date in place; this doc is the decision.

The rule is for new blocks. It isn't grounds for removing one that is here.

## 4. Output

No STL changes.

## 6. Alternatives

- **Keep counting uses.** Two designs can need the same three lines.
- **Put the whole brief in `CLAUDE.md`.** It would load in every session, and few look for blocks.

## 7. Non-goals

- Judging the blocks already here again.

## 8. Testing

None: a process. `make lint` checks the index.

## 9. Migration

None.
