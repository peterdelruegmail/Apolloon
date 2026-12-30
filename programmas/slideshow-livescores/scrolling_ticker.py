"""Draw long tickers using short text items near the visible canvas."""
from bisect import bisect_right
from tkinter import font as tkfont
from PIL import Image, ImageTk


class ScrollingTicker:
    def __init__(self, canvas):
        self.canvas = canvas
        self.signature = None
        self.chunks = []
        self.offsets = []
        self.width = 0
        self.items = []
        self.styles = []
        self.image_items = []
        self.image_styles = []
        self.pitch = 1

    def prepare(self, text, font, images=None):
        signature = (text, font, id(images))
        if signature == self.signature:
            return
        self.font = tkfont.Font(root=self.canvas, font=font)
        # Tk font sizes are points: use the measured pixel height so logos
        # follow both the selected font size and Windows display scaling.
        height = max(1, self.font.metrics('linespace'))
        # A visible logo gets one extra space at the current ticker font size.
        self.logo_padding = 2 + max(1, self.font.measure(' '))
        self.images = {}
        for key, original in (images or {}).items():
            width = max(1, round(original.width * height / original.height))
            icon = original.resize((width, height), Image.Resampling.LANCZOS)
            background = Image.new('RGBA', icon.size, 'white')
            background.alpha_composite(icon)
            self.images[key] = ImageTk.PhotoImage(background, master=self.canvas)
        self.chunks, self.offsets = [], []
        self.width = 0
        # Windows stops drawing a single long text item correctly after its
        # origin passes the signed 16-bit coordinate range. Keep every item
        # short and position only the pieces currently crossing the viewport.
        parts = (text,) if isinstance(text, str) else text
        pending = []
        for part in parts:
            if isinstance(part, str):
                pending.extend(part[i:i + 64] for i in range(0, len(part), 64))
            elif images and part[0] in images:
                pending.append(part)
        while pending:
            chunk = pending.pop(0)
            if isinstance(chunk, tuple):
                self.offsets.append(self.width)
                width = self.images[chunk[0]].width() + 2 * self.logo_padding
                self.chunks.append((chunk, width))
                self.width += width
                continue
            width = self.font.measure(chunk)
            if width > 2048 and len(chunk) > 1:
                middle = len(chunk) // 2
                pending[0:0] = [chunk[:middle], chunk[middle:]]
                continue
            self.offsets.append(self.width)
            self.chunks.append((chunk, max(1, width)))
            self.width += max(1, width)
        self.signature = signature

    def render(self, text, font, color, enabled, gap, x, y, images=None):
        self.prepare(text, font, images)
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
        text_visible, image_visible = [], []
        for chunk, left in visible:
            if isinstance(chunk, tuple):
                image_visible.append((self.images[chunk[0]], left + self.logo_padding))
            else:
                text_visible.append((chunk, left))
        while len(self.image_items) < len(image_visible):
            self.image_items.append(self.canvas.create_image(0, 0, anchor='w'))
            self.image_styles.append(None)
        for index, item in enumerate(self.image_items):
            if index < len(image_visible):
                image, left = image_visible[index]
                if self.image_styles[index] is not image:
                    self.canvas.itemconfigure(item, image=image)
                    self.image_styles[index] = image
                self.canvas.itemconfigure(item, state='normal')
                self.canvas.coords(item, left, y)
            else:
                if self.image_styles[index] is not None:
                    self.canvas.itemconfigure(item, image='')
                    self.image_styles[index] = None
                self.canvas.itemconfigure(item, state='hidden')
        while len(self.items) < len(text_visible):
            self.items.append(self.canvas.create_text(0, 0, anchor='w'))
            self.styles.append(None)
        for index, item in enumerate(self.items):
            if index < len(text_visible):
                chunk, left = text_visible[index]
                style = (chunk, font, color)
                if self.styles[index] != style:
                    self.canvas.itemconfigure(item, text=chunk, font=self.font, fill=color)
                    self.styles[index] = style
                self.canvas.itemconfigure(item, state='normal')
                self.canvas.coords(item, left, y)
            else:
                self.canvas.itemconfigure(item, state='hidden')
        return x
