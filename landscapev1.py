# landscape.py
# ============================================================
# Two Rover Mars Landscape Simulator
#
# Rover 1:
#   Human controlled with arrow keys
#
# Rover 2:
#   AI rover controlled by MarsGoalMind logic
#
# GUI:
#   Left   -> telemetry
#   Center -> landscape visualization
#   Right  -> logs
#
# ============================================================

import tkinter as tk
import random
import math

CELL = 40
W = 18
H = 12

PX = W * CELL
PY = H * CELL


# ============================================================
# ROVER
# ============================================================

class Rover:

    def __init__(self, name, x, y, color):

        self.name = name
        self.x = x
        self.y = y
        self.color = color

        self.battery = 100
        self.samples = 0
        self.heading = "N"

    def move(self, dx, dy):

        nx = self.x + dx
        ny = self.y + dy

        if 0 <= nx < W and 0 <= ny < H:
            self.x = nx
            self.y = ny
            self.battery = max(0, self.battery - 1)


# ============================================================
# LANDSCAPE
# ============================================================

FEATURES = {
    (3, 2): "Rock A",
    (6, 4): "Boulder C",
    (10, 6): "Ramp",
    (13, 8): "Slope Down",
    (15, 3): "Crater Edge",
    (4, 9): "Ice Patch"
}


# ============================================================
# APP
# ============================================================

class App:

    def __init__(self, root):

        self.root = root
        self.root.title("Mars Landscape")

        self.human = Rover("Human Rover", 1, 1, "cyan")
        self.ai = Rover("AI Rover", 16, 10, "orange")

        self.build_ui()

        self.root.bind("<Up>", lambda e: self.key_move(0, -1))
        self.root.bind("<Down>", lambda e: self.key_move(0, 1))
        self.root.bind("<Left>", lambda e: self.key_move(-1, 0))
        self.root.bind("<Right>", lambda e: self.key_move(1, 0))

        self.loop()

    # --------------------------------------------------------

    def build_ui(self):

        main = tk.Frame(self.root)
        main.pack(fill="both", expand=True)

        # LEFT
        left = tk.Frame(main)
        left.pack(side="left", fill="y")

        tk.Label(left, text="Telemetry",
                 font=("Arial", 12, "bold")).pack()

        self.telemetry = tk.Text(left, width=28, height=35)
        self.telemetry.pack()

        # CENTER
        center = tk.Frame(main)
        center.pack(side="left")

        self.canvas = tk.Canvas(
            center,
            width=PX,
            height=PY,
            bg="#442211"
        )
        self.canvas.pack()

        # RIGHT
        right = tk.Frame(main)
        right.pack(side="left", fill="y")

        tk.Label(right, text="Logs",
                 font=("Arial", 12, "bold")).pack()

        self.logs = tk.Text(right, width=34, height=35)
        self.logs.pack()

    # --------------------------------------------------------

    def log(self, msg):

        self.logs.insert(tk.END, msg + "\n")
        self.logs.see(tk.END)

    # --------------------------------------------------------

    def key_move(self, dx, dy):

        self.human.move(dx, dy)
        self.check_feature(self.human)
        self.draw()

    # --------------------------------------------------------
    # AI Rover Logic (marsgoalmind style)
    # --------------------------------------------------------

    def ai_step(self):

        tx, ty = self.closest_feature()

        dx = 0
        dy = 0

        if self.ai.x < tx:
            dx = 1
        elif self.ai.x > tx:
            dx = -1
        elif self.ai.y < ty:
            dy = 1
        elif self.ai.y > ty:
            dy = -1

        self.ai.move(dx, dy)

        self.check_feature(self.ai)

    # --------------------------------------------------------

    def closest_feature(self):

        best = None
        bestd = 999

        for (x, y) in FEATURES:

            d = abs(x - self.ai.x) + abs(y - self.ai.y)

            if d < bestd:
                bestd = d
                best = (x, y)

        return best

    # --------------------------------------------------------

    def check_feature(self, rover):

        pos = (rover.x, rover.y)

        if pos in FEATURES:

            name = FEATURES[pos]

            rover.samples += 1

            self.log(
                f"{rover.name} reached {name}"
            )

            if name == "Ramp":
                rover.battery -= 2

            elif name == "Slope Down":
                rover.battery -= 0

            elif name == "Ice Patch":
                rover.battery -= 1

    # --------------------------------------------------------

    def draw_grid(self):

        for i in range(W + 1):
            x = i * CELL
            self.canvas.create_line(x, 0, x, PY, fill="#664422")

        for j in range(H + 1):
            y = j * CELL
            self.canvas.create_line(0, y, PX, y, fill="#664422")

    # --------------------------------------------------------

    def draw_features(self):

        for (x, y), name in FEATURES.items():

            px = x * CELL
            py = y * CELL

            self.canvas.create_rectangle(
                px + 5, py + 5,
                px + CELL - 5,
                py + CELL - 5,
                fill="#886644"
            )

            self.canvas.create_text(
                px + CELL / 2,
                py + CELL / 2,
                text=name,
                font=("Arial", 7),
                fill="white"
            )

    # --------------------------------------------------------

    def draw_rover(self, rover):

        px = rover.x * CELL
        py = rover.y * CELL

        self.canvas.create_oval(
            px + 8, py + 8,
            px + CELL - 8,
            py + CELL - 8,
            fill=rover.color
        )

        self.canvas.create_text(
            px + CELL / 2,
            py + CELL / 2,
            text=rover.name[0],
            fill="black",
            font=("Arial", 10, "bold")
        )

    # --------------------------------------------------------

    def update_telemetry(self):

        txt = ""

        for r in [self.human, self.ai]:

            txt += f"{r.name}\n"
            txt += f"Position: ({r.x},{r.y})\n"
            txt += f"Battery: {r.battery}\n"
            txt += f"Samples: {r.samples}\n"
            txt += "\n"

        self.telemetry.delete("1.0", tk.END)
        self.telemetry.insert(tk.END, txt)

    # --------------------------------------------------------

    def draw(self):

        self.canvas.delete("all")

        self.draw_grid()
        self.draw_features()

        self.draw_rover(self.human)
        self.draw_rover(self.ai)

        self.update_telemetry()

    # --------------------------------------------------------

    def loop(self):

        self.ai_step()
        self.draw()

        self.root.after(900, self.loop)


# ============================================================

if __name__ == "__main__":

    root = tk.Tk()
    app = App(root)
    root.mainloop()