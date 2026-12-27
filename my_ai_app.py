"""
my_ai_app.py
------------
Standalone AidLink chatbot using Groq.

Run from the "Aidlink App" folder:
    python my_ai_app.py

The app reads GROQ_API_KEY from the process environment or a local .env file.
Never commit your real .env file to GitHub.
"""

import os
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None


GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL = "openai/gpt-oss-20b"


def load_local_env():
    """Load simple KEY=VALUE entries from .env without an extra dependency."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.isfile(env_path):
        return

    try:
        with open(env_path, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        # The app can still use environment variables set by the operating system.
        pass


def create_groq_client():
    load_local_env()

    if OpenAI is None:
        raise RuntimeError(
            "The OpenAI-compatible SDK is missing. Install project requirements with: "
            "python -m pip install -r requirements.txt"
        )

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY was not found. Create a file named .env beside my_ai_app.py "
            "and add: GROQ_API_KEY=your_key_here"
        )

    return OpenAI(
        api_key=api_key,
        base_url=GROQ_BASE_URL,
        timeout=45.0,
    )


class AidLinkChatbot:
    def __init__(self, root):
        self.root = root
        self.root.title("AidLink AI Assistant")
        self.root.geometry("820x650")
        self.root.minsize(620, 480)
        self.root.configure(bg="#f3f6f4")

        self.client = None
        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are the AidLink assistant, helping people use a community "
                    "assistance platform that connects people requesting support with "
                    "people willing to donate. Explain AidLink features, guide requesters "
                    "and donors, and answer in English or Amharic depending on the user's "
                    "language. Keep answers clear and practical. Never claim that a person "
                    "or request is verified, approved, or safe unless the application "
                    "provides confirmed information. Do not invent requests, donor records, "
                    "payments, or platform actions. You cannot submit requests or transfer "
                    "donations from this chat; explain how the user can do those things "
                    "inside AidLink."
                ),
            }
        ]

        self._build_ui()
        self._append_message(
            "AidLink AI",
            "Hello! I can explain how AidLink works and help requesters and donors. "
            "You can write in English or Amharic.",
        )

    def _build_ui(self):
        # Use grid so the message composer stays visible at the bottom
        # even when the chat history expands.
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        header = tk.Frame(self.root, bg="#176b3a", padx=22, pady=17)
        header.grid(row=0, column=0, sticky="ew")

        tk.Label(
            header,
            text="AidLink Chatbot",
            bg="#176b3a",
            fg="white",
            font=("Segoe UI", 19, "bold"),
        ).pack(anchor="w")

        tk.Label(
            header,
            text="Your assistant for community support, donors, and requests",
            bg="#176b3a",
            fg="#d9f2e2",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(4, 0))

        chat_frame = tk.Frame(self.root, bg="#f3f6f4")
        chat_frame.grid(row=1, column=0, sticky="nsew", padx=18, pady=(16, 10))
        chat_frame.grid_rowconfigure(0, weight=1)
        chat_frame.grid_columnconfigure(0, weight=1)

        self.chat_area = scrolledtext.ScrolledText(
            chat_frame,
            wrap=tk.WORD,
            state="disabled",
            font=("Segoe UI", 11),
            bg="white",
            fg="#202124",
            padx=16,
            pady=14,
            relief="flat",
            borderwidth=0,
            insertbackground="#202124",
        )
        self.chat_area.grid(row=0, column=0, sticky="nsew")
        self.chat_area.tag_config(
            "speaker",
            foreground="#176b3a",
            font=("Segoe UI", 10, "bold"),
            spacing1=8,
        )
        self.chat_area.tag_config(
            "user",
            foreground="#2457a6",
            font=("Segoe UI", 10, "bold"),
            spacing1=8,
        )
        self.chat_area.tag_config(
            "body",
            foreground="#202124",
            font=("Segoe UI", 11),
            lmargin1=4,
            lmargin2=4,
            spacing3=8,
        )

        composer = tk.Frame(self.root, bg="#f3f6f4", padx=18, pady=8)
        composer.grid(row=2, column=0, sticky="ew")
        composer.grid_columnconfigure(0, weight=1)

        input_frame = tk.Frame(
            composer,
            bg="white",
            padx=8,
            pady=7,
            highlightthickness=1,
            highlightbackground="#cbd8cf",
            highlightcolor="#218c50",
        )
        input_frame.grid(row=0, column=0, sticky="ew")
        input_frame.grid_columnconfigure(0, weight=1)

        self.input_box = tk.Text(
            input_frame,
            height=3,
            wrap=tk.WORD,
            font=("Segoe UI", 11),
            bg="white",
            fg="#202124",
            relief="flat",
            bd=0,
            padx=7,
            pady=6,
            insertbackground="#176b3a",
            undo=True,
        )
        self.input_box.grid(row=0, column=0, sticky="nsew")
        self.input_box.bind(
            "<Control-Return>",
            lambda _event: (self.send_message(), "break")[1],
        )

        self.send_button = tk.Button(
            input_frame,
            text="Send  ➤",
            command=self.send_message,
            bg="#218c50",
            fg="white",
            activebackground="#176b3a",
            activeforeground="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=20,
            pady=10,
            cursor="hand2",
            bd=0,
        )
        self.send_button.grid(row=0, column=1, padx=(8, 2), sticky="se")

        tk.Label(
            composer,
            text="Write a message in English or Amharic. Press Ctrl + Enter or click Send.",
            bg="#f3f6f4",
            fg="#68736c",
            font=("Segoe UI", 8),
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        tk.Label(
            self.root,
            text="For your privacy, do not share passwords or private account details.",
            bg="#f3f6f4",
            fg="#68736c",
            font=("Segoe UI", 8),
        ).grid(row=3, column=0, pady=(0, 8))

        # Put the cursor in the message box as soon as the app opens.
        self.input_box.focus_set()

    def _append_message(self, speaker, text, is_user=False):
        self.chat_area.configure(state="normal")
        self.chat_area.insert("end", speaker + "\n", "user" if is_user else "speaker")
        self.chat_area.insert("end", text + "\n\n", "body")
        self.chat_area.configure(state="disabled")
        self.chat_area.see("end")

    def send_message(self):
        user_text = self.input_box.get("1.0", "end").strip()
        if not user_text:
            return

        self.input_box.delete("1.0", "end")
        self._append_message("You", user_text, is_user=True)
        self.messages.append({"role": "user", "content": user_text})

        self.send_button.configure(state="disabled", text="Thinking...")
        self._append_message("AidLink AI", "Please wait while I prepare a response...")

        threading.Thread(
            target=self._request_ai_response,
            daemon=True,
        ).start()

    def _request_ai_response(self):
        try:
            if self.client is None:
                self.client = create_groq_client()

            response = self.client.chat.completions.create(
                model=GROQ_MODEL,
                messages=self.messages,
                temperature=0.5,
                max_tokens=700,
            )
            answer = response.choices[0].message.content
            if not answer:
                raise RuntimeError("Groq returned an empty response.")

            self.messages.append({"role": "assistant", "content": answer})
            self.root.after(0, lambda: self._finish_response(answer, None))
        except Exception as exc:
            self.root.after(0, lambda error=str(exc): self._finish_response(None, error))

    def _finish_response(self, answer, error):
        self.send_button.configure(state="normal", text="Send")

        # Replace the temporary waiting message with the actual result.
        self.chat_area.configure(state="normal")
        content = self.chat_area.get("1.0", "end")
        waiting = "AidLink AI\nPlease wait while I prepare a response...\n\n"
        if waiting in content:
            start = content.rfind("AidLink AI\nPlease wait while I prepare a response...")
            if start >= 0:
                end = start + len(waiting)
                self.chat_area.delete(f"1.0+{start}c", f"1.0+{end}c")
        self.chat_area.configure(state="disabled")

        if error:
            self._append_message(
                "AidLink AI",
                "I couldn't connect to Groq. Check your internet connection and "
                "GROQ_API_KEY in the .env file. Details: " + error,
            )
        else:
            self._append_message("AidLink AI", answer)


def main():
    root = tk.Tk()
    try:
        AidLinkChatbot(root)
    except Exception as exc:
        messagebox.showerror("AidLink AI", str(exc))
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
