# goalmindv6.py
# ============================================================
# GoalMind v6
#
# Upgrade over v5:
# ------------------------------------------------------------
# When VSCode is needed:
#   1. Agent first PREPARES Python code
#   2. Saves code as .py file in current working directory
#   3. Launches VSCode pointed at that file
#   4. Executes the .py file
#   5. Captures and returns result
#
# Preserves:
#   ✓ classifier-first routing
#   ✓ like / dislike
#   ✓ need temperature
#   ✓ goal setting
#   ✓ drift reminders
#   ✓ round counter
#   ✓ message bus
#   ✓ internal state
#   ✓ logs
#
# Requires:
#   supermindv11.py
# ============================================================

import os
import re
import json
import time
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

CWD = os.getcwd()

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
        self.progress = min(100, self.progress + n)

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
# QUERY CLASSIFIER
# ============================================================

class QueryClassifier:

    def classify(self, q):

        low = q.lower().strip()

        if any(x in low for x in [
            "python",
            ".py",
            "script",
            "code a",
            "write code",
            "program"
        ]):
            return "coding_task"

        if re.search(r"\d+\s*[\+\-\*/=]", low):
            return "math_task"

        if (
            low.endswith("?")
            or low.startswith("what")
            or low.startswith("who")
            or low.startswith("where")
            or low.startswith("when")
            or low.startswith("how")
        ):
            return "factual_search"

        if any(x in low for x in [
            "hello",
            "hi",
            "thanks",
            "how are you"
        ]):
            return "casual_chat"

        return "general"

# ============================================================
# TOOL LAYER
# ============================================================

class ToolLayer:

    def __init__(self, logger):
        self.log = logger
        self.counter = 0

    # --------------------------------------------------------

    def browse(self, query):

        try:
            url = (
                "https://www.bing.com/search?q="
                + query.replace(" ", "+")
            )

            subprocess.Popen([EDGE_PATH, url])

            self.log("[TOOL] Edge launched")

            return "Opened Edge search."

        except Exception as e:
            return str(e)

    # --------------------------------------------------------
    # NEW v6 FEATURE
    # --------------------------------------------------------

    def build_code_from_query(self, query):

        q = query.lower()

        # simple templates

        if "prime" in q:

            return """
def is_prime(n):
    if n < 2:
        return False
    for i in range(2,int(n**0.5)+1):
        if n % i == 0:
            return False
    return True

for x in range(2,51):
    if is_prime(x):
        print(x)
"""

        if "fibonacci" in q:

            return """
a,b=0,1
for _ in range(15):
    print(a)
    a,b=b,a+b
"""

        if "hello world" in q:

            return """
print("Hello World")
"""

        # default
        return f'''
print("GoalMind generated script")
print("Original request:")
print({repr(query)})
'''

    # --------------------------------------------------------

    def vscode_execute(self, query):

        try:

            self.counter += 1

            fname = f"agent_script_{self.counter}.py"

            path = os.path.join(
                CWD,
                fname
            )

            code = self.build_code_from_query(
                query
            )

            # save .py in cwd
            with open(
                path,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(code)

            self.log(
                f"[TOOL] Saved script: {fname}"
            )

            # launch vscode with file
            subprocess.Popen(
                [VSCODE_PATH, path]
            )

            self.log(
                "[TOOL] VSCode launched"
            )

            # execute script
            p = subprocess.run(
                ["python", path],
                capture_output=True,
                text=True,
                timeout=20
            )

            out = p.stdout.strip()
            err = p.stderr.strip()

            if out:
                return out

            return err if err else "Executed."

        except Exception as e:
            return str(e)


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

    # --------------------------------------------------------

    def answer(self, txt):

        mode = self.clf.classify(txt)

        self.inner.bus(
            "CLASSIFIER ---> SYSTEM"
        )

        self.inner.bus(
            "mode = " + mode
        )

        self.inner.bus("--------------------------------")

        if mode == "coding_task":
            return self.tools.vscode_execute(txt)

        if mode == "factual_search":
            return self.tools.browse(txt)

        return self.inner.answer(txt)

    @property
    def top(self):
        return self.inner.top

    def upgrade(self):
        self.inner.upgrade()

# ============================================================
# GUI
# ============================================================

class App:

    def __init__(self, root):

        self.root = root
        self.root.title("GoalMind v6")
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
            text="GoalMind v6",
            font=("Arial",22,"bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="VSCode prepares + runs scripts automatically",
            font=("Arial",11)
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

        self.chatbox = tk.Text(left,width=58,height=48)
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

    def chat(self, t):
        self.chatbox.insert(tk.END, t + "\n\n")
        self.chatbox.see(tk.END)

    def bus(self, t):
        self.busbox.insert(tk.END, t + "\n")
        self.busbox.see(tk.END)

    def state(self, t):
        self.statebox.delete("1.0", tk.END)
        self.statebox.insert(tk.END, t)

    def log(self, t):
        self.logbox.insert(tk.END, t + "\n")
        self.logbox.see(tk.END)

    def set_round(self, k):
        self.round_label.config(
            text=f"Round {k}/{K_INTERNAL}"
        )

    # --------------------------------------------------------

    def refresh_need(self):

        self.needbar["value"] = self.need

        self.needlabel.config(
            text=f"Need Temperature: {self.need} / 100"
        )

    def refresh_goal(self):

        self.goalbox.delete("1.0", tk.END)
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
        ).pack(padx=10,pady=10)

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