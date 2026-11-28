# Saved maps (copy of ~/maps, where the launch files read them)

- `<name>.yaml/.pgm`: occupancy grid, 5 cm cells. Use: `navigation.launch.py map:=$HOME/maps/<name>.yaml`
- `<name>_places.yaml`: named places for the LLM layer
- `logs/<name>/`: Mac + Pi logs from that mapping/navigation session

Best maps: `d_block_floor_2` (36 m corridor), `corridor1`, `room`. Lab maps (`control_systems_lab*`) have rotated far walls.
