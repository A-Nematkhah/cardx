# Feedback specification

`feedback.json` binds exact reward source, fixed training steps, number of seeds, gradient updates, evaluation episode count, measured terminal rates and navigation summaries. Clearance is the minimum over episodes. Navigation time and path efficiency summarize successful episodes when present. A representative collision takes precedence over another failure. The case contains only observed outcomes and measurements. Component statistics are marked unavailable.

For the recorded first iteration, the generated reward measured change in goal distance. Two development episodes yielded success 0, collision 0.5 and timeout 0.5. Case 980017 collided after 108 transitions with minimum clearance about -0.344 m and two geometric-overlap steps. This actual text-equivalent JSON was sent to the Mock in request two. The refined function subtracts 0.25 times the positive clearance deficit below 0.25 m.
