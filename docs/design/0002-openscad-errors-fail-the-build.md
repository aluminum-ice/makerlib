# 0002: OpenSCAD errors fail the build

- **Status:** Implemented
- **Implemented:** v0.22.0
- **Supersedes:** –

Recorded after the fact, as it stands in v0.24.1.

## 1. Problem

OpenSCAD carries on after some errors. "ERROR: The given mesh is not closed! Unable to convert to
CGAL_Nef_Polyhedron." drops a whole operand from a union or difference, and the STL it still writes
can be watertight, just wrong. Before 0.22, makerlib printed OpenSCAD's warnings and ignored its
errors, so a part could lose a feature without any test noticing.

## 2. Evidence

Rebuilding designs on 0.21 hit it twice:
- a lofted outline whose corners crossed the `rotate_extrude` axis, so OpenSCAD dropped them;
- a door stop whose `profiled_extrude(square=)` outline hit a cusp, so OpenSCAD dropped the operand.

Both STLs passed the mesh checks.

## 3. Design

A build fails on any line OpenSCAD prints that starts with `ERROR:`. It raises `OpenSCADError`
listing the lines, and removes the file OpenSCAD wrote, so no wrong STL is left behind.
`allow_openscad_errors=True` (or `--allow-openscad-errors`) keeps such a part when the error is
understood and harmless, and lists the lines in its build record (`outputs[].openscad_errors`).

## 4. Output

No STL changes. A design that hit an error stops building until its geometry is fixed.

## 5. Non-goals

Warnings stay warnings: OpenSCAD prints many that don't affect the mesh.

## 6. Testing

A part that makes OpenSCAD print an error fails with `OpenSCADError`, and leaves no file behind.
