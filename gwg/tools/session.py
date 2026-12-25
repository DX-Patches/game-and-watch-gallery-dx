"""Game & Watch Gallery play sessions in PyBoy: navigation, forced states, random play."""

import os, random, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from gbrun import Run

STATE = 0xC0A7
STATE_CHANGE = 0xC0A6
MISSES = 0xC115  # Fire's and Octopus's; held at 0, play reaches the later phases
AFTER_FLUSH = 0x0416  # in bank 0: the VBlank queue's flush is over, so VRAM and OAM are what the screen will show

# game -> rows down the Game Select list
GAMES = {"manhole": 0, "fire": 1, "octopus": 2, "oil": 3}


def tap(r, btn, wait=12):
    r.pb.button(btn, 4)
    r.tick(wait)


def to_game_select(r):
    r.tick(450)
    tap(r, "start", 200)
    tap(r, "left", 12)
    tap(r, "a", 320)


def start_game(r, game, modern, game_b=False):
    to_game_select(r)
    for _ in range(GAMES[game]):
        tap(r, "down", 30)
    tap(r, "a", 250)
    if not modern:
        tap(r, "down", 20)
    if game_b:
        tap(r, "right", 20)
    tap(r, "a", 120)


def force_state(r, n, frames=150):
    r.tick(250)
    r.m[STATE] = n
    r.m[STATE_CHANGE] = 1
    r.tick(frames)


def retry_and_pause(r):
    """for random_play(each=...): A now and then leaves game over, Start pauses"""
    if r.frame % 400 == 0:
        r.pb.button("a", 3)
    if r.frame % 2311 == 0:
        r.pb.button("start", 3)


def random_play(r, frames, seed=1, each=None):
    """press random buttons; each(r) is called every frame"""
    rng = random.Random(seed)
    held = None

    for f in range(frames):
        if f % 6 == 0:
            if held:
                r.pb.button_release(held)
                held = None
            b = rng.choice(
                [
                    "left", "right", "a", "b", "left", "right", "up", "down", "start",
                    None, None, None,
                ]
            )
            if b:
                r.pb.button_press(b)
                held = b

        r.tick(1)
        if each:
            each(r)

    if held:
        r.pb.button_release(held)
