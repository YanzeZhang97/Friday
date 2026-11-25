# One look at the scene of this task, at the reset of one start

Made on the host's CPU from the reset of a public record, with what two public tools give and nothing else. No
action had been taken; nothing is labelled, classified or thresholded here.

- `agentview.png`: the colour frame of `get_observation().cameras["agentview"]`, 512 x 800 pixels.
- `robot0_eye_in_hand.png`: the colour frame of `get_observation().cameras["robot0_eye_in_hand"]`, 512 x 800 pixels.
- `robot_state.json`: `get_robot_state()` at the reset: the hand (end effector) in `robot_base`, the
  joints of the arm, how far the gripper is open.
- `heightmap.csv`, `heightmap.png`: the depth frame of `agentview` (512 x 800 pixels in
  metres, smallest 0.702, largest 3.071; focal length 618.0 pixels; the
  camera at [1.319, 0.000, 0.698] in the robot's frame) as points in the robot's
  frame, one for each pixel, as `mask_to_point_cloud(depth > 0, "agentview")` gives them: 409600 points,
  238420 of them inside x 0.2 to 1.0, y -0.5 to
  0.5, z -0.05 to 0.6 m. Those are binned on x and y in cells of 0.015 m;
  each cell keeps its highest point. 2837 of the 3618 cells hold a point.
  - The CSV: the first row gives the y of the middle of each column, the first column the x of the middle of each
    row; a value is the highest point of the cell in millimetres; an empty value is a cell without a point.
  - The PNG: the same grid, 8 pixels to a cell. Rows run along x (the row nearest the robot at the top),
    columns along y (the smallest y at the left). Brightness is the height, from -0.05 m (black) to 0.30 m and
    above (white). A cell without a point is red: no pixel of this frame had its point there, for whatever reason.
