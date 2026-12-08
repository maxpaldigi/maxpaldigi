"""Community Connect Four for the profile README.

Visitors open an issue titled "connect4|drop|<1-7>" (or "connect4|new" after a
game ends). The workflow runs this script with the issue details in env vars;
it updates game/state.json, redraws the README block and writes the reply for
the issue to game/reply.md.

Render the README block without making a move:
    python3 scripts/connect4.py --render
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "game" / "state.json"
REPLY = ROOT / "game" / "reply.md"
README = ROOT / "README.md"
REPO = "maxpaldigi/maxpaldigi"
OWNER = "maxpaldigi"

ROWS, COLS = 6, 7
EMPTY, RED, YELLOW = ".", "R", "Y"
PIECE = {EMPTY: "⚪", RED: "🔴", YELLOW: "🟡"}
NAME = {RED: "Red", YELLOW: "Yellow"}
START, END = "<!-- CONNECT4:START -->", "<!-- CONNECT4:END -->"


def new_board():
    return [EMPTY * COLS for _ in range(ROWS)]


def fresh_state():
    return {
        "board": new_board(),
        "turn": RED,
        "status": "playing",  # playing | R | Y | draw
        "last_user": None,
        "moves": [],
        "players": {},
        "stats": {"games": 0, "R": 0, "Y": 0, "draw": 0},
    }


def load():
    return json.loads(STATE.read_text()) if STATE.exists() else fresh_state()


def save(state):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + "\n")


def drop(board, col, piece):
    """Return (new_board, row) or (None, None) if the column is full."""
    for row in range(ROWS - 1, -1, -1):
        if board[row][col] == EMPTY:
            line = board[row]
            board = board[:row] + [line[:col] + piece + line[col + 1:]] + board[row + 1:]
            return board, row
    return None, None


def wins(board, row, col):
    piece = board[row][col]
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        count = 1
        for sign in (1, -1):
            r, c = row + dr * sign, col + dc * sign
            while 0 <= r < ROWS and 0 <= c < COLS and board[r][c] == piece:
                count += 1
                r, c = r + dr * sign, c + dc * sign
        if count >= 4:
            return True
    return False


def play(state, title, user):
    """Apply one issue to the state. Returns the reply text."""
    title = title.strip().lower()
    if title == "connect4|new":
        if state["status"] == "playing" and state["moves"] and user != OWNER:
            return "This game is still going, so it can't be restarted yet. Drop a piece instead!"
        keep = {k: state[k] for k in ("players", "stats")}
        state.clear()
        state.update(fresh_state(), **keep)
        return "New game started. 🔴 Red goes first."

    m = re.fullmatch(r"connect4\|drop\|([1-7])", title)
    if not m:
        return "I couldn't read that move. Use the column links on the profile to play."
    if state["status"] != "playing":
        return "This game is over. Use the **Start a new game** link on the profile."
    if user == state["last_user"]:
        return "You made the last move, so let someone else go next. Come back after another player's turn!"

    col, piece = int(m.group(1)) - 1, state["turn"]
    board, row = drop(state["board"], col, piece)
    if board is None:
        return f"Column {col + 1} is full. Pick another one."

    state["board"] = board
    state["last_user"] = user
    state["moves"].append({"user": user, "piece": piece, "col": col + 1})
    state["players"][user] = state["players"].get(user, 0) + 1
    reply = f"{PIECE[piece]} dropped in column {col + 1}."

    if wins(board, row, col):
        state["status"] = piece
        state["stats"]["games"] += 1
        state["stats"][piece] += 1
        return reply + f" **{NAME[piece]} wins!** 🎉"
    if all(EMPTY not in line for line in board):
        state["status"] = "draw"
        state["stats"]["games"] += 1
        state["stats"]["draw"] += 1
        return reply + " The board is full: it's a draw."
    state["turn"] = YELLOW if piece == RED else RED
    return reply + f" Now it's {PIECE[state['turn']]} {NAME[state['turn']]}'s turn."


def issue_link(title, body):
    return f"https://github.com/{REPO}/issues/new?title={quote(title)}&body={quote(body)}"


def user_link(user):
    return f"[@{user}](https://github.com/{user})"


def render(state):
    body = "Just press **Submit new issue**, no typing needed. The bot plays your move and closes this issue within a minute."
    board, playing = state["board"], state["status"] == "playing"

    head = []
    for c in range(COLS):
        full = board[0][c] != EMPTY
        head.append(f"**{c + 1}**" if full or not playing else f"[**{c + 1}**]({issue_link(f'connect4|drop|{c + 1}', body)})")
    lines = ["| " + " | ".join(head) + " |", "|" + ":-:|" * COLS]
    lines += ["| " + " | ".join(PIECE[p] for p in row) + " |" for row in board]

    if playing:
        piece = state["turn"]
        status = f"**It's {PIECE[piece]} {NAME[piece]}'s turn.** Click a column number to drop a piece."
    elif state["status"] == "draw":
        status = f"**It's a draw!** [Start a new game]({issue_link('connect4|new', body)})"
    else:
        piece = state["status"]
        status = f"**{PIECE[piece]} {NAME[piece]} wins!** [Start a new game]({issue_link('connect4|new', body)})"

    last = " · ".join(f"{user_link(m['user'])} {PIECE[m['piece']]} {m['col']}" for m in reversed(state["moves"][-5:]))
    top = sorted(state["players"].items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    s = state["stats"]

    out = [
        START,
        "### Connect Four",
        "",
        "One board, shared by everyone who visits. Take a turn, then come back to see who won.",
        "",
        status,
        "",
        *lines,
        "",
        f"<sub>Last moves: {last or 'none yet, make the first one!'}</sub><br>",
    ]
    if top:
        out.append("<sub>Top players: " + " · ".join(f"{user_link(u)} ({n})" for u, n in top) + "</sub><br>")
    out.append(f"<sub>Games finished: {s['games']} · 🔴 {s['R']} · 🟡 {s['Y']} · draws {s['draw']}</sub>")
    out.append(END)
    return "\n".join(out)


def write_readme(state):
    text = README.read_text()
    block = render(state)
    start, end = text.index(START), text.index(END) + len(END)
    README.write_text(text[:start] + block + text[end:])


def main():
    state = load()
    if "--render" not in sys.argv:
        reply = play(state, os.environ["ISSUE_TITLE"], os.environ["ISSUE_USER"])
        save(state)
        REPLY.write_text(reply + f"\n\n[Back to the board](https://github.com/{OWNER}#connect-four)\n")
    else:
        save(state)
    write_readme(state)


if __name__ == "__main__":
    main()
