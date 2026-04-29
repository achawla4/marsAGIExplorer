# ============================================================
# landscape_v2.py
# ============================================================
# Mars Landscape Server + GUI
# Human rover (arrow keys)
# AI rover controlled by marsgoalmind_v2.py via sockets
# ============================================================

import tkinter as tk
import socket
import threading
import json

HOST = "127.0.0.1"
PORT = 5050

CELL = 40
W = 18
H = 12

FEATURES = {
    (3, 2): "Rock A",
    (6, 4): "Boulder C",
    (10, 6): "Ramp",
    (13, 8): "Slope Down",
    (15, 3): "Crater Edge",
    (4, 9): "Ice Patch",
}

# ============================================================

class Rover:
    def __init__(self, name, x, y, color):
        self.name = name
        self.x = x
        self.y = y
        self.color = color
        self.battery = 100
        self.samples = 0

    def move(self, dx, dy):
        nx = self.x + dx
        ny = self.y + dy
        if 0 <= nx < W and 0 <= ny < H:
            self.x = nx
            self.y = ny
            self.battery = max(0, self.battery - 1)

# ============================================================

class App:

    def __init__(self, root):

        self.root = root
        self.root.title("Landscape v2")

        self.human = Rover("Human", 1, 1, "cyan")
        self.ai = Rover("AI", 16, 10, "orange")

        self.conn = None
        self.last_cmd = "WAIT"

        self.build_ui()

        self.root.bind("<Up>", lambda e: self.hmove(0,-1))
        self.root.bind("<Down>", lambda e: self.hmove(0,1))
        self.root.bind("<Left>", lambda e: self.hmove(-1,0))
        self.root.bind("<Right>", lambda e: self.hmove(1,0))

        threading.Thread(
            target=self.socket_server,
            daemon=True
        ).start()

        self.loop()

    # --------------------------------------------------------

    def build_ui(self):

        main = tk.Frame(self.root)
        main.pack(fill="both", expand=True)

        left = tk.Frame(main)
        left.pack(side="left")

        self.tele = tk.Text(left, width=28, height=35)
        self.tele.pack()

        center = tk.Frame(main)
        center.pack(side="left")

        self.canvas = tk.Canvas(
            center,
            width=W*CELL,
            height=H*CELL,
            bg="#442211"
        )
        self.canvas.pack()

        right = tk.Frame(main)
        right.pack(side="left")

        self.logs = tk.Text(right, width=36, height=35)
        self.logs.pack()

    # --------------------------------------------------------

    def log(self, t):
        self.logs.insert(tk.END, t + "\n")
        self.logs.see(tk.END)

    # --------------------------------------------------------

    def socket_server(self):

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind((HOST, PORT))
        s.listen(1)

        self.log("Waiting for MarsGoalMind v2...")

        self.conn, addr = s.accept()

        self.log("Connected.")

        while True:

            try:
                state = self.make_state()
                self.send_json(state)

                cmd = self.recv_json()

                if cmd:
                    self.last_cmd = cmd["action"]

            except:
                self.conn = None
                break

    # --------------------------------------------------------

    def send_json(self, obj):

        msg = json.dumps(obj) + "\n"
        self.conn.send(msg.encode())

    def recv_json(self):

        data = b""

        while not data.endswith(b"\n"):
            chunk = self.conn.recv(1024)
            if not chunk:
                return None
            data += chunk

        return json.loads(data.decode())

    # --------------------------------------------------------

    def make_state(self):

        nearest = self.nearest_feature()

        return {
            "type": "state",
            "x": self.ai.x,
            "y": self.ai.y,
            "battery": self.ai.battery,
            "samples": self.ai.samples,
            "nearest": nearest
        }

    # --------------------------------------------------------

    def nearest_feature(self):

        best = None
        bestd = 999

        for (x,y), name in FEATURES.items():

            d = abs(x-self.ai.x)+abs(y-self.ai.y)

            if d < bestd:
                bestd = d
                best = name

        return best

    # --------------------------------------------------------

    def apply_ai(self):

        a = self.last_cmd

        if a == "MOVE_NORTH":
            self.ai.move(0,-1)
        elif a == "MOVE_SOUTH":
            self.ai.move(0,1)
        elif a == "MOVE_WEST":
            self.ai.move(-1,0)
        elif a == "MOVE_EAST":
            self.ai.move(1,0)
        elif a == "SAMPLE":
            self.ai.samples += 1
        elif a == "WAIT":
            pass

    # --------------------------------------------------------

    def hmove(self, dx, dy):
        self.human.move(dx,dy)

    # --------------------------------------------------------

    def draw(self):

        self.canvas.delete("all")

        # grid
        for i in range(W+1):
            x = i*CELL
            self.canvas.create_line(x,0,x,H*CELL)

        for j in range(H+1):
            y = j*CELL
            self.canvas.create_line(0,y,W*CELL,y)

        # features
        for (x,y), name in FEATURES.items():

            px = x*CELL
            py = y*CELL

            self.canvas.create_rectangle(
                px+4, py+4,
                px+CELL-4, py+CELL-4,
                fill="#886644"
            )

            self.canvas.create_text(
                px+20, py+20,
                text=name,
                font=("Arial",7),
                fill="white"
            )

        # rovers
        self.draw_rover(self.human)
        self.draw_rover(self.ai)

        self.tele.delete("1.0", tk.END)
        self.tele.insert(
            tk.END,
            f"Human ({self.human.x},{self.human.y})\n"
            f"AI ({self.ai.x},{self.ai.y})\n"
            f"Battery {self.ai.battery}\n"
            f"Samples {self.ai.samples}\n"
            f"LastCmd {self.last_cmd}\n"
        )

    def draw_rover(self, r):

        px = r.x*CELL
        py = r.y*CELL

        self.canvas.create_oval(
            px+8,py+8,
            px+32,py+32,
            fill=r.color
        )

    # --------------------------------------------------------

    def loop(self):

        self.apply_ai()
        self.draw()

        self.root.after(900, self.loop)

# ============================================================

if __name__ == "__main__":

    root = tk.Tk()
    app = App(root)
    root.mainloop()


