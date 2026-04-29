# marsgoalmindv1.py
# ============================================================
# MarsGoalMind v1
#
# Builds on creativegoalmindv2.py
#
# New Concept:
# ------------------------------------------------------------
# The mind now inhabits a Martian android body.
#
# Adds:
# ✓ Rover locomotion controls
# ✓ Battery / solar charging system
# ✓ Dust storm awareness
# ✓ Habitat / outside status
# ✓ Arm manipulation tools
# ✓ Mars mission goals
# ✓ Sensor telemetry
# ✓ Autonomous survival logic
# ✓ CreativeGoalMind cognition retained
#
# Requires:
#   creativegoalmindv2.py
# ============================================================

import random
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

from creativegoalmindv2 import App as BaseMind


# ============================================================
# MARTIAN BODY
# ============================================================

class MartianBody:

    def __init__(self):

        self.battery = 100
        self.solar = 60
        self.temperature = -28
        self.dust = 10

        self.location = "Habitat Dock"
        self.mode = "Idle"

        self.arm_busy = False
        self.samples = 0

        self.outside = False

    # --------------------------------------------------------

    def telemetry(self):

        return {
            "battery": self.battery,
            "solar": self.solar,
            "temperature": self.temperature,
            "dust": self.dust,
            "location": self.location,
            "mode": self.mode,
            "samples": self.samples,
            "outside": self.outside
        }

    # --------------------------------------------------------

    def tick(self):

        if self.outside:
            self.battery = max(0, self.battery - 1)
        else:
            self.battery = min(100, self.battery + 1)

        gain = self.solar // 20
        self.battery = min(100, self.battery + gain)

        self.temperature += random.randint(-2, 2)
        self.temperature = max(-95, min(10, self.temperature))

        self.dust += random.randint(-2, 3)
        self.dust = max(0, min(100, self.dust))

    # --------------------------------------------------------

    def move(self, place):

        if self.battery < 10:
            return "Battery too low to move."

        self.location = place
        self.mode = "Driving"
        self.outside = True
        self.battery -= 6
        return f"Moved to {place}"

    # --------------------------------------------------------

    def dock(self):

        self.location = "Habitat Dock"
        self.mode = "Docked"
        self.outside = False
        return "Docked at habitat."

    # --------------------------------------------------------

    def collect_sample(self):

        if self.location == "Habitat Dock":
            return "Need field location first."

        if self.battery < 15:
            return "Battery too low."

        self.samples += 1
        self.battery -= 8
        self.arm_busy = True
        self.mode = "Sampling"
        return "Regolith sample collected."

    # --------------------------------------------------------

    def clean_panels(self):

        self.dust = max(0, self.dust - 35)
        self.mode = "Maintenance"
        return "Solar panels cleaned."

    # --------------------------------------------------------

    def emergency_logic(self):

        if self.battery < 8:
            self.mode = "Emergency Return"
            self.location = "Habitat Dock"
            self.outside = False

        if self.dust > 85:
            self.mode = "Storm Shelter"
            self.location = "Habitat Dock"
            self.outside = False


# ============================================================
# MARS APP
# ============================================================

class MarsApp(BaseMind):

    def __init__(self, root):

        self.body = MartianBody()

        super().__init__(root)

        self.root.title("MarsGoalMind v1")

        self.add_mars_ui()

        self.loop_thread()

    # --------------------------------------------------------

    def add_mars_ui(self):

        top = tk.LabelFrame(
            self.root,
            text="Martian Android Controls"
        )
        top.pack(fill="x", padx=8, pady=6)

        tk.Button(
            top,
            text="Drive Crater",
            bg="orange",
            command=lambda: self.act(
                self.body.move("Crater Rim")
            )
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Drive Ice Field",
            bg="orange",
            command=lambda: self.act(
                self.body.move("Ice Field")
            )
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Collect Sample",
            bg="brown",
            fg="white",
            command=lambda: self.act(
                self.body.collect_sample()
            )
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Clean Panels",
            bg="gold",
            command=lambda: self.act(
                self.body.clean_panels()
            )
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Return Dock",
            bg="green",
            fg="white",
            command=lambda: self.act(
                self.body.dock()
            )
        ).pack(side="left", padx=4)

        self.marsbox = tk.Text(
            self.root,
            width=120,
            height=10,
            bg="#111111",
            fg="#00ff99"
        )
        self.marsbox.pack(fill="x", padx=8, pady=6)

    # --------------------------------------------------------

    def act(self, msg):

        self.chat("MARS BODY:\n" + msg)
        self.refresh_mars()

    # --------------------------------------------------------

    def refresh_mars(self):

        t = self.body.telemetry()

        txt = ""
        txt += f"Battery:      {t['battery']}%\n"
        txt += f"Solar Input:  {t['solar']}%\n"
        txt += f"Temperature:  {t['temperature']} C\n"
        txt += f"Dust Index:   {t['dust']}%\n"
        txt += f"Location:     {t['location']}\n"
        txt += f"Mode:         {t['mode']}\n"
        txt += f"Samples:      {t['samples']}\n"
        txt += f"Outside:      {t['outside']}\n"

        self.marsbox.delete("1.0", tk.END)
        self.marsbox.insert(tk.END, txt)

    # --------------------------------------------------------

    def loop_thread(self):

        threading.Thread(
            target=self.mars_loop,
            daemon=True
        ).start()

    # --------------------------------------------------------

    def mars_loop(self):

        while True:

            time.sleep(3)

            self.body.tick()
            self.body.emergency_logic()

            try:
                self.refresh_mars()
            except:
                pass

    # --------------------------------------------------------
    # Override chat intelligence with Mars awareness
    # --------------------------------------------------------

    def execute_entropy(self):

        q = self.pending_query.lower()

        if "status" in q or "battery" in q:

            self.chat(
                "SYSTEM:\nCurrent android telemetry shown."
            )
            self.refresh_mars()
            return

        if "go outside" in q:
            self.chat(
                "SYSTEM:\n" +
                self.body.move("Nearby Terrain")
            )
            self.refresh_mars()
            return

        if "collect rock" in q:
            self.chat(
                "SYSTEM:\n" +
                self.body.collect_sample()
            )
            self.refresh_mars()
            return

        # otherwise use inherited cognition
        super().execute_entropy()


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    root = tk.Tk()
    app = MarsApp(root)
    root.mainloop()