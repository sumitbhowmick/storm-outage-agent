# 2. Draw the map with MapLibre alone

**Evidence:** Measured

## Decision

Use MapLibre's own layers for the homes. Don't add deck.gl.

## Why

deck.gl was planned for speed with 50,000 meters. One library less is easier to maintain, if the map is fast enough without it.

## Evidence

50,898 points ran at 59 to 60 frames a second on a laptop with integrated graphics, while playing a storm and while moving the map. The worst single frame took 89 milliseconds. To repeat it, open the map with `?copies=51` in the address.

## Cost

Several hundred thousand points may need a different approach.

## Also considered

- *deck.gl:* built for very large data, and not needed at this size.

## Learned

The first measurement showed 1 frame a second, because the browser window was hidden. Check the measurement before changing the code.

## Look again if

The map must show several hundred thousand points.
