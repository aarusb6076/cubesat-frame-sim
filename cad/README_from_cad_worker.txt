CUBESAT FRAMES C01 AND C02, REVISION v2: FOR THE OFFICIAL SIMULATION
22 December 2026

This folder holds shapes, sizes, mass and material numbers. It holds no frequencies and no test results, on purpose,
so your answer stays independent. If someone sends you my results, please run yours first.

WHAT TO RUN
step/C01_v2_frame.step   plain frame. One solid.
step/C02_v2_frame.step   same frame with X straps on all four sides. One solid.
data/c01_v2.json, data/c02_v2.json   sizes, mass, material and axes.

SETTINGS
Natural frequencies of the empty frame, hanging free: no supports, no payload, no logger.
Leave out the six near-zero modes where the whole frame just drifts or turns.
Material: E 1.70 GPa, Poisson 0.38, 1270 kg/m3, solid plastic, the same in every direction.
Units in the STEP files are mm. z points up the rails, z = 0 is the print bed.
Mesh: second-order solid elements, 3 mm or finer. Run at least two mesh sizes and show how much the answer moves.
Ask for 12 modes, so that you still have six real ones after leaving out the near-zero ones.

PLEASE REPORT BACK
1. Solver and version, element type, mesh sizes, number of nodes.
2. The mass your solver used for each frame.
3. The six lowest real frequencies of each frame, on each mesh.
4. One picture or one plain sentence for each of the three lowest shapes: what moves which way.
5. Date and time you finished, before you saw anyone else's results.

CHANGED SINCE v1
Both frames: the inside corners where ring bars meet rails now have a 3 mm radius.
C02 only: straps are 3.5 mm wide instead of 4.4, with larger radii at their ends. Depth is still 2.5 mm.
Please use v2 and discard v1. Rail size, ring size and outside size did not change.

CHECK YOUR IMPORT
C01: 1 solid, 55,515 mm3, 70.50 g. C02: 1 solid, 66,374 mm3, 84.29 g. Both 100 x 100 x 113.5 mm.
