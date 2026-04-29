# supermainv1.py
# Enhanced GUI with visible inter-agent command flow
# Requires mainv4.py in same folder

import os
import time
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from mainv4 import (
    FleetConfig,
    AgentSpec,
    TinyFleetController,
    AGENT_NAMES
)

# ------------------------------------------------------------
# TOP AGENT
# ------------------------------------------------------------

class TopAgentSession:

    def __init__(self):
        self.version = 1
        self.memory = []

    def respond(self, prompt):

        self.memory.append(prompt)

        return (
            f"[TopAgent v{self.version}] "
            f"Processed request:\n{prompt}\n\n"
            f"Draft answer:\n{prompt[::-1]}"
        )

    def upgrade(self):
        self.version += 1


# ------------------------------------------------------------
# SOCIETY MANAGER
# ------------------------------------------------------------

class SocietyManager:

    def __init__(self, logger, flow):

        self.log = logger
        self.flow = flow

        self.config = FleetConfig()
        self.config.epochs = 1
        self.config.cycles = 2

        self.agents = []

        for name in AGENT_NAMES:
            a = AgentSpec(name)
            a.enabled = True
            a.csv_path = f"{name}.csv"
            self.agents.append(a)

        self.controller = TinyFleetController(
            self.config,
            logger
        )

    def ensure_csvs(self):

        for a in self.agents:
            if not os.path.exists(a.csv_path):
                with open(a.csv_path, "w", encoding="utf-8") as f:
                    f.write("text,label\n")
                    f.write("good example,1\n")
                    f.write("bad example,0\n")

    def run_visual_cycle(self):

        self.ensure_csvs()

        for c in range(1, self.config.cycles + 1):

            self.flow(f"===== CYCLE {c} =====")

            self.route("TopAgent", "LeftPlanner", "Unsat behavior report")
            self.route("LeftPlanner", "RightPlanner", "Goal decomposition")
            self.route("RightPlanner", "Executer", "Repair actions")
            self.route("Executer", "MemoryCritic", "Execution result")
            self.route("MemoryCritic", "TopAgent", "Score + feedback")

        self.log("Now invoking training backend...")
        self.controller.run(self.agents, "")

    def route(self, src, dst, msg):

        self.flow(f"{src}  --->  {dst}")
        self.flow(f"Command: {msg}")
        time.sleep(0.8)


# ------------------------------------------------------------
# GUI
# ------------------------------------------------------------

class SuperMainGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMain v1 - Visible Society of Mind")
        self.root.geometry("1220x920")

        self.agent = TopAgentSession()
        self.user_prompt = tk.StringVar()

        self.build_ui()

        self.society = SocietyManager(
            self.log,
            self.flow
        )

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMain v1",
            font=("Arial", 18, "bold")
        ).pack(pady=8)

        tk.Label(
            self.root,
            text="Observe commands flowing across the internal society of agents.",
            font=("Arial", 11)
        ).pack()

        # input
        top = tk.Frame(self.root)
        top.pack(fill="x", padx=15, pady=8)

        tk.Entry(
            top,
            textvariable=self.user_prompt,
            width=95
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Send",
            bg="blue",
            fg="white",
            command=self.send_prompt
        ).pack(side="left", padx=4)

        tk.Button(
            top,
            text="Retrain",
            bg="red",
            fg="white",
            command=self.thread_retrain
        ).pack(side="left", padx=4)

        # progress
        self.progress = ttk.Progressbar(
            self.root,
            mode="indeterminate",
            length=540
        )
        self.progress.pack(pady=6)

        # layout panels
        main = tk.Frame(self.root)
        main.pack(fill="both", expand=True, padx=10, pady=8)

        left = tk.Frame(main)
        left.pack(side="left", fill="both", expand=True)

        right = tk.Frame(main)
        right.pack(side="left", fill="both", expand=True)

        # chat
        tk.Label(
            left,
            text="Conversation"
        ).pack()

        self.chatbox = tk.Text(
            left,
            width=70,
            height=34
        )
        self.chatbox.pack(fill="both", expand=True, pady=4)

        # flow map
        tk.Label(
            right,
            text="Live Agent Command Flow"
        ).pack()

        self.flowbox = tk.Text(
            right,
            width=65,
            height=18,
            bg="black",
            fg="lime",
            font=("Consolas", 10)
        )
        self.flowbox.pack(fill="x", pady=4)

        # logs
        tk.Label(
            right,
            text="System Logs"
        ).pack()

        self.logbox = tk.Text(
            right,
            width=65,
            height=15
        )
        self.logbox.pack(fill="both", expand=True, pady=4)

        # agent map
        tk.Label(
            right,
            text="Agent Topology"
        ).pack()

        self.mapbox = tk.Text(
            right,
            width=65,
            height=8,
            bg="#f0f0f0"
        )
        self.mapbox.pack(fill="x", pady=4)

        self.mapbox.insert(
            tk.END,
            "TopAgent\n"
            "   |\n"
            "LeftPlanner\n"
            "   |\n"
            "RightPlanner\n"
            "   |\n"
            "Executer\n"
            "   |\n"
            "MemoryCritic\n"
            "   |\n"
            "TopAgent"
        )

    # --------------------------------------------------------

    def write_chat(self, txt):

        self.chatbox.insert(tk.END, txt + "\n\n")
        self.chatbox.see(tk.END)
        self.root.update()

    def log(self, txt):

        self.logbox.insert(tk.END, txt + "\n")
        self.logbox.see(tk.END)
        self.root.update()

    def flow(self, txt):

        self.flowbox.insert(tk.END, txt + "\n")
        self.flowbox.see(tk.END)
        self.root.update()

    # --------------------------------------------------------

    def send_prompt(self):

        prompt = self.user_prompt.get().strip()

        if not prompt:
            return

        self.write_chat("USER: " + prompt)

        self.flow("USER ---> TopAgent")
        self.flow("Command: Natural language request")

        reply = self.agent.respond(prompt)

        self.write_chat("TOPAGENT: " + reply)

        self.flow("TopAgent ---> USER")
        self.flow("Command: Response package")
        self.flow("----------------------------------")

        self.user_prompt.set("")

    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain_process
        )
        t.start()

    def retrain_process(self):

        try:
            self.progress.start()

            self.flow("\nUSER ---> TopAgent")
            self.flow("Command: Unsatisfactory result")
            self.flow("----------------------------------")

            self.log("Retraining initiated...")

            self.society.run_visual_cycle()

            self.agent.upgrade()

            self.write_chat(
                f"SYSTEM: Retraining complete. "
                f"TopAgent upgraded to v{self.agent.version}."
            )

            self.flow("MemoryCritic ---> TopAgent")
            self.flow("Command: Updated weights accepted")
            self.flow("TopAgent status: upgraded")
            self.flow("----------------------------------")

            messagebox.showinfo(
                "Done",
                "Retraining complete."
            )

        except Exception as e:

            self.log("ERROR: " + str(e))
            messagebox.showerror("Error", str(e))

        finally:
            self.progress.stop()


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()
    app = SuperMainGUI(root)
    root.mainloop()