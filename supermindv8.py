# supermindv8.py
# ============================================================
# Society-of-Mind v8
# Structured Messages + Anti-Generic Critic + Visible GUI
# ============================================================
# Requires:
#   mainv4.py
#
# Install:
# pip install transformers torch sentencepiece
# ============================================================

import json
import gc
import time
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

# ------------------------------------------------------------
# LLM CORE
# ------------------------------------------------------------

class SharedBrain:

    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            MODEL_NAME
        ).to(DEVICE)
        self.model.eval()

    def ask(self, prompt, max_new=120):

        inputs = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=512
        ).to(DEVICE)

        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=max_new,
                do_sample=True,
                temperature=0.45,
                top_p=0.9
            )

        return self.tokenizer.decode(
            outputs[0],
            skip_special_tokens=True
        ).strip()

    def unload(self):
        self.model = None
        self.tokenizer = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


# ------------------------------------------------------------
# MESSAGE OBJECT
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

    def dispatch(self, user_text):

        return packet(
            "TopAgent",
            "LeftPlanner",
            "analyze",
            {
                "user_text": user_text
            }
        )

    def compose(self, user_text, analysis, plan, work, review):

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
Be truthful, specific, concise.
"""

        return self.brain.ask(prompt, 160)

    def upgrade(self):
        self.version += 1


# ------------------------------------------------------------

class LeftPlanner:

    def __init__(self, brain):
        self.brain = brain

    def run(self, pkt):

        user_text = pkt["payload"]["user_text"]
        t = user_text.lower()

        if "error" in t or "grammar" in t:
            mode = "grammar"

        elif any(x in t for x in ["+", "-", "*", "/", "="]):
            mode = "math"

        elif "box" in t:
            mode = "unknown-object-query"

        elif "where are you" in t:
            mode = "identity"

        else:
            mode = "general"

        return packet(
            "LeftPlanner",
            "RightPlanner",
            "intent",
            {
                "mode": mode,
                "user_text": user_text
            }
        )


# ------------------------------------------------------------

class RightPlanner:

    def __init__(self, brain):
        self.brain = brain

    def run(self, pkt):

        mode = pkt["payload"]["mode"]

        plans = {
            "grammar":
                "Check tense, punctuation, wording.",
            "math":
                "Extract arithmetic expression and compute.",
            "unknown-object-query":
                "Unknown facts. Ask for clarification.",
            "identity":
                "Explain virtual existence truthfully.",
            "general":
                "Use concise reasoning."
        }

        return packet(
            "RightPlanner",
            "Executer",
            "plan",
            {
                "mode": mode,
                "plan": plans.get(mode, "General reasoning."),
                "user_text": pkt["payload"]["user_text"]
            }
        )


# ------------------------------------------------------------

class Executer:

    def __init__(self, brain):
        self.brain = brain

    def run(self, pkt):

        mode = pkt["payload"]["mode"]
        user_text = pkt["payload"]["user_text"]

        # deterministic branches
        if mode == "unknown-object-query":

            result = (
                "The contents of the box are unknown "
                "from the information given."
            )

        elif mode == "identity":

            result = (
                "I exist inside this software chat "
                "environment."
            )

        elif mode == "grammar":

            prompt = f"""
Correct grammar and tense only.

Text:
{user_text}

Return corrected text only.
"""
            result = self.brain.ask(prompt, 80)

        elif mode == "math":

            prompt = f"""
Solve this math problem:

{user_text}

Return concise answer.
"""
            result = self.brain.ask(prompt, 80)

        else:

            prompt = f"""
Answer clearly:

{user_text}
"""
            result = self.brain.ask(prompt, 100)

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

    BAD_PHRASES = [
        "key to success",
        "journey begins",
        "execution of the strategy",
        "believe in yourself",
        "dream big"
    ]

    def __init__(self, brain):
        self.brain = brain

    def run(self, pkt):

        result = pkt["payload"]["result"]
        mode = pkt["payload"]["mode"]

        review = {
            "approved": True,
            "notes": "Looks acceptable."
        }

        lower = result.lower()

        for bad in self.BAD_PHRASES:
            if bad in lower:
                review["approved"] = False
                review["notes"] = "Rejected generic nonsense."

        if mode == "unknown-object-query":
            if "unknown" not in lower and "cannot" not in lower:
                review["approved"] = False
                review["notes"] = (
                    "Should express uncertainty."
                )

        return packet(
            "MemoryCritic",
            "TopAgent",
            "review",
            review
        )


# ------------------------------------------------------------
# SOCIETY ENGINE
# ------------------------------------------------------------

class Society:

    def __init__(self, logger, bus, thought):

        self.log = logger
        self.bus = bus
        self.thought = thought

        self.brain = SharedBrain()

        self.top = TopAgent(self.brain)
        self.left = LeftPlanner(self.brain)
        self.right = RightPlanner(self.brain)
        self.execu = Executer(self.brain)
        self.critic = MemoryCritic(self.brain)

    # --------------------------------------------------------

    def show_packet(self, pkt):

        self.bus(
            f'{pkt["sender"]} ---> {pkt["target"]}'
        )

        self.bus(
            json.dumps(
                pkt["payload"],
                ensure_ascii=False,
                indent=2
            )
        )

        self.bus("--------------------------------")

    # --------------------------------------------------------

    def answer(self, user_text):

        # 1
        p1 = self.top.dispatch(user_text)
        self.show_packet(p1)

        # 2
        p2 = self.left.run(p1)
        self.show_packet(p2)

        # 3
        p3 = self.right.run(p2)
        self.show_packet(p3)

        # 4
        p4 = self.execu.run(p3)
        self.show_packet(p4)

        # 5
        p5 = self.critic.run(p4)
        self.show_packet(p5)

        # thoughts
        self.thought(
            "[Analysis]\n"
            + json.dumps(p2["payload"], indent=2)
            + "\n\n"
            "[Plan]\n"
            + json.dumps(p3["payload"], indent=2)
            + "\n\n"
            "[Work]\n"
            + json.dumps(p4["payload"], indent=2)
            + "\n\n"
            "[Review]\n"
            + json.dumps(p5["payload"], indent=2)
        )

        final = self.top.compose(
            user_text,
            p2["payload"],
            p3["payload"],
            p4["payload"],
            p5["payload"]
        )

        return final

    def upgrade(self):
        self.top.upgrade()


# ------------------------------------------------------------
# RETRAIN BACKEND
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
        self.root.title("SuperMind v8")
        self.root.geometry("1520x980")

        self.prompt = tk.StringVar()

        self.build_ui()

        self.society = Society(
            self.log,
            self.bus,
            self.thought
        )

        self.backend = BackendTrainer(self.log)

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMind v8",
            font=("Arial", 22, "bold")
        ).pack(pady=6)

        tk.Label(
            self.root,
            text="Structured multi-agent reasoning with visible packets",
            font=("Arial", 11)
        ).pack()

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=8)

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
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Retrain",
            bg="red",
            fg="white",
            command=self.thread_retrain
        ).pack(side="left", padx=4)

        self.progress = ttk.Progressbar(
            self.root,
            mode="indeterminate",
            length=760
        )
        self.progress.pack(pady=6)

        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)

        # left
        left = tk.Frame(body)
        left.pack(side="left", fill="both", expand=True)

        tk.Label(left, text="Conversation").pack()

        self.chatbox = tk.Text(
            left,
            width=58,
            height=48
        )
        self.chatbox.pack(fill="both", expand=True)

        # middle
        mid = tk.Frame(body)
        mid.pack(side="left", fill="both", expand=True)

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

        # right
        right = tk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(right, text="Internal State").pack()

        self.thoughtbox = tk.Text(
            right,
            width=58,
            height=30,
            bg="#f4f4f4"
        )
        self.thoughtbox.pack(fill="x")

        tk.Label(right, text="Logs").pack()

        self.logbox = tk.Text(
            right,
            width=58,
            height=18
        )
        self.logbox.pack(fill="both", expand=True)

    # --------------------------------------------------------

    def chat(self, txt):
        self.chatbox.insert(tk.END, txt + "\n\n")
        self.chatbox.see(tk.END)
        self.root.update()

    def bus(self, txt):
        self.busbox.insert(tk.END, txt + "\n")
        self.busbox.see(tk.END)
        self.root.update()

    def thought(self, txt):
        self.thoughtbox.delete("1.0", tk.END)
        self.thoughtbox.insert(tk.END, txt)
        self.root.update()

    def log(self, txt):
        self.logbox.insert(tk.END, txt + "\n")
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

        self.chat("USER:\n" + q)

        ans = self.society.answer(q)

        self.chat(
            f"TOPAGENT v{self.society.top.version}:\n{ans}"
        )

        self.prompt.set("")

    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain
        )
        t.start()

    def retrain(self):

        try:
            self.progress.start()

            self.log("Retraining...")

            self.backend.run()

            self.society.upgrade()

            self.chat(
                f"SYSTEM:\nRetraining complete.\n"
                f"TopAgent upgraded to "
                f"v{self.society.top.version}"
            )

            messagebox.showinfo(
                "Done",
                "Retraining complete."
            )

        except Exception as e:

            self.log("ERROR: " + str(e))

        finally:
            self.progress.stop()


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()
    app = App(root)
    root.mainloop()