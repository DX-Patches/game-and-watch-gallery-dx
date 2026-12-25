"""Shared PyBoy helpers: scripted runs, dumps."""

import os, warnings

warnings.filterwarnings("ignore")
from pyboy import PyBoy

BTN = {"a", "b", "start", "select", "up", "down", "left", "right"}


class Run:
    def __init__(self, rom, cgb=None):
        self.pb = PyBoy(rom, window="null", cgb=cgb, sound_emulated=False)
        self.m = self.pb.memory
        self.frame = 0

    def tick(self, n=1, render=False):
        self.pb.tick(n, render)
        self.frame += n

    def step(self, s, outdir="."):
        """one script step; returns True if it was consumed"""
        if s.isdigit():
            self.tick(int(s))
        elif s in BTN:
            self.pb.button(s, 4)
            self.tick(12)
        elif s.startswith("hold:"):
            self.pb.button_press(s[5:])
        elif s.startswith("rel:"):
            self.pb.button_release(s[4:])
        elif s.startswith("shot:"):
            self.tick(1, True)
            self.pb.screen.image.convert("RGB").save(os.path.join(outdir, s[5:] + ".png"))
        else:
            return False
        return True

    def io(self, r):
        return self.m[0xFF00 + r]

    def regs(self):
        n = {
            "LCDC": 0x40,
            "BGP": 0x47,
            "OBP0": 0x48,
            "OBP1": 0x49,
            "SCY": 0x42,
            "SCX": 0x43,
            "WY": 0x4A,
            "WX": 0x4B,
            "LYC": 0x45,
            "STAT": 0x41,
            "IE": 0xFF,
        }
        return " ".join("%s=%02X" % (k, self.io(v)) for k, v in n.items())

    def tilemap(self, base=None, w=20, h=18):
        if base is None:
            base = 0x9C00 if self.io(0x40) & 8 else 0x9800
        sx, sy = self.io(0x43) // 8, self.io(0x42) // 8
        return [
            [self.m[base + ((sy + y) & 31) * 32 + ((sx + x) & 31)] for x in range(w)]
            for y in range(h)
        ]

    def oam(self):
        out = []
        for i in range(40):
            y, x, t, a = (self.m[0xFE00 + i * 4 + k] for k in range(4))
            if 0 < y < 160 and 0 < x < 168:
                out.append((i, y, x, t, a))
        return out

    def dump(self, path):
        """raw snapshot for offline rendering: VRAM bank0 (+bank1), OAM, IO"""
        m = self.m
        vram = bytes(m[0x8000:0xA000])
        oam = bytes(m[0xFE00:0xFEA0])
        io = bytes(m[0xFF00:0xFF80])
        open(path, "wb").write(vram + oam + io)
