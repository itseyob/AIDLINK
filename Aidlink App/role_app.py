"""Role-based entry point for AidLink desktop.

The existing administrator workspace is reused after an authenticated admin login.
Requester and donor workspaces use account-owned records and role-specific screens.
"""
import tkinter as tk
import threading
from tkinter import ttk, messagebox, scrolledtext

import auth
import database as db
import ai_service as ai
import feature_store as features
import ui_theme

DARK = "#153f32"
GREEN = "#2e7657"
LIME = "#d5e9a7"
BG = "#f7f7f1"
WHITE = "#ffffff"
TEXT = "#1d2b25"
MUTED = "#718078"

WORDS = {
    "English": {
        "tag": "COMMUNITY SUPPORT PLATFORM", "headline": "When we connect, communities grow.",
        "choose": "Choose how you want to use AidLink", "requester": "I need support",
        "donor": "I want to help", "admin": "Administrator", "login": "Sign in",
        "register": "Create account", "name": "Full name", "email": "Email",
        "password": "Password", "language": "AI language", "submit": "Continue",
        "back": "Back", "welcome": "Welcome", "new_request": "Create a request",
        "my_requests": "My requests", "opportunities": "Matching opportunities",
        "profile": "Save donor profile", "category": "Category",
        "location": "Location", "description": "Describe the support needed",
        "logout": "Sign out", "ai": "AI request helper", "analyze": "Improve my description",
        "empty": "No records yet.", "about": "AI suggestions are advisory. People must review them.", "chatbot": "Chat with AidLink AI"
    },
    "Amharic": {
        "tag": "የማህበረሰብ ድጋፍ መድረክ", "headline": "ስንተባበር ማህበረሰባችን ይጠናከራል።",
        "choose": "AidLinkን እንዴት መጠቀም ይፈልጋሉ?", "requester": "ድጋፍ እፈልጋለሁ",
        "donor": "መርዳት እፈልጋለሁ", "admin": "አስተዳዳሪ", "login": "ግባ",
        "register": "መለያ ፍጠር", "name": "ሙሉ ስም", "email": "ኢሜይል",
        "password": "የይለፍ ቃል", "language": "የAI ቋንቋ", "submit": "ቀጥል",
        "back": "ተመለስ", "welcome": "እንኳን ደህና መጡ", "new_request": "የድጋፍ ጥያቄ ፍጠር",
        "my_requests": "የእኔ ጥያቄዎች", "opportunities": "የሚስማሙ የእርዳታ እድሎች",
        "profile": "የለጋሽ መገለጫ አስቀምጥ", "category": "ምድብ",
        "location": "አካባቢ", "description": "የሚፈለገውን ድጋፍ ይግለጹ",
        "logout": "ውጣ", "ai": "የAI የጥያቄ እገዛ", "analyze": "ጽሑፌን አሻሽል",
        "empty": "ገና መዝገብ የለም።", "about": "የAI ምክሮች ለመመሪያ ብቻ ናቸው። ሰው መከለስ አለበት።", "chatbot": "ከAidLink AI ጋር ይወያዩ"
    }
}


class RolePortal:
    def __init__(self, root):
        self.root = root
        self.root.title("AidLink | Community Support")
        try:
            self.root.state("zoomed")
        except tk.TclError:
            pass
        self.root.minsize(900, 620)
        self.root.configure(bg=BG)
        db.init_db()
        features.init_features()
        self.role = None
        self.language = tk.StringVar(value="English")
        self.user = None
        self.theme_name = ui_theme.load_theme()
        self.colors = ui_theme.palette(self.theme_name)
        globals().update({
            "DARK": self.colors["sidebar"], "GREEN": self.colors["primary"],
            "LIME": self.colors["accent"], "BG": self.colors["background"],
            "WHITE": self.colors["surface"], "TEXT": self.colors["text"],
            "MUTED": self.colors["muted"],
        })
        self._home()

    def tr(self, key):
        return WORDS[self.language.get()].get(key, WORDS["English"].get(key, key))

    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def frame(self):
        self.clear()
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True)
        top = tk.Frame(shell, bg=DARK, height=90)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text="A  AidLink", bg=DARK, fg=WHITE,
                 font=("Segoe UI", 24, "bold")).pack(side="left", padx=35, pady=22)
        if self.user is not None:
            tk.Button(top, text=self.tr("logout"), command=self._logout,
                      bg="#ffffff", fg=DARK, activebackground=LIME,
                      relief="flat", bd=0, padx=16, pady=9,
                      font=("Segoe UI", 9, "bold"), cursor="hand2").pack(
                          side="right", padx=(8, 24), pady=22)
        tk.Label(top, text=self.tr("tag"), bg=DARK, fg=LIME,
                 font=("Segoe UI", 9, "bold")).pack(side="right", padx=20)
        theme_button = tk.Button(top, text=("☾ Dark" if self.theme_name == "light" else "☀ Light"),
                                 command=self._toggle_theme, bg="#ffffff", fg=DARK,
                                 relief="flat", bd=0, padx=12, pady=8,
                                 font=("Segoe UI", 9, "bold"), cursor="hand2")
        theme_button.pack(side="right", padx=(0, 12), pady=22)
        body = tk.Frame(shell, bg=BG)
        body.pack(fill="both", expand=True, padx=55, pady=35)
        self.assistant_button = tk.Button(
            shell, text="✦", command=self._ai_chat,
            bg=GREEN, fg=WHITE, activebackground=DARK, activeforeground=WHITE,
            relief="flat", bd=0, font=("Segoe UI", 21, "bold"), cursor="hand2"
        )
        self.assistant_button.place(relx=1.0, rely=1.0, x=-28, y=-28,
                                    anchor="se", width=58, height=58)
        self.assistant_button.lift()
        return body

    def _toggle_theme(self):
        self.theme_name = ui_theme.next_theme(self.theme_name)
        ui_theme.save_theme(self.theme_name)
        self.colors = ui_theme.palette(self.theme_name)
        global DARK, GREEN, LIME, BG, WHITE, TEXT, MUTED
        DARK = self.colors["sidebar"]
        GREEN = self.colors["primary"]
        LIME = self.colors["accent"]
        BG = self.colors["background"]
        WHITE = self.colors["surface"]
        TEXT = self.colors["text"]
        MUTED = self.colors["muted"]
        # Rebuild the current screen so every widget receives the new palette.
        if self.user is None:
            self._home()
        elif self.role == "admin":
            return
        else:
            self._workspace()

    def button(self, parent, label, command, primary=True):
        return tk.Button(parent, text=label, command=command,
                         bg=GREEN if primary else WHITE, fg=WHITE if primary else DARK,
                         activebackground=DARK, activeforeground=WHITE,
                         relief="flat", bd=0, padx=22, pady=13,
                         font=("Segoe UI", 10, "bold"), cursor="hand2")

    def _home(self):
        body = self.frame()
        tk.Label(body, text=self.tr("headline"), bg=BG, fg=DARK,
                 font=("Segoe UI", 29, "bold"), wraplength=850).pack(anchor="w", pady=(15, 8))
        tk.Label(body, text=self.tr("choose"), bg=BG, fg=MUTED,
                 font=("Segoe UI", 13)).pack(anchor="w", pady=(0, 25))
        langrow = tk.Frame(body, bg=BG)
        langrow.pack(anchor="w", pady=(0, 22))
        tk.Label(langrow, text="Interface / AI language:", bg=BG, fg=TEXT).pack(side="left", padx=(0, 12))
        chooser = ttk.Combobox(langrow, textvariable=self.language, values=["English", "Amharic"],
                               state="readonly", width=14)
        chooser.pack(side="left")
        chooser.bind("<<ComboboxSelected>>", lambda event: self._home())
        cards = tk.Frame(body, bg=BG)
        cards.pack(fill="x", pady=8)
        for title, subtitle, role in [
            (self.tr("requester"), "Submit and follow your own assistance requests.", "requester"),
            (self.tr("donor"), "Discover requests that match what you can offer.", "donor"),
            (self.tr("admin"), "Manage the AidLink community workspace.", "admin")
        ]:
            card = tk.Frame(cards, bg=WHITE, highlightthickness=1, highlightbackground="#e3e9e1")
            card.pack(side="left", fill="both", expand=True, padx=(0, 14), ipadx=14, ipady=22)
            tk.Label(card, text=title, bg=WHITE, fg=DARK,
                     font=("Segoe UI", 17, "bold"), wraplength=220).pack(anchor="w", padx=20, pady=(20, 8))
            tk.Label(card, text=subtitle, bg=WHITE, fg=MUTED,
                     font=("Segoe UI", 10), wraplength=220, justify="left").pack(anchor="w", padx=20, pady=(0, 18))
            self.button(card, self.tr("submit"), lambda r=role: self._auth_screen(r)).pack(anchor="w", padx=20, pady=(0, 20))
        tk.Label(body, text="Food  •  Money  •  Clothes     |     Individuals  •  Organizations  •  Hotels",
                 bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=28)

    def _auth_screen(self, role):
        self.role = role
        body = self.frame()
        tk.Label(body, text=self.tr(role), bg=BG, fg=DARK,
                 font=("Segoe UI", 25, "bold")).pack(anchor="w")
        panel = tk.Frame(body, bg=WHITE, highlightthickness=1, highlightbackground="#e3e9e1")
        panel.pack(anchor="nw", fill="x", pady=20, padx=5)
        fields = {}
        def field(key, show=None):
            tk.Label(panel, text=self.tr(key), bg=WHITE, fg=TEXT,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=25, pady=(15, 4))
            entry = tk.Entry(panel, font=("Segoe UI", 11), relief="solid", bd=1, show=show)
            entry.pack(fill="x", padx=25, ipady=7)
            fields[key] = entry
        if role == "admin":
            tk.Label(panel, text="First-run administrator setup or existing admin sign-in",
                     bg=WHITE, fg=MUTED).pack(anchor="w", padx=25, pady=(20, 0))
        field("name") if role != "admin" else None
        field("email")
        field("password", "•")
        self.button(panel, self.tr("login"), lambda: self._do_login(role, fields)).pack(side="left", padx=25, pady=22)
        if role in ("requester", "donor"):
            self.button(panel, self.tr("register"), lambda: self._do_register(role, fields), False).pack(side="left", padx=5, pady=22)
        self.button(body, self.tr("back"), self._home, False).pack(anchor="w")

    def _do_register(self, role, fields):
        try:
            auth.register(fields["name"].get(), fields["email"].get(), fields["password"].get(),
                          role, self.language.get())
            messagebox.showinfo("AidLink", "Account created. Please sign in.")
        except Exception as error:
            messagebox.showerror("Registration", str(error))

    def _do_login(self, role, fields):
        email, password = fields["email"].get(), fields["password"].get()
        if role == "admin" and db.count_admin_users() == 0:
            name = "AidLink Administrator"
            try:
                auth.create_first_admin(name, email, password)
                messagebox.showinfo("Administrator", "Initial administrator account created. Sign in now.")
            except Exception as error:
                messagebox.showerror("Administrator setup", str(error))
            return
        user = auth.login(email, password, role)
        if not user:
            messagebox.showerror("Sign in failed", "Email, password, or account role is incorrect.")
            return
        self.user = user
        self.language.set(user.get("preferred_language") or "English")
        if role == "admin":
            from app import AidLinkApp
            self.clear()
            self.root.title("AidLink | Administrator")
            self.admin_app = AidLinkApp(self.root, on_sign_out=self._logout, current_user=self.user)
            return
        self._workspace()

    def _logout(self):
        """End the in-memory session and return to role selection."""
        self.user = None
        self.role = None
        self.language.set("English")
        self.admin_app = None
        self._home()

    def _workspace(self):
        body = self.frame()
        tk.Label(body, text=f'{self.tr("welcome")}, {self.user["full_name"]}',
                 bg=BG, fg=DARK, font=("Segoe UI", 25, "bold")).pack(anchor="w")
        tk.Label(body, text=self.tr("about"), bg=BG, fg=MUTED).pack(anchor="w", pady=(4, 20))
        actions = tk.Frame(body, bg=BG)
        actions.pack(anchor="w", pady=8)
        if self.role == "requester":
            self.button(actions, self.tr("new_request"), self._request_form).pack(side="left", padx=(0, 10))
            self.button(actions, self.tr("my_requests"), self._my_requests, False).pack(side="left")
        else:
            self.button(actions, self.tr("profile"), self._donor_form).pack(side="left", padx=(0, 10))
            self.button(actions, self.tr("opportunities"), self._donor_opportunities, False).pack(side="left")
        self.button(body, self.tr("chatbot"), self._ai_chat).pack(anchor="w", pady=8)
        self.button(body, "Notifications", self._notifications, False).pack(anchor="w", pady=8)
        self.button(body, "Community campaigns", self._campaigns, False).pack(anchor="w", pady=8)
        if self.role == "donor":
            self.button(body, "My contribution offers", self._my_offers, False).pack(anchor="w", pady=8)
        self.button(body, self.tr("logout"), self._logout, False).pack(anchor="w", pady=20)

    def _request_form(self):
        body = self.frame()
        tk.Label(body, text=self.tr("new_request"), bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        panel = tk.Frame(body, bg=WHITE); panel.pack(fill="x", pady=20)
        entries = {}
        for key in ("category", "location", "description"):
            tk.Label(panel, text=self.tr(key), bg=WHITE, fg=TEXT).pack(anchor="w", padx=24, pady=(14, 3))
            if key == "category":
                widget = ttk.Combobox(panel, values=["Food", "Money", "Clothes"], state="readonly")
            elif key == "description":
                widget = tk.Text(panel, height=6, font=("Segoe UI", 11))
            else:
                widget = tk.Entry(panel, font=("Segoe UI", 11))
            widget.pack(fill="x", padx=24, ipady=5)
            entries[key] = widget
        ai_status = tk.Label(panel, text=self.tr("about"), bg=WHITE, fg=MUTED,
                             font=("Segoe UI", 9))
        ai_status.pack(anchor="w", padx=24, pady=(10, 0))
        def improve_with_ai():
            category = entries["category"].get().strip()
            location = entries["location"].get().strip()
            desc = entries["description"].get("1.0", "end").strip()
            if not category or not location or len(desc) < 10:
                messagebox.showinfo("AidLink AI", "Choose a category and location, then write at least 10 characters first.")
                return
            ai_button.config(state="disabled", text="AI is working...")
            ai_status.config(text="Reviewing your description. Please wait.")
            selected_language = self.language.get()
            requester_name = self.user["full_name"]
            def task():
                try:
                    result = ai.analyze_request(requester_name, category, location,
                                                desc, selected_language)
                    def finish():
                        ai_button.config(state="normal", text=self.tr("analyze"))
                        revised = result.get("summary", "").strip()
                        if revised:
                            entries["description"].delete("1.0", "end")
                            entries["description"].insert("1.0", revised + "\n\n" + desc)
                        ai_status.config(text="AI suggestions added. Please review and edit before submitting.")
                    self.root.after(0, finish)
                except Exception as error:
                    error_text = str(error)
                    def fail(message=error_text):
                        ai_status.config(text="AI could not complete: " + message)
                        ai_button.config(state="normal", text=self.tr("analyze"))
                    self.root.after(0, fail)
            threading.Thread(target=task, daemon=True).start()
        ai_button = self.button(panel, self.tr("analyze"), improve_with_ai, False)
        ai_button.pack(anchor="w", padx=24, pady=(8, 0))
        def save():
            category = entries["category"].get().strip()
            location = entries["location"].get().strip()
            desc = entries["description"].get("1.0", "end").strip()
            try:
                reqid = db.add_request(self.user["full_name"], category, location, desc, self.user["id"])
                messagebox.showinfo("AidLink", f"Request #{reqid} submitted.")
                self._workspace()
            except Exception as error:
                messagebox.showerror("Request", str(error))
        self.button(panel, "Submit request", save).pack(anchor="e", padx=24, pady=22)
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w")

    def _my_requests(self):
        body = self.frame()
        tk.Label(body, text=self.tr("my_requests"), bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        rows = db.get_user_requests(self.user["id"])
        if not rows:
            tk.Label(body, text=self.tr("empty"), bg=BG, fg=MUTED).pack(anchor="w", pady=20)
        for item in rows:
            card = tk.Frame(body, bg=WHITE); card.pack(fill="x", pady=5)
            tk.Label(card, text=f'#{item["id"]}  {item["category"]}  |  {item["location"]}  |  {item["status"]}',
                     bg=WHITE, fg=DARK, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=18, pady=8)
            tk.Label(card, text=item["description"], bg=WHITE, fg=TEXT,
                     wraplength=900, justify="left").pack(anchor="w", padx=18, pady=(0, 8))
            if item.get("status") in ("Open", "Under Review"):
                controls = tk.Frame(card, bg=WHITE)
                controls.pack(anchor="w", padx=18, pady=(0, 8))
                self.button(controls, "Edit request",
                    lambda request=dict(item): self._edit_request(request), False).pack(side="left", padx=(0, 8))
                self.button(controls, "Cancel request",
                    lambda request_id=item["id"]: self._cancel_request(request_id), False).pack(side="left")
            history = features.request_history(item["id"])
            if history:
                timeline = "  →  ".join(row["new_status"] for row in history)
                tk.Label(card, text="Status history: " + timeline, bg=WHITE, fg=MUTED,
                         wraplength=900, justify="left").pack(anchor="w", padx=18, pady=(0, 10))
        self.button(body, "Review donor offers", self._received_offers, False).pack(anchor="w", pady=(0, 10))
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w", pady=15)


    def _edit_request(self, request):
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit request")
        dialog.configure(bg=BG)
        dialog.geometry("560x440")
        tk.Label(dialog, text="Update your request", bg=BG, fg=DARK,
                 font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=20, pady=(18, 10))
        tk.Label(dialog, text="Category", bg=BG, fg=TEXT).pack(anchor="w", padx=20)
        category = ttk.Combobox(dialog, values=["Food", "Money", "Clothes"], state="readonly")
        category.pack(fill="x", padx=20, pady=(3, 10)); category.set(request["category"])
        tk.Label(dialog, text="Approximate area (do not enter a home address)", bg=BG, fg=TEXT).pack(anchor="w", padx=20)
        location = tk.Entry(dialog); location.pack(fill="x", padx=20, pady=(3, 10))
        location.insert(0, request["location"])
        tk.Label(dialog, text="Description", bg=BG, fg=TEXT).pack(anchor="w", padx=20)
        description = tk.Text(dialog, height=7, wrap="word")
        description.pack(fill="both", expand=True, padx=20, pady=(3, 12))
        description.insert("1.0", request["description"])
        def save():
            try:
                db.update_user_request(request["id"], self.user["id"], category.get(),
                                       location.get(), description.get("1.0", "end").strip())
                dialog.destroy()
                self._my_requests()
            except Exception as exc:
                messagebox.showerror("Edit request", str(exc))
        self.button(dialog, "Save changes", save).pack(anchor="e", padx=20, pady=(0, 16))

    def _cancel_request(self, request_id):
        if not messagebox.askyesno("Cancel request", "Cancel this request? It will remain in the record as cancelled."):
            return
        try:
            db.cancel_user_request(request_id, self.user["id"])
            messagebox.showinfo("AidLink", "Request cancelled.")
            self._my_requests()
        except Exception as exc:
            messagebox.showerror("Cancel request", str(exc))

    def _received_offers(self):
        body = self.frame()
        tk.Label(body, text="Offers for my requests", bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        rows = features.offers_for_requester(self.user["id"])
        if not rows:
            tk.Label(body, text=self.tr("empty"), bg=BG, fg=MUTED).pack(anchor="w", pady=20)
        for item in rows:
            card = tk.Frame(body, bg=WHITE)
            card.pack(fill="x", pady=5)
            tk.Label(card, text=f'Request #{item["request_id"]} · {item["contribution_type"]} · {item["status"]}',
                     bg=WHITE, fg=DARK, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=16, pady=(10, 4))
            tk.Label(card, text=f'From: {item.get("donor_name") or "AidLink donor"}\n{item.get("details") or "No additional details"}',
                     bg=WHITE, fg=TEXT, justify="left", wraplength=850).pack(anchor="w", padx=16, pady=(0, 8))
            if item["status"] == "Offered":
                controls = tk.Frame(card, bg=WHITE)
                controls.pack(anchor="w", padx=16, pady=(0, 10))
                self.button(controls, "Accept offer",
                    lambda offer_id=item["id"]: self._review_offer(offer_id, "Accepted")).pack(side="left", padx=(0, 8))
                self.button(controls, "Decline",
                    lambda offer_id=item["id"]: self._review_offer(offer_id, "Declined"), False).pack(side="left")
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w", pady=15)

    def _review_offer(self, offer_id, decision):
        try:
            features.review_contribution(offer_id, self.user["id"], decision)
            messagebox.showinfo("AidLink", "Offer " + decision.lower() + ".")
            self._received_offers()
        except Exception as exc:
            messagebox.showerror("Offer review", str(exc))

    def _donor_form(self):
        body = self.frame()
        tk.Label(body, text=self.tr("profile"), bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        panel = tk.Frame(body, bg=WHITE); panel.pack(fill="x", pady=20)
        existing = db.get_donor_by_user(self.user["id"])
        fields = {}
        for key in ("organization", "location", "contact"):
            tk.Label(panel, text=key.title(), bg=WHITE, fg=TEXT).pack(anchor="w", padx=24, pady=(12, 3))
            entry = tk.Entry(panel, font=("Segoe UI", 11)); entry.pack(fill="x", padx=24, ipady=5)
            if existing:
                entry.insert(0, existing.get(key) or "")
            fields[key] = entry
        tk.Label(panel, text="Support categories", bg=WHITE, fg=TEXT).pack(anchor="w", padx=24, pady=(12, 3))
        checks = {}
        selected = {x.strip() for x in (existing.get("categories", "") if existing else "").split(",")}
        for category in ("Food", "Money", "Clothes"):
            var = tk.BooleanVar(value=category in selected)
            checks[category] = var
            tk.Checkbutton(panel, text=category, variable=var, bg=WHITE).pack(anchor="w", padx=24)
        def save():
            cats = [name for name, var in checks.items() if var.get()]
            try:
                db.add_donor(self.user["full_name"], fields["organization"].get(),
                             fields["location"].get(), ", ".join(cats), "",
                             fields["contact"].get(), self.user["id"])
                messagebox.showinfo("AidLink", "Donor profile saved.")
                self._workspace()
            except Exception as error:
                messagebox.showerror("Donor profile", str(error))
        self.button(panel, self.tr("profile"), save).pack(anchor="e", padx=24, pady=20)
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w")

    def _donor_opportunities(self):
        body = self.frame()
        tk.Label(body, text=self.tr("opportunities"), bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        rows = db.get_open_requests_for_donor(self.user["id"])
        if not rows:
            tk.Label(body, text="Create or update your donor profile to see suitable open requests.",
                     bg=BG, fg=MUTED).pack(anchor="w", pady=20)
        for item in rows:
            card = tk.Frame(body, bg=WHITE); card.pack(fill="x", pady=5)
            tk.Label(card, text=f'{item["category"]}  |  {item["location"]}  |  Fit: {item["match_score"]}%',
                     bg=WHITE, fg=DARK, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=18, pady=8)
            tk.Label(card, text=item["description"] + "\n" + item["match_reason"],
                     bg=WHITE, fg=TEXT, wraplength=900, justify="left").pack(anchor="w", padx=18, pady=(0, 10))
            self.button(card, "Offer assistance", lambda request_id=item["id"]: self._offer_help(request_id)).pack(anchor="w", padx=18, pady=(0, 12))
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w", pady=15)


    def _notifications(self):
        body = self.frame()
        tk.Label(body, text="Notifications", bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        rows = features.notifications_for(self.user["id"])
        if not rows:
            tk.Label(body, text=self.tr("empty"), bg=BG, fg=MUTED).pack(anchor="w", pady=20)
        for item in rows:
            tk.Label(body, text=f'{item["created_at"]}  |  {item["title"]}\\n{item["body"]}',
                     bg=WHITE, fg=TEXT, justify="left", wraplength=850,
                     padx=16, pady=12).pack(fill="x", pady=5)
        features.mark_notifications_read(self.user["id"])
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w", pady=15)

    def _offer_help(self, request_id):
        dialog = tk.Toplevel(self.root)
        dialog.title("Offer assistance")
        dialog.configure(bg=BG)
        tk.Label(dialog, text="Choose what you can offer", bg=BG, fg=DARK,
                 font=("Segoe UI", 13, "bold")).pack(padx=20, pady=(20, 8))
        kind = ttk.Combobox(dialog, values=["Food", "Money", "Clothes", "Transport", "Other"],
                            state="readonly")
        kind.pack(fill="x", padx=20, pady=8); kind.set("Food")
        details = tk.Entry(dialog, width=48)
        details.pack(fill="x", padx=20, pady=8)
        def submit():
            try:
                features.add_contribution(self.user["id"], request_id, kind.get(), details.get())
                messagebox.showinfo("AidLink", "Your offer was sent. The requester can review it.")
                dialog.destroy()
            except Exception as exc:
                messagebox.showerror("Offer", str(exc))
        self.button(dialog, "Send offer", submit).pack(pady=18)

    def _my_offers(self):
        body = self.frame()
        tk.Label(body, text="My contribution offers", bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        rows = features.contributions_for(self.user["id"])
        for item in rows:
            tk.Label(body, text=f'Request #{item["request_id"]} · {item["contribution_type"]} · {item["status"]}',
                     bg=WHITE, fg=TEXT, padx=16, pady=12).pack(fill="x", pady=5)
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w", pady=15)

    def _campaigns(self):
        body = self.frame()
        tk.Label(body, text="Community campaigns", bg=BG, fg=DARK,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        for item in features.campaigns(active_only=True):
            tk.Label(body, text=f'{item["title"]} · {item["category"]} · {item["location"]}\\n{item["description"]}',
                     bg=WHITE, fg=TEXT, wraplength=850, justify="left",
                     padx=16, pady=12).pack(fill="x", pady=5)
        if self.role == "admin":
            self.button(body, "Create campaign", self._create_campaign).pack(anchor="w", pady=10)
        self.button(body, self.tr("back"), self._workspace, False).pack(anchor="w", pady=15)

    def _create_campaign(self):
        dialog = tk.Toplevel(self.root); dialog.title("New campaign"); dialog.configure(bg=BG)
        fields = {}
        for key in ("Title", "Location", "Description", "Target amount"):
            tk.Label(dialog, text=key, bg=BG, fg=TEXT).pack(anchor="w", padx=18, pady=(8, 2))
            entry = tk.Entry(dialog, width=55); entry.pack(padx=18, fill="x")
            fields[key] = entry
        category = ttk.Combobox(dialog, values=["Food", "Money", "Clothes"], state="readonly")
        category.pack(padx=18, pady=8); category.set("Food")
        def save():
            try:
                features.create_campaign(fields["Title"].get(), category.get(), fields["Location"].get(),
                    fields["Description"].get(), fields["Target amount"].get() or 0, self.user["id"])
                dialog.destroy(); self._campaigns()
            except Exception as exc: messagebox.showerror("Campaign", str(exc))
        self.button(dialog, "Save campaign", save).pack(pady=16)


    def _ai_chat(self):
        """Session-only bilingual chat window for the signed-in role."""
        win = tk.Toplevel(self.root)
        win.title("AidLink AI Assistant")
        win.geometry("420x600+900+180")
        win.minsize(360, 440)
        win.configure(bg=BG)
        tk.Label(win, text="AidLink AI Assistant", bg=BG, fg=DARK,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w", padx=20, pady=(18, 4))
        mode = "Demo mode: local guidance only" if ai.is_demo_mode() else "AI service configured; human review is still required"
        tk.Label(win, text=mode, bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", padx=20, pady=(0, 12))
        transcript = scrolledtext.ScrolledText(win, wrap="word", state="disabled",
                                                font=("Segoe UI", 10), bg=WHITE,
                                                fg=TEXT, padx=14, pady=12)
        transcript.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        transcript.tag_configure("user", foreground=DARK, font=("Segoe UI", 10, "bold"))
        transcript.tag_configure("assistant", foreground=GREEN, font=("Segoe UI", 10, "bold"))
        history = []
        busy = {"value": False}

        def append(label, message, tag):
            if not win.winfo_exists():
                return
            transcript.configure(state="normal")
            transcript.insert("end", label + "\\n", tag)
            transcript.insert("end", message + "\\n\\n")
            transcript.configure(state="disabled")
            transcript.see("end")

        greeting = ("ሰላም! በAidLink ላይ እንዴት ልርዳዎት?" if self.language.get() == "Amharic"
                    else "Hello! I can guide you around AidLink. Try asking how to submit a request, find support, or manage your account.")
        append("AidLink", greeting, "assistant")
        suggestions = tk.Frame(win, bg=BG)
        suggestions.pack(fill="x", padx=20, pady=(0, 8))
        for question in ("How do I use AidLink?", "How do I track my request?", "How can I help someone?"):
            tk.Button(suggestions, text=question, command=lambda q=question: (entry.delete(0, "end"), entry.insert(0, q), submit()),
                      bg=WHITE, fg=DARK, relief="flat", bd=0, padx=8, pady=5,
                      font=("Segoe UI", 8), cursor="hand2").pack(anchor="w", pady=2)
        compose = tk.Frame(win, bg=BG)
        compose.pack(fill="x", padx=20, pady=(0, 18))
        entry = tk.Entry(compose, font=("Segoe UI", 11), relief="solid", bd=1)
        entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 8))
        send = tk.Button(compose, text="Send", bg=GREEN, fg=WHITE, relief="flat",
                         padx=20, pady=10, font=("Segoe UI", 10, "bold"))
        send.pack(side="right")

        def submit(event=None):
            prompt = entry.get().strip()
            if not prompt or busy["value"]:
                return "break"
            entry.delete(0, "end")
            busy["value"] = True
            send.configure(state="disabled", text="...")
            append("You", prompt, "user")
            previous = list(history)
            role, language = self.role, self.language.get()

            def worker():
                try:
                    result = ai.chat_reply(prompt, previous, role, language, context=str(role) + " workspace; floating AidLink assistant")
                    answer = result["reply"]
                    demo = result.get("_demo", False)
                    def finish():
                        if not win.winfo_exists():
                            return
                        append("AidLink" + (" · Demo" if demo else ""), answer, "assistant")
                        history.extend([{"role": "user", "content": prompt},
                                        {"role": "assistant", "content": answer}])
                        del history[:-20]
                        busy["value"] = False
                        send.configure(state="normal", text="Send")
                        entry.focus_set()
                    win.after(0, finish)
                except Exception as exc:
                    error = str(exc)
                    def fail():
                        if not win.winfo_exists():
                            return
                        append("AidLink", error, "assistant")
                        busy["value"] = False
                        send.configure(state="normal", text="Send")
                    win.after(0, fail)
            threading.Thread(target=worker, daemon=True).start()
            return "break"

        send.configure(command=submit)
        entry.bind("<Return>", submit)
        entry.focus_set()


def start(root):
    return RolePortal(root)
