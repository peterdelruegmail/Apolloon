"""Draw long tickers using short text items near the visible canvas."""
from bisect import bisect_right
from tkinter import font as tkfont


class ScrollingTicker:
    def __init__(self, canvas):
        self.canvas = canvas
        self.signature = None
        self.chunks = []
        self.offsets = []
        self.width = 0
        self.items = []
        self.styles = []
        self.pitch = 1

    def prepare(self, text, font):
        signature = (text, font)
        if signature == self.signature:
            return
        self.font = tkfont.Font(root=self.canvas, font=font)
        self.chunks, self.offsets = [], []
        self.width = 0
        # Windows stops drawing a single long text item correctly after its
        # origin passes the signed 16-bit coordinate range. Keep every item
        # short and position only the pieces currently crossing the viewport.
        pending = [text[i:i + 64] for i in range(0, len(text), 64)]
        while pending:
            chunk = pending.pop(0)
            width = self.font.measure(chunk)
            if width > 2048 and len(chunk) > 1:
                middle = len(chunk) // 2
                pending[0:0] = [chunk[:middle], chunk[middle:]]
                continue
            self.offsets.append(self.width)
            self.chunks.append((chunk, max(1, width)))
            self.width += max(1, width)
        self.signature = signature

    def render(self, text, font, color, enabled, gap, x, y):
        self.prepare(text, font)
        self.pitch = max(1, self.width + gap)
        # Normalize immediately, including when a refreshed result is shorter.
        x = -((-x) % self.pitch)
        visible = []
        if enabled and self.chunks:
            origin = x
            index = max(0, bisect_right(self.offsets, -origin) - 1)
            viewport = self.canvas.winfo_width()
            while origin + self.offsets[index] < viewport:
                chunk, width = self.chunks[index]
                left = origin + self.offsets[index]
                if left + width > 0:
                    visible.append((chunk, left))
                index += 1
                if index == len(self.chunks):
                    index = 0
                    origin += self.pitch
        while len(self.items) < len(visible):
            self.items.append(self.canvas.create_text(0, 0, anchor='w'))
            self.styles.append(None)
        for index, item in enumerate(self.items):
            if index < len(visible):
                chunk, left = visible[index]
                style = (chunk, font, color)
                if self.styles[index] != style:
                    self.canvas.itemconfigure(item, text=chunk, font=self.font, fill=color)
                    self.styles[index] = style
                self.canvas.itemconfigure(item, state='normal')
                self.canvas.coords(item, left, y)
            else:
                self.canvas.itemconfigure(item, state='hidden')
        return x
