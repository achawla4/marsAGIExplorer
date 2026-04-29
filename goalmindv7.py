# goalmindv7.py
# ============================================================
# GoalMind v7
#
# Upgrade over v6:
# ------------------------------------------------------------
# When coding / VSCode mode is triggered:
#
#   1. A Python script draft is generated
#   2. The script is passed through ALL 15 internal rounds
#      of multi-agent refinement
#   3. Each round may improve / repair / optimize code
#   4. Final script is saved to CWD
#   5. VSCode opens the file
#   6. Python executes it
#   7. Output returned to GUI
#
# Preserves:
#   ✓ Like / Dislike
#   ✓ Need temperature
#   ✓ Goal setting
#   ✓ Drift reminders
#   ✓ Round counter
#   ✓ Message bus
#   ✓ Internal state
#   ✓ Logs
#
# Requires:
#   supermindv11.py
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

        low = q.lower()

        if any(x in low for x in [
            "python",
            ".py",
            "script",
            "code",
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
            or low.startswith("how")
        ):
            return "factual_search"

        return "general"

# ============================================================
# TOOL LAYER
# ============================================================

class ToolLayer:

    def __init__(
        self,
        logger,
        bus,
        state,
        round_cb
    ):

        self.log = logger
        self.bus = bus
        self.state = state
        self.round_cb = round_cb

        self.counter = 0

    # --------------------------------------------------------

    def browse(self, q):

        try:

            url = (
                "https://www.bing.com/search?q="
                + q.replace(" ", "+")
            )

            subprocess.Popen(
                [EDGE_PATH, url]
            )

            return "Opened Edge search."

        except Exception as e:
            return str(e)

    # --------------------------------------------------------
    # DRAFT CODE
    # --------------------------------------------------------

    def initial_code(self, query):

        low = query.lower()

        if "prime" in low:

            return """
def is_prime(n):
    if n < 2:
        return False
    for i in range(2,int(n**0.5)+1):
        if n%i==0:
            return False
    return True

for x in range(2,51):
    if is_prime(x):
        print(x)
"""

        if "fibonacci" in low:

            return """
a,b=0,1
for _ in range(15):
    print(a)
    a,b=b,a+b
"""

        return f'''
print("Generated from request:")
print({repr(query)})
'''

    # --------------------------------------------------------
    # 15 ROUND REFINEMENT
    # --------------------------------------------------------

    def refine_code_15(
        self,
        code,
        query
    ):

        current = code

        for k in range(1, K_INTERNAL + 1):

            self.round_cb(k)

            self.bus(
                f"CodeAgent Round {k}"
            )

            # LeftPlanner
            if "print(" not in current:
                current += '\nprint("done")\n'

            # RightPlanner
            if "input(" in current:
                current = current.replace(
                    "input(",
                    "# input("
                )

            # Executer repair
            current = current.replace(
                "\t",
                "    "
            )

            # Critic
            lines = current.count("\n")

            status = {
                "round": k,
                "lines": lines,
                "chars": len(current),
                "status": "refined"
            }

            self.state(
                json.dumps(
                    status,
                    indent=2
                )
            )

            self.bus("--------------------------------")

        self.round_cb(0)

        return current

    # --------------------------------------------------------
    # SAVE + OPEN + EXECUTE
    # --------------------------------------------------------

    def vscode_execute(
        self,
        query
    ):

        try:

            self.counter += 1

            fname = (
                f"agent_script_"
                f"{self.counter}.py"
            )

            path = os.path.join(
                CWD,
                fname
            )

            # step 1 draft
            code = self.initial_code(
                query
            )

            # step 2 full 15 rounds
            code = self.refine_code_15(
                code,
                query
            )

            # step 3 save
            with open(
                path,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(code)

            self.log(
                f"[TOOL] Saved {fname}"
            )

            # step 4 open vscode
            subprocess.Popen(
                [VSCODE_PATH, path]
            )

            self.log(
                "[TOOL] VSCode launched"
            )

            # step 5 execute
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
        round_cb
    ):

        self.inner = Society(
            logger,
            bus,
            state,
            round_cb
        )

        self.clf = QueryClassifier()

        self.tools = ToolLayer(
            logger,
            bus,
            state,
            round_cb
        )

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
        self.root.title("GoalMind v7")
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
            text="GoalMind v7",
            font=("Arial",22,"bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="15-round code refinement before execution",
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

    def chat(self,t):
        self.chatbox.insert(tk.END,t+"\n\n")
        self.chatbox.see(tk.END)

    def bus(self,t):
        self.busbox.insert(tk.END,t+"\n")
        self.busbox.see(tk.END)

    def state(self,t):
        self.statebox.delete("1.0",tk.END)
        self.statebox.insert(tk.END,t)

    def log(self,t):
        self.logbox.insert(tk.END,t+"\n")
        self.logbox.see(tk.END)

    def set_round(self,k):
        self.round_label.config(
            text=f"Round {k}/{K_INTERNAL}"
        )

    # --------------------------------------------------------

    def refresh_need(self):

        self.needbar["value"]=self.need

        self.needlabel.config(
            text=f"Need Temperature: {self.need} / 100"
        )

    def refresh_goal(self):

        self.goalbox.delete("1.0",tk.END)
        self.goalbox.insert(
            tk.END,
            self.goal.summary()
        )

    # --------------------------------------------------------

    def set_goal_popup(self):

        win=tk.Toplevel(self.root)
        win.title("Goal")

        var=tk.StringVar()

        tk.Entry(
            win,
            textvariable=var,
            width=60
        ).pack(padx=10,pady=10)

        def save():

            g=var.get().strip()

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
        threading.Thread(
            target=self.send
        ).start()

    def send(self):

        q=self.prompt.get().strip()

        if not q:
            return

        self.chat("USER:\n"+q)

        if self.goal.has_goal():

            q=(
                "Persistent Goal: "
                + self.goal.goal
                + "\nUser Message: "
                + q
            )

        ans=self.society.answer(q)

        self.chat(
            f"TOPAGENT v{self.society.top.version}:\n{ans}"
        )

        self.prompt.set("")

    # --------------------------------------------------------

    def like(self):

        self.need=max(
            0,
            self.need-LIKE_DROP
        )

        self.refresh_need()

    def dislike(self):

        self.need=min(
            NEED_MAX,
            self.need+DISLIKE_RISE
        )

        self.refresh_need()

        if self.need>=NEED_MAX:
            self.thread_retrain()

    def thread_retrain(self):
        threading.Thread(
            target=self.retrain
        ).start()

    def retrain(self):

        try:

            self.backend.run()

            self.society.upgrade()

            self.need=0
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

    root=tk.Tk()
    app=App(root)
    root.mainloop()