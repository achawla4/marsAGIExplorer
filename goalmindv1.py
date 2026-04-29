# goalmindv1.py
# ============================================================
# GoalMind v1
# Agentic layer built on top of supermindv11.py
#
# Imports what is needed from supermindv11.py
#
# Purpose:
# Add persistent goals + progress tracking + drift detection
# while preserving SuperMind v11 intelligence core.
#
# ------------------------------------------------------------
# Requires:
#   supermindv11.py
#
# Install:
#   pip install transformers torch sentencepiece
# ============================================================

import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# ------------------------------------------------------------
# IMPORTS FROM supermindv11.py
# ------------------------------------------------------------

from supermindv11 import (
    Society,
    BackendTrainer,
    NEED_MAX,
    LIKE_DROP,
    DISLIKE_RISE,
    K_INTERNAL
)

# ------------------------------------------------------------
# GOAL AGENT
# ------------------------------------------------------------

class GoalSetter:

    def __init__(self):

        self.goal = None
        self.progress = 0
        self.deadline = ""
        self.subgoals = []
        self.last_action = ""
        self.drift = 0

    # --------------------------------------------------------

    def has_goal(self):

        return self.goal is not None

    def create_goal(self, txt):

        self.goal = txt
        self.progress = 0
        self.deadline = "Open"
        self.subgoals = []
        self.last_action = ""
        self.drift = 0

    def set_subgoals(self, goals):

        self.subgoals = goals

    def mark_progress(self, delta=5):

        self.progress = min(
            100,
            self.progress + delta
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


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class GoalMindApp:

    def __init__(self, root):

        self.root = root
        self.root.title("GoalMind v1")
        self.root.geometry("1600x980")

        self.prompt = tk.StringVar()

        self.need = 0

        self.last_prompt = ""
        self.last_answer = ""
        self.feedback_rows = []

        self.goal_agent = GoalSetter()

        self.build_ui()

        # Society imported from supermindv11.py
        self.society = Society(
            self.log,
            self.bus,
            self.state,
            self.set_round
        )

        self.backend = BackendTrainer(
            self.log
        )

    # --------------------------------------------------------
    # UI
    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="GoalMind v1",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="Persistent goal agent built on SuperMind v11",
            font=("Arial", 11)
        ).pack()

        # Input row
        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=6)

        tk.Entry(
            top,
            textvariable=self.prompt,
            width=122
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Send",
            bg="blue",
            fg="white",
            width=10,
            command=self.thread_send
        ).pack(side="left", padx=4)

        # Goal buttons
        gbar = tk.Frame(self.root)
        gbar.pack(fill="x")

        tk.Button(
            gbar,
            text="Set Goal",
            bg="purple",
            fg="white",
            command=self.set_goal_popup
        ).pack(side="left", padx=6)

        tk.Button(
            gbar,
            text="Advance +5%",
            bg="green",
            fg="white",
            command=self.advance_goal
        ).pack(side="left", padx=6)

        tk.Button(
            gbar,
            text="Clear Goal",
            bg="gray",
            fg="white",
            command=self.clear_goal
        ).pack(side="left", padx=6)

        # Feedback
        self.like_btn = tk.Button(
            gbar,
            text="👍 Like",
            bg="green",
            fg="white",
            state="disabled",
            command=self.like_last
        )
        self.like_btn.pack(side="left", padx=20)

        self.dislike_btn = tk.Button(
            gbar,
            text="👎 Dislike",
            bg="red",
            fg="white",
            state="disabled",
            command=self.dislike_last
        )
        self.dislike_btn.pack(side="left", padx=4)

        # Round label
        self.round_label = tk.Label(
            gbar,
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

        # Main body
        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)

        left = tk.Frame(body)
        left.pack(side="left", fill="both", expand=True)

        mid = tk.Frame(body)
        mid.pack(side="left", fill="both", expand=True)

        right = tk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        # Conversation
        tk.Label(left, text="Conversation").pack()

        self.chatbox = tk.Text(
            left,
            width=58,
            height=48
        )
        self.chatbox.pack(fill="both", expand=True)

        # Message bus
        tk.Label(mid, text="Message Bus").pack()

        self.busbox = tk.Text(
            mid,
            width=56,
            height=48,
            bg="black",
            fg="lime",
            font=("Consolas", 10)
        )
        self.busbox.pack(fill="both", expand=True)

        # Goal state
        tk.Label(right, text="Goal State").pack()

        self.goalbox = tk.Text(
            right,
            width=58,
            height=16,
            bg="#f0f8ff"
        )
        self.goalbox.pack(fill="x")

        tk.Label(right, text="Internal State").pack()

        self.statebox = tk.Text(
            right,
            width=58,
            height=18,
            bg="#f4f4f4"
        )
        self.statebox.pack(fill="x")

        tk.Label(right, text="Logs").pack()

        self.logbox = tk.Text(
            right,
            width=58,
            height=12
        )
        self.logbox.pack(fill="both", expand=True)

    # --------------------------------------------------------
    # Helpers
    # --------------------------------------------------------

    def refresh_goal(self):

        self.goalbox.delete(
            "1.0",
            tk.END
        )

        self.goalbox.insert(
            tk.END,
            self.goal_agent.summary()
        )

        self.root.update()

    def refresh_need(self):

        self.needbar["value"] = self.need

        self.needlabel.config(
            text=f"Need Temperature: "
                 f"{self.need} / 100"
        )

        self.root.update()

    def set_round(self, k):

        self.round_label.config(
            text=f"Round: {k} / {K_INTERNAL}"
        )

        self.root.update()

    # --------------------------------------------------------

    def chat(self, txt):

        self.chatbox.insert(
            tk.END,
            txt + "\n\n"
        )

        self.chatbox.see(tk.END)
        self.root.update()

    def bus(self, txt):

        self.busbox.insert(
            tk.END,
            txt + "\n"
        )

        self.busbox.see(tk.END)
        self.root.update()

    def state(self, txt):

        self.statebox.delete(
            "1.0",
            tk.END
        )

        self.statebox.insert(
            tk.END,
            txt
        )

        self.root.update()

    def log(self, txt):

        self.logbox.insert(
            tk.END,
            txt + "\n"
        )

        self.logbox.see(tk.END)
        self.root.update()

    # --------------------------------------------------------
    # Goal actions
    # --------------------------------------------------------

    def set_goal_popup(self):

        win = tk.Toplevel(self.root)
        win.title("Set Goal")
        win.geometry("500x140")

        tk.Label(
            win,
            text="Enter persistent goal:"
        ).pack(pady=8)

        goal_var = tk.StringVar()

        tk.Entry(
            win,
            textvariable=goal_var,
            width=60
        ).pack()

        def save():

            g = goal_var.get().strip()

            if g:
                self.goal_agent.create_goal(g)
                self.goal_agent.set_subgoals(
                    [
                        "Start",
                        "Progress",
                        "Complete"
                    ]
                )
                self.refresh_goal()

            win.destroy()

        tk.Button(
            win,
            text="Save",
            command=save
        ).pack(pady=10)

    def advance_goal(self):

        self.goal_agent.mark_progress(5)
        self.goal_agent.drift_down()
        self.refresh_goal()

    def clear_goal(self):

        self.goal_agent = GoalSetter()
        self.refresh_goal()

    # --------------------------------------------------------
    # Send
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

        # Drift detection
        if self.goal_agent.has_goal():

            goal_words = (
                self.goal_agent.goal.lower().split()
            )

            low = q.lower()

            match = any(
                w in low
                for w in goal_words
            )

            if not match:
                self.goal_agent.drift_up()

            else:
                self.goal_agent.drift_down()

            # Nudge if drift high
            if self.goal_agent.drift >= 3:

                self.chat(
                    "GOALSETTER:\n"
                    "You appear off-track.\n"
                    "Reminder goal:\n"
                    + self.goal_agent.goal
                )

        # Prefix goal context
        if self.goal_agent.has_goal():

            q2 = (
                "Persistent Goal: "
                + self.goal_agent.goal
                + "\nUser message: "
                + q
            )

        else:
            q2 = q

        ans = self.society.answer(q2)

        self.last_answer = ans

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
    # Feedback
    # --------------------------------------------------------

    def like_last(self):

        self.need = max(
            0,
            self.need - LIKE_DROP
        )

        self.refresh_need()

        self.log(
            "User liked response."
        )

    def dislike_last(self):

        self.need = min(
            NEED_MAX,
            self.need + DISLIKE_RISE
        )

        self.refresh_need()

        self.log(
            "User disliked response."
        )

        if self.need >= NEED_MAX:
            self.thread_retrain()

    # --------------------------------------------------------
    # Retrain
    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain
        )
        t.start()

    def retrain(self):

        try:

            self.log(
                "Need threshold reached."
            )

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


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()
    app = GoalMindApp(root)
    root.mainloop()