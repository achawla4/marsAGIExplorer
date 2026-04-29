# goalmindv2.py
# ============================================================
# GoalMind v2
# Fixes TopAgent echo bug + adds stronger final composition
# Imports from supermindv11.py
#
# Purpose:
# Persistent goals + progress + drift + deterministic compose
#
# Requires:
#   supermindv11.py
# ============================================================

import json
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

# ------------------------------------------------------------
# GOAL AGENT
# ------------------------------------------------------------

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

    def clear(self):

        self.__init__()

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
# BETTER SOCIETY WRAPPER
# ------------------------------------------------------------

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

    # --------------------------------------------------------
    # Key Fix:
    # deterministic finalization
    # --------------------------------------------------------

    def answer(self, txt):

        # Run internal v11 pipeline manually
        p1 = self.inner.top.dispatch(txt)
        self.inner.show_packet(p1)

        p2 = self.inner.left.run(p1)
        self.inner.show_packet(p2)

        state = p2["payload"]

        for k in range(1, K_INTERNAL + 1):

            self.inner.rounds_cb(k)

            p3 = self.inner.right.run(
                {
                    "sender": "Loop",
                    "target": "RightPlanner",
                    "kind": "plan",
                    "payload": state
                }
            )
            self.inner.show_packet(p3)

            p4 = self.inner.execu.run(p3)
            self.inner.show_packet(p4)

            p5 = self.inner.critic.run(p4)
            self.inner.show_packet(p5)

            state = {
                "round": k,
                "mode":
                    p3["payload"]["mode"],

                "user_text":
                    p3["payload"]["user_text"],

                "plan":
                    p3["payload"]["plan"],

                "result":
                    p4["payload"]["result"],

                "review":
                    p5["payload"]
            }

            self.inner.thought(
                json.dumps(
                    state,
                    indent=2
                )
            )

            if (
                p5["payload"]["approved"]
                and k >= 13
            ):
                break

        self.inner.rounds_cb(0)

        # ----------------------------------------------------
        # FIXED COMPOSE LAYER
        # ----------------------------------------------------

        result = str(
            state["result"]
        ).strip()

        approved = state["review"].get(
            "approved",
            False
        )

        # Prefer worker result directly
        if approved and result:

            # beautify yes/no
            low = result.lower()

            if low == "yes":
                return "Yes."

            if low == "no":
                return "No."

            return result

        # fallback synthesis only if needed
        return self.inner.top.compose(
            txt,
            p2["payload"],
            {"rounds": state["round"]},
            {"result": result},
            state["review"]
        )

    # --------------------------------------------------------

    @property
    def top(self):
        return self.inner.top

    def upgrade(self):
        self.inner.upgrade()


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class GoalMindApp:

    def __init__(self, root):

        self.root = root
        self.root.title("GoalMind v2")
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
            text="GoalMind v2",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="Goal agent + fixed TopAgent compose layer",
            font=("Arial", 11)
        ).pack()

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
            command=self.thread_send
        ).pack(side="left", padx=4)

        # Goal bar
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

        self.round_label = tk.Label(
            gbar,
            text=f"Round: 0 / {K_INTERNAL}"
        )
        self.round_label.pack(side="right", padx=20)

        # Need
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

        tk.Label(left, text="Conversation").pack()

        self.chatbox = tk.Text(
            left,
            width=58,
            height=48
        )
        self.chatbox.pack(fill="both", expand=True)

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

        tk.Label(right, text="Goal State").pack()

        self.goalbox = tk.Text(
            right,
            width=58,
            height=16,
            bg="#eef7ff"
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

    def refresh_goal(self):

        self.goalbox.delete(
            "1.0",
            tk.END
        )

        self.goalbox.insert(
            tk.END,
            self.goal_agent.summary()
        )

    def refresh_need(self):

        self.needbar["value"] = self.need

        self.needlabel.config(
            text=f"Need Temperature: "
                 f"{self.need} / 100"
        )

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

        tk.Label(
            win,
            text="Enter goal:"
        ).pack(pady=8)

        var = tk.StringVar()

        tk.Entry(
            win,
            textvariable=var,
            width=60
        ).pack()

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

            goal_words = (
                self.goal_agent.goal.lower().split()
            )

            matched = any(
                w in low
                for w in goal_words
            )

            if matched:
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
                "SYSTEM:\nAutomatic retraining complete."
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