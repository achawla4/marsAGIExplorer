# supermainv1.py
# User-Facing Controller for TinyFleet
# Uses functionality imported from mainv4.py
#
# Flow:
# User <-> TopAgent
# If user dislikes response:
# Press RETRAIN
# -> invokes Society-of-Mind fleet retraining
# -> updates TopAgent behavior
#
# Requires:
# mainv4.py in same folder

import os
import threading
import tkinter as tk
from tkinter import messagebox, ttk

# ------------------------------------------------------------
# IMPORT FROM mainv4.py
# ------------------------------------------------------------

from mainv4 import (
    FleetConfig,
    AgentSpec,
    TinyFleetController,
    AGENT_NAMES
)

# ------------------------------------------------------------
# SIMPLE TOP AGENT
# (placeholder inference layer)
# ------------------------------------------------------------

class TopAgentSession:

    def __init__(self):
        self.version = 1
        self.memory = []

    def respond(self, prompt):

        self.memory.append(prompt)

        # Placeholder logic
        # Replace later with real model inference
        txt = (
            f"[TopAgent v{self.version}] "
            f"I received: {prompt}\n\n"
            f"Current interpretation: "
            f"{prompt[::-1]}"
        )

        return txt

    def upgrade(self):
        self.version += 1


# ------------------------------------------------------------
# SOCIETY MANAGER
# ------------------------------------------------------------

class SocietyManager:

    def __init__(self, logger):

        self.log = logger
        self.config = FleetConfig()

        self.config.epochs = 1
        self.config.cycles = 2

        self.agents = []

        for name in AGENT_NAMES:
            a = AgentSpec(name)
            a.enabled = True

            # default expected csv names
            a.csv_path = f"{name}.csv"

            self.agents.append(a)

        self.controller = TinyFleetController(
            self.config,
            logger
        )

    def retrain_all(self):

        self.log("Launching society retraining...")

        self.ensure_csvs()

        self.controller.run(
            self.agents,
            "routing.csv"
        )

        self.log("Society retraining complete.")

    def ensure_csvs(self):

        # Create minimal CSVs if missing
        for a in self.agents:

            if not os.path.exists(a.csv_path):

                with open(a.csv_path, "w", encoding="utf-8") as f:
                    f.write("text,label\n")
                    f.write("good example,1\n")
                    f.write("bad example,0\n")

        if not os.path.exists("routing.csv"):

            with open("routing.csv", "w", encoding="utf-8") as f:
                f.write("source,target,input_csv,output_csv\n")
                f.write("TopAgent,LeftPlanner,TopAgent.csv,t1.csv\n")
                f.write("LeftPlanner,RightPlanner,t1.csv,t2.csv\n")
                f.write("RightPlanner,Executer,t2.csv,t3.csv\n")
                f.write("Executer,MemoryCritic,t3.csv,t4.csv\n")


# ------------------------------------------------------------
# MAIN GUI
# ------------------------------------------------------------

class SuperMainGUI:

    def __init__(self, root):

        self.root = root
        self.root.title("SuperMain v1 - User Facing Minsky Interface")
        self.root.geometry("980x860")

        self.agent = TopAgentSession()
        self.society = SocietyManager(self.log)

        self.user_prompt = tk.StringVar()

        self.build_ui()

    # --------------------------------------------------------

    def build_ui(self):

        tk.Label(
            self.root,
            text="SuperMain v1",
            font=("Arial", 18, "bold")
        ).pack(pady=10)

        tk.Label(
            self.root,
            text="Interact with TopAgent. If dissatisfied, press Retrain.",
            font=("Arial", 11)
        ).pack()

        # Prompt Area
        top = tk.Frame(self.root)
        top.pack(fill="x", padx=20, pady=10)

        tk.Entry(
            top,
            textvariable=self.user_prompt,
            width=90
        ).pack(side="left", padx=5)

        tk.Button(
            top,
            text="Send",
            bg="blue",
            fg="white",
            command=self.send_prompt
        ).pack(side="left", padx=5)

        # Buttons
        btn = tk.Frame(self.root)
        btn.pack(pady=8)

        tk.Button(
            btn,
            text="Retrain",
            bg="red",
            fg="white",
            font=("Arial", 11, "bold"),
            command=self.thread_retrain
        ).pack(side="left", padx=8)

        tk.Button(
            btn,
            text="Clear Chat",
            command=self.clear_chat
        ).pack(side="left", padx=8)

        tk.Button(
            btn,
            text="TopAgent +1",
            command=self.manual_upgrade
        ).pack(side="left", padx=8)

        self.progress = ttk.Progressbar(
            self.root,
            mode="indeterminate",
            length=500
        )
        self.progress.pack(pady=8)

        # Chat
        tk.Label(
            self.root,
            text="Conversation"
        ).pack()

        self.chatbox = tk.Text(
            self.root,
            width=118,
            height=24
        )
        self.chatbox.pack(padx=10, pady=6)

        # Logs
        tk.Label(
            self.root,
            text="Society Logs"
        ).pack()

        self.logbox = tk.Text(
            self.root,
            width=118,
            height=14
        )
        self.logbox.pack(padx=10, pady=6)

    # --------------------------------------------------------

    def write_chat(self, txt):

        self.chatbox.insert(
            tk.END,
            txt + "\n\n"
        )

        self.chatbox.see(tk.END)
        self.root.update()

    def log(self, txt):

        self.logbox.insert(
            tk.END,
            txt + "\n"
        )

        self.logbox.see(tk.END)
        self.root.update()

    # --------------------------------------------------------

    def send_prompt(self):

        prompt = self.user_prompt.get().strip()

        if not prompt:
            return

        self.write_chat("USER: " + prompt)

        reply = self.agent.respond(prompt)

        self.write_chat("TOPAGENT: " + reply)

        self.user_prompt.set("")

    def clear_chat(self):

        self.chatbox.delete("1.0", tk.END)

    # --------------------------------------------------------

    def manual_upgrade(self):

        self.agent.upgrade()

        messagebox.showinfo(
            "TopAgent",
            f"TopAgent upgraded to v{self.agent.version}"
        )

    # --------------------------------------------------------

    def thread_retrain(self):

        t = threading.Thread(
            target=self.retrain_process
        )
        t.start()

    def retrain_process(self):

        try:
            self.progress.start()

            self.log("User marked behavior unsatisfactory.")
            self.log("TopAgent requesting society assistance.")

            self.society.retrain_all()

            self.agent.upgrade()

            self.log(
                f"TopAgent upgraded to v{self.agent.version}"
            )

            self.write_chat(
                f"SYSTEM: Retraining complete. "
                f"TopAgent is now v{self.agent.version}."
            )

            messagebox.showinfo(
                "Retrain Complete",
                "TopAgent has been improved."
            )

        except Exception as e:

            self.log("ERROR: " + str(e))

            messagebox.showerror(
                "Error",
                str(e)
            )

        finally:
            self.progress.stop()


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()
    app = SuperMainGUI(root)
    root.mainloop()