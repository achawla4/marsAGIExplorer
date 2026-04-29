# goalmindv5.py
# ============================================================
# GoalMind v5
#
# Upgrades over v3/v4:
# ------------------------------------------------------------
# ✓ DOES NOT rely on FACT_WORDS keyword lists
# ✓ First runs query classification
# ✓ Routes by intent:
#       factual_search
#       followup_reference
#       casual_chat
#       coding_task
#       browsing_task
#       math_task
#       creative_task
#       goal_management
#
# ✓ Preserves:
#   Like / Dislike
#   NEED temperature
#   Goal setting
#   Drift reminders
#   Round counter
#   Message bus
#   Internal state
#   Logs
#
# ✓ Agents other than TopAgent can use:
#   - Microsoft Edge
#   - VSCode
#   - Python execution
#
# Imports from supermindv11.py
# ============================================================

import os
import re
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

WORK_DIR = os.path.abspath("gmv5_workspace")
os.makedirs(WORK_DIR, exist_ok=True)

# ============================================================
# GOAL AGENT
# ============================================================

class GoalSetter:

    def __init__(self):

        self.goal = None
        self.progress = 0
        self.drift = 0

    def create_goal(self, g):

        self.goal = g
        self.progress = 0
        self.drift = 0

    def clear(self):
        self.__init__()

    def has_goal(self):
        return self.goal is not None

    def advance(self, n=5):

        self.progress = min(
            100,
            self.progress + n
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
                "drift": self.drift
            },
            indent=2
        )


# ============================================================
# TOOLS
# ============================================================

class ToolLayer:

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

            return (
                "Opened Microsoft Edge "
                "search for: " + query
            )

        except Exception as e:
            return str(e)

    def vscode(self):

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
                f.write("# GoalMind workspace\n")

            subprocess.Popen(
                [VSCODE_PATH, path]
            )

            self.log("[TOOL] VSCode launched")

            return "Opened VSCode."

        except Exception as e:
            return str(e)

    def python_run(self, code):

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

            if p.stdout.strip():
                return p.stdout.strip()

            return p.stderr.strip()

        except Exception as e:
            return str(e)


# ============================================================
# QUERY CLASSIFIER
# ============================================================

class QueryClassifier:

    def classify(
        self,
        query,
        history=None
    ):

        q = query.lower().strip()

        # Follow-up reference
        if len(q.split()) <= 5 and any(
            x in q for x in [
                "their",
                "those",
                "them",
                "it",
                "they"
            ]
        ):
            return "followup_reference"

        # Coding task
        if any(
            x in q for x in [
                "python",
                ".py",
                "script",
                "code"
            ]
        ):
            return "coding_task"

        # Math
        if re.search(
            r"[\d]+\s*[\+\-\*/=]",
            q
        ):
            return "math_task"

        # Creative
        if any(
            x in q for x in [
                "poem",
                "story",
                "lyrics",
                "write a song"
            ]
        ):
            return "creative_task"

        # Casual
        if any(
            x in q for x in [
                "hello",
                "hi",
                "how are you",
                "thanks",
                "good morning"
            ]
        ):
            return "casual_chat"

        # Goal management
        if any(
            x in q for x in [
                "my goal",
                "progress",
                "remind me",
                "track this"
            ]
        ):
            return "goal_management"

        # Question-form factual likely
        if (
            q.endswith("?")
            or q.startswith("what")
            or q.startswith("who")
            or q.startswith("when")
            or q.startswith("where")
            or q.startswith("how many")
            or q.startswith("why")
        ):
            return "factual_search"

        # default
        return "general"


# ============================================================
# SOCIETY WRAPPER
# ============================================================

class GoalSociety:

    def __init__(
        self,
        logger,
        bus,
        state,
        rounds_cb
    ):

        self.inner = Society(
            logger,
            bus,
            state,
            rounds_cb
        )

        self.tools = ToolLayer(
            logger
        )

        self.clf = QueryClassifier()

        self.last_topic = ""

    # --------------------------------------------------------

    def answer(self, txt):

        mode = self.clf.classify(
            txt
        )

        self.inner.bus(
            "CLASSIFIER ---> SYSTEM"
        )

        self.inner.bus(
            "mode = " + mode
        )

        self.inner.bus("--------------------------------")

        # ----------------------------------------------------
        # Route by classification
        # ----------------------------------------------------

        if mode == "factual_search":

            self.last_topic = txt
            return self.tools.browse(txt)

        if mode == "followup_reference":

            if self.last_topic:
                q = self.last_topic + " " + txt
                return self.tools.browse(q)

        if mode == "coding_task":

            if "python:" in txt.lower():

                code = txt.split(
                    "python:",
                    1
                )[1]

                return self.tools.python_run(code)

            return self.tools.vscode()

        if mode == "math_task":
            return self.inner.answer(txt)

        if mode == "casual_chat":
            return self.inner.answer(txt)

        if mode == "creative_task":
            return self.inner.answer(txt)

        if mode == "goal_management":
            return self.inner.answer(txt)

        return self.inner.answer(txt)

    @property
    def top(self):
        return self.inner.top

    def upgrade(self):
        self.inner.upgrade()


# ============================================================
# APP
# ============================================================

class App:

    def __init__(self, root):

        self.root = root
        self.root.title("GoalMind v5")
        self.root.geometry("1600x980")

        self.prompt = tk.StringVar()

        self.need = 0

        self.goal = GoalSetter()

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
            text="GoalMind v5",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="Classifier-first routing system",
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
        ).pack(side="left")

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

        tk.Button(
            bar,
            text="👍 Like",
            bg="green",
            fg="white",
            command=self.like
        ).pack(side="left", padx=20)

        tk.Button(
            bar,
            text="👎 Dislike",
            bg="red",
            fg="white",
            command=self.dislike
        ).pack(side="left", padx=4)

        self.round_label = tk.Label(
            bar,
            text=f"Round 0/{K_INTERNAL}"
        )
        self.round_label.pack(side="right", padx=20)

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
            height=14,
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
            height=14
        )
        self.logbox.pack(fill="both", expand=True)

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

    def set_round(self, k):

        self.round_label.config(
            text=f"Round {k}/{K_INTERNAL}"
        )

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
            self.goal.summary()
        )

    # --------------------------------------------------------

    def set_goal_popup(self):

        win = tk.Toplevel(self.root)
        win.title("Goal")

        var = tk.StringVar()

        tk.Entry(
            win,
            textvariable=var,
            width=60
        ).pack(padx=10, pady=10)

        def save():

            g = var.get().strip()

            if g:
                self.goal.create_goal(g)
                self.refresh_goal()

            win.destroy()

        tk.Button(
            win,
            text="Save",
            command=save
        ).pack(pady=8)

    def advance_goal(self):

        self.goal.advance(5)
        self.refresh_goal()

    def clear_goal(self):

        self.goal.clear()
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

        self.chat("USER:\n" + q)

        if self.goal.has_goal():

            q = (
                "Persistent Goal: "
                + self.goal.goal
                + "\nUser Message: "
                + q
            )

        ans = self.society.answer(q)

        self.chat(
            f"TOPAGENT v"
            f"{self.society.top.version}:\n"
            f"{ans}"
        )

        self.prompt.set("")

    # --------------------------------------------------------

    def like(self):

        self.need = max(
            0,
            self.need - LIKE_DROP
        )

        self.refresh_need()

    def dislike(self):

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
                "SYSTEM:\nAutomatic retraining complete."
            )

            messagebox.showinfo(
                "Retrained",
                "Automatic retraining complete."
            )

        except Exception as e:

            self.log(str(e))


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    root = tk.Tk()
    app = App(root)
    root.mainloop()