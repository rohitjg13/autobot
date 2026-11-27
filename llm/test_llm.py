"""Offline check of the agent loop + memory: fake robot, scripted 'LLM', no network.
  python llm/test_llm.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent import Agent
from memory import Memory
from robot import FakeRobot, nearest


def scripted(replies):
    """Fake chat(): returns the queued replies in order; tool calls as (name, args)."""
    def chat(messages, tools=None):
        r = replies.pop(0)
        if isinstance(r, tuple):
            return {'content': None, 'tool_calls': [{'id': 'c1', 'function': {'name': r[0], 'arguments': json.dumps(r[1])}}]}
        return {'content': r}
    return chat


d = tempfile.mkdtemp()
img = os.path.join(d, 'frame.jpg')
open(img, 'wb').write(b'\xff\xd8fakejpeg')
robot = FakeRobot(os.path.join(d, 'places.yaml'), img)
mem = Memory(os.path.join(d, 'm.db'))  # no Qdrant: keyword recall

# save a place, drive there (auto-look logs a sighting), then recall it
robot._pose = (2.0, 1.0, 0.0)
assert Agent(robot, mem, scripted([('save_place', {'name': 'desk'}), 'Saved.'])).handle('remember this as desk') == 'Saved.'
robot._pose = (0.0, 0.0, 0.0)
a = Agent(robot, mem, scripted([('go_to', {'place': 'desk'}), 'red backpack, laptop', "I'm at the desk."]))
assert a.handle('go to the desk') == "I'm at the desk."
assert robot.pose() == (2.0, 1.0, 0.0)
hits = mem.recall('where is the backpack')
assert any('backpack' in h and '@ desk' in h for h in hits), hits

# unknown place fails cleanly and is logged
a = Agent(robot, mem, scripted([('go_to', {'place': 'kitchen'}), 'No kitchen saved.']))
assert a.handle('go to kitchen') == 'No kitchen saved.'
assert any("unknown place 'kitchen'" in e for e in mem.recent(5))

# system prompt carries places + recent memory
assert 'desk' in a.system_prompt() and 'backpack' in a.system_prompt()
assert nearest(robot.places(), (2.5, 1.0, 0)) == 'desk' and nearest(robot.places(), (9, 9, 0)) is None
print('ok')
