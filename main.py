# tiny_model_finetune_gui.py
# ------------------------------------------------------------
# Simple GUI for fine-tuning a tiny text classification model
# using Hugging Face Transformers + Tkinter
#
# Install first:
# pip install transformers datasets torch pandas scikit-learn
#
# Run:
# python tiny_model_finetune_gui.py
#
# CSV format required:
# text,label
# "I love this",1
# "This is bad",0
# ------------------------------------------------------------

import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd
from sklearn.model_selection import train_test_split

import torch
from datasets import Dataset
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer,
)

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
DEFAULT_MODEL = "distilbert-base-uncased"
SAVE_DIR = "trained_tiny_model"

# ------------------------------------------------------------
# GUI APP
# ------------------------------------------------------------
class FineTuneApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Tiny Model Fine-Tuner")
        self.root.geometry("700x620")

        self.csv_path = tk.StringVar()
        self.model_name = tk.StringVar(value=DEFAULT_MODEL)
        self.epochs = tk.IntVar(value=3)
        self.batch_size = tk.IntVar(value=8)
        self.lr = tk.DoubleVar(value=2e-5)
        self.max_len = tk.IntVar(value=128)

        self.build_ui()

    def build_ui(self):
        pad = 8

        tk.Label(self.root, text="Tiny Model Fine-Tuning GUI",
                 font=("Arial", 16, "bold")).pack(pady=10)

        frm = tk.Frame(self.root)
        frm.pack(fill="x", padx=15)

        # CSV
        tk.Label(frm, text="Training CSV").grid(row=0, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.csv_path, width=55).grid(row=0, column=1)
        tk.Button(frm, text="Browse", command=self.browse_file).grid(row=0, column=2, padx=5)

        # Model
        tk.Label(frm, text="Base Model").grid(row=1, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.model_name, width=55).grid(row=1, column=1)

        # Epochs
        tk.Label(frm, text="Epochs").grid(row=2, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.epochs).grid(row=2, column=1, sticky="w")

        # Batch size
        tk.Label(frm, text="Batch Size").grid(row=3, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.batch_size).grid(row=3, column=1, sticky="w")

        # LR
        tk.Label(frm, text="Learning Rate").grid(row=4, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.lr).grid(row=4, column=1, sticky="w")

        # Max len
        tk.Label(frm, text="Max Token Length").grid(row=5, column=0, sticky="w", pady=pad)
        tk.Entry(frm, textvariable=self.max_len).grid(row=5, column=1, sticky="w")

        # Train button
        tk.Button(
            self.root,
            text="Start Fine-Tuning",
            bg="green",
            fg="white",
            font=("Arial", 12, "bold"),
            command=self.start_training_thread
        ).pack(pady=15)

        # Progress
        self.progress = ttk.Progressbar(self.root, mode="indeterminate", length=400)
        self.progress.pack(pady=5)

        # Log box
        tk.Label(self.root, text="Logs").pack()
        self.log_box = tk.Text(self.root, height=20, width=82)
        self.log_box.pack(padx=15, pady=8)

    def log(self, msg):
        self.log_box.insert(tk.END, msg + "\n")
        self.log_box.see(tk.END)
        self.root.update()

    def browse_file(self):
        path = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if path:
            self.csv_path.set(path)

    def start_training_thread(self):
        thread = threading.Thread(target=self.train_model)
        thread.start()

    def train_model(self):
        try:
            self.progress.start()
            self.log("Loading dataset...")

            csv_path = self.csv_path.get().strip()
            if not os.path.exists(csv_path):
                raise Exception("CSV file not found.")

            df = pd.read_csv(csv_path)

            if "text" not in df.columns or "label" not in df.columns:
                raise Exception("CSV must contain columns: text,label")

            train_df, val_df = train_test_split(
                df, test_size=0.2, random_state=42
            )

            train_ds = Dataset.from_pandas(train_df)
            val_ds = Dataset.from_pandas(val_df)

            model_name = self.model_name.get().strip()

            self.log(f"Loading tokenizer: {model_name}")
            tokenizer = AutoTokenizer.from_pretrained(
                 model_name,
                 use_fast=False
            )

            self.log("Tokenizing...")

            def tokenize(batch):
                return tokenizer(
                    batch["text"],
                    truncation=True,
                    padding="max_length",
                    max_length=self.max_len.get()
                )

            train_ds = train_ds.map(tokenize, batched=True)
            val_ds = val_ds.map(tokenize, batched=True)

            train_ds.set_format(
                type="torch",
                columns=["input_ids", "attention_mask", "label"]
            )
            val_ds.set_format(
                type="torch",
                columns=["input_ids", "attention_mask", "label"]
            )

            num_labels = len(df["label"].unique())

            self.log("Loading model...")
            model = AutoModelForSequenceClassification.from_pretrained(
                model_name,
                num_labels=num_labels
            )

            args = TrainingArguments(
                output_dir="./results",
                num_train_epochs=self.epochs.get(),
                per_device_train_batch_size=self.batch_size.get(),
                per_device_eval_batch_size=self.batch_size.get(),
                learning_rate=self.lr.get(),
                eval_strategy="epoch",
                save_strategy="epoch",
                logging_steps=10,
                load_best_model_at_end=True,
                report_to="none"
            )

            trainer = Trainer(
                model=model,
                args=args,
                train_dataset=train_ds,
                eval_dataset=val_ds,
            )

            self.log("Starting training...")
            trainer.train()

            self.log("Saving model...")
            model.save_pretrained(SAVE_DIR)
            tokenizer.save_pretrained(SAVE_DIR)

            self.log(f"Done. Saved to: {SAVE_DIR}")
            messagebox.showinfo("Success", f"Model saved in {SAVE_DIR}")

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
    app = FineTuneApp(root)
    root.mainloop()