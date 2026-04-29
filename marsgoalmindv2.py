# ============================================================
# marsgoalmind_v2.py
# ============================================================
# Socket client controlling AI rover
# Full decision loop inspired by MarsGoalMind architecture
# ============================================================

import socket
import json
import time
import random

HOST = "127.0.0.1"
PORT = 5050

# ============================================================

class GoalMind:

    def __init__(self):

        self.goal = "Collect samples safely"

    # --------------------------------------------------------

    def left_planner(self, state):

        if state["battery"] < 15:
            return "survival"

        return "science"

    # --------------------------------------------------------

    def right_planner(self, mode, state):

        if mode == "survival":
            return "move toward west dock"

        return "approach feature"

    # --------------------------------------------------------

    def executer(self, plan, state):

        x = state["x"]
        y = state["y"]

        if "west dock" in plan:

            if x > 0:
                return "MOVE_WEST"
            return "WAIT"

        # science mode random explore
        choices = [
            "MOVE_NORTH",
            "MOVE_SOUTH",
            "MOVE_EAST",
            "MOVE_WEST"
        ]

        if random.random() < 0.25:
            return "SAMPLE"

        return random.choice(choices)

    # --------------------------------------------------------

    def critic(self, cmd, state):

        if state["battery"] <= 3:
            return "WAIT"

        return cmd

    # --------------------------------------------------------

    def think(self, state):

        mode = self.left_planner(state)
        plan = self.right_planner(mode, state)
        cmd = self.executer(plan, state)
        cmd = self.critic(cmd, state)

        return cmd

# ============================================================

def recv_json(sock):

    data = b""

    while not data.endswith(b"\n"):
        chunk = sock.recv(1024)
        if not chunk:
            return None
        data += chunk

    return json.loads(data.decode())

def send_json(sock, obj):

    msg = json.dumps(obj) + "\n"
    sock.send(msg.encode())

# ============================================================

def main():

    brain = GoalMind()

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    while True:
        try:
            sock.connect((HOST,PORT))
            break
        except:
            time.sleep(1)

    print("Connected to landscape_v2")

    while True:

        state = recv_json(sock)

        if not state:
            break

        cmd = brain.think(state)

        send_json(
            sock,
            {
                "type":"command",
                "action":cmd
            }
        )

# ============================================================

if __name__ == "__main__":
    main()