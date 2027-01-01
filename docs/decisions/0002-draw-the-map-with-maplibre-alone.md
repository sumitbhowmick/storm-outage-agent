# 2. Draw the map with MapLibre alone

**Decision:** use MapLibre's own layers for the homes. Don't add deck.gl.

**Why:** deck.gl was planned for speed with 50,000 meters. A test with 50,898 points ran at 59 to 60 frames a second on a laptop with integrated graphics, both while playing a storm and while moving the map. The worst single frame took 89 milliseconds.

**Cost:** if the project grows to several hundred thousand points, this may need to change.

**To repeat the test,** open the map with `?copies=51` in the address.
