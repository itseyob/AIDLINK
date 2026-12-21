"""
app.py
------
AidLink AI Desktop Application — the Tkinter GUI.

Layout:
  - Left sidebar (green) with navigation buttons.
  - Main content area on the right that switches between screens:
        Dashboard | Submit Request | All Requests | AI Assist
  - Modern green-and-white design with card-style frames.

Run with:  python app.py
"""
import threading
import os
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import database as db
import ai_service as ai
import reports
import feature_store as features
import ui_theme

# ---------- Color palette (green & white) ----------
# AidLink web-version visual system, translated into native Tkinter styles.
GREEN_DARK = "#153f32"       # forest
GREEN_MAIN = "#2e7657"       # green
GREEN_LIGHT = "#d5e9a7"      # lime
GREEN_HOVER = "#205744"
WHITE = "#ffffff"
GREY_BG = "#f7f7f1"          # warm cream
GREY_TEXT = "#718078"
BORDER = "#e7ebe5"
INK = "#1d2b25"
MINT = "#e8f1e9"
PANEL_BG = "#ffffff"

FONT_TITLE = ("Segoe UI", 22, "bold")
FONT_H2 = ("Segoe UI", 15, "bold")
FONT_BODY = ("Segoe UI", 10)
FONT_SMALL = ("Segoe UI", 9)

SEARCH_PLACEHOLDER = "Search name, location, description..."


# ============================================================
#  MAIN APPLICATION CLASS
# ============================================================
class AidLinkApp:
    def __init__(self, root, on_sign_out=None, current_user=None):
        self.root = root
        self.on_sign_out = on_sign_out
        self.current_user_id = (current_user or {}).get('id')
        self.root.title("AidLink | AI Assistance")
        self.root.state("zoomed")          # Windows: open maximized
        self.root.minsize(1000, 650)
        self.root.configure(bg=GREY_BG)

        db.init_db()
        features.init_features()

        self.theme_name = ui_theme.load_theme()
        self.theme_colors = ui_theme.palette(self.theme_name)
        self._apply_saved_theme()
        self.current_screen = None
        self.selected_request_id = None
        self._analysis_running = False

        self._build_layout()
        self._build_floating_assistant()
        self.show_dashboard()
        self._bind_shortcuts()

        # One-time demo-mode warning
        if ai.is_demo_mode():
         messagebox.showinfo(
        "Demo Mode",
        "No GROQ_API_KEY found in your environment.\n\n"
        "The app will use demo AI responses.\n"
        "Set the GROQ_API_KEY environment variable to enable real AI."
     )

    def _sign_out(self):
        """Ask for confirmation, then hand control back to the role portal."""
        if not self.on_sign_out:
            return
        if messagebox.askyesno("Sign out", "Are you sure you want to sign out?"):
            callback = self.on_sign_out
            self.on_sign_out = None
            callback()

    # ---------- Keyboard shortcuts ----------
    def _bind_shortcuts(self):
        """Bind Ctrl+N (new), Ctrl+R (refresh), Ctrl+Q (quit)."""
        self.root.bind("<Control-n>", lambda e: self.show_submit())
        self.root.bind("<Control-r>", lambda e: self._refresh_current())
        self.root.bind("<Control-q>", lambda e: self.root.destroy())

    def _refresh_current(self):
        """Refresh whichever screen is currently open."""
        if self.current_screen == "all":
            self._load_requests_table()
        elif self.current_screen == "dashboard":
            self.show_dashboard()
        elif self.current_screen == "ai":
            self._refresh_ai_combo()
        elif self.current_screen == "donors":
            self.show_donors()

    # ---------- Layout shell ----------
    def _build_layout(self):
        """Build the web-inspired AidLink shell using native Tkinter widgets."""
        self.sidebar = tk.Frame(self.root, bg=GREEN_DARK, width=250)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg=GREEN_DARK)
        brand.pack(fill="x", padx=22, pady=(28, 42))
        mark = tk.Label(
            brand, text="A", bg=GREEN_LIGHT, fg=GREEN_DARK,
            font=("Segoe UI", 23, "bold"), width=2, height=1
        )
        mark.pack(side="left", padx=(0, 11))
        brand_text = tk.Frame(brand, bg=GREEN_DARK)
        brand_text.pack(side="left")
        tk.Label(
            brand_text, text="AidLink", bg=GREEN_DARK, fg=WHITE,
            font=("Segoe UI", 20, "bold")
        ).pack(anchor="w")
        tk.Label(
            brand_text, text="C O M M U N I T Y   S U P P O R T",
            bg=GREEN_DARK, fg="#a9c2b3", font=("Segoe UI", 7, "bold")
        ).pack(anchor="w", pady=(1, 0))

        tk.Label(
            self.sidebar, text="N A V I G A T I O N", bg=GREEN_DARK,
            fg="#8da99a", font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=25, pady=(0, 12))

        nav_items = [
            ("⌂   Home", self.show_dashboard),
            ("▦   Dashboard", self.show_dashboard),
            ("♡   Find requests", self.show_all_requests),
            ("♧   Donor network", self.show_donors),
            ("＋   Ask for help", self.show_submit),
            ("✧   AI Assist", self.show_ai_assist),
            ("☏   AI Chatbot", self.show_chatbot),
            ("ⓘ   About", self.show_about),
            ("◎   Campaigns", self.show_campaigns),
            ("▤   Analytics", self.show_analytics),
            ("♙   User accounts", self.show_user_accounts),
        ]
        self.nav_buttons = []
        for label, command in nav_items:
            self._sidebar_button(label, command)

        bottom = tk.Frame(
            self.sidebar, bg="#1b4b3b", highlightthickness=1,
            highlightbackground="#315d4d"
        )
        bottom.pack(side="bottom", fill="x", padx=15, pady=18)
        tk.Label(bottom, text="♡", bg="#1b4b3b", fg=GREEN_LIGHT,
                 font=("Segoe UI", 22, "bold")).pack(anchor="w", padx=14, pady=(10, 0))
        tk.Label(bottom, text="Small acts. Real impact.", bg="#1b4b3b",
                 fg=WHITE, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14)
        tk.Label(
            bottom, text="Stronger communities start\nwhen we help one another.",
            bg="#1b4b3b", fg="#b8c9bf", font=FONT_SMALL, justify="left"
        ).pack(anchor="w", padx=14, pady=(3, 12))

        mode = "DEMO MODE" if ai.is_demo_mode() else "AI CONNECTED"
        mode_color = "#e9c77a" if ai.is_demo_mode() else GREEN_LIGHT
        tk.Label(
            self.sidebar, text=mode, bg=GREEN_DARK, fg=mode_color,
            font=("Segoe UI", 8, "bold")
        ).pack(side="bottom", pady=(0, 5))

        self.content = tk.Frame(self.root, bg=self.theme_colors["background"])
        self.content.pack(side="right", fill="both", expand=True)

        # A slim top bar mirrors the website's header.
        self.topbar = tk.Frame(
            self.content, bg=WHITE, height=88,
            highlightthickness=1, highlightbackground=BORDER
        )
        self.topbar.pack(fill="x", side="top")
        self.topbar.pack_propagate(False)
        title_area = tk.Frame(self.topbar, bg=WHITE)
        title_area.pack(side="left", padx=38, pady=15)
        tk.Label(
            title_area, text="A I D L I N K   C O M M U N I T Y   P L A T F O R M",
            bg=WHITE, fg=GREEN_MAIN, font=("Segoe UI", 8, "bold")
        ).pack(anchor="w")
        tk.Label(
            title_area, text="Community support, made simple",
            bg=WHITE, fg=INK, font=("Segoe UI", 17, "bold")
        ).pack(anchor="w", pady=(2, 0))
        self.theme_button = tk.Button(
            self.topbar, text=("☾  Dark mode" if self.theme_name == "light" else "☀  Light mode"),
            command=self._toggle_theme, bg=WHITE, fg=GREEN_DARK,
            activebackground=MINT, relief="flat", borderwidth=0,
            padx=12, pady=8, cursor="hand2", font=("Segoe UI", 9, "bold")
        )
        self.theme_button.pack(side="right", padx=8, pady=22)
        if self.on_sign_out:
            tk.Button(
                self.topbar, text="Sign out", command=self._sign_out,
                bg=GREEN_DARK, fg=WHITE, activebackground=GREEN_MAIN,
                activeforeground=WHITE, relief="flat", borderwidth=0,
                padx=16, pady=9, cursor="hand2",
                font=("Segoe UI", 9, "bold")
            ).pack(side="right", padx=(8, 24), pady=22)
        tk.Label(
            self.topbar, text="●  DESKTOP APP",
            bg=WHITE, fg=GREY_TEXT, font=("Segoe UI", 8, "bold")
        ).pack(side="right", padx=12)

    def _build_floating_assistant(self):
        """Persistent circular AI launcher, anchored to the bottom-right."""
        self.assistant_button = tk.Button(
            self.root, text="✦", command=self.show_chatbot,
            bg=GREEN_MAIN, fg=WHITE, activebackground=GREEN_HOVER,
            activeforeground=WHITE, relief="flat", bd=0,
            font=("Segoe UI", 22, "bold"), cursor="hand2"
        )
        self.assistant_button.place(relx=1.0, rely=1.0, x=-28, y=-28,
                                    anchor="se", width=58, height=58)
        self.assistant_button.lift()

    def _apply_saved_theme(self):
        """Apply the saved palette before any widgets are created."""
        colors = self.theme_colors
        globals().update({
            "GREEN_DARK": colors["sidebar"], "GREEN_MAIN": colors["primary"],
            "GREEN_LIGHT": colors["accent"], "GREEN_HOVER": colors["sidebar_hover"],
            "WHITE": colors["surface"], "GREY_BG": colors["background"],
            "GREY_TEXT": colors["muted"], "BORDER": colors["border"],
            "INK": colors["text"], "MINT": colors["surface_alt"],
            "PANEL_BG": colors["surface"],
        })

    def _toggle_theme(self):
        """Switch the desktop palette and remember the preference locally."""
        self.theme_name = ui_theme.next_theme(self.theme_name)
        ui_theme.save_theme(self.theme_name)
        self.theme_colors = ui_theme.palette(self.theme_name)
        colors = self.theme_colors
        globals().update({
            "GREEN_DARK": colors["sidebar"], "GREEN_MAIN": colors["primary"],
            "GREEN_LIGHT": colors["accent"], "GREEN_HOVER": colors["sidebar_hover"],
            "WHITE": colors["surface"], "GREY_BG": colors["background"],
            "GREY_TEXT": colors["muted"], "BORDER": colors["border"],
            "INK": colors["text"], "MINT": colors["surface_alt"],
            "PANEL_BG": colors["surface"],
        })
        self._recolor_tree(self.root)
        self.theme_button.configure(
            text=("☾  Dark mode" if self.theme_name == "light" else "☀  Light mode"),
            bg=colors["surface"], fg=colors["text"])
        self.assistant_button.configure(bg=colors["primary"], fg="#FFFFFF")

    def _recolor_tree(self, widget):
        colors = self.theme_colors
        try:
            kind = widget.winfo_class()
            if kind in ("Frame", "Labelframe"):
                widget.configure(bg=colors["surface"] if widget.master and widget.master.winfo_class() not in ("Tk", "Toplevel") else colors["background"])
            elif kind == "Label":
                old = str(widget.cget("fg")).lower()
                fg = colors["muted"] if old in ("#718078", "#687a70", "#8da99a") else colors["text"]
                widget.configure(bg=colors["surface"], fg=fg)
            elif kind in ("Text", "Entry", "Listbox"):
                widget.configure(bg=colors["input"], fg=colors["text"], insertbackground=colors["text"])
            elif kind == "Button":
                old = str(widget.cget("bg")).lower()
                if old in ("#153f32", "#123d32", "#1b4b3b"):
                    widget.configure(bg=colors["sidebar"], fg="#FFFFFF")
                elif old in ("#2e7657", "#218653", "#205744"):
                    widget.configure(bg=colors["primary"], fg="#FFFFFF")
                else:
                    widget.configure(bg=colors["surface"], fg=colors["text"])
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            self._recolor_tree(child)

    def _sidebar_button(self, label, cmd):
        """Create a web-style sidebar navigation button."""
        btn = tk.Button(
            self.sidebar, text=label, command=cmd,
            bg=GREEN_DARK, fg="#c5d6cc", font=("Segoe UI", 10, "bold"),
            relief="flat", anchor="w", padx=18, pady=12,
            activebackground=GREEN_HOVER, activeforeground=WHITE,
            cursor="hand2", borderwidth=0
        )
        btn.pack(fill="x", padx=12, pady=3)
        btn.bind("<Enter>", lambda event: btn.config(bg=GREEN_HOVER, fg=WHITE))
        btn.bind("<Leave>", lambda event: btn.config(bg=GREEN_DARK, fg="#c5d6cc"))
        self.nav_buttons.append(btn)

    # ---------- Screen switching ----------
    def _clear_content(self):
        """Clear the current page while keeping the shared website-style top bar."""
        for widget in self.content.winfo_children():
            if widget is not getattr(self, "topbar", None):
                widget.destroy()

    def _set_screen(self, name):
        self.current_screen = name

    # ============================================================
    #  DASHBOARD
    # ============================================================
    def show_dashboard(self):
        """Web-inspired dashboard with a welcome hero, compact stats and activity."""
        self._set_screen("dashboard")
        self._clear_content()

        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=38, pady=28)

        stats = db.get_dashboard_stats()
        recent = db.get_all_requests()[:5]

        hero = tk.Frame(page, bg=GREEN_DARK, height=205)
        hero.pack(fill="x", pady=(0, 18))
        hero.pack_propagate(False)
        hero_copy = tk.Frame(hero, bg=GREEN_DARK)
        hero_copy.pack(side="left", fill="both", expand=True, padx=30, pady=25)
        tk.Label(
            hero_copy, text="WELCOME TO AIDLINK", bg=GREEN_DARK,
            fg=GREEN_LIGHT, font=("Segoe UI", 8, "bold")
        ).pack(anchor="w")
        tk.Label(
            hero_copy, text="When we connect,\ncommunities grow.",
            bg=GREEN_DARK, fg=WHITE, font=("Segoe UI", 25, "bold"),
            justify="left"
        ).pack(anchor="w", pady=(9, 5))
        tk.Label(
            hero_copy,
            text="Bring people who need support together with people ready to help.",
            bg=GREEN_DARK, fg="#c5d6cc", font=FONT_BODY
        ).pack(anchor="w")
        tk.Label(
            hero, text="♡", bg="#205744", fg=GREEN_LIGHT,
            font=("Segoe UI", 72, "bold"), width=4
        ).pack(side="right", padx=35, pady=30)

        stat_area = tk.Frame(page, bg=GREY_BG)
        stat_area.pack(fill="x", pady=(0, 18))
        stat_cards = [
            ("TOTAL REQUESTS", stats["total"], "Community needs"),
            ("OPEN REQUESTS", stats["open"], "Looking for support"),
            ("COMPLETED", stats["completed"], "Help delivered"),
            ("DONORS", stats["donors"], "Registered helpers"),
        ]
        for col, (label, value, note) in enumerate(stat_cards):
            card = tk.Frame(
                stat_area, bg=WHITE, highlightthickness=1,
                highlightbackground=BORDER
            )
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 8 if col < 2 else 0))
            tk.Label(card, text=label, bg=WHITE, fg=GREY_TEXT,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=18, pady=(15, 0))
            tk.Label(card, text=str(value), bg=WHITE, fg=GREEN_DARK,
                     font=("Segoe UI", 25, "bold")).pack(anchor="w", padx=18, pady=(2, 0))
            tk.Label(card, text=note, bg=WHITE, fg=GREY_TEXT,
                     font=("Segoe UI", 8)).pack(anchor="w", padx=18, pady=(0, 14))
            stat_area.columnconfigure(col, weight=1)

        lower = tk.Frame(page, bg=GREY_BG)
        lower.pack(fill="both", expand=True)

        activity = tk.Frame(
            lower, bg=WHITE, highlightthickness=1,
            highlightbackground=BORDER
        )
        activity.pack(side="left", fill="both", expand=True, padx=(0, 12))
        head = tk.Frame(activity, bg=WHITE)
        head.pack(fill="x", padx=20, pady=(18, 12))
        tk.Label(head, text="LATEST ACTIVITY", bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(head, text="Recent requests", bg=WHITE, fg=INK,
                 font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(3, 0))

        if recent:
            for request in recent:
                self._mini_request_row(activity, request)
        else:
            tk.Label(
                activity, text="Nothing here just yet.\nNew requests will appear here.",
                bg=WHITE, fg=GREY_TEXT, font=FONT_BODY, justify="center"
            ).pack(fill="x", pady=35)

        categories = tk.Frame(
            lower, bg="#e8eee4", width=225,
            highlightthickness=1, highlightbackground="#dce6d9"
        )
        categories.pack(side="right", fill="y")
        categories.pack_propagate(False)
        tk.Label(
            categories, text="WAYS TO HELP", bg="#e8eee4",
            fg=GREEN_MAIN, font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=18, pady=(20, 5))
        tk.Label(
            categories, text="Help comes in\nmany forms.",
            bg="#e8eee4", fg=GREEN_DARK,
            font=("Segoe UI", 16, "bold"), justify="left"
        ).pack(anchor="w", padx=18, pady=(0, 14))
        for icon, category, color in [
            ("🍞", "Food", GREEN_MAIN),
            ("♥", "Money", "#9a6a38"),
            ("♧", "Clothes", "#557b67"),
        ]:
            item = tk.Frame(categories, bg=WHITE)
            item.pack(fill="x", padx=13, pady=5)
            tk.Label(item, text=icon, bg=MINT, fg=color,
                     font=("Segoe UI", 14), width=3).pack(side="left", padx=8, pady=8)
            tk.Label(item, text=category, bg=WHITE, fg=INK,
                     font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Button(
            categories, text="＋  Create a request",
            command=self.show_submit, bg=GREEN_DARK, fg=WHITE,
            activebackground=GREEN_MAIN, activeforeground=WHITE,
            relief="flat", borderwidth=0, cursor="hand2",
            font=("Segoe UI", 9, "bold"), padx=12, pady=10
        ).pack(fill="x", padx=13, pady=(18, 7))
        tk.Button(
            categories, text="↗  Back up data",
            command=self._backup_database, bg=WHITE, fg=GREEN_DARK,
            activebackground=MINT, activeforeground=GREEN_DARK,
            relief="flat", borderwidth=1, cursor="hand2",
            font=("Segoe UI", 9, "bold"), padx=12, pady=9
        ).pack(fill="x", padx=13, pady=(0, 10))

    def _draw_bar_chart(self, canvas, data):
        """Draw a simple horizontal bar chart using Canvas."""
        canvas.update_idletasks()
        width = max(canvas.winfo_width(), 600)
        max_val = max(data.values()) if data and max(data.values()) > 0 else 1

        colors = {"Food": "#388e3c", "Money": "#1565c0", "Clothes": "#6a1b9a"}
        y = 10
        bar_h = 30
        gap = 15

        for label, value in data.items():
            # Label
            canvas.create_text(10, y + bar_h / 2, text=label, anchor="w",
                               font=("Segoe UI", 10, "bold"), fill="#333")
            # Bar
            bar_w = int((value / max_val) * (width - 200))
            canvas.create_rectangle(
                100, y, 100 + bar_w, y + bar_h,
                fill=colors.get(label, GREEN_MAIN), outline=""
            )
            # Value
            canvas.create_text(105 + bar_w, y + bar_h / 2, text=str(value),
                               anchor="w", font=("Segoe UI", 10, "bold"),
                               fill=colors.get(label, GREEN_MAIN))
            y += bar_h + gap

    def _mini_request_row(self, parent, r):
        """Small row used in the recent requests preview."""
        row = tk.Frame(parent, bg=WHITE, highlightthickness=0)
        row.pack(fill="x", padx=18, pady=3)
        tk.Label(row, text=f"#{r['id']}", bg=WHITE, fg=GREY_TEXT,
                 font=FONT_SMALL, width=5).pack(side="left", padx=8)
        tk.Label(row, text=r["category"], bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 10, "bold"), width=10).pack(side="left")
        tk.Label(row, text=r["full_name"], bg=WHITE, fg="#222",
                 font=FONT_BODY, width=20, anchor="w").pack(side="left")
        tk.Label(row, text=r["location"], bg=WHITE, fg=GREY_TEXT,
                 font=FONT_SMALL, width=20, anchor="w").pack(side="left")
        status_color = GREEN_MAIN if r["status"] == "Open" else "#ef6c00"
        tk.Label(row, text=r["status"], bg=WHITE, fg=status_color,
                 font=("Segoe UI", 9, "bold")).pack(side="right", padx=10)

    # ============================================================
    #  SUBMIT REQUEST
    # ============================================================
    def show_submit(self):
        """Form to submit a new assistance request."""
        self._set_screen("submit")
        self._clear_content()

        tk.Label(self.content, text="ASK YOUR COMMUNITY", bg=GREY_BG, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=38, pady=(26, 3))
        tk.Label(self.content, text="What support would make a difference?",
                 bg=GREY_BG, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=38, pady=(0, 5))
        tk.Label(self.content, text="Share the details helpers need to understand your request.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=38)

        form = tk.Frame(self.content, bg=WHITE, highlightthickness=1,
                        highlightbackground=BORDER)
        form.pack(padx=38, pady=22, fill="x")

        fields = tk.Frame(form, bg=WHITE)
        fields.pack(fill="x", padx=30, pady=28)

        tk.Label(fields, text="Full Name *", bg=WHITE, fg="#333",
                 font=FONT_BODY).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.ent_name = tk.Entry(fields, font=FONT_BODY, relief="solid",
                                 bd=1, width=60)
        self.ent_name.grid(row=1, column=0, sticky="we", pady=(0, 15), ipady=5)

        tk.Label(fields, text="Assistance Category *", bg=WHITE, fg="#333",
                 font=FONT_BODY).grid(row=2, column=0, sticky="w", pady=(0, 4))
        self.cmb_category = ttk.Combobox(
            fields, values=["Food", "Money", "Clothes"],
            state="readonly", font=FONT_BODY, width=58
        )
        self.cmb_category.grid(row=3, column=0, sticky="we", pady=(0, 15), ipady=4)

        tk.Label(fields, text="Location *", bg=WHITE, fg="#333",
                 font=FONT_BODY).grid(row=4, column=0, sticky="w", pady=(0, 4))
        self.ent_location = tk.Entry(fields, font=FONT_BODY, relief="solid",
                                     bd=1, width=60)
        self.ent_location.grid(row=5, column=0, sticky="we", pady=(0, 15), ipady=5)

        tk.Label(fields, text="Description of the Problem *", bg=WHITE,
                 fg="#333", font=FONT_BODY).grid(row=6, column=0, sticky="w", pady=(0, 4))
        self.txt_desc = tk.Text(fields, height=6, width=60, font=FONT_BODY,
                                relief="solid", bd=1)
        self.txt_desc.grid(row=7, column=0, sticky="we", pady=(0, 15))

        fields.columnconfigure(0, weight=1)

        tk.Button(
            form, text="  Submit Request  ", command=self._submit_request,
            bg=GREEN_MAIN, fg=WHITE, font=("Segoe UI", 11, "bold"),
            relief="flat", padx=20, pady=10, cursor="hand2",
            activebackground=GREEN_HOVER, activeforeground=WHITE, borderwidth=0
        ).pack(anchor="e", padx=25, pady=(0, 25))

    def _submit_request(self):
        """Validate the form and save a new request to the database."""
        name = self.ent_name.get().strip()
        category = self.cmb_category.get().strip()
        location = self.ent_location.get().strip()
        description = self.txt_desc.get("1.0", "end").strip()

        errors = []
        if not name:
            errors.append("• Full name is required")
        if not category:
            errors.append("• Category is required")
        if not location:
            errors.append("• Location is required")
        if category and category not in ("Food", "Money", "Clothes"):
            errors.append("• Please choose a valid assistance category")
        if len(name) > 100:
            errors.append("• Full name must be 100 characters or fewer")
        if len(location) > 120:
            errors.append("• Location must be 120 characters or fewer")
        if not description:
            errors.append("• Description is required")
        elif len(description) < 10:
            errors.append("• Description must be at least 10 characters")
        elif len(description) > 2000:
            errors.append("• Description must be 2,000 characters or fewer")

        if errors:
            messagebox.showwarning("Incomplete Form", "\n".join(errors))
            return

        db.add_request(name, category, location, description)
        messagebox.showinfo("Success", "Request submitted successfully!")
        self.show_all_requests()

    # ============================================================
    #  ALL REQUESTS
    # ============================================================
    def show_all_requests(self):
        """Table of all requests with filters, search, and actions."""
        self._set_screen("all")
        self._clear_content()

        top = tk.Frame(self.content, bg=GREY_BG)
        top.pack(fill="x", padx=25, pady=(20, 10))
        tk.Label(top, text="All Requests", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(side="left")

        self.lbl_count = tk.Label(top, text="", bg=GREY_BG,
                                  fg=GREY_TEXT, font=FONT_SMALL)
        self.lbl_count.pack(side="right", pady=(8, 0))

        # Filter card
        filter_card = tk.Frame(self.content, bg=WHITE,
                               highlightthickness=1, highlightbackground=BORDER)
        filter_card.pack(fill="x", padx=25, pady=(0, 12))

        inner = tk.Frame(filter_card, bg=WHITE)
        inner.pack(fill="x", padx=15, pady=12)

        tk.Label(inner, text="🔍", bg=WHITE, fg=GREY_TEXT,
                 font=("Segoe UI", 11)).pack(side="left")
        self.ent_search = tk.Entry(inner, width=26, font=FONT_BODY,
                                   relief="flat", bg="#f1f3f5")
        self.ent_search.pack(side="left", padx=(4, 15), ipady=6)
        self.ent_search.insert(0, SEARCH_PLACEHOLDER)
        self.ent_search.config(fg="#9aa0a6")
        self.ent_search.bind("<FocusIn>", self._clear_search_placeholder)
        self.ent_search.bind("<FocusOut>", self._restore_search_placeholder)
        self.ent_search.bind("<KeyRelease>", lambda e: self._load_requests_table())

        tk.Label(inner, text="Category", bg=WHITE, fg=GREY_TEXT,
                 font=FONT_SMALL).pack(side="left", padx=(0, 4))
        self.cmb_filter_cat = ttk.Combobox(
            inner, values=["All", "Food", "Money", "Clothes"],
            state="readonly", width=10, font=FONT_BODY
        )
        self.cmb_filter_cat.set("All")
        self.cmb_filter_cat.pack(side="left", padx=(0, 15))
        self.cmb_filter_cat.bind("<<ComboboxSelected>>", lambda e: self._load_requests_table())

        tk.Label(inner, text="Status", bg=WHITE, fg=GREY_TEXT,
                 font=FONT_SMALL).pack(side="left", padx=(0, 4))
        self.cmb_filter_status = ttk.Combobox(
            inner, values=["All", "Open", "Under Review", "Approved", "Matched", "Completed", "Rejected"],
            state="readonly", width=10, font=FONT_BODY
        )
        self.cmb_filter_status.set("All")
        self.cmb_filter_status.pack(side="left", padx=(0, 15))
        self.cmb_filter_status.bind("<<ComboboxSelected>>", lambda e: self._load_requests_table())

        tk.Button(inner, text="✕ Clear", command=self._clear_filters,
                  bg="#eceff1", fg="#37474f", font=("Segoe UI", 9, "bold"),
                  relief="flat", padx=10, pady=5, cursor="hand2",
                  borderwidth=0).pack(side="left")

        tk.Button(inner, text="⟳", command=self._load_requests_table,
                  bg="#eceff1", fg="#37474f", font=("Segoe UI", 11, "bold"),
                  relief="flat", padx=10, pady=3, cursor="hand2",
                  borderwidth=0).pack(side="left", padx=(6, 0))

        tk.Button(inner, text="⬇ Export CSV", command=self._export_csv,
                  bg="#eceff1", fg="#37474f", font=("Segoe UI", 9, "bold"),
                  relief="flat", padx=10, pady=5, cursor="hand2",
                  borderwidth=0).pack(side="left", padx=(6, 0))
        tk.Button(inner, text="📄 Export PDF", command=self._export_pdf,
                  bg=MINT, fg=GREEN_DARK, font=("Segoe UI", 9, "bold"),
                  relief="flat", padx=10, pady=5, cursor="hand2",
                  borderwidth=0).pack(side="left", padx=(6, 0))

        # Table card
        table_frame = tk.Frame(self.content, bg=WHITE,
                               highlightthickness=1, highlightbackground=BORDER)
        table_frame.pack(fill="both", expand=True, padx=25, pady=(0, 15))

        columns = ("id", "name", "category", "location", "status", "date")
        self.tree = ttk.Treeview(table_frame, columns=columns,
                                 show="headings", selectmode="browse")

        style = ttk.Style()
        style.configure("Treeview", font=FONT_BODY, rowheight=30)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background=GREEN_DARK, foreground=WHITE)

        headings = {
            "id": ("ID", 45),
            "name": ("Name", 150),
            "category": ("Category", 95),
            "location": ("Location", 150),
            "status": ("Status", 95),
            "date": ("Submitted", 135),
        }
        for col, (text, width) in headings.items():
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w")

        self.tree.tag_configure("odd", background="#fafbfc")
        self.tree.tag_configure("even", background=WHITE)
        self.tree.tag_configure("open", foreground="#2e7d32")
        self.tree.tag_configure("completed", foreground="#8a8a8a")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical",
                                  command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_select_request)
        self.tree.bind("<Double-1>", self._open_request_detail)

        # Action buttons
        btn_frame = tk.Frame(self.content, bg=GREY_BG)
        btn_frame.pack(fill="x", padx=25, pady=(0, 20))

        for label, status, color in [("Review", "Under Review", "#547c9b"), ("Approve", "Approved", GREEN_DARK), ("Matched", "Matched", "#6d7f38"), ("Reject", "Rejected", "#a94442")]:
            tk.Button(btn_frame, text=label, command=lambda value=status: self._set_status(value),
                      bg=color, fg=WHITE, font=("Segoe UI", 9, "bold"),
                      relief="flat", padx=10, pady=8, cursor="hand2",
                      borderwidth=0).pack(side="left", padx=3)
        tk.Button(btn_frame, text="✓ Mark Completed",
                  command=lambda: self._set_status("Completed"),
                  bg=GREEN_MAIN, fg=WHITE, font=("Segoe UI", 10, "bold"),
                  relief="flat", padx=15, pady=8, cursor="hand2",
                  borderwidth=0).pack(side="left", padx=5)
        tk.Button(btn_frame, text="↺ Reopen",
                  command=lambda: self._set_status("Open"),
                  bg="#ef6c00", fg=WHITE, font=("Segoe UI", 10, "bold"),
                  relief="flat", padx=15, pady=8, cursor="hand2",
                  borderwidth=0).pack(side="left", padx=5)
        tk.Button(btn_frame, text="🗑 Delete",
                  command=self._delete_selected,
                  bg="#c62828", fg=WHITE, font=("Segoe UI", 10, "bold"),
                  relief="flat", padx=15, pady=8, cursor="hand2",
                  borderwidth=0).pack(side="left", padx=5)

        self._load_requests_table()

    def _clear_search_placeholder(self, event):
        if self.ent_search.get() == SEARCH_PLACEHOLDER:
            self.ent_search.delete(0, "end")
            self.ent_search.config(fg="#222")

    def _restore_search_placeholder(self, event):
        if not self.ent_search.get().strip():
            self.ent_search.insert(0, SEARCH_PLACEHOLDER)
            self.ent_search.config(fg="#9aa0a6")

    def _clear_filters(self):
        """Reset all filters and reload."""
        self.ent_search.delete(0, "end")
        self.ent_search.insert(0, SEARCH_PLACEHOLDER)
        self.ent_search.config(fg="#9aa0a6")
        self.cmb_filter_cat.set("All")
        self.cmb_filter_status.set("All")
        self._load_requests_table()

    def _load_requests_table(self):
        """Load requests from DB and apply current filters."""
        if not hasattr(self, "tree"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)

        raw_search = self.ent_search.get().strip().lower()
        search = "" if raw_search == SEARCH_PLACEHOLDER.lower() else raw_search
        cat = self.cmb_filter_cat.get()
        status = self.cmb_filter_status.get()

        all_reqs = db.get_all_requests()
        shown = 0
        for i, r in enumerate(all_reqs):
            if cat != "All" and r["category"] != cat:
                continue
            if status != "All" and r["status"] != status:
                continue
            if search and search not in (
                r["full_name"].lower() + " " + r["location"].lower() +
                " " + r["category"].lower() + " " + r["status"].lower() +
                " " + r["description"].lower()
            ):
                continue

            tags = ["odd" if i % 2 else "even"]
            tags.append("open" if r["status"] == "Open" else "completed")
            self.tree.insert("", "end", iid=str(r["id"]), tags=tuple(tags),
                             values=(r["id"], r["full_name"], r["category"],
                                     r["location"], r["status"], r["date_submitted"]))
            shown += 1

        self.lbl_count.config(text=f"Showing {shown} of {len(all_reqs)} requests")

    def _on_select_request(self, event):
        sel = self.tree.selection()
        self.selected_request_id = int(sel[0]) if sel else None

    def _open_request_detail(self, event=None):
        """Open a website-inspired request detail window."""
        if self.selected_request_id is None:
            return
        request = db.get_request(self.selected_request_id)
        if not request:
            return
        win = tk.Toplevel(self.root)
        win.title(f"AidLink | Request #{request['id']}")
        win.configure(bg=GREY_BG)
        win.geometry("700x560")
        panel = tk.Frame(win, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
        panel.pack(fill="both", expand=True, padx=22, pady=22)
        tk.Label(panel, text=f"COMMUNITY REQUEST  ·  #{request['id']}", bg=WHITE,
                 fg=GREEN_MAIN, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=25, pady=(24, 5))
        tk.Label(panel, text=f"{request['category']} assistance", bg=WHITE,
                 fg=GREEN_DARK, font=("Segoe UI", 23, "bold")).pack(anchor="w", padx=25)
        tk.Label(panel, text=request["status"].upper(), bg=MINT, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold"), padx=12, pady=6).pack(anchor="w", padx=25, pady=(10, 18))
        details = tk.Frame(panel, bg="#f7f9f5")
        details.pack(fill="x", padx=25, pady=(0, 18))
        for label, value in [("LOCATION", request["location"]), ("SHARED BY", request["full_name"]), ("DATE SHARED", request["date_submitted"])]:
            cell = tk.Frame(details, bg="#f7f9f5")
            cell.pack(side="left", fill="x", expand=True, padx=12, pady=13)
            tk.Label(cell, text=label, bg="#f7f9f5", fg=GREY_TEXT, font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(cell, text=value, bg="#f7f9f5", fg=INK, font=("Segoe UI", 10, "bold"),
                     wraplength=170).pack(anchor="w", pady=(4, 0))
        tk.Label(panel, text="WHAT IS NEEDED", bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=25)
        tk.Label(panel, text=request["description"], bg=WHITE, fg=INK, font=FONT_BODY,
                 wraplength=600, justify="left", anchor="nw").pack(fill="both", expand=True, padx=25, pady=(8, 20))
        actions = tk.Frame(panel, bg=WHITE)
        actions.pack(fill="x", padx=25, pady=(0, 22))
        tk.Button(actions, text="Find matching donors",
                  command=lambda rid=request["id"]: self.show_matching_donors(rid),
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", borderwidth=0,
                  padx=16, pady=9, cursor="hand2").pack(side="left")
        tk.Button(actions, text="Close", command=win.destroy, bg=GREEN_DARK, fg=WHITE,
                  relief="flat", borderwidth=0, padx=18, pady=9, cursor="hand2").pack(side="right")

    def show_matching_donors(self, request_id):
        """Display registered donors whose categories match a request."""
        request = db.get_request(request_id)
        if not request:
            messagebox.showerror("Request not found", "This request is no longer available.")
            return

        matches = db.get_matching_donors(request_id)
        win = tk.Toplevel(self.root)
        win.title(f"AidLink | Donor matches for request #{request_id}")
        win.configure(bg=GREY_BG)
        win.geometry("700x520")
        win.minsize(560, 400)

        tk.Label(win, text="SMART DONOR MATCHING", bg=GREY_BG, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=24, pady=(22, 3))
        tk.Label(win, text=f"Matching helpers for {request['category']}",
                 bg=GREY_BG, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=24)
        tk.Label(win, text=f"Request location: {request['location']}",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=24, pady=(4, 14))

        body = tk.Frame(win, bg=GREY_BG)
        body.pack(fill="both", expand=True, padx=24, pady=(0, 18))
        if not matches:
            panel = tk.Frame(body, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
            panel.pack(fill="x", pady=8)
            tk.Label(panel, text="No matching donors yet", bg=WHITE, fg=GREEN_DARK,
                     font=FONT_H2).pack(anchor="w", padx=20, pady=(18, 5))
            tk.Label(panel, text="Register donors who support this category, then check again.",
                     bg=WHITE, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=20, pady=(0, 18))
        else:
            for donor in matches:
                panel = tk.Frame(body, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
                panel.pack(fill="x", pady=6)
                tk.Label(panel, text=donor["organization"] or donor["name"],
                         bg=WHITE, fg=GREEN_DARK, font=FONT_H2).pack(anchor="w", padx=18, pady=(13, 2))
                tk.Label(panel, text=f"{donor['name']}  ·  {donor['location'] or 'Location not listed'}",
                         bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", padx=18)
                tk.Label(panel, text=donor["categories"], bg=WHITE, fg=GREEN_MAIN,
                         font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=18, pady=(6, 2))
                tk.Label(panel, text=f"{donor['match_score']}% category/location fit  ·  {donor['match_reason']}",
                         bg=WHITE, fg=INK, font=FONT_BODY, wraplength=620,
                         justify="left").pack(anchor="w", padx=18, pady=(0, 13))

        tk.Label(win, text="Matching is a suggestion only. Confirm availability and details directly.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", padx=24, pady=(0, 18))

    def _set_status(self, status):
        """Change status with confirmation."""
        if self.selected_request_id is None:
            messagebox.showinfo("Select a request", "Please select a request first.")
            return
        if not messagebox.askyesno("Confirm", f"Mark this request as {status}?"):
            return
        features.set_request_status(self.selected_request_id, status, note='Updated by administrator')
        self._load_requests_table()
        messagebox.showinfo("Updated", f"Request marked as {status}.")

    def _delete_selected(self):
        if self.selected_request_id is None:
            messagebox.showinfo("Select a request", "Please select a request first.")
            return
        if messagebox.askyesno("Confirm Delete",
                               "Delete this request permanently?"):
            db.delete_request(self.selected_request_id)
            self.selected_request_id = None
            self._load_requests_table()

    def _backup_database(self):
        """Let the user save a safe copy of the local SQLite database."""
        source = db.DB_FILE
        if not os.path.exists(source):
            messagebox.showwarning("No data file", "The AidLink database has not been created yet.")
            return
        destination = filedialog.asksaveasfilename(
            title="Back up AidLink data",
            defaultextension=".db",
            initialfile="aidlink_backup.db",
            filetypes=[("SQLite database", "*.db"), ("All files", "*.*")]
        )
        if not destination:
            return
        try:
            import shutil
            if os.path.abspath(source) == os.path.abspath(destination):
                messagebox.showwarning("Choose another file", "The backup must be saved to a different file.")
                return
            shutil.copy2(source, destination)
            messagebox.showinfo("Backup complete", f"Your data backup was saved to:\\n{destination}")
        except Exception as error:
            messagebox.showerror("Backup failed", str(error))

    def _export_pdf(self):
        """Export all requests to a formatted PDF report."""
        path = filedialog.asksaveasfilename(
            title="Save AidLink report",
            defaultextension=".pdf",
            initialfile="aidlink_requests_report.pdf",
            filetypes=[("PDF document", "*.pdf")]
        )
        if not path:
            return
        try:
            reports.export_requests_pdf(path, db.get_all_requests(), db.get_all_donors())
            messagebox.showinfo("PDF created", f"Report saved successfully:\\n{path}")
        except Exception as error:
            messagebox.showerror("PDF export failed", str(error))

    def _export_csv(self):
        """Export all requests to a CSV file."""
        rows = db.get_all_requests()
        if not rows:
            messagebox.showinfo("No data", "There are no requests to export.")
            return
        try:
            with open("aidlink_requests.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["ID", "Name", "Category", "Location", "Status",
                            "Date", "Description"])
                for r in rows:
                    w.writerow([r["id"], r["full_name"], r["category"],
                                r["location"], r["status"], r["date_submitted"],
                                r["description"]])
            messagebox.showinfo("Exported", "Saved as aidlink_requests.csv")
        except Exception as e:
            messagebox.showerror("Export failed", str(e))

    # ============================================================
    #  AI ASSIST
    # ============================================================
    # ============================================================
    #  DONOR NETWORK
    # ============================================================
    def show_donors(self):
        """Show donor cards inspired by the website directory."""
        self._set_screen("donors")
        self._clear_content()
        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=38, pady=28)
        tk.Label(page, text="COMMUNITY NETWORK", bg=GREY_BG, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        head = tk.Frame(page, bg=GREY_BG)
        head.pack(fill="x", pady=(4, 8))
        tk.Label(head, text="Meet the helpers", bg=GREY_BG, fg=GREEN_DARK,
                 font=FONT_TITLE).pack(side="left")
        tk.Button(head, text="＋ Register a donor", command=self.show_add_donor,
                  bg=GREEN_DARK, fg=WHITE, relief="flat", borderwidth=0,
                  padx=15, pady=9, font=("Segoe UI", 9, "bold"),
                  cursor="hand2").pack(side="right")
        tk.Label(page, text="Explore people and organizations ready to support the community.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", pady=(0, 15))
        donors = db.get_all_donors()
        if not donors:
            empty = tk.Frame(page, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
            empty.pack(fill="x", pady=10)
            tk.Label(empty, text="♡", bg=WHITE, fg=GREEN_MAIN, font=("Segoe UI", 34, "bold")).pack(pady=(20, 3))
            tk.Label(empty, text="The donor network is growing.", bg=WHITE, fg=GREEN_DARK,
                     font=("Segoe UI", 15, "bold")).pack()
            tk.Label(empty, text="Register the first community donor profile.",
                     bg=WHITE, fg=GREY_TEXT, font=FONT_BODY).pack(pady=(4, 20))
            return
        grid = tk.Frame(page, bg=GREY_BG)
        grid.pack(fill="both", expand=True)
        for col in range(3):
            grid.columnconfigure(col, weight=1)
        for i, donor in enumerate(donors):
            row, col = divmod(i, 3)
            card = tk.Frame(grid, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
            card.grid(row=row, column=col, sticky="nsew", padx=8, pady=8)
            tk.Label(card, text=(donor["name"][:1] or "?").upper(), bg=MINT, fg=GREEN_DARK,
                     font=("Segoe UI", 17, "bold"), width=3, height=1).pack(anchor="w", padx=17, pady=(17, 10))
            tk.Label(card, text="COMMUNITY DONOR", bg=WHITE, fg=GREEN_MAIN,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=17)
            tk.Label(card, text=donor["organization"] or donor["name"], bg=WHITE, fg=INK,
                     font=("Segoe UI", 13, "bold"), wraplength=210, justify="left").pack(anchor="w", padx=17, pady=(5, 2))
            tk.Label(card, text=donor["location"] or "Location not listed", bg=WHITE,
                     fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", padx=17)
            tk.Label(card, text=donor["categories"], bg=WHITE, fg=GREEN_MAIN,
                     font=("Segoe UI", 8, "bold"), wraplength=210).pack(anchor="w", padx=17, pady=12)
            tk.Button(card, text="View profile  →",
                      command=lambda donor_id=donor["id"]: self.show_donor_detail(donor_id),
                      bg=MINT, fg=GREEN_DARK, relief="flat", borderwidth=0,
                      padx=12, pady=8, font=("Segoe UI", 8, "bold"),
                      cursor="hand2").pack(anchor="w", padx=17, pady=(0, 17))

    def show_add_donor(self):
        """Donor registration form."""
        self._set_screen("add_donor")
        self._clear_content()
        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=38, pady=28)
        tk.Label(page, text="JOIN THE COMMUNITY NETWORK", bg=GREY_BG, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(page, text="Register a donor", bg=GREY_BG, fg=GREEN_DARK,
                 font=FONT_TITLE).pack(anchor="w", pady=(4, 5))
        tk.Label(page, text="Add a person or organization willing to offer support.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w")
        panel = tk.Frame(page, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
        panel.pack(fill="x", pady=18)
        fields = tk.Frame(panel, bg=WHITE)
        fields.pack(fill="x", padx=28, pady=24)
        def entry(label, row):
            tk.Label(fields, text=label, bg=WHITE, fg=INK,
                     font=("Segoe UI", 9, "bold")).grid(row=row, column=0, sticky="w", pady=(8, 4))
            box = tk.Entry(fields, font=FONT_BODY, relief="solid", bd=1)
            box.grid(row=row+1, column=0, sticky="ew", ipady=6)
            return box
        self.donor_name = entry("Contact person's name *", 0)
        self.donor_org = entry("Organization or business (optional)", 2)
        self.donor_location = entry("Location", 4)
        self.donor_contact = entry("Public contact (optional)", 6)
        tk.Label(fields, text="Support categories *", bg=WHITE, fg=INK,
                 font=("Segoe UI", 9, "bold")).grid(row=8, column=0, sticky="w", pady=(12, 5))
        self.donor_categories = {}
        checks = tk.Frame(fields, bg=WHITE)
        checks.grid(row=9, column=0, sticky="w")
        for category in ("Food", "Money", "Clothes"):
            variable = tk.BooleanVar(value=False)
            self.donor_categories[category] = variable
            tk.Checkbutton(checks, text=category, variable=variable, bg=WHITE,
                           fg=INK, activebackground=WHITE, selectcolor=MINT,
                           font=FONT_BODY).pack(side="left", padx=(0, 18))
        tk.Label(fields, text="About this donor", bg=WHITE, fg=INK,
                 font=("Segoe UI", 9, "bold")).grid(row=10, column=0, sticky="w", pady=(12, 4))
        self.donor_about = tk.Text(fields, height=4, font=FONT_BODY, relief="solid", bd=1)
        self.donor_about.grid(row=11, column=0, sticky="ew")
        fields.columnconfigure(0, weight=1)
        tk.Button(panel, text="Save donor profile", command=self._save_donor,
                  bg=GREEN_DARK, fg=WHITE, relief="flat", borderwidth=0,
                  padx=18, pady=10, font=("Segoe UI", 9, "bold"),
                  cursor="hand2").pack(anchor="e", padx=28, pady=(0, 22))

    def _save_donor(self):
        name = self.donor_name.get().strip()
        categories = [category for category, var in self.donor_categories.items() if var.get()]
        if not name or not categories:
            messagebox.showwarning("Missing information", "Enter a donor name and choose at least one support category.")
            return
        try:
            db.add_donor(name, self.donor_org.get().strip(), self.donor_location.get().strip(),
                         ", ".join(categories), self.donor_about.get("1.0", "end").strip(),
                         self.donor_contact.get().strip())
        except Exception as error:
            messagebox.showerror("Could not save donor", str(error))
            return
        messagebox.showinfo("Saved", "Donor profile added.")
        self.show_donors()

    def show_donor_detail(self, donor_id):
        donor = db.get_donor(donor_id)
        if not donor:
            messagebox.showerror("Not found", "Donor profile not found.")
            return
        self._set_screen("donor_detail")
        self._clear_content()
        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=38, pady=28)
        panel = tk.Frame(page, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
        panel.pack(fill="x", padx=10, pady=10)
        tk.Label(panel, text=(donor["name"][:1] or "?").upper(), bg=MINT, fg=GREEN_DARK,
                 font=("Segoe UI", 24, "bold"), width=3, height=2).pack(anchor="w", padx=28, pady=(25, 12))
        tk.Label(panel, text="AIDLINK DONOR", bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=28)
        tk.Label(panel, text=donor["organization"] or donor["name"], bg=WHITE,
                 fg=GREEN_DARK, font=("Segoe UI", 22, "bold")).pack(anchor="w", padx=28, pady=(5, 2))
        tk.Label(panel, text=f"Profile managed by {donor['name']}  ·  {donor['location'] or 'Location not listed'}",
                 bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", padx=28)
        tk.Label(panel, text=donor["about"] or "This donor is part of the AidLink community and is ready to explore ways to help.",
                 bg=WHITE, fg=INK, font=FONT_BODY, wraplength=700, justify="left").pack(anchor="w", padx=28, pady=(18, 15))
        tk.Label(panel, text="SUPPORT CATEGORIES", bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=28)
        tk.Label(panel, text=donor["categories"], bg=MINT, fg=GREEN_DARK,
                 font=("Segoe UI", 9, "bold"), padx=12, pady=8).pack(anchor="w", padx=28, pady=(7, 14))
        if donor["contact"]:
            tk.Label(panel, text=f"Public contact: {donor['contact']}", bg=WHITE,
                     fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=28, pady=(0, 16))
        tk.Button(panel, text="← Back to donor network", command=self.show_donors,
                  bg=GREEN_DARK, fg=WHITE, relief="flat", borderwidth=0,
                  padx=16, pady=9, font=("Segoe UI", 9, "bold"),
                  cursor="hand2").pack(anchor="w", padx=28, pady=(0, 25))

    def show_ai_assist(self):
        """Screen for running AI analysis on a selected request."""
        self._set_screen("ai")
        self._clear_content()

        tk.Label(self.content, text="AI Assist", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=25, pady=(20, 5))
        tk.Label(self.content,
                 text="Select a request and click 'Analyze with AI' to get help understanding it.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=25)

        top = tk.Frame(self.content, bg=GREY_BG)
        top.pack(fill="x", padx=25, pady=15)
        tk.Label(top, text="Request:", bg=GREY_BG, font=FONT_BODY).pack(side="left")

        self.ai_combo = ttk.Combobox(top, state="readonly", width=60,
                                     font=FONT_BODY)
        self.ai_combo.pack(side="left", padx=10)
        self._refresh_ai_combo()
        self.ai_combo.bind("<<ComboboxSelected>>", self._on_ai_selected)

        self.btn_analyze = tk.Button(
            top, text="🤖 Analyze with AI",
            command=self._run_ai_analysis,
            bg=GREEN_MAIN, fg=WHITE, font=("Segoe UI", 10, "bold"),
            relief="flat", padx=15, pady=6, cursor="hand2",
            borderwidth=0
        )
        self.btn_analyze.pack(side="left", padx=5)

        self.ai_panel = tk.Frame(self.content, bg=WHITE,
                                 highlightthickness=1, highlightbackground=BORDER)
        self.ai_panel.pack(fill="both", expand=True, padx=25, pady=(0, 20))

        self.ai_text = tk.Text(self.ai_panel, wrap="word", font=FONT_BODY,
                               bg=WHITE, fg="#222", relief="flat",
                               padx=20, pady=20, state="disabled")
        scrollbar = ttk.Scrollbar(self.ai_panel, orient="vertical",
                                  command=self.ai_text.yview)
        self.ai_text.configure(yscrollcommand=scrollbar.set)
        self.ai_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Text tags for nicer formatting
        self.ai_text.tag_configure("h", font=("Segoe UI", 11, "bold"),
                                   foreground=GREEN_DARK)
        self.ai_text.tag_configure("k", font=("Segoe UI", 10, "bold"),
                                   foreground="#333")
        self.ai_text.tag_configure("demo", foreground="#c62828",
                                   font=("Segoe UI", 9, "bold"))

        self._write_ai_text(
            "Select a request above and click 'Analyze with AI'.\n\n"
            "The AI will summarize the request, suggest donor types, "
            "identify missing information, and recommend next steps.\n\n"
            "Note: The AI does not approve requests or verify anyone."
        )

    def _refresh_ai_combo(self):
        all_reqs = db.get_all_requests()
        values = [
            f"#{r['id']} — {r['full_name']} ({r['category']}, {r['location']})"
            for r in all_reqs
        ]
        self.ai_combo["values"] = values
        self.ai_combo.set(values[0] if values else "")

    def _on_ai_selected(self, event):
        """When a request is selected, show any saved analysis immediately."""
        sel = self.ai_combo.get().strip()
        if not sel:
            return
        try:
            req_id = int(sel.split("—")[0].strip().replace("#", ""))
        except ValueError:
            return
        req = db.get_request(req_id)
        if not req:
            return
        if req.get("ai_summary"):
            self._write_ai_text(
                f"(Saved analysis)\n\n"
                f"REQUEST #{req_id}\n"
                f"{'─' * 55}\n"
                f"Requester : {req['full_name']}\n"
                f"Category  : {req['category']}\n"
                f"Location  : {req['location']}\n"
                f"Status    : {req['status']}\n"
                f"Submitted : {req['date_submitted']}\n"
                f"Description: {req['description']}\n\n"
                f"{'─' * 55}\n"
                f"🧾 SUMMARY\n{req['ai_summary']}\n\n"
                f"📂 IDENTIFIED CATEGORY\n{req['ai_category']}\n\n"
                f"❓ MISSING INFORMATION\n{req['ai_missing_info']}\n\n"
                f"🤝 SUGGESTED DONOR TYPES\n{req['ai_donors']}\n\n"
                f"➡ NEXT STEPS\n{req['ai_next_steps']}"
            )

    def _write_ai_text(self, text):
        """Replace the AI text area contents."""
        self.ai_text.config(state="normal")
        self.ai_text.delete("1.0", "end")
        self.ai_text.insert("1.0", text)
        self.ai_text.config(state="disabled")

    def _write_ai_structured(self, req_id, req, analysis):
        """Write AI results with bold headers and colors."""
        self.ai_text.config(state="normal")
        self.ai_text.delete("1.0", "end")

        self.ai_text.insert("end", f"REQUEST #{req_id}\n", "h")
        self.ai_text.insert("end", "─" * 55 + "\n")
        self.ai_text.insert("end", f"Requester : {req['full_name']}\n")
        self.ai_text.insert("end", f"Category  : {req['category']}\n")
        self.ai_text.insert("end", f"Location  : {req['location']}\n")
        self.ai_text.insert("end", f"Status    : {req['status']}\n")
        self.ai_text.insert("end", f"Submitted : {req['date_submitted']}\n")
        self.ai_text.insert("end", f"Description: {req['description']}\n\n")
        self.ai_text.insert("end", "─" * 55 + "\n")

        for title, key in [
            ("🧾 SUMMARY", "summary"),
            ("📂 IDENTIFIED CATEGORY", "category"),
            ("❓ MISSING INFORMATION", "missing_info"),
            ("🤝 SUGGESTED DONOR TYPES", "donors"),
            ("➡ NEXT STEPS", "next_steps"),
        ]:
            self.ai_text.insert("end", "\n" + title + "\n", "h")
            self.ai_text.insert("end", (analysis.get(key) or "") + "\n")

        if analysis.get("_demo"):
            self.ai_text.insert(
                "end",
                "\n⚠ DEMO FALLBACK — the AI service did not return a live result.\n"
                "Check your GROQ_API_KEY, internet connection, model access, and try again.\n",
                "demo"
            )

        self.ai_text.config(state="disabled")


    def _run_ai_analysis(self):
        """Run AI analysis in the background without freezing Tkinter."""
    
        sel = self.ai_combo.get().strip()
    
        if not sel:
            messagebox.showinfo("No request", "Please submit a request first.")
            return
    
        try:
            req_id = int(sel.split("—")[0].strip().replace("#", ""))
        except ValueError:
            messagebox.showerror("Error", "Could not read request id.")
            return
    
        req = db.get_request(req_id)
    
        if not req:
            messagebox.showerror("Not found", "Request no longer exists.")
            return
    
        # Show loading status
        self._write_ai_text(
            "⏳ AidLink AI is analyzing your request...\n"
            "Please wait. You can still use the application."
        )
    
        if self._analysis_running:
            return
        self._analysis_running = True
        self.btn_analyze.config(
            state="disabled",
            text="⏳ Analyzing..."
        )
    
        # This function runs after the background task finishes.
        def finish_analysis(analysis=None, error=None):
    
            self.btn_analyze.config(
                state="normal",
                text="🤖 Analyze with AI"
            )
    
            if error:
                self._write_ai_text(
                    "❌ Analysis failed.\n\n"
                    f"Error: {error}"
                )
                return
    
            try:
                db.save_ai_analysis(
                    req_id,
                    analysis["summary"],
                    analysis["category"],
                    analysis["missing_info"],
                    analysis["donors"],
                    analysis["next_steps"]
                )
    
                self._write_ai_structured(req_id, req, analysis)
    
            except Exception as e:
                self._write_ai_text(
                    f"❌ Could not save or display the analysis:\n{e}"
                )
    
        # This function runs on a separate thread.
        def background_task():
    
            try:
                analysis = ai.analyze_request(
                    req["full_name"],
                    req["category"],
                    req["location"],
                    req["description"]
                )
    
                self.root.after(
                    0,
                    lambda: finish_analysis(analysis=analysis)
                )
    
            except Exception as e:
                self.root.after(
                    0,
                    lambda err=str(e): finish_analysis(error=err)
                )
    
        # Start the background task
        threading.Thread(
            target=background_task,
            daemon=True
        ).start()
    


    def show_user_accounts(self):
        """Administrator-only account overview and activation controls."""
        self._set_screen("users")
        self._clear_content()
        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=30, pady=24)
        tk.Label(page, text="User account management", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w")
        tk.Label(page, text="Deactivate access when necessary. Account records are retained for audit purposes.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", pady=(4, 14))
        rows = db.list_users_for_admin()
        if not rows:
            tk.Label(page, text="No user accounts found.", bg=GREY_BG, fg=GREY_TEXT).pack(anchor="w")
        for user in rows:
            card = tk.Frame(page, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
            card.pack(fill="x", pady=4)
            status = "Active" if user["is_active"] else "Deactivated"
            tk.Label(card, text=f'{user["full_name"]}  ·  {user["role"].title()}  ·  {status}',
                     bg=WHITE, fg=GREEN_DARK, font=FONT_H2).pack(anchor="w", padx=14, pady=(10, 2))
            tk.Label(card, text=f'{user["email"]}  ·  {user["preferred_language"]}  ·  Joined {user["created_at"]}',
                     bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", padx=14, pady=(0, 8))
            def toggle(uid=user["id"], active=bool(user["is_active"])):
                action = "deactivate" if active else "reactivate"
                if not messagebox.askyesno("Confirm account change", f"Are you sure you want to {action} this account?"):
                    return
                try:
                    db.set_user_active_for_admin(uid, not active, getattr(self, "current_user_id", -1))
                    self.show_user_accounts()
                except Exception as exc:
                    messagebox.showerror("Account management", str(exc))
            tk.Button(card, text="Deactivate" if user["is_active"] else "Reactivate",
                      command=toggle, bg=GREEN_MAIN, fg=WHITE, relief="flat",
                      padx=12, pady=6).pack(anchor="e", padx=14, pady=(0, 10))

    def show_chatbot(self):
        """Open the administrator's bilingual AidLink chat assistant."""
        win = tk.Toplevel(self.root)
        win.title("AidLink AI Assistant")
        win.geometry("760x620")
        win.minsize(560, 420)
        win.configure(bg=GREY_BG)
        tk.Label(win, text="AidLink AI Assistant", bg=GREY_BG, fg=GREEN_DARK,
                 font=FONT_TITLE).pack(anchor="w", padx=20, pady=(18, 4))
        mode = "Demo mode: local guidance only" if ai.is_demo_mode() else "AI service configured; human review is still required"
        tk.Label(win, text=mode, bg=GREY_BG, fg=GREY_TEXT,
                 font=FONT_SMALL).pack(anchor="w", padx=20, pady=(0, 12))
        transcript = tk.Text(win, wrap="word", state="disabled", font=FONT_BODY,
                             bg=WHITE, fg=INK, padx=14, pady=12)
        scroll = ttk.Scrollbar(win, orient="vertical", command=transcript.yview)
        transcript.configure(yscrollcommand=scroll.set)
        transcript.pack(side="left", fill="both", expand=True, padx=(20, 0), pady=(0, 12))
        scroll.pack(side="left", fill="y", pady=(0, 12))
        transcript.tag_configure("speaker", foreground=GREEN_DARK, font=("Segoe UI", 10, "bold"))
        history = []
        busy = {"value": False}
        compose = tk.Frame(win, bg=GREY_BG)
        compose.pack(fill="x", padx=20, pady=(0, 18))
        entry = tk.Entry(compose, font=FONT_BODY, relief="solid", bd=1)
        entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 8))
        send = tk.Button(compose, text="Send", bg=GREEN_MAIN, fg=WHITE, relief="flat",
                         padx=20, pady=10, font=("Segoe UI", 10, "bold"))
        send.pack(side="right")

        def append(speaker, message):
            if not win.winfo_exists():
                return
            transcript.configure(state="normal")
            transcript.insert("end", speaker + "\\n", "speaker")
            transcript.insert("end", message + "\\n\\n")
            transcript.configure(state="disabled")
            transcript.see("end")

        append("AidLink", "Hello. I can help explain admin tools, request review, reports, campaigns, and safe AidLink workflows.")

        def submit(event=None):
            prompt = entry.get().strip()
            if not prompt or busy["value"]:
                return "break"
            entry.delete(0, "end")
            busy["value"] = True
            send.configure(state="disabled", text="...")
            append("You", prompt)
            previous = list(history)
            def worker():
                try:
                    result = ai.chat_reply(prompt, previous, "admin", "English")
                    answer = result["reply"]
                    demo = result.get("_demo", False)
                    def finish():
                        if not win.winfo_exists():
                            return
                        append("AidLink" + (" · Demo" if demo else ""), answer)
                        history.extend([{"role": "user", "content": prompt},
                                        {"role": "assistant", "content": answer}])
                        del history[:-20]
                        busy["value"] = False
                        send.configure(state="normal", text="Send")
                    win.after(0, finish)
                except Exception as exc:
                    error = str(exc)
                    def fail():
                        if not win.winfo_exists():
                            return
                        append("AidLink", error)
                        busy["value"] = False
                        send.configure(state="normal", text="Send")
                    win.after(0, fail)
            threading.Thread(target=worker, daemon=True).start()
            return "break"

        send.configure(command=submit)
        entry.bind("<Return>", submit)
        entry.focus_set()

    def show_about(self):
        """Show application information and the supported assistance categories."""
        self._set_screen("about")
        self._clear_content()
        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=38, pady=30)
        panel = tk.Frame(page, bg=WHITE, highlightthickness=1, highlightbackground=BORDER)
        panel.pack(fill="x", padx=10, pady=10)
        tk.Label(panel, text="ABOUT AIDLINK", bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=28, pady=(25, 5))
        tk.Label(panel, text="Connecting people who need help\nwith people who can help.",
                 bg=WHITE, fg=GREEN_DARK, font=("Segoe UI", 23, "bold"),
                 justify="left").pack(anchor="w", padx=28, pady=(0, 12))
        tk.Label(
            panel,
            text="AidLink is a community assistance application that helps people share needs "
                 "and connect with individuals and organizations willing to support them.",
            bg=WHITE, fg=GREY_TEXT, font=FONT_BODY, wraplength=720,
            justify="left"
        ).pack(anchor="w", padx=28, pady=(0, 20))
        tk.Label(panel, text="WAYS TO HELP", bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=28)
        tk.Label(panel, text="Food     ·     Money     ·     Clothes",
                 bg=WHITE, fg=INK, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=28, pady=(6, 28))


    def show_analytics(self):
        self._set_screen("analytics")
        self._clear_content()
        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=38, pady=28)
        tk.Label(page, text="Community impact overview", bg=GREY_BG, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", pady=12)
        data = features.stats()
        for label, key in [("Requests", "requests"), ("Active requests", "open_requests"), ("Completed", "completed"), ("Donors", "donors"), ("Offers", "offers"), ("Active campaigns", "campaigns")]:
            tk.Label(page, text=f"{label}: {data[key]}", bg=WHITE, fg=INK, font=FONT_H2, padx=15, pady=10).pack(fill="x", pady=3)
        tk.Label(page, text="Requests by category", bg=GREY_BG, fg=GREEN_DARK, font=FONT_H2).pack(anchor="w", pady=12)
        for category in ("Food", "Money", "Clothes"):
            tk.Label(page, text=f"{category}: {data['by_category'].get(category, 0)}", bg=WHITE, fg=INK, padx=15, pady=8).pack(fill="x", pady=2)

    def show_campaigns(self):
        self._set_screen("campaigns")
        self._clear_content()
        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=38, pady=28)
        tk.Label(page, text="Community campaigns", bg=GREY_BG, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w")
        tk.Button(page, text="Create campaign", command=self._create_campaign_dialog, bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=14, pady=9).pack(anchor="w", pady=12)
        rows = features.campaigns()
        if not rows:
            tk.Label(page, text="No campaigns have been created yet.", bg=GREY_BG, fg=GREY_TEXT).pack(anchor="w", pady=12)
        for item in rows:
            tk.Label(page, text=f"{item['title']} | {item['category']} | {item['location']}\\n{item['description']}", bg=WHITE, fg=INK, wraplength=850, justify="left", padx=15, pady=12).pack(fill="x", pady=4)

    def _create_campaign_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Create campaign")
        win.configure(bg=GREY_BG)
        fields = {}
        for key in ("Title", "Location", "Description", "Target amount"):
            tk.Label(win, text=key, bg=GREY_BG, fg=INK).pack(anchor="w", padx=18, pady=(9, 2))
            entry = tk.Entry(win, width=55)
            entry.pack(fill="x", padx=18)
            fields[key] = entry
        category = ttk.Combobox(win, values=["Food", "Money", "Clothes"], state="readonly")
        category.pack(padx=18, pady=10)
        category.set("Food")
        def save():
            try:
                features.create_campaign(fields["Title"].get(), category.get(), fields["Location"].get(), fields["Description"].get(), fields["Target amount"].get() or 0)
                win.destroy()
                self.show_campaigns()
            except Exception as exc:
                messagebox.showerror("Campaign", str(exc))
        tk.Button(win, text="Save campaign", command=save, bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=15, pady=9).pack(pady=15)


if __name__ == "__main__":
    root = tk.Tk()
    from role_app import start
    app = start(root)
    root.mainloop()
