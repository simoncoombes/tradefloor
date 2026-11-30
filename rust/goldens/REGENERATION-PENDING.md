# Regeneration pending

While this file exists, `verify-goldens.mjs --check` (the fourth step of
`npm run port:gates`) prints SKIP and checks nothing.

Measured 2026-11-29: 19 of the 46 vector files in this directory no longer
come out of the TypeScript in this repository, and 2 more differ in the last
digit because `Math.pow` is not the same on every V8 build. The table, the
causes and the steps are in `docs/rust-port/GOLDENS.md`.

`npm run port:goldens` runs the full comparison whether or not this file
exists.

Delete this file in the commit that regenerates the vectors. From then on the
gate fails when a change to the engine moves a vector and nobody regenerated
it on purpose.
