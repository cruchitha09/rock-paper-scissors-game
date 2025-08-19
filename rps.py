# rps_pro.py
import tkinter as tk
from tkinter import ttk, messagebox
from collections import defaultdict, deque
import random
import math

# ------------- Game Logic -------------
CLASSIC_CHOICES = [
    ("Rock", "🪨"),
    ("Paper", "📄"),
    ("Scissors", "✂️")
]

LIZARD_SPOCK_CHOICES = CLASSIC_CHOICES + [
    ("Lizard", "🦎"),
    ("Spock", "🖖")
]

# Win map: A beats set(...)
WIN_RULES_CLASSIC = {
    "Rock": {"Scissors"},
    "Paper": {"Rock"},
    "Scissors": {"Paper"},
}

WIN_RULES_EXTENDED = {
    **WIN_RULES_CLASSIC,
    "Lizard": {"Spock", "Paper"},
    "Spock": {"Scissors", "Rock"},
}

# Fun rule blurbs for the extended mode
RULE_BLURBS = {
    ("Rock", "Scissors"): "Rock crushes Scissors",
    ("Paper", "Rock"): "Paper covers Rock",
    ("Scissors", "Paper"): "Scissors cuts Paper",
    ("Rock", "Lizard"): "Rock crushes Lizard",
    ("Lizard", "Spock"): "Lizard poisons Spock",
    ("Spock", "Scissors"): "Spock smashes Scissors",
    ("Scissors", "Lizard"): "Scissors decapitates Lizard",
    ("Lizard", "Paper"): "Lizard eats Paper",
    ("Paper", "Spock"): "Paper disproves Spock",
    ("Spock", "Rock"): "Spock vaporizes Rock",
}

def beats(a, b, extended=False):
    rules = WIN_RULES_EXTENDED if extended else WIN_RULES_CLASSIC
    return b in rules[a]

def outcome(user, cpu, extended=False):
    if user == cpu:
        return "Draw", "It's a tie!"
    if beats(user, cpu, extended):
        blurb = RULE_BLURBS.get((user, cpu), f"{user} beats {cpu}")
        return "Win", blurb
    else:
        blurb = RULE_BLURBS.get((cpu, user), f"{cpu} beats {user}")
        return "Lose", blurb

# ------------- Adaptive CPU -------------
class AdaptiveCPU:
    """
    Simple hybrid predictor:
      1) Frequency model over player's history
      2) First-order Markov model: P(next | last_move)
      3) Small exploration epsilon to avoid being too predictable
    """
    def __init__(self, window=50, epsilon=0.15):
        self.freq = defaultdict(int)
        self.trans = defaultdict(lambda: defaultdict(int))
        self.last_move = None
        self.recent = deque(maxlen=window)
        self.epsilon = epsilon

    def observe(self, player_move):
        self.freq[player_move] += 1
        if self.last_move is not None:
            self.trans[self.last_move][player_move] += 1
        self.last_move = player_move
        self.recent.append(player_move)

    def predict_player_next(self, choices):
        if not self.recent:
            # No data: uniform guess
            return random.choice(choices)[0]

        # Frequency distribution
        freq_scores = {c[0]: self.freq.get(c[0], 0) for c in choices}
        total_freq = sum(freq_scores.values()) or 1
        freq_prob = {k: v/total_freq for k, v in freq_scores.items()}

        # Markov using last move
        if self.last_move is not None:
            trans_counts = self.trans[self.last_move]
            t_sum = sum(trans_counts.values()) or 0
            if t_sum > 0:
                markov_prob = {c[0]: trans_counts.get(c[0], 0)/t_sum for c in choices}
            else:
                markov_prob = {c[0]: 1/len(choices) for c in choices}
        else:
            markov_prob = {c[0]: 1/len(choices) for c in choices}

        # Blend probs (weighted average)
        # Heavier weight to Markov for short-term adaptation
        blended = {}
        for c, _emoji in choices:
            blended[c] = 0.65 * markov_prob.get(c, 0) + 0.35 * freq_prob.get(c, 0)

        # Normalize
        s = sum(blended.values()) or 1
        blended = {k: v/s for k, v in blended.items()}

        # Sample with exploration epsilon: mix with uniform
        if random.random() < self.epsilon:
            return random.choice(choices)[0]
        else:
            # Weighted random selection
            r = random.random()
            cum = 0
            for c, _ in choices:
                cum += blended[c]
                if r <= cum:
                    return c
            return choices[-1][0]

    def counter_to(self, predicted, extended=False):
        # Return a move that beats "predicted"
        rules = WIN_RULES_EXTENDED if extended else WIN_RULES_CLASSIC
        counters = [m for m, wins in rules.items() if predicted in wins]
        return random.choice(counters) if counters else predicted

    def play(self, choices, extended=False):
        predicted = self.predict_player_next(choices)
        return self.counter_to(predicted, extended=extended)

# ------------- GUI App -------------
class RPSApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Rock • Paper • Scissors — Pro")
        self.geometry("880x560")
        self.minsize(840, 520)
        self.configure(bg="#0f172a")  # slate-900

        # State
        self.extended = tk.BooleanVar(value=False)  # Classic by default
        self.best_of = tk.IntVar(value=5)
        self.player_score = 0
        self.cpu_score = 0
        self.draws = 0
        self.rounds = 0
        self.streak = 0
        self.last_result = None
        self.cpu = AdaptiveCPU(window=60, epsilon=0.12)
        self.history_rows = 0

        self._build_ui()
        self._refresh_ui()

    def _build_ui(self):
        # --- Header ---
        header = tk.Frame(self, bg="#0f172a")
        header.pack(fill="x", padx=16, pady=12)

        title = tk.Label(header, text="Rock • Paper • Scissors — Pro",
                         fg="#e2e8f0", bg="#0f172a",
                         font=("Segoe UI Semibold", 22))
        title.pack(side="left")

        # Mode switch
        mode_frame = tk.Frame(header, bg="#0f172a")
        mode_frame.pack(side="right")

        ttk.Style().theme_use("clam")
        ttk.Style().configure("TCheckbutton", background="#0f172a", foreground="#e2e8f0")
        ttk.Style().configure("TSpinbox", fieldbackground="#1e293b", background="#1e293b", foreground="#e2e8f0")
        ttk.Style().configure("TButton", padding=6)

        self.mode_chk = ttk.Checkbutton(mode_frame, text="Extended: Lizard & Spock",
                                        variable=self.extended, command=self._on_mode_change)
        self.mode_chk.pack(side="left", padx=(0, 12))

        tk.Label(mode_frame, text="Best of:", fg="#94a3b8", bg="#0f172a").pack(side="left")
        self.best_spin = ttk.Spinbox(mode_frame, from_=3, to=21, increment=2, width=4,
                                     textvariable=self.best_of, command=self._on_best_change)
        self.best_spin.pack(side="left", padx=8)

        self.reset_btn = ttk.Button(mode_frame, text="Reset Match", command=self._reset_match)
        self.reset_btn.pack(side="left")

        # --- Scoreboard ---
        board = tk.Frame(self, bg="#111827", bd=0, highlightthickness=0)
        board.pack(fill="x", padx=16, pady=(0, 10))

        def stat_card(parent, title_text):
            c = tk.Frame(parent, bg="#111827")
            title = tk.Label(c, text=title_text, fg="#93c5fd", bg="#111827", font=("Segoe UI", 10))
            value = tk.Label(c, text="0", fg="#e5e7eb", bg="#111827", font=("Consolas", 22, "bold"))
            title.pack(anchor="w")
            value.pack(anchor="w")
            return c, value

        self.card_ply, self.lbl_ply = stat_card(board, "Player")
        self.card_cpu, self.lbl_cpu = stat_card(board, "CPU")
        self.card_draw, self.lbl_draw = stat_card(board, "Draws")
        self.card_round, self.lbl_round = stat_card(board, "Rounds")
        self.card_wr, self.lbl_wr = stat_card(board, "Win Rate")
        self.card_streak, self.lbl_streak = stat_card(board, "Streak")

        for i, card in enumerate([self.card_ply, self.card_cpu, self.card_draw,
                                  self.card_round, self.card_wr, self.card_streak]):
            card.grid(row=0, column=i, padx=12, pady=10, sticky="w")

        # --- Battlefield ---
        arena = tk.Frame(self, bg="#0f172a")
        arena.pack(fill="x", padx=16, pady=4)

        self.you_lbl = tk.Label(arena, text="You: —", fg="#f8fafc", bg="#0f172a", font=("Segoe UI", 16))
        self.vs_lbl = tk.Label(arena, text="VS", fg="#a5b4fc", bg="#0f172a", font=("Segoe UI", 16, "bold"))
        self.cpu_lbl = tk.Label(arena, text="CPU: —", fg="#f8fafc", bg="#0f172a", font=("Segoe UI", 16))
        self.result_lbl = tk.Label(arena, text="Make your move!", fg="#34d399", bg="#0f172a", font=("Segoe UI", 18, "bold"))

        self.you_lbl.pack(side="left")
        self.vs_lbl.pack(side="left", padx=8)
        self.cpu_lbl.pack(side="left")
        self.result_lbl.pack(side="right")

        # --- Buttons ---
        self.btns_frame = tk.Frame(self, bg="#0f172a")
        self.btns_frame.pack(fill="x", padx=16, pady=(8, 4))

        # --- History ---
        hist_wrapper = tk.Frame(self, bg="#0f172a")
        hist_wrapper.pack(fill="both", expand=True, padx=16, pady=(8, 16))

        hist_header = tk.Label(hist_wrapper, text="Round History", fg="#93c5fd", bg="#0f172a", font=("Segoe UI", 12, "bold"))
        hist_header.pack(anchor="w")

        self.tree = ttk.Treeview(hist_wrapper, columns=("round", "you", "cpu", "result", "detail"), show="headings", height=8)
        self.tree.heading("round", text="Round")
        self.tree.heading("you", text="You")
        self.tree.heading("cpu", text="CPU")
        self.tree.heading("result", text="Result")
        self.tree.heading("detail", text="Rule")
        self.tree.column("round", width=70, anchor="center")
        self.tree.column("you", width=120, anchor="center")
        self.tree.column("cpu", width=120, anchor="center")
        self.tree.column("result", width=100, anchor="center")
        self.tree.column("detail", width=420, anchor="w")
        self.tree.pack(fill="both", expand=True)
        self._style_treeview()

    def _style_treeview(self):
        style = ttk.Style(self)
        style.configure("Treeview",
                        background="#0b1220",
                        fieldbackground="#0b1220",
                        foreground="#e5e7eb",
                        rowheight=26)
        style.configure("Treeview.Heading",
                        background="#111827",
                        foreground="#bfdbfe",
                        font=("Segoe UI", 10, "bold"))
        style.map("Treeview",
                  background=[("selected", "#1f2937")])

    def _on_mode_change(self):
        self._build_choice_buttons()
        self._refresh_ui()

    def _on_best_change(self):
        # Ensure odd number
        val = int(self.best_of.get())
        if val % 2 == 0:
            val += 1
            self.best_of.set(val)

    def _reset_match(self):
        self.player_score = 0
        self.cpu_score = 0
        self.draws = 0
        self.rounds = 0
        self.streak = 0
        self.last_result = None
        self.cpu = AdaptiveCPU(window=60, epsilon=0.12)
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.history_rows = 0
        self.you_lbl.config(text="You: —")
        self.cpu_lbl.config(text="CPU: —")
        self.result_lbl.config(text="New match! Make your move.")
        self._refresh_ui()

    def _refresh_ui(self):
        self.lbl_ply.config(text=str(self.player_score))
        self.lbl_cpu.config(text=str(self.cpu_score))
        self.lbl_draw.config(text=str(self.draws))
        self.lbl_round.config(text=str(self.rounds))
        wr = (self.player_score / max(1, self.rounds - self.draws)) * 100 if (self.rounds - self.draws) > 0 else 0
        self.lbl_wr.config(text=f"{wr:.1f}%")
        self.lbl_streak.config(text=str(self.streak))

        # Check for best-of completion
        target = int(self.best_of.get())
        need = target // 2 + 1
        if self.player_score >= need or self.cpu_score >= need:
            winner = "You" if self.player_score > self.cpu_score else "CPU"
            self.result_lbl.config(text=f"Match Over — {winner} win!", fg="#facc15")
            # Disable buttons after match end
            for w in self.btns_frame.winfo_children():
                w.configure(state="disabled")
        else:
            # Ensure buttons enabled if match ongoing
            for w in self.btns_frame.winfo_children():
                w.configure(state="normal")

    def _build_choice_buttons(self):
        for w in self.btns_frame.winfo_children():
            w.destroy()

        choices = LIZARD_SPOCK_CHOICES if self.extended.get() else CLASSIC_CHOICES

        def mk_btn(name, emoji):
            b = tk.Button(self.btns_frame,
                          text=f"{emoji}\n{name}",
                          font=("Segoe UI", 14, "bold"),
                          fg="#0b1220", bg="#bfdbfe",
                          activebackground="#93c5fd",
                          relief="flat", bd=0,
                          width=10, height=3,
                          command=lambda n=name: self._on_player_choice(n))
            b.pack(side="left", padx=8, pady=4)
            return b

        for nm, emj in choices:
            mk_btn(nm, emj)

        # Quick tips
        tip = "Classic mode: best of {} | Extended adds Lizard & Spock".format(self.best_of.get())
        tk.Label(self.btns_frame, text=tip, fg="#94a3b8", bg="#0f172a",
                 font=("Segoe UI", 10)).pack(side="left", padx=12)

    def _on_player_choice(self, player_move):
        extended = self.extended.get()
        choices = LIZARD_SPOCK_CHOICES if extended else CLASSIC_CHOICES

        cpu_move = self.cpu.play(choices, extended=extended)
        result, blurb = outcome(player_move, cpu_move, extended=extended)

        # Update CPU model AFTER playing (to avoid using this round input)
        self.cpu.observe(player_move)

        # Update scores
        self.rounds += 1
        if result == "Win":
            self.player_score += 1
            self.streak = self.streak + 1 if self.last_result == "Win" else 1
        elif result == "Lose":
            self.cpu_score += 1
            self.streak = self.streak - 1 if self.last_result == "Lose" else -1
        else:
            self.draws += 1
            # streak unchanged on draw

        self.last_result = result

        # Update battlefield labels
        self.you_lbl.config(text=f"You: {player_move}")
        self.cpu_lbl.config(text=f"CPU: {cpu_move}")

        tone = {"Win": "#34d399", "Lose": "#f87171", "Draw": "#a78bfa"}[result]
        self.result_lbl.config(text=f"{result}! {blurb}", fg=tone)

        # Append history
        self.history_rows += 1
        self.tree.insert("", "end", values=(self.history_rows, player_move, cpu_move, result, blurb))

        self._refresh_ui()

# ------------- Run -------------
if __name__ == "__main__":
    app = RPSApp()
    app._build_choice_buttons()
    app.mainloop()
