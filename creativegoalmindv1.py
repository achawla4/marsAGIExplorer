# creativegoalmindv1.py
# ============================================================
# CreativeGoalMind v1
#
# Uses goalmindv14.py via import
#
# NEW META-FLOW:
# ------------------------------------------------------------
# User prompt
#   ->
# Tool Planner generates candidate tools
#   ->
# Ask user permission tool-by-tool (Yes / No)
#   ->
# Approved tools become active
#   ->
# Execute through CMD / imported GoalMind subsystems
#   ->
# Return answer / output
#
# Example:
#   "find latest Neptune moon count"
#      asks permission:
#         use Headless Browser? yes/no
#         use CMD shell? yes/no
#
#   "write script to merge csv files"
#      asks:
#         use Python Executor? yes/no
#         use VSCode launch? yes/no
#         use CMD shell? yes/no
#
# Preserves:
# ------------------------------------------------------------
# ✓ GUI
# ✓ Goal setting
# ✓ Like / Dislike
# ✓ Need temperature
# ✓ Logs
# ✓ Uses goalmindv14 ToolLayer / Society
#
# Requires:
#   goalmindv14.py
# ============================================================

import os
import re
import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# ============================================================
# IMPORT FROM GOALMIND V14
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
# TOOL PLANNER
# ============================================================

class ToolPlanner:

    def suggest(self, query):

        low = query.lower()

        tools = []

        # Browser
        if any(x in low for x in [
            "latest",
            "current",
            "how many",
            "who is",
            "what is",
            "search",
            "find"
        ]):
            tools.append("Headless Browser Search")

        # Python execution
        if any(x in low for x in [
            ".py",
            "python",
            "script",
            "program",
            "code"
        ]):
            tools.append("Python Script Executor")

        # CMD
        if any(x in low for x in [
            "run",
            "execute",
            "cmd",
            "directory",
            "files",
            "folder"
        ]):
            tools.append("CMD Shell")

        # VSCode
        if any(x in low for x in [
            ".py",
            "python",
            "script",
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

    def __init__(self, root):

        self.root = root
        self.root.title("CreativeGoalMind v1")
        self.root.geometry("1650x980")

        self.prompt = tk.StringVar()

        self.need = 0

        self.goal = GoalSetter()

        self.toolplanner = ToolPlanner()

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

        self.allowed_tools = []

        self.pending_query = ""

    # ========================================================
    # UI
    # ========================================================

    def build_ui(self):

        tk.Label(
            self.root,
            text="CreativeGoalMind v1",
            font=("Arial",22,"bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="Plan tools first, ask permission, then act",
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
            text="Analyze Request",
            bg="blue",
            fg="white",
            command=self.thread_plan
        ).pack(side="left")

        # ----------------------------------------------------

        self.permission_frame = tk.LabelFrame(
            self.root,
            text="Tool Permissions"
        )

        self.permission_frame.pack(
            fill="x",
            padx=10,
            pady=6
        )

        # ----------------------------------------------------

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
            text="👍 Like",
            bg="green",
            fg="white",
            command=self.like
        ).pack(side="left", padx=10)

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

        # ----------------------------------------------------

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

        self.goalbox = tk.Text(
            right,
            width=58,
            height=12,
            bg="#eef7ff"
        )
        self.goalbox.pack(fill="x")

        self.logbox = tk.Text(
            right,
            width=58,
            height=18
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

    def refresh_goal(self):

        self.goalbox.delete("1.0",tk.END)
        self.goalbox.insert(
            tk.END,
            self.goal.summary()
        )

    # ========================================================
    # TOOL PLANNING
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

        self.chat(
            "SYSTEM:\nSuggested tools generated."
        )

        # clear old widgets
        for w in self.permission_frame.winfo_children():
            w.destroy()

        self.allowed_tools = []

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
    # EXECUTION
    # ========================================================

    def thread_execute(self):
        threading.Thread(
            target=self.execute_with_permissions
        ).start()

    def execute_with_permissions(self):

        self.allowed_tools = []

        for tool, var in self.tool_vars.items():
            if var.get() == 1:
                self.allowed_tools.append(tool)

        self.chat(
            "SYSTEM:\nAllowed tools:\n"
            + ", ".join(self.allowed_tools)
        )

        q = self.pending_query

        # ----------------------------------------------------
        # Route according to permissions
        # ----------------------------------------------------

        if (
            "Headless Browser Search"
            in self.allowed_tools
        ):
            self.bus(
                "USER PERMITTED SEARCH"
            )

        if (
            "CMD Shell"
            in self.allowed_tools
        ):
            self.bus(
                "USER PERMITTED CMD"
            )

        if (
            "Python Script Executor"
            in self.allowed_tools
        ):
            self.bus(
                "USER PERMITTED PYTHON"
            )

        # Use imported GoalMind engine
        ans = self.society.answer(q)

        self.chat(
            f"TOPAGENT v{self.society.top.version}:\n{ans}"
        )

        self.prompt.set("")

    # ========================================================
    # GOAL
    # ========================================================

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