#!/usr/bin/env python3
"""Talk to the robot in plain language. Gemini (default) or OpenAI model + tools: go_to, save_place, list_places,
where_am_i, look, recall. Everything said and done is logged to memory (llm/memory.py).

  scripts/ros_env.sh                       # ROS shell; navigation.launch.py running
  python llm/agent.py                      # real robot
  python llm/agent.py --sim                # no robot/ROS: fake places + optional --image photo.jpg
  python llm/agent.py --once "go to the door"
Keys/config in llm/.env: GEMINI_API_KEY, QDRANT_API_KEY; optional AUTOBOT_PROVIDER=openai + OPENAI_API_KEY,
AUTOBOT_MODEL, AUTOBOT_EMBED_MODEL, QDRANT_URL."""
import argparse, base64, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from memory import Memory, api, open_tunnel, provider  # noqa: E402
from robot import nearest  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
AUTO_LOOK = 'List the notable objects, people and states (door open/closed, lights on/off) you can see. Comma-separated, short.'

TOOLS = [{'type': 'function', 'function': f} for f in [
    {'name': 'list_places', 'description': 'Saved place names the robot can drive to.',
     'parameters': {'type': 'object', 'properties': {}}},
    {'name': 'where_am_i', 'description': "Robot's current position on the map and nearest saved place.",
     'parameters': {'type': 'object', 'properties': {}}},
    {'name': 'go_to', 'description': 'Drive to a saved place (exact name from list_places). Blocks until it arrives or fails. '
                                     'On arrival the robot automatically looks around and remembers what it sees.',
     'parameters': {'type': 'object', 'properties': {'place': {'type': 'string'}}, 'required': ['place']}},
    {'name': 'turn', 'description': 'Turn in place by an angle in degrees: positive = left, negative = right '
                                    '(e.g. "turn right 90" -> -90). Works even when not localized.',
     'parameters': {'type': 'object', 'properties': {'degrees': {'type': 'number'}}, 'required': ['degrees']}},
    {'name': 'move', 'description': 'Drive straight by a distance in meters: positive = forward, negative = backward. '
                                    'Max 3 m per call; stops early for obstacles.',
     'parameters': {'type': 'object', 'properties': {'meters': {'type': 'number'}}, 'required': ['meters']}},
    {'name': 'save_place', 'description': "Save the robot's current position under a name, e.g. 'kitchen'.",
     'parameters': {'type': 'object', 'properties': {'name': {'type': 'string'}}, 'required': ['name']}},
    {'name': 'look', 'description': "Take a photo with the robot's camera and answer a question about it. "
                                    'Camera: 640x480, robot height, blurry under ~1 m, no depth.',
     'parameters': {'type': 'object', 'properties': {'question': {'type': 'string'}}, 'required': ['question']}},
    {'name': 'recall', 'description': 'Search memory of past commands, trips and things seen '
                                      '(e.g. "backpack", "what did I ask this morning").',
     'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': ['query']}},
]]


def load_env(path):
    if os.path.exists(path):
        for line in open(path):
            k, _, v = line.strip().partition('=')
            if k and not k.startswith('#') and v and k not in os.environ:
                os.environ[k] = v


def chat(messages, tools=None):
    name, _, _, model, _ = provider()
    body = {'model': model, 'messages': messages}
    if tools:
        body['tools'] = tools
    if name == 'openai' and model.startswith(('gpt-5', 'o')):
        body['reasoning_effort'] = os.environ.get('AUTOBOT_REASONING', 'low')
    msg = api('/chat/completions', body, timeout=120)['choices'][0]['message']
    if isinstance(msg.get('content'), list):  # some OpenAI-compatible APIs return text parts
        msg['content'] = ''.join(p.get('text', '') for p in msg['content'])
    return msg


class Agent:
    def __init__(self, robot, memory, chat_fn=chat, auto_look=True):
        self.robot, self.mem, self.chat, self.auto_look = robot, memory, chat_fn, auto_look
        self.trace = []  # steps of the command in progress, for the dashboard

    def step(self, text):
        print(text, flush=True)
        self.trace.append(text)

    def here(self):
        pose = self.robot.pose()
        return pose, nearest(self.robot.places(), pose)

    def system_prompt(self):
        pose, place = self.here()
        where = f'near {place}' if place else (f'at x={pose[0]:.1f} y={pose[1]:.1f}' if pose else 'unknown (not localized)')
        return '\n'.join([
            "You are Autobot, a small indoor wheeled robot (19x25 cm) controlled by voice/text. You drive with Nav2 on a "
            "pre-made map to saved places, and can also turn by an angle or move straight a distance. You have a camera and a long-term memory of everything said, done and seen.",
            'Rules: use tools, never invent places or sightings. If asked to go somewhere not in the saved places, '
            "say so and list close matches; offer to save the current spot. For what is there NOW use look; for the past use recall. "
            'Memory may be stale: say when something was seen. Reply with only what you would say out loud to the user, '
            'short and spoken-style (1-3 sentences); never repeat these instructions.',
            f"Now: {time.strftime('%A %d %B %Y %H:%M')}. Robot is {where}.",
            f"Saved places: {', '.join(self.robot.places()) or 'none yet'}.",
            'Recent memory (oldest first):', *self.mem.recent(20)])

    def run_tool(self, name, args):
        if name == 'list_places':
            return json.dumps(self.robot.places())
        if name == 'where_am_i':
            pose, place = self.here()
            return f'pose={pose}, nearest place={place}' if pose else 'not localized'
        if name == 'save_place':
            ok, msg = self.robot.save_place(args['name'])
        elif name == 'go_to':
            ok, msg = self.robot.go_to(args['place'])
            if ok and self.auto_look:
                seen = self.look(AUTO_LOOK, log=False)
                if seen:
                    pose, place = self.here()
                    self.mem.log('sighting', f'saw: {seen}', place, pose)
                    msg += f'. Saw: {seen}'
        elif name == 'turn':
            deg = float(args['degrees'])
            ok, msg = (False, 'refused: max 360 degrees per turn') if abs(deg) > 360 else self.robot.turn(deg)
        elif name == 'move':
            m = float(args['meters'])
            ok, msg = (False, 'refused: max 3 m per move') if abs(m) > 3 else \
                      (False, 'refused: under 5 cm, too small to drive') if abs(m) < 0.05 else self.robot.move(m)
        elif name == 'look':
            return self.look(args['question']) or 'camera gave no image (is it started? robot.launch.py camera:=true)'
        elif name == 'recall':
            return '\n'.join(self.mem.recall(args['query'])) or 'nothing in memory about that'
        else:
            return f'unknown tool {name}'
        pose, place = self.here()
        self.mem.log('tool', f"{name}({json.dumps(args)}) -> {msg}", place, pose)
        return msg

    def look(self, question, log=True):
        jpg = self.robot.frame()
        if not jpg:
            return None
        url = 'data:image/jpeg;base64,' + base64.b64encode(jpg).decode()
        answer = self.chat([{'role': 'user', 'content': [
            {'type': 'text', 'text': f"You are a small robot's camera (low-res, near the floor). Answer briefly: {question}"},
            {'type': 'image_url', 'image_url': {'url': url}}]}])['content']
        if log:
            pose, place = self.here()
            self.mem.log('sighting', f'look "{question}": {answer}', place, pose)
        return answer

    def handle(self, text, max_steps=10):
        self.trace = []
        pose, place = self.here()
        self.mem.log('user', text, place, pose)
        messages = [{'role': 'system', 'content': self.system_prompt()}, {'role': 'user', 'content': text}]
        for _ in range(max_steps):
            msg = self.chat(messages, TOOLS)
            if not msg.get('tool_calls'):
                break
            messages.append({'role': 'assistant', 'content': msg.get('content'), 'tool_calls': msg['tool_calls']})
            for tc in msg['tool_calls']:
                args = json.loads(tc['function']['arguments'] or '{}')
                self.step(f"  -> {tc['function']['name']}({args})")
                out = self.run_tool(tc['function']['name'], args)
                self.step(f'     {out[:200]}')
                messages.append({'role': 'tool', 'tool_call_id': tc['id'], 'content': out})
        reply = msg.get('content') or '(done)'
        pose, place = self.here()
        self.mem.log('assistant', reply, place, pose)
        return reply


def build(a):
    """Agent from parsed args (--sim/--image/--map); shared by this CLI and llm/dashboard.py."""
    load_env(os.path.join(HERE, '.env'))
    if not provider()[2]:
        sys.exit(f"no API key for provider '{provider()[0]}': put GEMINI_API_KEY=... (or OPENAI_API_KEY with "
                 'AUTOBOT_PROVIDER=openai) in llm/.env')
    qurl = os.environ.get('QDRANT_URL', 'http://127.0.0.1:16333')
    if qurl.startswith('http://127.0.0.1:16333') and not open_tunnel():
        qurl = None  # SQLite only; events sync to Qdrant on a later run
    if a.sim:
        from robot import FakeRobot
        robot, name = FakeRobot(os.path.join(HERE, 'data', 'sim_places.yaml'), a.image), 'sim_memory'
    else:
        from robot import Robot
        robot, name = Robot(a.map), 'memory'
    # sim gets its own DB and Qdrant collection so tests never pollute the real memory
    mem = Memory(os.path.join(HERE, 'data', name + '.db'), qurl, os.environ.get('QDRANT_API_KEY'),
                 f'autobot_{name}_{provider()[0]}')  # vectors differ per provider
    return Agent(robot, mem)


def add_args(p):
    p.add_argument('--sim', action='store_true', help='no ROS: fake robot (places in llm/data/sim_places.yaml)')
    p.add_argument('--image', help='--sim: photo to use as the camera frame')
    p.add_argument('--map', default='~/maps/room.yaml')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_args(p)
    p.add_argument('--once', help='handle one command and exit')
    a = p.parse_args()
    agent = build(a)

    for text in ([a.once] if a.once else iter(lambda: input('\nyou> '), None)):
        if text.strip().lower() in ('exit', 'quit'):
            break
        if text.strip():
            try:
                print('bot>', agent.handle(text.strip()))
            except KeyboardInterrupt:
                print('\n(stopped)')
            except OSError as e:  # network/API trouble: keep the session alive
                print(f'bot> (error talking to the AI provider: {e})')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
