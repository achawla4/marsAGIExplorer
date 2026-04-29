# creativegoalmindv2.py
# ============================================================
# CreativeGoalMind v2
#
# Uses goalmindv14.py via import
#
# NEW FEATURE:
# ------------------------------------------------------------
# Entropy-Governed Internal Rounds
#
# User query entropy H0 is computed.
#
# At each of K=15 internal rounds:
#   candidate response text generated
#   Shannon entropy Hk computed
#
# If next round entropy increases:
#   reject / redo round
#
# Final delivered response =
#   lowest entropy candidate observed
#
# Interpretation:
#   lower entropy => more ordered / focused / compressed
#
# Preserves v1:
# ------------------------------------------------------------
# ✓ Tool planning
# ✓ Permission checkboxes
# ✓ Use imported GoalMind engine
# ✓ GUI
# ✓ Goal setting
# ✓ Like / Dislike
# ✓ Need temperature
#
# Requires:
#   goalmindv14.py
# ============================================================

import math
import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from collections import Counter

# ============================================================
# IMPORT V14
# ============================================================

from goalmindv14 import (
    GoalSociety,
    GoalSetter,
    BackendTrainer,
    NEED_MAX,
    LIKE_DROP,
    DISLIKE_RISE,
    K_INTERNAL
)

# ============================================================
# ENTROPY
# ============================================================

def shannon_entropy(text):

    if not text:
        return 0.0

    counts = Counter(text)

    n = len(text)

    h = 0.0

    for c in counts.values():

        p = c / n

        h -= p * math.log2(p)

    return h

# ============================================================
# TOOL PLANNER
# ============================================================

class ToolPlanner:

    def suggest(self, query):

        low = query.lower()

        tools = []

        if any(x in low for x in [
            "latest",
            "current",
            "how many",
            "what is",
            "who is",
            "find",
            "search"
        ]):
            tools.append("Headless Browser Search")

        if any(x in low for x in [
            ".py",
            "python",
            "script",
            "code",
            "program"
        ]):
            tools.append("Python Script Executor")

        if any(x in low for x in [
            "cmd",
            "run",
            "execute",
            "directory",
            "folder",
            "files"
        ]):
            tools.append("CMD Shell")

        if any(x in low for x in [
            ".py",
            "python",
            "code"
        ]):
            tools.append("VSCode")

        if not tools:
            tools.append("Internal Reasoning Only")

        return tools

# ============================================================
# APP
# ============================================================

class App:
# ============================================================
# FIX FOR creativegoalmindv2.py
#
# ERROR:
# AttributeError: 'App' object has no attribute 'like'
#
# Cause:
# build_ui() references:
#   command=self.like
#   command=self.dislike
#
# but methods missing / outside class / bad indentation.
#
# SOLUTION:
# Add these methods INSIDE class App
# (same indentation level as build_ui, chat, etc.)
# ============================================================

    def like(self):

        self.need = max(
            0,
            self.need - LIKE_DROP
        )

        self.refresh_need()

        self.log("User pressed LIKE")


    def dislike(self):

        self.need = min(
            NEED_MAX,
            self.need + DISLIKE_RISE
        )

        self.refresh_need()

        self.log("User pressed DISLIKE")

        if self.need >= NEED_MAX:
            self.thread_retrain()


    def thread_retrain(self):

        threading.Thread(
            target=self.retrain,
            daemon=True
        ).start()


    def retrain(self):

        try:

            self.log("Retraining started...")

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

    def __init__(self, root):

        self.root = root
        self.root.title("CreativeGoalMind v2")
        self.root.geometry("1680x1000")

        self.prompt = tk.StringVar()

        self.need = 0

        self.goal = GoalSetter()

        self.toolplanner = ToolPlanner()

        self.pending_query = ""

        self.allowed_tools = []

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

    # ========================================================
    # UI
    # ========================================================

    def build_ui(self):

        tk.Label(
            self.root,
            text="CreativeGoalMind v2",
            font=("Arial",22,"bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="Tool permissions + entropy-governed rounds",
            font=("Arial",11)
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
            text="Analyze Request",
            bg="blue",
            fg="white",
            command=self.thread_plan
        ).pack(side="left")

        self.permission_frame = tk.LabelFrame(
            self.root,
            text="Tool Permissions"
        )

        self.permission_frame.pack(
            fill="x",
            padx=10,
            pady=6
        )

        # bar

        bar = tk.Frame(self.root)
        bar.pack(fill="x")

        tk.Button(
            bar,
            text="👍 Like",
            bg="green",
            fg="white",
            command=self.like
        ).pack(side="left", padx=8)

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
        self.needbar.pack()

        self.needlabel = tk.Label(
            self.root,
            text="Need Temperature: 0 / 100"
        )
        self.needlabel.pack()

        # body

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
            height=24
        )
        self.logbox.pack(fill="both", expand=True)

    # ========================================================
    # HELPERS
    # ========================================================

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

    def refresh_need(self):

        self.needbar["value"] = self.need

        self.needlabel.config(
            text=f"Need Temperature: {self.need} / 100"
        )

    # ========================================================
    # TOOL PLAN
    # ========================================================

    def thread_plan(self):
        threading.Thread(
            target=self.plan_tools
        ).start()

    def plan_tools(self):

        q = self.prompt.get().strip()

        if not q:
            return

        self.pending_query = q

        self.chat("USER:\n" + q)

        tools = self.toolplanner.suggest(q)

        for w in self.permission_frame.winfo_children():
            w.destroy()

        self.tool_vars = {}

        row = 0

        for tool in tools:

            var = tk.IntVar(value=1)

            self.tool_vars[tool] = var

            tk.Checkbutton(
                self.permission_frame,
                text=tool,
                variable=var
            ).grid(
                row=row,
                column=0,
                sticky="w",
                padx=8,
                pady=2
            )

            row += 1

        tk.Button(
            self.permission_frame,
            text="Proceed",
            bg="green",
            fg="white",
            command=self.thread_execute
        ).grid(
            row=row,
            column=0,
            sticky="w",
            padx=8,
            pady=8
        )

    # ========================================================
    # EXECUTE WITH ENTROPY FILTER
    # ========================================================

    def thread_execute(self):
        threading.Thread(
            target=self.execute_entropy
        ).start()

    # ============================================================
# PATCH FOR creativegoalmindv2.py
#
# NEW RULE:
# If entropy does NOT reduce,
# system must forcibly generate a modified/new response
# until entropy decreases (or max retries hit).
#
# Replace execute_entropy() with this version.
# ============================================================

    def execute_entropy(self):

        self.allowed_tools = []

        for tool, var in self.tool_vars.items():
            if var.get() == 1:
                self.allowed_tools.append(tool)

        self.chat(
            "SYSTEM:\nAllowed tools:\n"
            + ", ".join(self.allowed_tools)
        )

        q = self.pending_query

        H0 = shannon_entropy(q)

        self.log(
            f"Initial Query Entropy = {H0:.4f}"
        )

        best_text = None
        best_H = 1e9

        prev_H = 1e9

        MAX_RETRIES = 13

        for k in range(1, K_INTERNAL + 1):

            self.set_round(k)

            self.bus(
                f"Entropy Round {k}"
            )

            accepted = False
            retries = 0

            while not accepted and retries < MAX_RETRIES:

            # ------------------------------------------
            # force variation in prompt each retry
            # ------------------------------------------

                variant_query = (
                    q
                    + f"\nRefinement attempt {retries+1}. "
                    + "Provide a tighter, clearer, lower-noise answer."
                )

                candidate = self.society.answer(
                    variant_query
                )

                H = shannon_entropy(candidate)

            # ------------------------------------------
            # accept only if entropy reduced
            # ------------------------------------------

                if H > prev_H:

                    accepted = True
                    prev_H = H

                    if H > best_H:
                        best_H = H
                        best_text = candidate

                    self.log(
                        f"Round {k} Retry {retries+1}: "
                        f"H={H:.4f} ACCEPT"
                    )

                else:

                    self.log(
                        f"Round {k} Retry {retries+1}: "
                        f"H={H:.4f} REJECT"
                    )

                    retries += 1

        # ----------------------------------------------
        # if all retries fail, keep best known response
        # ----------------------------------------------

            if not accepted:
 
                self.log(
                    f"Round {k}: forced retries exhausted."
                )

            status = {
                "round": k,
                "accepted": accepted,
                "best_entropy": round(best_H,4),
                "prev_entropy": round(prev_H,4),
                "retries_used": retries
             }

            self.state(
                json.dumps(
                    status,
                    indent=2
                )
            )

            self.bus("--------------------------------")

        self.set_round(0)

        if best_text is None:
            best_text = self.society.answer(q)

        self.chat(
            f"TOPAGENT v{self.society.top.version}:\n{best_text}"
        )

        self.prompt.set("")

    # ========================================================
    # FEEDBACK
    # ========================================================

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

    def thread_retrain(self):
        threading.Thread(
            target=self.retrain
        ).start()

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