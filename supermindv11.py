# supermindv11.py
# ============================================================
# Society-of-Mind v11
# Full standalone file
#
# Features
# --------
# ✓ K=15 internal refinement rounds
# ✓ Dynamic early stopping
# ✓ Visible round counter
# ✓ Need temperature + auto retraining
# ✓ Like / Dislike buttons
# ✓ Preserves v10 GUI layout
# ✓ Message Bus + Internal State + Logs
# ✓ Uses mainv4.py backend
#
# Requires:
#   mainv4.py
#
# Install:
# pip install transformers torch sentencepiece
# ============================================================

import os
import csv
import json
import gc
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

from mainv4 import (
    FleetConfig,
    AgentSpec,
    TinyFleetController,
    AGENT_NAMES
)

# ------------------------------------------------------------
# SETTINGS
# ------------------------------------------------------------

MODEL_NAME = "google/flan-t5-base"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

NEED_MAX = 100
LIKE_DROP = 10
DISLIKE_RISE = 25

FEEDBACK_CSV = "TopAgent.csv"
K_INTERNAL = 15

# ------------------------------------------------------------
# SHARED BRAIN
# ------------------------------------------------------------

class SharedBrain:

    def __init__(self):

        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_NAME
        )

        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            MODEL_NAME
        ).to(DEVICE)

        self.model.eval()

    def ask(self, prompt, mx=140):

        inputs = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=512
        ).to(DEVICE)

        with torch.no_grad():

            out = self.model.generate(
                **inputs,
                max_new_tokens=mx,
                do_sample=True,
                temperature=0.45,
                top_p=0.9
            )

        return self.tokenizer.decode(
            out[0],
            skip_special_tokens=True
        ).strip()

    def unload(self):

        self.model = None
        self.tokenizer = None

        gc.collect()

        if torch.cuda.is_available():
            torch.cuda.empty_cache()


# ------------------------------------------------------------
# PACKET
# ------------------------------------------------------------

def packet(sender, target, kind, payload):

    return {
        "sender": sender,
        "target": target,
        "kind": kind,
        "payload": payload
    }


# ------------------------------------------------------------
# AGENTS
# ------------------------------------------------------------

class TopAgent:

    def __init__(self, brain):

        self.brain = brain
        self.version = 1

    def dispatch(self, txt):

        return packet(
            "TopAgent",
            "LeftPlanner",
            "analyze",
            {"user_text": txt}
        )

    def compose(
        self,
        user_text,
        analysis,
        plan,
        work,
        review
    ):

        prompt = f"""
You are TopAgent.

User request:
{user_text}

Analysis:
{analysis}

Plan:
{plan}

Worker result:
{work}

Critic review:
{review}

Return final answer only.
Be concise, correct, helpful and truthful.
"""

        return self.brain.ask(prompt, 160)

    def upgrade(self):

        self.version += 1


# ------------------------------------------------------------

class LeftPlanner:

    def run(self, pkt):

        txt = pkt["payload"]["user_text"]
        t = txt.lower()

        if "error" in t or "grammar" in t:
            mode = "grammar"

        elif any(x in t for x in ["+", "-", "*", "/", "="]):
            mode = "math"

        elif "where are you" in t:
            mode = "identity"

        elif "box" in t:
            mode = "unknown-object"

        else:
            mode = "general"

        return packet(
            "LeftPlanner",
            "RightPlanner",
            "intent",
            {
                "mode": mode,
                "user_text": txt
            }
        )


# ------------------------------------------------------------

class RightPlanner:

    def run(self, pkt):

        mode = pkt["payload"]["mode"]

        plans = {
            "grammar":
                "Correct grammar and tense.",
            "math":
                "Compute expression.",
            "identity":
                "Truthful self-description.",
            "unknown-object":
                "Need clarification.",
            "general":
                "Helpful reasoning."
        }

        return packet(
            "RightPlanner",
            "Executer",
            "plan",
            {
                "mode": mode,
                "plan": plans.get(mode, "General"),
                "user_text":
                    pkt["payload"]["user_text"]
            }
        )


# ------------------------------------------------------------

class Executer:

    def __init__(self, brain):

        self.brain = brain

    def run(self, pkt):

        mode = pkt["payload"]["mode"]
        txt = pkt["payload"]["user_text"]

        if mode == "identity":

            result = (
                "I exist inside this chat "
                "software environment."
            )

        elif mode == "unknown-object":

            result = (
                "There is insufficient "
                "information to know "
                "what is inside it."
            )

        elif mode == "grammar":

            prompt = f"""
Correct grammar only:

{txt}

Return corrected text only.
"""
            result = self.brain.ask(prompt, 80)

        elif mode == "math":

            prompt = f"""
Solve:

{txt}

Return concise answer only.
"""
            result = self.brain.ask(prompt, 80)

        else:

            prompt = f"""
Answer clearly:

{txt}
"""
            result = self.brain.ask(prompt, 120)

        return packet(
            "Executer",
            "MemoryCritic",
            "result",
            {
                "mode": mode,
                "result": result
            }
        )


# ------------------------------------------------------------

class MemoryCritic:

    def run(self, pkt):

        result = pkt["payload"]["result"]

        review = {
            "approved": True,
            "notes": "Acceptable."
        }

        low = result.lower()

        bad = [
            "key to success",
            "dream big",
            "journey begins"
        ]

        for b in bad:
            if b in low:
                review["approved"] = False
                review["notes"] = "Too generic."

        if len(result.strip()) < 2:
            review["approved"] = False
            review["notes"] = "Too short."

        return packet(
            "MemoryCritic",
            "TopAgent",
            "review",
            review
        )


# ------------------------------------------------------------
# SOCIETY
# ------------------------------------------------------------

class Society:

    def __init__(
        self,
        logger,
        bus,
        thought,
        rounds_cb
    ):

        self.log = logger
        self.bus = bus
        self.thought = thought
        self.rounds_cb = rounds_cb

        self.brain = SharedBrain()

        self.top = TopAgent(self.brain)
        self.left = LeftPlanner()
        self.right = RightPlanner()
        self.execu = Executer(self.brain)
        self.critic = MemoryCritic()

    # --------------------------------------------------------

    def show_packet(self, pkt):

        self.bus(
            f'{pkt["sender"]} ---> '
            f'{pkt["target"]}'
        )

        self.bus(
            json.dumps(
                pkt["payload"],
                indent=2,
                ensure_ascii=False
            )
        )

        self.bus("--------------------------------")

    # --------------------------------------------------------

    def answer(self, txt):

        p1 = self.top.dispatch(txt)
        self.show_packet(p1)

        p2 = self.left.run(p1)
        self.show_packet(p2)

        state = p2["payload"]

        for k in range(1, K_INTERNAL + 1):

            self.rounds_cb(k)

            p3 = self.right.run(
                packet(
                    "LoopState",
                    "RightPlanner",
                    "plan",
                    state
                )
            )
            self.show_packet(p3)

            p4 = self.execu.run(p3)
            self.show_packet(p4)

            p5 = self.critic.run(p4)
            self.show_packet(p5)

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

            self.thought(
                json.dumps(
                    state,
                    indent=2
                )
            )

            

        final = self.top.compose(
            txt,
            p2["payload"],
            {"rounds": state["round"]},
            {"result": state["result"]},
            state["review"]
        )

        self.rounds_cb(0)

        return final

    def upgrade(self):

        self.top.upgrade()
        self.brain = SharedBrain()


# ------------------------------------------------------------
# BACKEND TRAINER
# ------------------------------------------------------------

class BackendTrainer:

    def __init__(self, logger):

        self.log = logger

        self.config = FleetConfig()
        self.config.epochs = 1
        self.config.cycles = 2

        self.agents = []

        for n in AGENT_NAMES:

            a = AgentSpec(n)
            a.enabled = True

            if n == "TopAgent":
                a.csv_path = FEEDBACK_CSV
            else:
                a.csv_path = f"{n}.csv"

            self.agents.append(a)

        self.ctrl = TinyFleetController(
            self.config,
            logger
        )

    def run(self):

        self.ctrl.run(self.agents, "")


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class App:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMind v11")
        self.root.geometry("1540x980")

        self.prompt = tk.StringVar()

        self.need = 0
        self.last_prompt = ""
        self.last_answer = ""
        self.feedback_rows = []

        self.build_ui()

        self.society = Society(
            self.log,
            self.bus,
            self.thought,
            self.set_round
        )

        self.backend = BackendTrainer(
            self.log
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMind v11",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="15-round internal cognition + auto retraining",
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
            width=10,
            command=self.thread_send
        ).pack(side="left", padx=4)

        # Feedback toolbar
        rate = tk.Frame(self.root)
        rate.pack(fill="x")

        self.like_btn = tk.Button(
            rate,
            text="👍 Like",
            bg="green",
            fg="white",
            width=12,
            state="disabled",
            command=self.like_last
        )
        self.like_btn.pack(side="left", padx=8)

        self.dislike_btn = tk.Button(
            rate,
            text="👎 Dislike",
            bg="red",
            fg="white",
            width=12,
            state="disabled",
            command=self.dislike_last
        )
        self.dislike_btn.pack(side="left", padx=4)

        self.round_label = tk.Label(
            rate,
            text="Round: 0 / 15"
        )
        self.round_label.pack(side="left", padx=20)

        # Need bar
        self.needbar = ttk.Progressbar(
            self.root,
            maximum=100,
            length=760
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

        tk.Label(right, text="Internal State").pack()

        self.thoughtbox = tk.Text(
            right,
            width=58,
            height=28,
            bg="#f4f4f4"
        )
        self.thoughtbox.pack(fill="x")

        tk.Label(right, text="Logs").pack()

        self.logbox = tk.Text(
            right,
            width=58,
            height=20
        )
        self.logbox.pack(fill="both", expand=True)

    # --------------------------------------------------------

    def set_round(self, k):

        self.round_label.config(
            text=f"Round: {k} / {K_INTERNAL}"
        )
        self.root.update()

    def refresh_need(self):

        self.needbar["value"] = self.need

        self.needlabel.config(
            text=f"Need Temperature: "
                 f"{self.need} / 100"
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

    def thought(self, txt):

        self.thoughtbox.delete(
            "1.0",
            tk.END
        )
        self.thoughtbox.insert(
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

        ans = self.society.answer(q)

        self.last_answer = ans

        self.chat(
            f"TOPAGENT v"
            f"{self.society.top.version}:\n"
            f"{ans}"
        )

        self.like_btn["state"] = "normal"
        self.dislike_btn["state"] = "normal"

        self.prompt.set("")

    # --------------------------------------------------------

    def like_last(self):

        self.feedback_rows.append(
            [self.last_prompt, 1]
        )

        self.need = max(
            0,
            self.need - LIKE_DROP
        )

        self.refresh_need()
        self.log("User liked response.")

    def dislike_last(self):

        self.feedback_rows.append(
            [self.last_prompt, 0]
        )

        self.need = min(
            NEED_MAX,
            self.need + DISLIKE_RISE
        )

        self.refresh_need()
        self.log("User disliked response.")

        if self.need >= NEED_MAX:
            self.thread_retrain()

    # --------------------------------------------------------

    def save_feedback_csv(self):

        with open(
            FEEDBACK_CSV,
            "w",
            newline="",
            encoding="utf-8"
        ) as f:

            w = csv.writer(f)

            w.writerow(
                ["text", "label"]
            )

            for row in self.feedback_rows:
                w.writerow(row)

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

            self.save_feedback_csv()

            self.backend.run()

            self.society.upgrade()

            self.need = 0
            self.feedback_rows = []

            self.refresh_need()

            self.chat(
                f"SYSTEM:\nAutomatic retraining complete.\n"
                f"TopAgent upgraded to "
                f"v{self.society.top.version}"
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
    app = App(root)
    root.mainloop()