# goalmindv3.py
# ============================================================
# GoalMind v3 (Corrected)
#
# Preserves ALL GoalMind v2 functionality:
#   ✓ Like / Dislike buttons
#   ✓ NEED temperature + auto retraining
#   ✓ Goal setting / clearing / progress
#   ✓ Drift reminders
#   ✓ Round counter
#   ✓ Message bus
#   ✓ Internal state
#   ✓ Logs
#
# Adds:
#   ✓ Non-TopAgent agents may use:
#       - Microsoft Edge for browsing
#       - VSCode for script workspace
#       - Python execution
#
# Imports from supermindv11.py
# ============================================================

import os
import csv
import json
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from supermindv11 import (
    Society,
    BackendTrainer,
    NEED_MAX,
    LIKE_DROP,
    DISLIKE_RISE,
    K_INTERNAL
)

# ============================================================
# CONFIG
# ============================================================

EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
VSCODE_PATH = r"C:\Users\acer\AppData\Local\Programs\Microsoft VS Code\Code.exe"

WORK_DIR = os.path.abspath("gmv3_workspace")
os.makedirs(WORK_DIR, exist_ok=True)

# ============================================================
# GOAL AGENT
# ============================================================

class GoalSetter:

    def __init__(self):

        self.goal = None
        self.progress = 0
        self.deadline = "Open"
        self.subgoals = []
        self.drift = 0

    def has_goal(self):
        return self.goal is not None

    def create_goal(self, txt):

        self.goal = txt
        self.progress = 0
        self.deadline = "Open"
        self.subgoals = [
            "Start",
            "Progress",
            "Complete"
        ]
        self.drift = 0

    def clear(self):
        self.__init__()

    def mark_progress(self, d=5):

        self.progress = min(
            100,
            self.progress + d
        )

    def drift_up(self):
        self.drift += 1

    def drift_down(self):
        self.drift = max(
            0,
            self.drift - 1
        )

    def summary(self):

        if not self.goal:
            return "No active goal."

        return json.dumps(
            {
                "goal": self.goal,
                "progress": self.progress,
                "deadline": self.deadline,
                "drift": self.drift,
                "subgoals": self.subgoals
            },
            indent=2
        )


# ============================================================
# TOOL ACCESS
# ============================================================

class ToolAccess:

    def __init__(self, logger):
        self.log = logger

    def browse(self, query):

        try:
            url = (
                "https://www.bing.com/search?q="
                + query.replace(" ", "+")
            )

            subprocess.Popen([EDGE_PATH, url])

            self.log("[TOOL] Edge launched")

            return "Opened Edge browser."

        except Exception as e:
            self.log(str(e))
            return None

    def open_vscode(self):

        try:
            path = os.path.join(
                WORK_DIR,
                "agent_workspace.py"
            )

            with open(
                path,
                "w",
                encoding="utf-8"
            ) as f:
                f.write("# agent workspace\n")

            subprocess.Popen(
                [VSCODE_PATH, path]
            )

            self.log("[TOOL] VSCode launched")

            return "Opened VSCode."

        except Exception as e:
            self.log(str(e))
            return None

    def run_python(self, code):

        try:
            path = os.path.join(
                WORK_DIR,
                "run.py"
            )

            with open(
                path,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(code)

            p = subprocess.run(
                ["python", path],
                capture_output=True,
                text=True,
                timeout=20
            )

            out = p.stdout.strip()

            if out:
                return out

            return p.stderr.strip()

        except Exception as e:
            self.log(str(e))
            return None


# ============================================================
# SOCIETY WRAPPER
# ============================================================

class GoalSociety:

    def __init__(
        self,
        logger,
        bus,
        thought,
        rounds_cb
    ):

        self.inner = Society(
            logger,
            bus,
            thought,
            rounds_cb
        )

        self.tools = ToolAccess(
            logger
        )

    # --------------------------------------------------------

    def maybe_tool(self, txt):

        low = txt.lower()

        if "latest" in low or "news" in low:
            return self.tools.browse(txt)

        if "python:" in low:
            code = txt.split(
                "python:",
                1
            )[1]
            return self.tools.run_python(code)

        if ".py" in low or "script" in low:
            return self.tools.open_vscode()

        return None

    # --------------------------------------------------------

    def answer(self, txt):

        tool = self.maybe_tool(txt)

        if tool:
            return tool

        return self.inner.answer(txt)

    @property
    def top(self):
        return self.inner.top

    def upgrade(self):
        self.inner.upgrade()


# ============================================================
# APP
# ============================================================

class GoalMindApp:

    def __init__(self, root):

        self.root = root
        self.root.title("GoalMind v3")
        self.root.geometry("1600x980")

        self.prompt = tk.StringVar()

        self.need = 0
        self.last_prompt = ""

        self.goal_agent = GoalSetter()

        self.build_ui()

        self.society = GoalSociety(
            self.log,
            self.bus,
            self.state,
            self.set_round
        )

        self.backend = BackendTrainer(
            self.log
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="GoalMind v3",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="v2 preserved + Edge / VSCode tools",
            font=("Arial", 11)
        ).pack()

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=6)

        tk.Entry(
            top,
            textvariable=self.prompt,
            width=118
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Send",
            bg="blue",
            fg="white",
            command=self.thread_send
        ).pack(side="left", padx=4)

        # Toolbar
        bar = tk.Frame(self.root)
        bar.pack(fill="x")

        tk.Button(
            bar,
            text="Set Goal",
            bg="purple",
            fg="white",
            command=self.set_goal_popup
        ).pack(side="left", padx=6)

        tk.Button(
            bar,
            text="Advance +5%",
            bg="green",
            fg="white",
            command=self.advance_goal
        ).pack(side="left", padx=6)

        tk.Button(
            bar,
            text="Clear Goal",
            bg="gray",
            fg="white",
            command=self.clear_goal
        ).pack(side="left", padx=6)

        self.like_btn = tk.Button(
            bar,
            text="👍 Like",
            bg="green",
            fg="white",
            state="disabled",
            command=self.like_last
        )
        self.like_btn.pack(side="left", padx=20)

        self.dislike_btn = tk.Button(
            bar,
            text="👎 Dislike",
            bg="red",
            fg="white",
            state="disabled",
            command=self.dislike_last
        )
        self.dislike_btn.pack(side="left", padx=4)

        self.round_label = tk.Label(
            bar,
            text=f"Round: 0 / {K_INTERNAL}"
        )
        self.round_label.pack(side="right", padx=20)

        # Need bar
        self.needbar = ttk.Progressbar(
            self.root,
            maximum=100,
            length=700
        )
        self.needbar.pack(pady=4)

        self.needlabel = tk.Label(
            self.root,
            text="Need Temperature: 0 / 100"
        )
        self.needlabel.pack()

        # Body
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)

        left = tk.Frame(body)
        left.pack(side="left", fill="both", expand=True)

        mid = tk.Frame(body)
        mid.pack(side="left", fill="both", expand=True)

        right = tk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        self.chatbox = tk.Text(
            left,
            width=58,
            height=48
        )
        self.chatbox.pack(fill="both", expand=True)

        self.busbox = tk.Text(
            mid,
            width=56,
            height=48,
            bg="black",
            fg="lime"
        )
        self.busbox.pack(fill="both", expand=True)

        self.goalbox = tk.Text(
            right,
            width=58,
            height=16,
            bg="#eef7ff"
        )
        self.goalbox.pack(fill="x")

        self.statebox = tk.Text(
            right,
            width=58,
            height=18,
            bg="#f4f4f4"
        )
        self.statebox.pack(fill="x")

        self.logbox = tk.Text(
            right,
            width=58,
            height=12
        )
        self.logbox.pack(fill="both", expand=True)

    # --------------------------------------------------------

    def refresh_need(self):

        self.needbar["value"] = self.need

        self.needlabel.config(
            text=f"Need Temperature: "
                 f"{self.need} / 100"
        )

    def refresh_goal(self):

        self.goalbox.delete(
            "1.0",
            tk.END
        )

        self.goalbox.insert(
            tk.END,
            self.goal_agent.summary()
        )

    def set_round(self, k):

        self.round_label.config(
            text=f"Round: {k} / {K_INTERNAL}"
        )

    # --------------------------------------------------------

    def chat(self, txt):

        self.chatbox.insert(
            tk.END,
            txt + "\n\n"
        )
        self.chatbox.see(tk.END)

    def bus(self, txt):

        self.busbox.insert(
            tk.END,
            txt + "\n"
        )
        self.busbox.see(tk.END)

    def state(self, txt):

        self.statebox.delete(
            "1.0",
            tk.END
        )

        self.statebox.insert(
            tk.END,
            txt
        )

    def log(self, txt):

        self.logbox.insert(
            tk.END,
            txt + "\n"
        )
        self.logbox.see(tk.END)

    # --------------------------------------------------------

    def set_goal_popup(self):

        win = tk.Toplevel(self.root)
        win.title("Set Goal")

        var = tk.StringVar()

        tk.Entry(
            win,
            textvariable=var,
            width=60
        ).pack(padx=10, pady=10)

        def save():

            g = var.get().strip()

            if g:
                self.goal_agent.create_goal(g)
                self.refresh_goal()

            win.destroy()

        tk.Button(
            win,
            text="Save",
            command=save
        ).pack(pady=8)

    def advance_goal(self):

        self.goal_agent.mark_progress(5)
        self.refresh_goal()

    def clear_goal(self):

        self.goal_agent.clear()
        self.refresh_goal()

    # --------------------------------------------------------

    def thread_send(self):

        t = threading.Thread(
            target=self.send
        )
        t.start()

    def send(self):

        q = self.prompt.get().strip()

        if not q:
            return

        self.last_prompt = q

        self.chat("USER:\n" + q)

        if self.goal_agent.has_goal():

            low = q.lower()

            words = self.goal_agent.goal.lower().split()

            match = any(
                w in low
                for w in words
            )

            if match:
                self.goal_agent.drift_down()
            else:
                self.goal_agent.drift_up()

            if self.goal_agent.drift >= 3:

                self.chat(
                    "GOALSETTER:\n"
                    "You appear off-track.\n"
                    "Goal reminder:\n"
                    + self.goal_agent.goal
                )

            q = (
                "Persistent Goal: "
                + self.goal_agent.goal
                + "\nUser Message: "
                + q
            )

        ans = self.society.answer(q)

        self.chat(
            f"TOPAGENT v"
            f"{self.society.top.version}:\n"
            f"{ans}"
        )

        self.like_btn["state"] = "normal"
        self.dislike_btn["state"] = "normal"

        self.prompt.set("")

        self.refresh_goal()

    # --------------------------------------------------------

    def like_last(self):

        self.need = max(
            0,
            self.need - LIKE_DROP
        )

        self.refresh_need()

    def dislike_last(self):

        self.need = min(
            NEED_MAX,
            self.need + DISLIKE_RISE
        )

        self.refresh_need()

        if self.need >= NEED_MAX:
            self.thread_retrain()

    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain
        )
        t.start()

    def retrain(self):

        try:

            self.backend.run()

            self.society.upgrade()

            self.need = 0
            self.refresh_need()

            self.chat(
                "SYSTEM:\n"
                "Automatic retraining complete."
            )

            messagebox.showinfo(
                "Retrained",
                "Automatic retraining complete."
            )

        except Exception as e:

            self.log(
                "ERROR: " + str(e)
            )


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    root = tk.Tk()
    app = GoalMindApp(root)
    root.mainloop()