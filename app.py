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
from tkinter import ttk, messagebox, simpledialog

import database as db
import ai_service as ai

# ---------- Color palette (green & white) ----------
GREEN_DARK = "#00321B"
GREEN_MAIN = "#004225"
GREEN_LIGHT = "#B8D4C2"
GREEN_HOVER = "#002D19"
WHITE = "#FFFFFF"
GREY_BG = "#F4F7F5"
GREY_TEXT = "#647067"
BORDER = "#DCE7DF"

FONT_TITLE = ("Segoe UI", 18, "bold")
FONT_H2 = ("Segoe UI", 13, "bold")
FONT_BODY = ("Segoe UI", 10)
FONT_SMALL = ("Segoe UI", 9)

SEARCH_PLACEHOLDER = "Search name, location, description..."


# ============================================================
#  MAIN APPLICATION CLASS
# ============================================================
class AidLinkApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AidLink | AI Assistance")
        self.root.state("zoomed")          # Windows: open maximized
        self.root.minsize(1000, 650)
        self.root.configure(bg=GREY_BG)

        db.init_db()

        self.current_screen = None
        self.selected_request_id = None
        self.current_user = None
        self.dark_mode = False
        self.language = "English"

        self._build_layout()
        self.show_welcome()
        self._bind_shortcuts()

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

    # ---------- Layout shell ----------
    def _build_layout(self):
        """Build the sidebar and main content frame."""
        # Sidebar
        self.sidebar = tk.Frame(self.root, bg=GREEN_DARK, width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        tk.Label(
            self.sidebar, text="🌿 AidLink",
            bg=GREEN_DARK, fg=WHITE, font=("Segoe UI", 18, "bold")
        ).pack(pady=(25, 5))

        tk.Label(
            self.sidebar, text="AI Community Assistance",
            bg=GREEN_DARK, fg=GREEN_LIGHT, font=FONT_SMALL
        ).pack(pady=(0, 25))

        self.nav_area = tk.Frame(self.sidebar, bg=GREEN_DARK)
        self.nav_area.pack(fill="both", expand=True)
        self._render_navigation()
        self._sidebar_button("☼  Light / Dark", self.toggle_theme, side="bottom")
        self._sidebar_button("🌐  English / አማርኛ", self.toggle_language, side="bottom")
        self._sidebar_button("↪  Sign out", self.sign_out, side="bottom")
        self._sidebar_button("ℹ  About", self.show_about, side="bottom")

        mode = "DEMO MODE (Groq not configured)" if ai.is_demo_mode() else "GROQ CONFIGURED"
        mode_color = "#ffb74d" if ai.is_demo_mode() else GREEN_LIGHT
        tk.Label(
            self.sidebar, text=mode,
            bg=GREEN_DARK, fg=mode_color, font=("Segoe UI", 9, "bold")
        ).pack(side="bottom", pady=15)

        # Main content area
        self.content = tk.Frame(self.root, bg=GREY_BG)
        self.content.pack(side="right", fill="both", expand=True)

        # Floating robot assistant launcher (bottom-right).
        self.chat_launcher = tk.Button(
            self.root,
            text="🤖",
            command=self.open_chatbot,
            bg="#218c50",
            fg="white",
            activebackground="#176b3a",
            activeforeground="white",
            font=("Segoe UI Emoji", 22),
            relief="flat",
            bd=0,
            width=3,
            height=1,
            cursor="hand2",
        )
        self.chat_launcher.place(relx=0.985, rely=0.965, anchor="se")
        self.chat_launcher.lift()

    def _sidebar_button(self, label, cmd, side="top", parent=None):
        """Create a hover-aware sidebar button."""
        btn = tk.Button(
            parent or self.sidebar, text=label, command=cmd,
            bg=GREEN_DARK, fg=WHITE, font=("Segoe UI", 11),
            relief="flat", anchor="w", padx=25, pady=12,
            activebackground=GREEN_HOVER, activeforeground=WHITE,
            cursor="hand2", borderwidth=0
        )
        btn.pack(side=side, fill="x", pady=2)
        btn.bind("<Enter>", lambda e: btn.config(bg=GREEN_HOVER))
        btn.bind("<Leave>", lambda e: btn.config(bg=GREEN_DARK))

    # ---------- Screen switching ----------
    def _back_to_role_home(self):
        if not self.current_user:
            return self.show_welcome()
        role = self.current_user["role"]
        if role == "requester":
            self.show_requester_home()
        elif role == "donor":
            self.show_donor_home()
        else:
            self.show_dashboard()

    def _clear_content(self):
        """Clear the page and add a consistent back-to-home control."""
        for w in self.content.winfo_children():
            w.destroy()
        if self.current_user and self.current_screen not in (
            "welcome", "requester_home", "donor_home", "dashboard"
        ):
            bar = tk.Frame(self.content, bg=GREY_BG)
            bar.pack(fill="x", padx=24, pady=(10, 0))
            tk.Button(
                bar, text="← Back to my home",
                command=self._back_to_role_home,
                bg=WHITE, fg=GREEN_DARK, activebackground=GREEN_LIGHT,
                relief="flat", bd=0, padx=13, pady=7,
                font=("Segoe UI", 9, "bold"), cursor="hand2"
            ).pack(side="left")

    def _set_screen(self, name):
        self.current_screen = name


    # ============================================================
    #  ABOUT AIDLINK
    # ============================================================

    def show_requester_home(self):
        self._set_screen("requester_home")
        self._clear_content()
        user = self.current_user
        requests = db.get_user_requests(user["id"])
        tk.Label(self.content, text=f"Welcome, {user['full_name']}", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=28, pady=(28, 5))
        tk.Label(self.content, text="Your assistance workspace", bg=GREY_BG,
                 fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=28)
        self._home_card("My requests", len(requests), f"{sum(1 for r in requests if r['status']=='Open')} open · {sum(1 for r in requests if r['status']=='Completed')} completed")
        tk.Button(self.content, text="＋ Submit a request", command=self.show_submit,
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=18, pady=10).pack(anchor="w", padx=28, pady=12)
        for req in requests[:8]:
            self._mini_request_row(self.content, req)

    def show_donor_home(self):
        self._set_screen("donor_home")
        self._clear_content()
        user = self.current_user
        offers = db.get_user_contributions(user["id"])
        campaigns = db.get_campaigns()
        tk.Label(self.content, text=f"Welcome, {user['full_name']}", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=28, pady=(28, 5))
        tk.Label(self.content, text="Discover opportunities to support your community.", bg=GREY_BG,
                 fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=28)
        self._home_card("My contribution offers", len(offers), f"{sum(1 for o in offers if o['status']=='Pending')} pending review")
        self._home_card("Active campaigns", len([c for c in campaigns if c["status"]=="Active"]), "Explore current community campaigns")
        tk.Button(self.content, text="Browse assistance requests", command=self.show_donor_requests,
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=18, pady=10).pack(anchor="w", padx=28, pady=12)

    def _home_card(self, title, value, detail):
        card = tk.Frame(self.content, bg=WHITE, highlightthickness=1, highlightbackground=BORDER, padx=18, pady=14)
        card.pack(anchor="w", fill="x", padx=28, pady=8)
        tk.Label(card, text=title, bg=WHITE, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w")
        tk.Label(card, text=str(value), bg=WHITE, fg=GREEN_MAIN, font=("Segoe UI", 24, "bold")).pack(anchor="w")
        tk.Label(card, text=detail, bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w")

    def show_my_requests(self):
        if not self._require_role("requester"):
            return
        self._set_screen("my_requests")
        self._clear_content()
        tk.Label(self.content, text="My Requests", bg=GREY_BG, fg=GREEN_DARK,
                 font=FONT_TITLE).pack(anchor="w", padx=25, pady=15)
        requests = db.get_user_requests(self.current_user["id"])
        if not requests:
            tk.Label(self.content, text="You have not submitted a request yet.",
                     bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=25, pady=12)
        for req in requests:
            card = tk.Frame(self.content, bg=WHITE, highlightthickness=1,
                            highlightbackground=BORDER, padx=16, pady=12)
            card.pack(fill="x", padx=25, pady=6)
            tk.Label(card, text=f"#{req['id']} · {req['category']} · {req['location']} · {req['status']}",
                     bg=WHITE, fg=GREEN_DARK, font=("Segoe UI", 10, "bold")).pack(anchor="w")
            tk.Label(card, text=req["description"], bg=WHITE, fg=GREY_TEXT,
                     font=FONT_BODY, wraplength=850, justify="left").pack(anchor="w", pady=6)
            if req["status"] == "Open" and not db.has_linked_contribution(req["id"]):
                tk.Button(card, text="Edit request",
                          command=lambda rid=req["id"]: self.show_edit_request(rid),
                          bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=12, pady=7).pack(anchor="e")
            else:
                reason = ("A donor offer is linked. This request is locked from editing."
                          if db.has_linked_contribution(req["id"])
                          else "This request is no longer open and cannot be edited.")
                tk.Label(card, text="🔒 " + reason, bg=WHITE, fg=GREY_TEXT,
                         font=FONT_SMALL).pack(anchor="w")

    def show_donor_requests(self):
        """Let donors browse requester-created open offers and contribute directly."""
        if not self._require_role("donor"):
            return
        self._set_screen("donor_requests")
        self._clear_content()
        tk.Label(self.content, text="Open Assistance Requests", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=25, pady=(20, 8))
        tk.Label(self.content, text="Review requests published by community members. Open a request to read the details and make a contribution offer.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY, wraplength=900,
                 justify="left").pack(anchor="w", padx=25, pady=(0, 12))
        requests = db.get_open_requests_for_donors()
        if not requests:
            tk.Label(self.content, text="There are no open requests right now.",
                     bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=25, pady=18)
        for req in requests:
            card = tk.Frame(self.content, bg=WHITE, highlightthickness=1,
                            highlightbackground=BORDER, padx=16, pady=12)
            card.pack(fill="x", padx=25, pady=6)
            tk.Label(card, text=f"#{req['id']} · {req['category']} · {req['location']}",
                     bg=WHITE, fg=GREEN_DARK, font=("Segoe UI", 11, "bold")).pack(anchor="w")
            tk.Label(card, text=f"Requested by {req['full_name']} · {req['date_submitted']}",
                     bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", pady=(3, 5))
            preview = req["description"]
            tk.Label(card, text=preview[:260] + ("…" if len(preview) > 260 else ""),
                     bg=WHITE, fg=GREY_TEXT, font=FONT_BODY,
                     wraplength=900, justify="left").pack(anchor="w")
            tk.Button(card, text="View details & contribute",
                      command=lambda rid=req["id"]: self._show_donor_request_detail(rid),
                      bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=13, pady=7
                      ).pack(anchor="e", pady=(8, 0))

    def _show_donor_request_detail(self, request_id):
        if not self._require_role("donor"):
            return
        req = db.get_request(request_id)
        if not req or req["status"] != "Open":
            messagebox.showinfo("Request unavailable", "This request is no longer open.")
            self.show_donor_requests()
            return
        win = tk.Toplevel(self.root)
        win.title(f"Request #{request_id}")
        win.geometry("560x560")
        win.minsize(460, 450)
        win.configure(bg=GREY_BG)
        win.transient(self.root)
        body = tk.Frame(win, bg=WHITE, padx=22, pady=18)
        body.pack(fill="both", expand=True, padx=16, pady=16)
        tk.Label(body, text=f"Request #{req['id']} · {req['category']}",
                 bg=WHITE, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w")
        for label, value in (("Requester", req["full_name"]), ("Location", req["location"]),
                             ("Published", req["date_submitted"])):
            tk.Label(body, text=f"{label}: {value}", bg=WHITE, fg=GREY_TEXT,
                     font=FONT_BODY).pack(anchor="w", pady=(6, 0))
        tk.Label(body, text="Description", bg=WHITE, fg=GREEN_DARK,
                 font=FONT_H2).pack(anchor="w", pady=(14, 4))
        description = tk.Text(body, height=9, wrap="word", font=FONT_BODY,
                              bg="#f7faf8", fg="#263238", relief="flat")
        description.pack(fill="both", expand=True)
        description.insert("1.0", req["description"])
        description.config(state="disabled")
        tk.Button(body, text="＋ Make a contribution offer",
                  command=lambda: self._open_direct_contribution(req, win),
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=16, pady=10
                  ).pack(anchor="e", pady=(14, 0))

    def _open_direct_contribution(self, req, detail_window=None):
        if not self._require_role("donor"):
            return
        win = tk.Toplevel(self.root)
        win.title("Make a contribution offer")
        win.geometry("460x500")
        win.configure(bg=WHITE)
        win.transient(self.root)
        win.grab_set()
        tk.Label(win, text=f"Offer support for request #{req['id']}",
                 bg=WHITE, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=22, pady=(20, 12))
        tk.Label(win, text="Contribution type", bg=WHITE, fg=GREY_TEXT,
                 font=FONT_BODY).pack(anchor="w", padx=22)
        kind = ttk.Combobox(win, values=["Money", "Food", "Clothes", "Other"],
                            state="readonly", font=FONT_BODY)
        kind.set("Money")
        kind.pack(fill="x", padx=22, pady=(4, 10), ipady=4)
        tk.Label(win, text="Amount (for money offers)", bg=WHITE, fg=GREY_TEXT,
                 font=FONT_BODY).pack(anchor="w", padx=22)
        amount = tk.Entry(win, font=FONT_BODY, relief="solid", bd=1)
        amount.pack(fill="x", padx=22, pady=(4, 10), ipady=5)
        tk.Label(win, text="Describe the goods / items (for non-money offers)",
                 bg=WHITE, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=22)
        item = tk.Entry(win, font=FONT_BODY, relief="solid", bd=1)
        item.pack(fill="x", padx=22, pady=(4, 10), ipady=5)
        tk.Label(win, text="Note (optional)", bg=WHITE, fg=GREY_TEXT,
                 font=FONT_BODY).pack(anchor="w", padx=22)
        note = tk.Text(win, height=4, font=FONT_BODY, relief="solid", bd=1)
        note.pack(fill="x", padx=22, pady=(4, 12))

        def submit():
            selected_kind = kind.get().strip()
            try:
                value = float(amount.get().strip()) if selected_kind == "Money" else 0
                if selected_kind == "Money" and value <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid amount", "Enter an amount greater than zero.", parent=win)
                return
            goods = item.get().strip()
            if selected_kind != "Money" and not goods:
                messagebox.showwarning("Describe your offer", "Describe the goods you can offer.", parent=win)
                return
            latest = db.get_request(req["id"])
            if not latest or latest["status"] != "Open":
                messagebox.showwarning("Request closed", "This request is no longer accepting offers.", parent=win)
                win.destroy()
                return
            db.add_contribution(
                latest.get("campaign_id"), self.current_user["full_name"],
                selected_kind, value, goods, note.get("1.0", "end").strip(),
                request_id=latest["id"], donor_user_id=self.current_user["id"]
            )
            messagebox.showinfo("Offer submitted",
                                "Your offer has been linked to this request and is pending administrator review.",
                                parent=win)
            win.destroy()
            if detail_window is not None:
                detail_window.destroy()
            self.show_donor_requests()

        tk.Button(win, text="Submit offer", command=submit,
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=18, pady=9
                  ).pack(anchor="e", padx=22, pady=12)

    def show_donor_network(self):
        if not self._require_role("admin"):
            return
        self._set_screen("donor_network")
        self._clear_content()
        tk.Label(self.content, text="Donor Network · Administrator view", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=25, pady=(18, 8))
        tk.Label(self.content, text="Administrator-only directory with donor account and profile information. Passwords and password hashes are never displayed.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY, wraplength=850,
                 justify="left").pack(anchor="w", padx=25, pady=(0, 10))
        profiles = db.get_donor_profiles()
        for profile in profiles:
            card = tk.Frame(self.content, bg=WHITE, highlightthickness=1,
                            highlightbackground=BORDER, padx=17, pady=13)
            card.pack(fill="x", padx=25, pady=6)
            tk.Label(card, text="🤝  " + profile["full_name"], bg=WHITE,
                     fg=GREEN_DARK, font=("Segoe UI", 12, "bold")).pack(anchor="w")
            tk.Label(card, text="Username: " + (profile.get("username") or ""),
                     bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", pady=(3, 0))
            tk.Label(card, text="Joined: " + (profile.get("date_created") or ""),
                     bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w")
            if profile.get("donor_location"):
                tk.Label(card, text="📍 " + profile["donor_location"], bg=WHITE,
                         fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", pady=(4, 0))
            if profile.get("donor_bio"):
                tk.Label(card, text=profile["donor_bio"], bg=WHITE, fg=GREY_TEXT,
                         font=FONT_BODY, wraplength=850, justify="left").pack(anchor="w", pady=(6, 0))
            if profile.get("donor_interests"):
                tk.Label(card, text="Interested in: " + profile["donor_interests"],
                         bg=WHITE, fg=GREEN_MAIN, font=FONT_SMALL).pack(anchor="w", pady=(5, 0))
        if not profiles:
            tk.Label(self.content, text="No donor profiles have been created yet.",
                     bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=25, pady=16)

    def show_my_contributions(self):
        if not self._require_role("donor"):
            return
        self._set_screen("my_contributions")
        self._clear_content()
        tk.Label(self.content, text="My Contributions", bg=GREY_BG, fg=GREEN_DARK,
                 font=FONT_TITLE).pack(anchor="w", padx=25, pady=20)
        for offer in db.get_user_contributions(self.current_user["id"]):
            self._home_card(offer["campaign_title"], offer["contribution_type"],
                            f"{offer['status']} · {offer['date_submitted']}")

    def show_analytics(self):
        if not self._require_role("admin"):
            return
        self._set_screen("analytics")
        self._clear_content()
        stats = db.get_dashboard_stats()
        tk.Label(self.content, text="AidLink Analytics", bg=GREY_BG, fg=GREEN_DARK,
                 font=FONT_TITLE).pack(anchor="w", padx=25, pady=20)
        for label, value in [("Total requests", stats["total"]), ("Open requests", stats["open"]),
                             ("Completed requests", stats["completed"]), ("Registered accounts", db.count_users()),
                             ("Campaigns", len(db.get_campaigns())), ("Contribution offers", len(db.get_contributions()))]:
            self._home_card(label, value, "Current local database total")

    def show_user_accounts(self):
        if not self._require_role("admin"):
            return
        self._set_screen("users")
        self._clear_content()
        tk.Label(self.content, text="User Accounts", bg=GREY_BG, fg=GREEN_DARK,
                 font=FONT_TITLE).pack(anchor="w", padx=25, pady=(20, 8))
        actions = tk.Frame(self.content, bg=GREY_BG)
        actions.pack(fill="x", padx=25, pady=(0, 8))
        tk.Button(actions, text="＋ Create requester account",
                  command=lambda: self._open_account_form("requester", "Create requester account"),
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=12, pady=8).pack(side="left", padx=(0, 8))
        tk.Button(actions, text="＋ Create donor account",
                  command=lambda: self._open_account_form("donor", "Create donor account"),
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=12, pady=8).pack(side="left")
        tree = ttk.Treeview(self.content, columns=("id","name","username","role","created"),
                            show="headings", height=14)
        for col, title, width in [("id","ID",55),("name","Full name",190),("username","Username",160),("role","Role",100),("created","Created",150)]:
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor="w")
        tree.pack(fill="both", expand=True, padx=25, pady=10)
        for user in db.get_users():
            tree.insert("", "end", iid=str(user["id"]),
                        values=(user["id"], user["full_name"], user["username"], user["role"], user["date_created"]))
        def remove():
            selected = tree.selection()
            if not selected:
                return
            uid = int(selected[0])
            if uid == self.current_user["id"]:
                messagebox.showwarning("Not allowed", "You cannot delete the account currently signed in.")
                return
            selected_user = next((u for u in db.get_users() if u["id"] == uid), None)
            admins = [u for u in db.get_users() if u["role"] == "admin"]
            if selected_user and selected_user["role"] == "admin" and len(admins) <= 1:
                messagebox.showwarning("Not allowed", "AidLink must keep at least one administrator account.")
                return
            if messagebox.askyesno("Confirm", "Delete this account? Existing request and contribution history will remain."):
                db.delete_user(uid)
                self.show_user_accounts()
        tk.Button(self.content, text="Delete selected account", command=remove,
                  bg="#b91c1c", fg=WHITE, relief="flat", padx=14, pady=8).pack(anchor="e", padx=25, pady=12)

    def show_about(self):
        """Display basic information about the AidLink project."""
        self._set_screen("about")
        self._clear_content()

        page = tk.Frame(self.content, bg=GREY_BG)
        page.pack(fill="both", expand=True, padx=32, pady=28)

        card = tk.Frame(
            page, bg=WHITE,
            highlightthickness=1, highlightbackground=BORDER
        )
        card.pack(fill="both", expand=True)

        hero = tk.Frame(card, bg=GREEN_DARK, padx=28, pady=24)
        hero.pack(fill="x")
        self._draw_aidlink_logo(hero, size=88, background=GREEN_DARK)
        tk.Label(
            hero, text="About AidLink",
            bg=GREEN_DARK, fg=WHITE,
            font=("Segoe UI", 23, "bold")
        ).pack(anchor="w", pady=(12, 3))
        tk.Label(
            hero, text="Connecting Kindness. Changing Lives.",
            bg=GREEN_DARK, fg="#D1FAE5",
            font=("Segoe UI", 11)
        ).pack(anchor="w")

        body = tk.Frame(card, bg=WHITE, padx=30, pady=26)
        body.pack(fill="both", expand=True)
        tk.Label(
            body, text="A community assistance platform",
            bg=WHITE, fg=GREEN_DARK,
            font=("Segoe UI", 16, "bold")
        ).pack(anchor="w")
        tk.Label(
            body,
            text=(
                "AidLink is designed to help organize requests for essential "
                "support and make it easier for potential donors to discover "
                "ways to help. The desktop application includes request "
                "management, AI-powered guidance and request analysis."
            ),
            bg=WHITE, fg=GREY_TEXT,
            font=("Segoe UI", 11), wraplength=760, justify="left"
        ).pack(anchor="w", pady=(10, 20))

        features = [
            ("Community requests", "Organize needs such as food, clothing and financial support."),
            ("Donor coordination", "Make assistance requests easier to review and manage."),
            ("AI assistance", "Get summaries and practical guidance. AI does not verify or approve requests."),
        ]
        for title, description in features:
            item = tk.Frame(body, bg="#F4F7F5", padx=16, pady=12)
            item.pack(fill="x", pady=5)
            tk.Label(
                item, text=title, bg="#F4F7F5", fg=GREEN_DARK,
                font=("Segoe UI", 10, "bold")
            ).pack(anchor="w")
            tk.Label(
                item, text=description, bg="#F4F7F5", fg=GREY_TEXT,
                font=("Segoe UI", 9), wraplength=740, justify="left"
            ).pack(anchor="w", pady=(3, 0))

        tk.Button(
            body, text="← Back to dashboard",
            command=self.show_dashboard,
            bg=GREEN_MAIN, fg=WHITE,
            activebackground=GREEN_HOVER, activeforeground=WHITE,
            font=("Segoe UI", 10, "bold"), relief="flat",
            padx=18, pady=10, cursor="hand2", bd=0
        ).pack(anchor="w", pady=(18, 0))

    # ============================================================
    #  WELCOME / LAUNCH SCREEN
    # ============================================================
    def _draw_aidlink_logo(self, parent, size=116, background="#14532d"):
        """Draw a compact AidLink mark: a heart held by helping hands."""
        canvas = tk.Canvas(
            parent, width=size, height=size, bg=background,
            highlightthickness=0, bd=0
        )
        canvas.pack()
        pad = size * 0.12
        canvas.create_oval(
            pad, pad, size - pad, size - pad,
            fill="#1f7a45", outline="#86efac", width=max(1, int(size * .018))
        )
        # Open, supportive hands
        canvas.create_arc(
            size*.23, size*.42, size*.78, size*.82,
            start=205, extent=125, style="arc",
            outline="#D1FAE5", width=max(3, int(size*.055))
        )
        canvas.create_arc(
            size*.23, size*.42, size*.78, size*.82,
            start=210, extent=-125, style="arc",
            outline="#D1FAE5", width=max(3, int(size*.055))
        )
        # Heart symbol
        cx, cy = size*.50, size*.43
        canvas.create_polygon(
            cx, cy+size*.20,
            cx-size*.22, cy-size*.01,
            cx-size*.22, cy-size*.12,
            cx-size*.15, cy-size*.18,
            cx-size*.07, cy-size*.17,
            cx, cy-size*.08,
            cx+size*.07, cy-size*.17,
            cx+size*.15, cy-size*.18,
            cx+size*.22, cy-size*.12,
            cx+size*.22, cy-size*.01,
            fill="#FFFFFF", outline=""
        )
        return canvas

    def _render_navigation(self):
        for widget in self.nav_area.winfo_children():
            widget.destroy()
        role = self.current_user["role"] if self.current_user else None
        items = [("📊  Dashboard", self.show_dashboard)]
        if role == "requester":
            items += [("📝  Submit Request", self.show_submit),
                      ("📌  My Requests", self.show_my_requests),
                      ("🎯  Campaigns", self.show_campaigns),
                      ("🤖  AI Assist", self.show_ai_assist)]
        elif role == "donor":
            items += [("🔎  Browse Requests", self.show_donor_requests),
                      ("🎯  Campaigns", self.show_campaigns),
                      ("📈  My Contributions", self.show_my_contributions)]
        elif role == "admin":
            items += [("📋  All Requests", self.show_all_requests),
                      ("🤝  Donor Network", self.show_donor_network),
                      ("🎯  Campaigns", self.show_campaigns),
                      ("📈  Analytics", self.show_analytics),
                      ("👥  User Accounts", self.show_user_accounts),
                      ("🤖  AI Assist", self.show_ai_assist)]
        if self.language == "Amharic":
            translations = {
                "📊  Dashboard": "📊  ዳሽቦርድ",
                "📝  Submit Request": "📝  የእርዳታ ጥያቄ",
                "📌  My Requests": "📌  የእኔ ጥያቄዎች",
                "🔎  Browse Requests": "🔎 ጥያቄዎችን ይመልከቱ",
                "📋  All Requests": "📋  ሁሉም ጥያቄዎች",
                "🤝  Donor Network": "🤝 የለጋሾች አውታረ መረብ",
                "🎯  Campaigns": "🎯 ዘመቻዎች",
                "🎯  Campaigns & Contributions": "🎯 ዘመቻዎች እና አስተዋጽኦዎች",
                "📈  My Contributions": "📈 የእኔ አስተዋጽኦዎች",
                "📈  Analytics": "📈 ትንታኔ",
                "👥  User Accounts": "👥 የተጠቃሚ መለያዎች",
                "🤖  AI Assist": "🤖 የAI እገዛ",
            }
            items = [(translations.get(label, label), command) for label, command in items]
        for label, command in items:
            self._sidebar_button(label, command, parent=self.nav_area)

    def _require_role(self, *roles):
        if not self.current_user or self.current_user["role"] not in roles:
            messagebox.showwarning("Access restricted", "This page is not available for your account.")
            self.show_dashboard()
            return False
        return True

    def _open_account_form(self, role, title):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("390x390")
        win.transient(self.root)
        win.grab_set()
        win.configure(bg=WHITE)
        tk.Label(win, text=title, bg=WHITE, fg=GREEN_DARK,
                 font=("Segoe UI", 17, "bold")).pack(anchor="w", padx=25, pady=(22, 14))
        fields = {}
        for key, label, secret in [
            ("name", "Full name", False), ("username", "Username", False),
            ("password", "Password (at least 8 characters)", True),
        ]:
            tk.Label(win, text=label, bg=WHITE, fg=GREY_TEXT,
                     font=FONT_BODY).pack(anchor="w", padx=25, pady=(7, 2))
            entry = tk.Entry(win, show="•" if secret else "", font=FONT_BODY,
                             relief="solid", bd=1)
            entry.pack(fill="x", padx=25, ipady=6)
            fields[key] = entry
        donor_fields = {}
        if role == "donor":
            for key, label in [
                ("location", "City / area (optional)"),
                ("interests", "What kinds of support can you offer? (optional)"),
            ]:
                tk.Label(win, text=label, bg=WHITE, fg=GREY_TEXT,
                         font=FONT_BODY).pack(anchor="w", padx=25, pady=(7, 2))
                entry = tk.Entry(win, font=FONT_BODY, relief="solid", bd=1)
                entry.pack(fill="x", padx=25, ipady=6)
                donor_fields[key] = entry
            tk.Label(win, text="Short donor profile (optional)", bg=WHITE,
                     fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=25, pady=(7, 2))
            donor_fields["bio"] = tk.Text(win, height=3, font=FONT_BODY, relief="solid", bd=1)
            donor_fields["bio"].pack(fill="x", padx=25)
            win.geometry("430x590")

        def save():
            name = fields["name"].get().strip()
            username = fields["username"].get().strip()
            password = fields["password"].get()
            if not name or not username or len(password) < 8:
                messagebox.showwarning("Check details", "Enter all fields and use a password with at least 8 characters.", parent=win)
                return
            try:
                db.create_user(
                    name, username, password, role,
                    donor_fields["location"].get() if role == "donor" else "",
                    donor_fields["bio"].get("1.0", "end").strip() if role == "donor" else "",
                    donor_fields["interests"].get() if role == "donor" else ""
                )
            except Exception as exc:
                messagebox.showerror("Could not create account", str(exc), parent=win)
                return
            messagebox.showinfo("Account created", "Your account has been created. Sign in to continue.", parent=win)
            win.destroy()
            if self.current_user and self.current_user["role"] == "admin" and self.current_screen == "users":
                self.show_user_accounts()
        tk.Button(win, text="Create account", command=save, bg=GREEN_MAIN,
                  fg=WHITE, relief="flat", font=("Segoe UI", 10, "bold"),
                  padx=18, pady=9).pack(anchor="e", padx=25, pady=22)

    def setup_first_admin(self):
        if db.count_users():
            messagebox.showinfo("Administrator exists", "An administrator account has already been created.")
            return
        self._open_account_form("admin", "Set up the first administrator")

    def register_account(self):
        self._open_account_form("requester", "Create a requester account")
        # The login screen also provides a separate donor registration action.

    def register_donor(self):
        self._open_account_form("donor", "Create a donor account")

    def sign_in(self):
        username = self.login_username.get().strip()
        password = self.login_password.get()
        user = db.authenticate_user(username, password)
        if not user:
            messagebox.showerror("Sign-in failed", "Username or password is incorrect.")
            return
        self.current_user = user
        self.sidebar.pack(side="left", fill="y")
        self.chat_launcher.place(relx=.985, rely=.965, anchor="se")
        self._render_navigation()
        self.show_dashboard()

    def sign_out(self):
        self.current_user = None
        self.sidebar.pack_forget()
        self.chat_launcher.place_forget()
        self.show_welcome()

    def toggle_theme(self):
        global GREEN_DARK, GREEN_MAIN, GREEN_LIGHT, GREEN_HOVER, WHITE, GREY_BG, GREY_TEXT, BORDER
        self.dark_mode = not self.dark_mode
        if self.dark_mode:
            GREEN_DARK, GREEN_MAIN, GREEN_LIGHT, GREEN_HOVER = "#001F13", "#176B45", "#B8D4C2", "#00321B"
            WHITE, GREY_BG, GREY_TEXT, BORDER = "#1d2b24", "#111b16", "#bdc9c0", "#34483b"
        else:
            GREEN_DARK, GREEN_MAIN, GREEN_LIGHT, GREEN_HOVER = "#00321B", "#004225", "#B8D4C2", "#002D19"
            WHITE, GREY_BG, GREY_TEXT, BORDER = "#FFFFFF", "#F4F7F5", "#647067", "#DCE7DF"
        self.root.configure(bg=GREY_BG)
        self.sidebar.configure(bg=GREEN_DARK)
        self.nav_area.configure(bg=GREEN_DARK)
        self.content.configure(bg=GREY_BG)
        if self.current_user:
            self._render_navigation()
            screen_map = {
                "requester_home": self.show_requester_home,
                "donor_home": self.show_donor_home,
                "dashboard": self.show_dashboard,
                "my_requests": self.show_my_requests,
                "donor_network": self.show_donor_network,
                "donor_requests": self.show_donor_requests,
                "campaigns": self.show_campaigns,
                "my_contributions": self.show_my_contributions,
                "analytics": self.show_analytics,
                "users": self.show_user_accounts,
                "all": self.show_all_requests,
                "ai": self.show_ai_assist,
            }
            screen_map.get(self.current_screen, self.show_dashboard)()
        else:
            self.show_welcome()

    def toggle_language(self):
        self.language = "Amharic" if self.language == "English" else "English"
        messagebox.showinfo("Language", "Language preference: " + self.language +
                            ". Main navigation and AI replies are being localized progressively.")
        if self.current_user:
            self._render_navigation()

    def show_welcome(self):
        self._set_screen("welcome")
        self._clear_content()
        self.sidebar.pack_forget()
        self.chat_launcher.place_forget()
        shell = tk.Frame(self.content, bg=WHITE)
        shell.pack(fill="both", expand=True, padx=22, pady=22)
        left = tk.Frame(shell, bg=GREEN_DARK, width=460)
        left.pack(side="left", fill="both", expand=True)
        left.pack_propagate(False)
        brand = tk.Frame(left, bg=GREEN_DARK)
        brand.pack(fill="both", expand=True, padx=42, pady=34)
        self._draw_aidlink_logo(brand, size=112, background=GREEN_DARK)
        tk.Label(brand, text="AidLink", bg=GREEN_DARK, fg=WHITE,
                 font=("Segoe UI", 32, "bold")).pack(anchor="w", pady=(12, 4))
        tk.Label(brand, text="Connecting Kindness. Changing Lives.",
                 bg=GREEN_DARK, fg=GREEN_LIGHT, font=("Segoe UI", 14, "bold"),
                 wraplength=350).pack(anchor="w", pady=(4, 18))
        for line in ["Request essential support", "Discover ways to contribute",
                     "Coordinate community campaigns"]:
            tk.Label(brand, text="✦  " + line, bg=GREEN_DARK, fg=WHITE,
                     font=FONT_BODY).pack(anchor="w", pady=8)

        right = tk.Frame(shell, bg=WHITE, width=430)
        right.pack(side="right", fill="both", expand=True)
        right.pack_propagate(False)
        card = tk.Frame(right, bg=WHITE)
        card.place(relx=.5, rely=.5, anchor="center", relwidth=.78)
        tk.Label(card, text="WELCOME BACK", bg=WHITE, fg=GREEN_MAIN,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 10))
        tk.Label(card, text="Sign in to AidLink", bg=WHITE, fg=GREEN_DARK,
                 font=("Segoe UI", 24, "bold")).pack(anchor="w")
        tk.Label(card, text="Your account opens the right workspace for your role.",
                 bg=WHITE, fg=GREY_TEXT, font=FONT_BODY, wraplength=340,
                 justify="left").pack(anchor="w", pady=(8, 18))
        tk.Label(card, text="Username", bg=WHITE, fg=GREY_TEXT).pack(anchor="w")
        self.login_username = tk.Entry(card, font=FONT_BODY, relief="solid", bd=1)
        self.login_username.pack(fill="x", pady=(3, 12), ipady=7)
        tk.Label(card, text="Password", bg=WHITE, fg=GREY_TEXT).pack(anchor="w")
        self.login_password = tk.Entry(card, show="•", font=FONT_BODY, relief="solid", bd=1)
        self.login_password.pack(fill="x", pady=(3, 14), ipady=7)
        tk.Button(card, text="Sign in  →", command=self.sign_in, bg=GREEN_MAIN,
                  fg=WHITE, relief="flat", font=("Segoe UI", 11, "bold"),
                  padx=20, pady=11).pack(fill="x", pady=(2, 10))
        if db.count_users() == 0:
            tk.Button(card, text="First-time administrator setup",
                      command=self.setup_first_admin, bg="#f3f4f6",
                      fg="#374151", relief="flat", pady=8).pack(fill="x", pady=(10, 0))
            tk.Label(card, text="Create the administrator first. The admin can then manage requester and donor accounts.",
                     bg=WHITE, fg=GREY_TEXT, font=("Segoe UI", 8),
                     wraplength=340).pack(anchor="w", pady=(8, 0))
        else:
            row = tk.Frame(card, bg=WHITE)
            row.pack(fill="x", pady=4)
            tk.Button(row, text="Requester registration", command=self.register_account,
                      bg="#e7f4eb", fg=GREEN_DARK, relief="flat", padx=7, pady=8).pack(fill="x", pady=3)
            tk.Button(row, text="Donor registration", command=self.register_donor,
                      bg="#e7f4eb", fg=GREEN_DARK, relief="flat", padx=7, pady=8).pack(fill="x", pady=3)
        tk.Label(card, text="Local desktop accounts · passwords are stored as salted hashes",
                 bg=WHITE, fg=GREY_TEXT, font=("Segoe UI", 8),
                 wraplength=340).pack(anchor="w", pady=(12, 0))


    # ============================================================
    #  DASHBOARD
    # ============================================================
    def show_dashboard(self):
        """Dashboard with stat cards, bar chart, and recent requests."""
        if not self.current_user:
            return self.show_welcome()
        if self.current_user["role"] == "requester":
            return self.show_requester_home()
        if self.current_user["role"] == "donor":
            return self.show_donor_home()
        self._set_screen("dashboard")
        self._clear_content()

        header = tk.Frame(self.content, bg=GREY_BG)
        header.pack(fill="x", padx=25, pady=(20, 10))
        tk.Label(header, text="Dashboard", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(side="left")
        tk.Label(header, text="Overview of all assistance requests",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(side="left", padx=15, pady=(8, 0))

        stats = db.get_dashboard_stats()

        cards_frame = tk.Frame(self.content, bg=GREY_BG)
        cards_frame.pack(fill="x", padx=25, pady=15)

        cards = [
            ("Total Requests", stats["total"], GREEN_DARK),
            ("Open", stats["open"], "#ef6c00"),
            ("Completed", stats["completed"], GREEN_MAIN),
            ("Food", stats["food"], "#388e3c"),
            ("Money", stats["money"], "#1565c0"),
            ("Clothes", stats["clothes"], "#6a1b9a"),
        ]

        for i, (title, value, color) in enumerate(cards):
            row, col = divmod(i, 3)
            card = tk.Frame(cards_frame, bg=WHITE, highlightthickness=1,
                            highlightbackground=BORDER)
            card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")

            tk.Frame(card, bg=color, height=5).pack(fill="x")
            tk.Label(card, text=title, bg=WHITE, fg=GREY_TEXT,
                     font=FONT_SMALL).pack(anchor="w", padx=15, pady=(12, 0))
            tk.Label(card, text=str(value), bg=WHITE, fg=color,
                     font=("Segoe UI", 26, "bold")).pack(anchor="w", padx=15, pady=(0, 15))

        for c in range(3):
            cards_frame.columnconfigure(c, weight=1)

        # Bar chart
        tk.Label(self.content, text="Requests by Category", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_H2).pack(anchor="w", padx=25, pady=(15, 5))

        chart_card = tk.Frame(self.content, bg=WHITE, highlightthickness=1,
                              highlightbackground=BORDER)
        chart_card.pack(fill="x", padx=25, pady=(0, 15))

        canvas = tk.Canvas(chart_card, bg=WHITE, height=160, highlightthickness=0)
        canvas.pack(fill="x", padx=20, pady=15)

        self._draw_bar_chart(canvas, {
            "Food": stats["food"],
            "Money": stats["money"],
            "Clothes": stats["clothes"],
        })

        # Recent requests
        tk.Label(self.content, text="Recent Requests", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_H2).pack(anchor="w", padx=25, pady=(10, 5))

        recent = db.get_all_requests()[:5]
        if not recent:
            tk.Label(self.content, text="No requests yet. Go to 'Submit Request'.",
                     bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=25)
            return

        for r in recent:
            self._mini_request_row(self.content, r)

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
        row = tk.Frame(parent, bg=WHITE, highlightthickness=1,
                       highlightbackground=BORDER)
        row.pack(fill="x", padx=25, pady=3)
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
        if not self._require_role("requester", "admin"):
            return
        self._set_screen("submit")
        self._clear_content()

        tk.Label(self.content, text="Submit Assistance Request",
                 bg=GREY_BG, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=25, pady=(20, 5))
        tk.Label(self.content, text="Fill in the form below to request help.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", padx=25)

        form = tk.Frame(self.content, bg=WHITE, highlightthickness=1,
                        highlightbackground=BORDER)
        form.pack(padx=25, pady=20, fill="x")

        fields = tk.Frame(form, bg=WHITE)
        fields.pack(fill="x", padx=25, pady=25)

        tk.Label(fields, text="Full Name *", bg=WHITE, fg="#333",
                 font=FONT_BODY).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.ent_name = tk.Entry(fields, font=FONT_BODY, relief="solid",
                                 bd=1, width=60)
        self.ent_name.grid(row=1, column=0, sticky="we", pady=(0, 15), ipady=5)
        if self.current_user and self.current_user["role"] == "requester":
            self.ent_name.insert(0, self.current_user["full_name"])
            self.ent_name.config(state="disabled")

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

        desc_head = tk.Frame(fields, bg=WHITE)
        desc_head.grid(row=6, column=0, sticky="we", pady=(0, 4))
        tk.Label(desc_head, text="Description of the Problem *", bg=WHITE,
                 fg="#333", font=FONT_BODY).pack(side="left")
        tk.Button(desc_head, text="✦ Improve with AI", command=self._improve_request_description,
                  bg=GREEN_LIGHT, fg=GREEN_DARK, relief="flat", padx=10, pady=5,
                  font=("Segoe UI", 9, "bold")).pack(side="right")
        self.txt_desc = tk.Text(fields, height=6, width=60, font=FONT_BODY,
                                relief="solid", bd=1)
        self.txt_desc.grid(row=7, column=0, sticky="we", pady=(0, 15))

        tk.Label(fields, text="Link to a Campaign (optional)", bg=WHITE,
                 fg="#333", font=FONT_BODY).grid(row=8, column=0, sticky="w", pady=(0, 4))
        self.cmb_request_campaign = ttk.Combobox(
            fields, values=self._campaign_choices(), state="readonly",
            font=FONT_BODY, width=58
        )
        self.cmb_request_campaign.grid(row=9, column=0, sticky="we", pady=(0, 15), ipady=4)
        self.cmb_request_campaign.set("No campaign")

        fields.columnconfigure(0, weight=1)

        tk.Button(
            form, text="  Submit Request  ", command=self._submit_request,
            bg=GREEN_MAIN, fg=WHITE, font=("Segoe UI", 11, "bold"),
            relief="flat", padx=20, pady=10, cursor="hand2",
            activebackground=GREEN_HOVER, activeforeground=WHITE, borderwidth=0
        ).pack(anchor="e", padx=25, pady=(0, 25))

    def show_edit_request(self, request_id):
        if not self._require_role("requester"):
            return
        req = db.get_request(request_id)
        if not req or req.get("requester_id") != self.current_user["id"]:
            messagebox.showerror("Not available", "This request does not belong to your account.")
            return
        if req["status"] != "Open" or db.has_linked_contribution(request_id):
            messagebox.showwarning("Request locked", "A donor offer is linked or the request is no longer open. Editing is disabled.")
            self.show_my_requests()
            return
        self._set_screen("edit_request")
        self._clear_content()
        tk.Label(self.content, text=f"Edit Request #{request_id}", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=25, pady=15)
        form = tk.Frame(self.content, bg=WHITE, padx=20, pady=18)
        form.pack(fill="x", padx=25, pady=10)
        tk.Label(form, text="Category", bg=WHITE, fg=GREY_TEXT).pack(anchor="w")
        category = ttk.Combobox(form, values=["Food", "Money", "Clothes"], state="readonly")
        category.pack(fill="x", pady=(3, 10))
        category.set(req["category"])
        tk.Label(form, text="Location", bg=WHITE, fg=GREY_TEXT).pack(anchor="w")
        location = tk.Entry(form, font=FONT_BODY)
        location.pack(fill="x", pady=(3, 10), ipady=5)
        location.insert(0, req["location"])
        tk.Label(form, text="Description", bg=WHITE, fg=GREY_TEXT).pack(anchor="w")
        description = tk.Text(form, height=7, font=FONT_BODY)
        description.pack(fill="x", pady=(3, 10))
        description.insert("1.0", req["description"])
        tk.Label(form, text="Campaign", bg=WHITE, fg=GREY_TEXT).pack(anchor="w")
        campaign = ttk.Combobox(form, values=self._campaign_choices(), state="readonly")
        campaign.pack(fill="x", pady=(3, 12))
        campaign.set(f"{req['campaign_id']}: " + next((c["title"] for c in db.get_campaigns() if c["id"] == req.get("campaign_id")), "Campaign") if req.get("campaign_id") else "No campaign")
        def save():
            cat, loc, desc = category.get().strip(), location.get().strip(), description.get("1.0", "end").strip()
            if not cat or not loc or len(desc) < 10:
                messagebox.showwarning("Check details", "Choose a category, enter a location, and provide at least 10 description characters.")
                return
            choice = campaign.get().strip()
            campaign_id = int(choice.split(":", 1)[0]) if choice and choice != "No campaign" else None
            changed = db.update_request(request_id, self.current_user["id"], cat, loc, desc, campaign_id)
            if changed:
                messagebox.showinfo("Saved", "Your request has been updated.")
            else:
                messagebox.showwarning("Request locked", "A donor offer may have arrived while editing. No changes were saved.")
            self.show_my_requests()
        tk.Button(form, text="Save changes", command=save, bg=GREEN_MAIN, fg=WHITE,
                  relief="flat", padx=16, pady=9).pack(anchor="e")

    def _improve_request_description(self):
        draft = self.txt_desc.get("1.0", "end").strip()
        if len(draft) < 10:
            messagebox.showinfo("Add a little detail", "Write a few sentences about the support needed first.")
            return
        self.description_ai_button = None
        def worker():
            try:
                improved = ai.improve_request_description(draft)
                self.root.after(0, lambda: self._apply_improved_description(improved, None))
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): self._apply_improved_description(None, err))
        threading.Thread(target=worker, daemon=True).start()
        messagebox.showinfo("AI writing assistant", "Improving your description. The text will be updated when ready.")

    def _apply_improved_description(self, improved, error):
        if error:
            messagebox.showerror("AI writing assistant", "Could not improve the description.\n" + error)
            return
        try:
            self.txt_desc.delete("1.0", "end")
            self.txt_desc.insert("1.0", improved)
        except tk.TclError:
            pass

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
        if not description:
            errors.append("• Description is required")
        elif len(description) < 10:
            errors.append("• Description must be at least 10 characters")

        if errors:
            messagebox.showwarning("Incomplete Form", "\n".join(errors))
            return

        campaign_choice = self.cmb_request_campaign.get()
        campaign_id = int(campaign_choice.split(":", 1)[0]) if campaign_choice and campaign_choice != "No campaign" else None
        owner_id = self.current_user["id"] if self.current_user and self.current_user["role"] == "requester" else None
        db.add_request(name, category, location, description, campaign_id, owner_id)
        messagebox.showinfo("Success", "Request submitted successfully!")
        if self.current_user and self.current_user["role"] == "requester":
            self.show_my_requests()
        else:
            self.show_dashboard()


    # ============================================================
    #  CAMPAIGNS: ADMIN CREATION + DONOR CONTRIBUTIONS
    # ============================================================
    def _campaign_choices(self):
        return ["No campaign"] + [
            f"{c['id']}: {c['title']}" for c in db.get_campaigns()
            if c["status"] == "Active"
        ]

    def show_campaigns(self):
        """Campaign workspace: create campaigns, link requests, and record donor offers."""
        if not self._require_role("admin", "donor", "requester"):
            return
        self._set_screen("campaigns")
        self._clear_content()

        outer = tk.Frame(self.content, bg=GREY_BG)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=GREY_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        page = tk.Frame(canvas, bg=GREY_BG)
        window_id = canvas.create_window((0, 0), window=page, anchor="nw")
        page.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))

        header = tk.Frame(page, bg=GREY_BG)
        header.pack(fill="x", padx=25, pady=(20, 8))
        tk.Label(header, text="Campaigns & Contributions", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w")
        tk.Label(header, text="Admins create campaigns. Requesters link needs to them. Donors offer money or goods.",
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", pady=(4, 0))

        # Campaign creation panel (admin workflow in this local demo).
        create = tk.LabelFrame(page, text="  Admin: Create a campaign  ",
                               bg=WHITE, fg=GREEN_DARK, font=FONT_H2,
                               padx=16, pady=12)
        if self.current_user["role"] == "admin":
            create.pack(fill="x", padx=25, pady=10)
        self.ent_campaign_title = tk.Entry(create, font=FONT_BODY, relief="solid", bd=1)
        self.ent_campaign_title.pack(fill="x", pady=5, ipady=5)
        self.ent_campaign_title.insert(0, "Campaign title")
        self.ent_campaign_description = tk.Text(create, height=3, font=FONT_BODY,
                                                 relief="solid", bd=1)
        self.ent_campaign_description.pack(fill="x", pady=5)
        self.ent_campaign_description.insert("1.0", "Describe the goal and who the campaign will support.")
        goal_row = tk.Frame(create, bg=WHITE)
        goal_row.pack(fill="x", pady=5)
        tk.Label(goal_row, text="Fundraising target (optional):", bg=WHITE,
                 fg=GREY_TEXT, font=FONT_BODY).pack(side="left")
        self.ent_campaign_goal = tk.Entry(goal_row, width=18, font=FONT_BODY,
                                          relief="solid", bd=1)
        self.ent_campaign_goal.pack(side="left", padx=8, ipady=4)
        self.ent_campaign_goal.insert(0, "0")
        tk.Button(create, text="＋ Create Campaign", command=self._create_campaign,
                  bg=GREEN_MAIN, fg=WHITE, font=("Segoe UI", 10, "bold"),
                  relief="flat", padx=16, pady=8, cursor="hand2",
                  activebackground=GREEN_HOVER, activeforeground=WHITE,
                  bd=0).pack(anchor="e", pady=(5, 0))

        # Campaign list.
        tk.Label(page, text="Active campaigns", bg=GREY_BG,
                 fg=GREEN_DARK, font=FONT_H2).pack(anchor="w", padx=25, pady=(8, 4))
        campaign_list = tk.Frame(page, bg=GREY_BG)
        campaign_list.pack(fill="x", padx=25)
        campaigns = db.get_campaigns()
        if not campaigns:
            tk.Label(campaign_list, text="No campaigns yet. An admin can create the first one above.",
                     bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY).pack(anchor="w", pady=8)
        for campaign in campaigns:
            card = tk.Frame(campaign_list, bg=WHITE, highlightthickness=1,
                            highlightbackground=BORDER, padx=14, pady=10)
            card.pack(fill="x", pady=4)
            raised = db.get_campaign_raised(campaign["id"])
            pending = db.get_campaign_pending(campaign["id"])
            goal = float(campaign["goal_amount"] or 0)
            progress = min(100, int(raised / goal * 100)) if goal > 0 else 0
            tk.Label(card, text=campaign["title"], bg=WHITE, fg=GREEN_DARK,
                     font=("Segoe UI", 11, "bold")).pack(anchor="w")
            tk.Label(card, text=campaign["description"], bg=WHITE, fg=GREY_TEXT,
                     font=FONT_SMALL, wraplength=850, justify="left").pack(anchor="w", pady=3)
            summary = f"Approved funding: {raised:,.2f}  |  Pending review: {pending:,.2f}"
            if goal > 0:
                summary += f"  |  Target: {goal:,.2f}  |  {progress}% funded (approved only)"
            tk.Label(card, text=summary, bg=WHITE, fg=GREEN_MAIN,
                     font=("Segoe UI", 9, "bold")).pack(anchor="w")

            linked_requests = db.get_requests_by_campaign(campaign["id"])
            open_requests = [req for req in linked_requests if req["status"] == "Open"]
            request_summary = f"Linked requests: {len(linked_requests)} total · {len(open_requests)} still open"
            tk.Label(card, text=request_summary, bg=WHITE, fg=GREY_TEXT,
                     font=FONT_SMALL).pack(anchor="w", pady=(4, 0))
            if linked_requests:
                for req in linked_requests[:4]:
                    status_color = GREEN_MAIN if req["status"] == "Open" else GREY_TEXT
                    tk.Label(card,
                             text=f"#{req['id']} · {req['category']} · {req['location']} · {req['status']}\n{req['description']}",
                             bg=WHITE, fg=status_color, font=FONT_SMALL,
                             wraplength=850, justify="left").pack(anchor="w", padx=10, pady=2)
                if len(linked_requests) > 4:
                    tk.Label(card, text=f"+ {len(linked_requests) - 4} more linked requests",
                             bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", padx=10)
            else:
                tk.Label(card, text="No requests have been linked to this campaign yet.",
                         bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", pady=(3, 0))

        # Donor contribution form.
        contribute = tk.LabelFrame(page, text="  Donor: Offer a contribution  ",
                                   bg=WHITE, fg=GREEN_DARK, font=FONT_H2,
                                   padx=16, pady=12)
        if self.current_user["role"] in ("admin", "donor"):
            contribute.pack(fill="x", padx=25, pady=12)
        self.cmb_donor_campaign = ttk.Combobox(
            contribute, values=self._campaign_choices(), state="readonly",
            font=FONT_BODY
        )
        self.cmb_donor_campaign.pack(fill="x", pady=5, ipady=4)
        if self.cmb_donor_campaign["values"]:
            self.cmb_donor_campaign.current(0)
        tk.Label(contribute, text="Optionally choose a specific open request to support:",
                 bg=WHITE, fg=GREY_TEXT, font=FONT_SMALL).pack(anchor="w", pady=(5, 0))
        self.cmb_donor_request = ttk.Combobox(
            contribute, values=["General campaign support"], state="readonly",
            font=FONT_BODY
        )
        self.cmb_donor_request.pack(fill="x", pady=5, ipady=4)
        self.cmb_donor_campaign.bind("<<ComboboxSelected>>",
                                     self._refresh_donor_request_choices)
        self._refresh_donor_request_choices()
        donor_row = tk.Frame(contribute, bg=WHITE)
        donor_row.pack(fill="x", pady=4)
        self.ent_donor_name = tk.Entry(donor_row, font=FONT_BODY, relief="solid", bd=1)
        if self.current_user["role"] == "admin":
            self.ent_donor_name.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=5)
            self.ent_donor_name.insert(0, "Donor name")
        self.cmb_contribution_type = ttk.Combobox(
            donor_row, values=["Money", "Food", "Clothes", "Other"],
            state="readonly", width=14, font=FONT_BODY
        )
        self.cmb_contribution_type.pack(side="left", padx=6)
        self.cmb_contribution_type.set("Money")
        self.ent_contribution_amount = tk.Entry(donor_row, width=16, font=FONT_BODY,
                                                 relief="solid", bd=1)
        self.ent_contribution_amount.pack(side="left", padx=6, ipady=5)
        self.ent_contribution_amount.insert(0, "Amount (if money)")
        self.ent_contribution_item = tk.Entry(contribute, font=FONT_BODY, relief="solid", bd=1)
        self.ent_contribution_item.pack(fill="x", pady=5, ipady=5)
        self.ent_contribution_item.insert(0, "Describe goods / items (if not money)")
        self.txt_contribution_note = tk.Text(contribute, height=2, font=FONT_BODY,
                                             relief="solid", bd=1)
        self.txt_contribution_note.pack(fill="x", pady=5)
        self.txt_contribution_note.insert("1.0", "Optional note or preferred handover arrangement")
        tk.Button(contribute, text="Send contribution offer", command=self._submit_contribution,
                  bg="#2563A6", fg=WHITE, font=("Segoe UI", 10, "bold"),
                  relief="flat", padx=16, pady=8, cursor="hand2",
                  bd=0).pack(anchor="e", pady=(4, 0))

        # Admin review list.
        if self.current_user["role"] == "admin":
            admin_review_header = tk.Frame(page, bg=GREY_BG)
            admin_review_header.pack(fill="x", padx=25, pady=(5, 4))
            tk.Label(admin_review_header, text="Contribution offers · Admin review",
                     bg=GREY_BG, fg=GREEN_DARK, font=FONT_H2).pack(side="left")
            tk.Button(admin_review_header, text="↻ Refresh offers",
                      command=self.show_campaigns, bg=GREEN_MAIN, fg=WHITE,
                      relief="flat", padx=12, pady=6).pack(side="right")
        review = tk.Frame(page, bg=WHITE, highlightthickness=1,
                          highlightbackground=BORDER)
        if self.current_user["role"] == "admin":
            review.pack(fill="both", expand=True, padx=25, pady=(0, 18))
        cols = ("id", "campaign", "target", "donor", "type", "offer", "status")
        self.contribution_tree = ttk.Treeview(review, columns=cols, show="headings",
                                              height=5, selectmode="browse")
        for col, label, width in [
            ("id", "ID", 45), ("campaign", "Campaign", 150), ("target", "Linked request", 180),
            ("donor", "Donor", 115), ("type", "Type", 80), ("offer", "Offer", 180),
            ("status", "Status", 85)
        ]:
            self.contribution_tree.heading(col, text=label)
            self.contribution_tree.column(col, width=width, anchor="w")
        self.contribution_tree.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        scroll = ttk.Scrollbar(review, orient="vertical", command=self.contribution_tree.yview)
        self.contribution_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        for offer in db.get_contributions():
            detail = f"{offer['amount']:,.2f}" if offer["contribution_type"] == "Money" else offer["item_description"]
            target = (f"#{offer['request_id']} · {offer['request_category']}"
                      if offer.get("request_id") and offer.get("request_category")
                      else "General campaign")
            self.contribution_tree.insert("", "end", iid=str(offer["id"]),
                values=(offer["id"], offer["campaign_title"], target, offer["donor_name"],
                        offer["contribution_type"], detail, offer["status"]))
        actions = tk.Frame(page, bg=GREY_BG)
        if self.current_user["role"] == "admin":
            actions.pack(fill="x", padx=25, pady=(0, 15))
        tk.Button(actions, text="Approve selected", command=lambda: self._review_contribution("Approved"),
                  bg=GREEN_MAIN, fg=WHITE, relief="flat", padx=12, pady=7).pack(side="left", padx=4)
        tk.Button(actions, text="Decline selected", command=lambda: self._review_contribution("Declined"),
                  bg="#B45309", fg=WHITE, relief="flat", padx=12, pady=7).pack(side="left", padx=4)

    def _refresh_donor_request_choices(self, event=None):
        """Refresh target requests whenever the donor changes campaign."""
        if not hasattr(self, "cmb_donor_request"):
            return
        choice = self.cmb_donor_campaign.get().strip()
        if not choice or choice == "No campaign":
            requests = []
        else:
            campaign_id = int(choice.split(":", 1)[0])
            requests = [req for req in db.get_requests_by_campaign(campaign_id)
                        if req["status"] == "Open"]
        self._donor_request_map = {
            f"#{req['id']} · {req['category']} · {req['location']} · {req['full_name']}": req["id"]
            for req in requests
        }
        choices = ["General campaign support"] + list(self._donor_request_map.keys())
        self.cmb_donor_request["values"] = choices
        self.cmb_donor_request.current(0)

    def _create_campaign(self):
        if not self._require_role("admin"):
            return
        title = self.ent_campaign_title.get().strip()
        description = self.ent_campaign_description.get("1.0", "end").strip()
        try:
            goal = float(self.ent_campaign_goal.get().strip() or 0)
            if goal < 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Invalid target", "Enter a valid non-negative number for the target.")
            return
        if not title or title == "Campaign title" or not description or description.startswith("Describe the goal"):
            messagebox.showwarning("Missing details", "Enter a campaign title and description.")
            return
        db.add_campaign(title, description, goal)
        messagebox.showinfo("Campaign created", "The campaign is now listed for requesters and donors.")
        self.show_campaigns()

    def _submit_contribution(self):
        if not self._require_role("donor", "admin"):
            return
        choice = self.cmb_donor_campaign.get().strip()
        donor = self.current_user["full_name"] if self.current_user["role"] == "donor" else self.ent_donor_name.get().strip()
        kind = self.cmb_contribution_type.get().strip()
        item = self.ent_contribution_item.get().strip()
        if not choice or choice == "No campaign":
            messagebox.showwarning("Choose a campaign", "Create or select an active campaign first.")
            return
        if not donor or donor == "Donor name":
            messagebox.showwarning("Donor name required", "Enter the donor's name.")
            return
        try:
            amount = float(self.ent_contribution_amount.get().strip()) if kind == "Money" else 0
            if kind == "Money" and amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Invalid amount", "For money offers, enter an amount greater than zero.")
            return
        if kind != "Money" and (not item or item.startswith("Describe goods")):
            messagebox.showwarning("Describe the offer", "Describe the goods or items being offered.")
            return
        campaign_id = int(choice.split(":", 1)[0])
        note = self.txt_contribution_note.get("1.0", "end").strip()
        if note.startswith("Optional note"):
            note = ""
        target_label = self.cmb_donor_request.get().strip()
        request_id = self._donor_request_map.get(target_label)
        donor_user_id = self.current_user["id"] if self.current_user["role"] == "donor" else None
        db.add_contribution(campaign_id, donor, kind, amount, item, note, request_id, donor_user_id)
        messagebox.showinfo(
            "Offer submitted",
            "Your offer is saved as Pending until an admin reviews it. "
            "The admin will coordinate the handover; the request is not completed automatically."
        )
        self.show_campaigns()

    def _review_contribution(self, status):
        if not self._require_role("admin"):
            return
        selected = self.contribution_tree.selection()
        if not selected:
            messagebox.showinfo("Select an offer", "Select a contribution offer first.")
            return
        offer_id = int(selected[0])
        db.update_contribution_status(offer_id, status)
        self.show_campaigns()
        messagebox.showinfo("Updated", f"Contribution marked {status.lower()}.")

    # ============================================================
    #  ALL REQUESTS
    # ============================================================
    def show_all_requests(self):
        """Table of all requests with filters, search, and actions."""
        if not self._require_role("admin"):
            return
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
            inner, values=["All", "Open", "Completed"],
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

        # Action buttons
        btn_frame = tk.Frame(self.content, bg=GREY_BG)
        btn_frame.pack(fill="x", padx=25, pady=(0, 20))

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

    def _set_status(self, status):
        """Change status with confirmation."""
        if self.selected_request_id is None:
            messagebox.showinfo("Select a request", "Please select a request first.")
            return
        if not messagebox.askyesno("Confirm", f"Mark this request as {status}?"):
            return
        db.update_status(self.selected_request_id, status)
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
    #  FLOATING AIDLINK CHATBOT
    # ============================================================
    def open_chatbot(self):
        """Open a reliable floating chatbot with a permanently visible composer."""
        existing = getattr(self, "chat_window", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.deiconify()
                    existing.lift()
                    existing.focus_force()
                    self.chat_input.focus_set()
                    return
            except tk.TclError:
                pass
        window = tk.Toplevel(self.root)
        self.chat_window = window
        window.title("AidLink Chatbot")
        window.geometry("560x720")
        window.minsize(460, 560)
        window.configure(bg="#f2f6f3")
        window.transient(self.root)
        window.grid_columnconfigure(0, weight=1)
        window.grid_rowconfigure(2, weight=1)
        self.chat_messages = [{"role": "assistant", "content":
            "Hello! I'm your AidLink assistant. Ask me about requests, campaigns, contributions, or using the app. Write in English or Amharic."}]
        header = tk.Frame(window, bg=GREEN_DARK, padx=18, pady=13)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(header, text="🤖  AidLink Chatbot", bg=GREEN_DARK, fg=WHITE,
                 font=("Segoe UI", 16, "bold")).pack(side="left")
        tk.Button(header, text="Clear", command=self._clear_chat_history,
                  bg="#1f7a45", fg=WHITE, relief="flat", bd=0,
                  padx=10, pady=5).pack(side="right", padx=(5, 0))
        tk.Button(header, text="×", command=self._close_chatbot,
                  bg="#1f7a45", fg=WHITE, relief="flat", bd=0,
                  padx=10, pady=5).pack(side="right")
        quick = tk.Frame(window, bg="#f2f6f3", padx=12, pady=7)
        quick.grid(row=1, column=0, sticky="ew")
        for prompt in ("How do I submit a request?", "How can I contribute?", "What can AI Assist do?"):
            tk.Button(quick, text=prompt, command=lambda p=prompt: self._use_chat_prompt(p),
                      bg="#e8f5ec", fg="#14532d", relief="flat", bd=0,
                      padx=7, pady=5, font=("Segoe UI", 8)).pack(side="left", padx=(0, 5))
        chat_card = tk.Frame(window, bg=WHITE, highlightthickness=1,
                             highlightbackground="#dce7df")
        chat_card.grid(row=2, column=0, sticky="nsew", padx=12, pady=(4, 8))
        chat_card.grid_rowconfigure(0, weight=1)
        chat_card.grid_columnconfigure(0, weight=1)
        self.chat_display = tk.Text(chat_card, wrap="word", state="disabled",
                                    bg=WHITE, fg="#1f2937", font=("Segoe UI", 10),
                                    relief="flat", padx=13, pady=12)
        scroll = ttk.Scrollbar(chat_card, orient="vertical", command=self.chat_display.yview)
        self.chat_display.configure(yscrollcommand=scroll.set)
        self.chat_display.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.chat_display.tag_configure("bot_name", foreground="#15803d", font=("Segoe UI", 9, "bold"), spacing1=8)
        self.chat_display.tag_configure("user_name", foreground="#2563eb", font=("Segoe UI", 9, "bold"), spacing1=8)
        self.chat_display.tag_configure("bot_text", foreground="#263238", font=("Segoe UI", 10), lmargin1=8, lmargin2=8)
        self.chat_display.tag_configure("user_text", foreground="#1e3a8a", font=("Segoe UI", 10), lmargin1=8, lmargin2=8)
        composer = tk.Frame(window, bg="#f2f6f3", padx=12, pady=8)
        composer.grid(row=3, column=0, sticky="ew")
        composer.grid_columnconfigure(0, weight=1)
        tk.Label(composer, text="WRITE A MESSAGE", bg="#f2f6f3", fg=GREEN_DARK,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 5))
        entry_row = tk.Frame(composer, bg=WHITE, highlightthickness=2,
                             highlightbackground=GREEN_MAIN, padx=6, pady=6)
        entry_row.grid(row=1, column=0, sticky="ew")
        entry_row.grid_columnconfigure(0, weight=1)
        self.chat_input = tk.Text(entry_row, height=3, wrap="word", font=("Segoe UI", 11),
                                  bg=WHITE, fg="#202124", relief="flat", bd=0,
                                  padx=8, pady=7, insertbackground=GREEN_MAIN, takefocus=True)
        self.chat_input.grid(row=0, column=0, sticky="nsew")
        self.chat_input.bind("<Control-Return>", lambda _event: (self._send_chat_message(), "break")[1])
        self.chat_send_button = tk.Button(entry_row, text="Send  ➤", command=self._send_chat_message,
            bg=GREEN_MAIN, fg=WHITE, activebackground=GREEN_HOVER, activeforeground=WHITE,
            font=("Segoe UI", 10, "bold"), relief="flat", bd=0, padx=16, pady=12,
            cursor="hand2", takefocus=True)
        self.chat_send_button.grid(row=0, column=1, padx=(7, 1), sticky="se")
        tk.Label(composer, text="English or Amharic · Ctrl + Enter to send",
                 bg="#f2f6f3", fg="#718078", font=("Segoe UI", 8)).grid(row=2, column=0, sticky="w", pady=(5, 0))
        tk.Label(window, text="Never share passwords or private account details.",
                 bg="#f2f6f3", fg="#718078", font=("Segoe UI", 8)).grid(row=4, column=0, pady=(0, 6))
        self._append_chat_message("AidLink AI", self.chat_messages[0]["content"])
        window.protocol("WM_DELETE_WINDOW", self._close_chatbot)
        window.after(150, lambda: self.chat_input.focus_force())

    def _use_chat_prompt(self, prompt):
        """Place a suggested question in the composer and send it."""
        if not getattr(self, "chat_input", None):
            return
        self.chat_input.delete("1.0", "end")
        self.chat_input.insert("1.0", prompt)
        self._send_chat_message()

    def _clear_chat_history(self):
        """Reset the visible conversation to the initial welcome message."""
        greeting = (
            "Hello! I'm your AidLink assistant. I can guide you through "
            "submitting requests, understanding donations, and using the app. "
            "You can write in English or Amharic."
        )
        self.chat_messages = [{"role": "assistant", "content": greeting}]
        if getattr(self, "chat_display", None):
            self.chat_display.configure(state="normal")
            self.chat_display.delete("1.0", "end")
            self.chat_display.configure(state="disabled")
            self._append_chat_message("AidLink AI", greeting, is_user=False)

    def _close_chatbot(self):
        """Close the chat window safely."""
        if getattr(self, "chat_window", None) is not None:
            try:
                self.chat_window.destroy()
            except tk.TclError:
                pass
        self.chat_window = None

    def _append_chat_message(self, speaker, text, is_user=False):
        """Append a formatted message to the chat history."""
        if not getattr(self, "chat_display", None):
            return
        try:
            self.chat_display.configure(state="normal")
            self.chat_display.insert(
                "end", speaker + "\n", "user_name" if is_user else "bot_name"
            )
            self.chat_display.insert(
                "end", text + "\n\n", "user_text" if is_user else "bot_text"
            )
            self.chat_display.configure(state="disabled")
            self.chat_display.see("end")
        except tk.TclError:
            pass

    def _send_chat_message(self):
        """Send the user's message to Groq without freezing the UI."""
        user_text = self.chat_input.get("1.0", "end").strip()
        if not user_text or user_text == "Type your question here…":
            return

        self.chat_input.delete("1.0", "end")
        self.chat_input.config(fg="#202124")
        self._append_chat_message("You", user_text, is_user=True)
        self.chat_messages.append({"role": "user", "content": user_text})
        self.chat_send_button.configure(state="disabled", text="Sending…")
        self._append_chat_message("AidLink AI", "Thinking…")

        # Keep the prompt history bounded so the conversation remains responsive.
        request_history = self.chat_messages[-13:].copy()

        def worker():
            try:
                answer = ai.chat_response(
                    request_history,
                    user_role=self.current_user["role"] if self.current_user else None
                )
                self.chat_messages.append({"role": "assistant", "content": answer})
                self.root.after(0, lambda: self._finish_chat_response(answer, None))
            except Exception as exc:
                self.root.after(
                    0, lambda error=str(exc): self._finish_chat_response(None, error)
                )

        threading.Thread(target=worker, daemon=True).start()

    def _finish_chat_response(self, answer=None, error=None):
        """Display the completed Groq response."""
        try:
            self.chat_send_button.configure(state="normal", text="Send  ➤")
        except tk.TclError:
            return

        # Remove the latest temporary thinking message.
        self.chat_display.configure(state="normal")
        content = self.chat_display.get("1.0", "end")
        marker = "AidLink AI\nThinking…\n\n"
        position = content.rfind(marker)
        if position >= 0:
            self.chat_display.delete(
                f"1.0+{position}c", f"1.0+{position + len(marker)}c"
            )
        self.chat_display.configure(state="disabled")

        if error:
            self._append_chat_message(
                "AidLink AI",
                "I couldn't get a response from Groq. Check your internet connection "
                "and GROQ_API_KEY in the .env file.\n\nDetails: " + error,
            )
        else:
            self._append_chat_message("AidLink AI", answer or "I couldn't create a response.")

    # ============================================================
    #  AI ASSIST
    # ============================================================
    def show_ai_assist(self):
        """Modern AI request-analysis workspace."""
        if not self._require_role("admin", "requester"):
            return
        self._set_screen("ai")
        self._clear_content()

        if self.current_user["role"] == "requester":
            tk.Label(self.content, text="AI Request Writing Assistant",
                     bg=GREY_BG, fg=GREEN_DARK, font=FONT_TITLE).pack(anchor="w", padx=28, pady=(24, 8))
            tk.Label(self.content,
                     text="Improve your request description before publishing. The AI will keep your original facts and will not invent details.",
                     bg=GREY_BG, fg=GREY_TEXT, font=FONT_BODY, wraplength=820,
                     justify="left").pack(anchor="w", padx=28)
            tk.Button(self.content, text="Open request form · Improve with AI",
                      command=self.show_submit, bg=GREEN_MAIN, fg=WHITE,
                      relief="flat", padx=16, pady=10).pack(anchor="w", padx=28, pady=16)
            return

        page_header = tk.Frame(self.content, bg=GREY_BG)
        page_header.pack(fill="x", padx=28, pady=(24, 12))
        tk.Button(page_header, text="Test Groq connection",
                  command=self._test_ai_connection, bg=GREEN_MAIN, fg=WHITE,
                  relief="flat", padx=12, pady=7).pack(side="right")
        tk.Label(page_header, text="Model: " + ai.get_model_name(),
                 bg=GREY_BG, fg=GREY_TEXT, font=FONT_SMALL).pack(side="right", padx=12)
        tk.Label(
            page_header, text="AI Request Assistant",
            bg=GREY_BG, fg=GREEN_DARK,
            font=("Segoe UI", 21, "bold"),
        ).pack(anchor="w")
        tk.Label(
            page_header,
            text="Understand requests faster with AI-powered summaries and practical guidance.",
            bg=GREY_BG, fg=GREY_TEXT, font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(5, 0))

        intro = tk.Frame(
            self.content, bg="#e8f5ec",
            highlightthickness=1, highlightbackground="#c7e4cf",
        )
        intro.pack(fill="x", padx=28, pady=(0, 14))
        tk.Label(
            intro, text="✦  Your AidLink analysis workspace",
            bg="#e8f5ec", fg="#14532d",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=16, pady=(12, 3))
        tk.Label(
            intro,
            text="Choose a submitted request to receive a clear summary, missing details, "
                 "potential donor groups, and suggested next steps.",
            bg="#e8f5ec", fg="#355b43",
            font=("Segoe UI", 9), wraplength=850, justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        selector_card = tk.Frame(
            self.content, bg=WHITE,
            highlightthickness=1, highlightbackground=BORDER,
        )
        selector_card.pack(fill="x", padx=28, pady=(0, 14))

        tk.Label(
            selector_card, text="SELECT A REQUEST",
            bg=WHITE, fg="#64748b",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", padx=16, pady=(13, 5))

        controls = tk.Frame(selector_card, bg=WHITE)
        controls.pack(fill="x", padx=16, pady=(0, 14))
        self.ai_combo = ttk.Combobox(
            controls, state="readonly", width=55, font=("Segoe UI", 10)
        )
        self.ai_combo.pack(side="left", fill="x", expand=True, ipady=5)
        self._refresh_ai_combo()
        self.ai_combo.bind("<<ComboboxSelected>>", self._on_ai_selected)

        self.btn_analyze = tk.Button(
            controls, text="✦  Analyze request",
            command=self._run_ai_analysis,
            bg="#15803d", fg=WHITE,
            activebackground="#166534", activeforeground=WHITE,
            font=("Segoe UI", 10, "bold"),
            relief="flat", padx=17, pady=10,
            cursor="hand2", borderwidth=0,
        )
        self.btn_analyze.pack(side="left", padx=(10, 0))

        result_header = tk.Frame(self.content, bg=GREY_BG)
        result_header.pack(fill="x", padx=28, pady=(2, 7))
        tk.Label(
            result_header, text="Analysis results",
            bg=GREY_BG, fg=GREEN_DARK,
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left")
        tk.Label(
            result_header, text="AI-generated guidance",
            bg=GREY_BG, fg=GREY_TEXT,
            font=("Segoe UI", 9),
        ).pack(side="left", padx=10, pady=(3, 0))

        self.ai_panel = tk.Frame(
            self.content, bg=WHITE,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.ai_panel.pack(fill="both", expand=True, padx=28, pady=(0, 22))

        self.ai_text = tk.Text(
            self.ai_panel, wrap="word", font=("Segoe UI", 10),
            bg=WHITE, fg="#27332b", relief="flat",
            padx=22, pady=20, state="disabled",
            spacing3=7,
        )
        scrollbar = ttk.Scrollbar(
            self.ai_panel, orient="vertical", command=self.ai_text.yview
        )
        self.ai_text.configure(yscrollcommand=scrollbar.set)
        self.ai_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.ai_text.tag_configure(
            "h", font=("Segoe UI", 11, "bold"), foreground=GREEN_DARK,
            spacing1=9, spacing3=3,
        )
        self.ai_text.tag_configure(
            "k", font=("Segoe UI", 10, "bold"), foreground="#334155"
        )
        self.ai_text.tag_configure(
            "demo", foreground="#b45309", font=("Segoe UI", 9, "bold")
        )

        self._write_ai_text(
            "Welcome to AidLink AI Assist\n\n"
            "Select a request above, then choose “Analyze request”. Your analysis will "
            "appear here with:\n\n"
            "• A concise summary of the request\n"
            "• Information that may still be missing\n"
            "• Potentially suitable donor groups\n"
            "• Practical next steps\n\n"
            "AI provides guidance only. It does not approve requests or verify people."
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
                "\n⚠ DEMO MODE — no API key was found.\n"
                "Set GROQ_API_KEY in your environment to use the real AI.\n",
                "demo"
            )

        self.ai_text.config(state="disabled")


    def _test_ai_connection(self):
        if self.current_screen != "ai":
            return
        self._write_ai_text("Testing the Groq connection and configured model…")
        def worker():
            try:
                result = ai.test_groq_connection()
                self.root.after(0, lambda: self._write_ai_text(
                    "✓ Groq connection successful.\n\nModel: " + ai.get_model_name() +
                    "\n\nTest response: " + result
                ))
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): self._write_ai_text(
                    "✕ Groq connection failed.\n\n" + err +
                    "\n\nCheck the GROQ_API_KEY and optional GROQ_MODEL values in your .env file."
                ))
        threading.Thread(target=worker, daemon=True).start()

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

        self.btn_analyze.config(
            state="disabled",
            text="⏳ Analyzing..."
        )

        # This function runs after the background task finishes.
        def finish_analysis(analysis=None, error=None):
            # A user may navigate away while the background request is running.
            # Never update widgets that have already been destroyed.
            if error:
                if self.current_screen == "ai":
                    try:
                        self.btn_analyze.config(state="normal", text="🤖 Analyze with AI")
                        self._write_ai_text("❌ Analysis failed.\\n\\n" + f"Error: {error}")
                    except tk.TclError:
                        pass
                else:
                    messagebox.showerror("AI analysis failed", str(error))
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
            except Exception as exc:
                if self.current_screen == "ai":
                    try:
                        self.btn_analyze.config(state="normal", text="🤖 Analyze with AI")
                        self._write_ai_text(f"❌ Could not save the analysis:\\n{exc}")
                    except tk.TclError:
                        pass
                return

            if self.current_screen != "ai":
                return
            try:
                if not self.btn_analyze.winfo_exists() or not self.ai_text.winfo_exists():
                    return
                self.btn_analyze.config(state="normal", text="🤖 Analyze with AI")
                self._write_ai_structured(req_id, req, analysis)
            except tk.TclError:
                return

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


if __name__ == "__main__":
    root = tk.Tk()
    app = AidLinkApp(root)
    root.mainloop()
