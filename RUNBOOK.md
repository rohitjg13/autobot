# Autobot runbook

The plan for the first full test: map a room, then let the robot drive itself.

**Who does what:**
- **Pi** (`rohitjg@autobot.local`): runs only the drivers: lidar, camera, IMU, Arduino
  (motors and encoders), and the EKF that turns wheels and IMU into odometry.
- **Mac** (hotspot IP varies): runs everything heavy: mapping (slam_toolbox), self-driving
  (Nav2) and the 3D view (rviz).
- They talk over the phone hotspot with ROS 2 (DDS, domain 0). No cables between them.

**Terminals:** every "Mac terminal" below starts in this repo with:

```bash
cd ~/Desktop/projects/autobot
scripts/ros_env.sh        # opens a ROS shell (pixi) with the right network settings
```

Every "Pi terminal" is `ssh rohitjg@autobot.local`.

---

## 1. Power on

1. Turn on the phone hotspot. Connect the Mac to it.
2. Power the Pi. Wait about a minute, then check from a Mac terminal: `ping autobot.local`.
3. **Check the clocks match.** Run `date` on the Mac and on the Pi (`ssh rohitjg@autobot.local date`).
   They must agree to within about a second. The Pi sets its clock from the internet
   (systemd-timesyncd) through the hotspot, so it needs the hotspot to have mobile data.
   If it's wrong: on the Pi, `timedatectl` (look for "System clock synchronized: yes");
   `sudo systemctl restart systemd-timesyncd` and wait a minute.
   Wrong clocks are the #1 cause of "nothing shows up in rviz" (see Troubleshooting).
4. Leave the **motor-driver power switch OFF** until step 5.

## 2. Copy the code to the Pi and build it

From a Mac terminal (plain shell is fine, no ROS needed):

```bash
scripts/sync_to_pi.sh --build
```

It prints every copy it makes, then builds on the Pi (takes a few minutes; it builds slowly on purpose
so the 4 GB Pi doesn't run out of memory). Without `--build` it only copies.

## 3. First time only: install the Pi's extra packages

```bash
ssh -t rohitjg@autobot.local 'sudo apt install -y ros-jazzy-ros2-control ros-jazzy-ros2-controllers ros-jazzy-xacro ros-jazzy-robot-state-publisher ros-jazzy-robot-localization libserial-dev ros-jazzy-teleop-twist-keyboard'
```
Then run step 2 again. (Same list as `pi/README.md`.)

## 4. Start the robot (Pi)

```bash
ssh rohitjg@autobot.local
ros2 launch autobot_bringup robot.launch.py      # add camera:=true for the camera
```
Leave that Pi terminal open. Ctrl-C stops everything.

## 5. Check the Pi from the Mac

In a Mac terminal:

```bash
ros2 topic list                       # should include /scan /odometry/filtered /imu/data_raw /cmd_vel /tf
ros2 topic hz /scan                   # about 7-11 per second
ros2 topic hz /odometry/filtered
ros2 run tf2_ros tf2_echo odom base_link   # prints a position every second
```

If `ros2 topic list` shows only `/parameter_events` and `/rosout`, see "No topics from the Pi" below.

## 6. Drive by hand and check the odometry

Turn the **motor-driver power switch ON**. Put the robot on the floor with space around it.

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Keys: `i` forward, `,` (comma) back, `j`/`l` turn on the spot, `u`/`o` curve, `k` stop.
`.` is back *and turn*, not straight back. Holding `i` or `,` with no turn key, the robot holds its
gyro heading (cmd_vel_relay); any turn key releases that.
Press `x` twice first (speed ~0.4): at 0.5 the weak left side has no headroom to steer straight.
It starts at speed 0.5 m/s and turn 1.0 rad/s, which is too slow for our motors
(they stall below ~0.27 m/s per side, i.e. ~2.1 rad/s on the spot): press `e` about nine times
until it shows turn ≈ 2.3. (`w`/`x` change only the speed; don't go below 0.3.)
The robot stops by itself 2 seconds after the last key, so hold the key down.

**Straight-line check:** in a second Mac terminal run
`ros2 topic echo /odometry/filtered --field pose.pose.position`.
Mark the floor, drive about 1 m straight, measure with a tape. `x` should say about 1.0 (within ~10 %).

**Spin check:** turn on the spot one full turn (360°, use a mark on the floor).
`ros2 run tf2_ros tf2_echo odom base_link` should show the yaw ("RPY (degree)") back near where it started.

If these are badly off, stop here: mapping can't fix bad odometry. (Wheel size and track width live
in the Pi side's config; PINMAP.md has the measured values.)

## 7. Make a map

Mac terminal:

```bash
ros2 launch mac/launch/mapping.launch.py
```

rviz opens. You should see green lidar dots and a grey/black map starting to grow.
In another Mac terminal start teleop (step 6) and **drive slowly** around the room: slow turns,
come back past where you started (that lets it fix up drift, called "loop closure").
Walls should stay sharp; if they double or smear, you're turning too fast.

When the map looks complete, save it (another Mac terminal, while mapping is still running):

```bash
mkdir -p ~/maps
python mac/scripts/save_map.py ~/maps/room   # map_saver_cli times out over the hotspot
```

That writes `~/maps/room.pgm` (the picture) and `~/maps/room.yaml`. Then stop mapping with Ctrl-C.

## 8. Navigate on the map

Mac terminal (the Pi must still be running step 4, motor power ON):

```bash
ros2 launch mac/launch/navigation.launch.py map:=$HOME/maps/room.yaml
```

1. In rviz, click **2D Pose Estimate**, then click where the robot really is on the map and drag
   in the direction it's facing. The green lidar dots should line up with the map's walls.
   If not, do it again more carefully. A cloud of small green arrows shows how sure it is.
2. Click **Nav2 Goal**, click a spot on the map and drag to set the final direction.
3. The robot plans a path (a line in rviz) and drives it. To stop it: the "Cancel" button in the
   Navigation 2 panel, or the motor power switch.

Expect: it drives at ~0.35 m/s, turns on the spot fast and a little jerky (slower turns stall
these motors), and stops within ~25 cm of the goal.

### Named places

With step 8 running, in a second Mac terminal:

```bash
python mac/scripts/places.py save door          # saves where the robot is now (position + heading)
python mac/scripts/places.py save desk --click  # or: rviz "Publish Point", then click the spot
python mac/scripts/places.py list
python mac/scripts/places.py go door            # drives there; prints "arrived" or why it failed
python mac/scripts/places.py rm desk
```

Places are saved in `~/maps/room_places.yaml` (next to the map; a new map needs new places;
`--map ~/maps/other.yaml` picks another map). `--click` places face along +x of the map. Keep places
~0.4 m or more from walls, or Nav2 may refuse them.

## 9. Talk to the robot (LLM)

Needs: step 8 running (robot localized), Mac on the hotspot with internet.
One-time: put a Gemini key in `llm/.env` (`GEMINI_API_KEY=...`, free at aistudio.google.com; the file is gitignored and
already has the Qdrant key). For OpenAI instead: `AUTOBOT_PROVIDER=openai` + `OPENAI_API_KEY=sk-...`.

```bash
python llm/agent.py            # in a scripts/ros_env.sh terminal
```

Or the web dashboard: `python llm/dashboard.py`, then open http://localhost:8080. It has a chat box, the
live camera, position and saved places (click one to drive there), the memory log and a big **STOP**
(cancels the Nav2 goal). `--host 0.0.0.0` makes it reachable from your phone on the hotspot (there's no login,
so only do that on your own network). `--sim --image photo.jpg` works there too.

Type in plain English: "save this spot as kitchen", "go to the kitchen", "is the door open?",
"turn left 45 degrees and see if there is a bottle", "go forward 1 m", "back up half a meter",
"where did you last see my bag?", "what did I ask you this morning?". `exit` quits; Ctrl-C during a
drive cancels the Nav2 goal.

- On every arrival it takes a photo and remembers what it saw. For the camera, start the Pi with
  `robot.launch.py camera:=true`; without it everything works except looking.
- Memory: `llm/data/memory.db` on the Mac (SQLite, the real copy) + search vectors in Qdrant on the VPS
  (collection `autobot_memory_<provider>`, reached by an SSH tunnel to `vps` that the agent opens itself).
  If the VPS is unreachable it still works and catches up next run.
- No robot? `python llm/agent.py --sim --image some_photo.jpg` uses fake places and that photo.
- Check without network: `python llm/test_llm.py` prints `ok`.
- Model: `AUTOBOT_MODEL` in `llm/.env` (default `gemini-flash-lite-latest`: the bigger Flash models timed out on the free tier; or `gpt-5-mini` with OpenAI; must take
  images and tools). Each provider has its own Qdrant collection (`autobot_memory_gemini`, ...); switching
  re-indexes the SQLite memory automatically.

---

## Troubleshooting

**No topics from the Pi** (`ros2 topic list` on the Mac shows nothing from the Pi)
- Both sides must use the same domain (`echo $ROS_DOMAIN_ID` → `0`) and the same DDS
  (`echo $RMW_IMPLEMENTATION` → `rmw_fastrtps_cpp` on the Mac; on the Pi empty also means Fast DDS).
- Did you open the Mac terminal with `scripts/ros_env.sh`? A plain terminal has no ROS.
- macOS firewall: System Settings → Network → Firewall. Turn it off for the test, or allow
  incoming connections for `python3`, `rviz2` and the ROS programs.
- Phone hotspots sometimes block the "multicast" messages ROS uses to find each other.
  `scripts/ros_env.sh` makes discovery unicast instead (`mac/config/fastdds_peers.xml`: the Pi + every
  ROS process on the Mac). Start *every* Mac ROS terminal through it, or rviz/Nav2/teleop miss each
  other (symptom: rviz "Send goal call failed"). If the Pi's IP changes, edit that XML.
- Check the IPs haven't changed: `ipconfig getifaddr en0` on the Mac, `hostname -I` on the Pi.
- After any change: `ros2 daemon stop` on both, then try again.
- Topics listed but no data arriving (`ros2 topic hz` silent): usually firewall, or Wi-Fi too weak.

**"Extrapolation into the future/past" or "Timed out waiting for transform" errors, robot not shown in rviz**
- Almost always clocks out of sync. Do step 1.3 again.
- Or the Pi has stopped publishing (check `ros2 topic hz /odometry/filtered`).

**Robot doesn't move**
- Motor-driver power switch is ON? (Encoders also need it: without it odometry won't change.)
- Is anything being sent? `ros2 topic echo /cmd_vel`.
- The motors stop 2 s after the last command. That's on purpose: if the Mac or Wi-Fi drops, the robot stops.
- Commands slower than ~0.27 m/s (or turns slower than ~2.1 rad/s) just make the motors hum.
- During navigation, the "collision monitor" stops it if the lidar sees something too close in front,
  or if lidar data is late (bad Wi-Fi).

**The Pi reboots or disappears**
- Undervoltage (power supply too weak, especially when motors start). On the Pi:
  `vcgencmd get_throttled` (anything other than `0x0` means it happened) or
  `journalctl -k -b -1 | grep -i voltage` after it comes back.
- Use the proper 5 V 5 A supply; keep motor and Pi power separate; drive gently.

**Map looks smeared or doubled**: drive and turn slower; check step 6 again (odometry).

**Robot can't find its place on the map (lidar dots don't match walls)**: do 2D Pose Estimate again; drive
a little so it can settle.

## Where to tune things (Mac side)

- `mac/config/nav2_params.yaml`: speeds (search for `MOTOR:`), robot size (`MEASURE:` footprint).
  New motors → update every `MOTOR:` line.
- `mac/config/slam_toolbox_mapping.yaml`: mapping.
- `mac/rviz/autobot.rviz`: what rviz shows.
