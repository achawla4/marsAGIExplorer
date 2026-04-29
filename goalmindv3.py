# goalmindv3.py
# ============================================================
# GoalMind v3
# Multi-agent goal system with Tool Access
#
# Adds:
#   - Non-TopAgent agents can use:
#       • VSCode (script execution)
#       • Microsoft Edge (web browsing)
#
# TopAgent remains user-facing only.
#
# Imports from:
#   supermindv11.py
#
# ============================================================

import os
import re
import json
import time
import queue
import shlex
import threading
import subprocess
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
# TOOL LAYER
# ============================================================

class ToolAccess:
    """
    Available ONLY to agents other than TopAgent.
    """

    def __init__(self, logger):
        self.log = logger

    # --------------------------------------------------------

    def browse(self, query):

        try:
            url = "https://www.bing.com/search?q=" + query.replace(" ", "+")
            subprocess.Popen([EDGE_PATH, url])
            self.log(f"[TOOL] Edge opened: {query}")
            return f"Opened Edge search: {query}"

        except Exception as e:
            self.log(f"[TOOL ERROR] Edge: {e}")
            return f"Edge failed: {e}"

    # --------------------------------------------------------

    def run_python(self, code_text):

        try:
            script_path = os.path.join(
                WORK_DIR,
                "agent_script.py"
            )

            with open(
                script_path,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(code_text)

            result = subprocess.run(
                ["python", script_path],
                capture_output=True,
                text=True,
                timeout=20
            )

            output = result.stdout.strip()
            err = result.stderr.strip()

            if err:
                self.log("[TOOL] Python stderr captured")

            return (
                output
                if output else err
            )

        except Exception as e:
            self.log(f"[TOOL ERROR] Python: {e}")
            return str(e)

    # --------------------------------------------------------

    def open_vscode(self, file_text):

        try:
            path = os.path.join(
                WORK_DIR,
                "agent_notes.py"
            )

            with open(
                path,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(file_text)

            subprocess.Popen([VSCODE_PATH, path])

            self.log("[TOOL] VSCode opened")

            return "Opened in VSCode."

        except Exception as e:
            self.log(f"[TOOL ERROR] VSCode: {e}")
            return str(e)


# ============================================================
# GOAL AGENT
# ============================================================

class GoalSetter:

    def __init__(self):

        self.goal = None
        self.progress = 0
        self.drift = 0

    def set_goal(self, g):

        self.goal = g
        self.progress = 0
        self.drift = 0

    def clear(self):

        self.__init__()

    def advance(self, n=5):

        self.progress = min(
            100,
            self.progress + n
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
# TOOL ENABLED SOCIETY
# ============================================================

class GoalSociety:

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

        self.inner = Society(
            logger,
            bus,
            state,
            round_cb
        )

        self.tools = ToolAccess(logger)

    # --------------------------------------------------------
    # AGENT TOOL ROUTER
    # --------------------------------------------------------

    def maybe_use_tools(
        self,
        txt,
        mode
    ):

        low = txt.lower()

        # RightPlanner / Executer can browse
        if "latest" in low or "news" in low:
            return self.tools.browse(txt)

        # Executer can run code
        if "python:" in low:

            code = txt.split("python:", 1)[1]
            return self.tools.run_python(code)

        # Planner can open vscode
        if "script" in low or ".py" in low:
            return self.tools.open_vscode(
                "# agent workspace\n"
            )

        return None

    # --------------------------------------------------------

    def answer(self, txt):

        p1 = self.inner.top.dispatch(txt)
        self.inner.show_packet(p1)

        p2 = self.inner.left.run(p1)
        self.inner.show_packet(p2)

        state = p2["payload"]

        final_state = None

        for k in range(1, K_INTERNAL + 1):

            self.round_cb(k)

            p3 = self.inner.right.run(
                {
                    "sender": "Loop",
                    "target": "RightPlanner",
                    "kind": "plan",
                    "payload": state
                }
            )

            self.inner.show_packet(p3)

            # --------------------------------------------
            # TOOL ACCESS HERE
            # --------------------------------------------

            tool_result = self.maybe_use_tools(
                txt,
                p3["payload"]["mode"]
            )

            if tool_result:

                p4 = {
                    "sender": "Executer",
                    "target": "MemoryCritic",
                    "kind": "result",
                    "payload": {
                        "mode":
                            p3["payload"]["mode"],
                        "result":
                            tool_result
                    }
                }

            else:
                p4 = self.inner.execu.run(p3)

            self.inner.show_packet(p4)

            p5 = self.inner.critic.run(p4)
            self.inner.show_packet(p5)

            final_state = {
                "round": k,
                "mode":
                    p3["payload"]["mode"],
                "user_text":
                    txt,
                "plan":
                    p3["payload"]["plan"],
                "result":
                    p4["payload"]["result"],
                "review":
                    p5["payload"]
            }

            self.state(
                json.dumps(
                    final_state,
                    indent=2
                )
            )

        self.round_cb(0)

        result = final_state["result"]

        if result.strip():
            return result

        return "No result."

    # --------------------------------------------------------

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
        self.root.title("GoalMind v3")
        self.root.geometry("1600x980")

        self.prompt = tk.StringVar()

        self.need = 0
        self.last_prompt = ""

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
            text="GoalMind v3",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="Agents (except TopAgent) can use Edge + VSCode",
            font=("Arial", 11)
        ).pack()

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=6)

        tk.Entry(
            top,
            textvariable=self.prompt,
            width=120
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Send",
            bg="blue",
            fg="white",
            command=self.thread_send
        ).pack(side="left")

        tk.Button(
            top,
            text="Set Goal",
            bg="purple",
            fg="white",
            command=self.set_goal_popup
        ).pack(side="left", padx=8)

        # Round label
        self.round_label = tk.Label(
            top,
            text=f"Round 0/{K_INTERNAL}"
        )
        self.round_label.pack(side="right")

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
                self.goal.set_goal(g)
                self.goalbox.delete(
                    "1.0",
                    tk.END
                )
                self.goalbox.insert(
                    tk.END,
                    self.goal.summary()
                )

            win.destroy()

        tk.Button(
            win,
            text="Save",
            command=save
        ).pack(pady=8)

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

        if self.goal.goal:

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


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    root = tk.Tk()
    app = App(root)
    root.mainloop()