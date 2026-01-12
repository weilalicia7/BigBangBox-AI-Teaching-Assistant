"""
Screen capture module - handles region selection and screenshot capture
"""
import tkinter as tk
from PIL import Image
import mss
import mss.tools
import io
import base64
import ctypes
from dataclasses import dataclass
from typing import Optional, Callable

# Fix DPI scaling on Windows
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-monitor DPI aware
except:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except:
        pass


@dataclass
class CaptureRegion:
    """Represents a screen region to capture."""
    x: int
    y: int
    width: int
    height: int


class RegionSelector:
    """Overlay window for selecting screen region."""

    def __init__(self, on_select: Callable[[CaptureRegion], None]):
        self.on_select = on_select
        self.start_x = 0
        self.start_y = 0
        self.current_rect = None
        self.dpi_scale = 1.0

    def start(self):
        """Show fullscreen overlay for region selection."""
        self.root = tk.Tk()

        # Get DPI scale factor
        try:
            self.dpi_scale = self.root.winfo_fpixels('1i') / 72.0
        except:
            self.dpi_scale = 1.0

        self.root.attributes('-fullscreen', True)
        self.root.attributes('-alpha', 0.3)
        self.root.attributes('-topmost', True)
        self.root.configure(bg='gray')

        self.canvas = tk.Canvas(
            self.root,
            cursor="cross",
            bg='gray',
            highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Bind mouse events
        self.canvas.bind('<Button-1>', self._on_press)
        self.canvas.bind('<B1-Motion>', self._on_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_release)
        self.root.bind('<Escape>', lambda e: self.root.destroy())

        # Instructions
        self.canvas.create_text(
            self.root.winfo_screenwidth() // 2,
            50,
            text="Click and drag to select region. Press ESC to cancel.",
            fill='white',
            font=('Arial', 16, 'bold')
        )

        self.root.mainloop()

    def _on_press(self, event):
        """Mouse button pressed - start selection."""
        self.start_x = event.x
        self.start_y = event.y
        if self.current_rect:
            self.canvas.delete(self.current_rect)

    def _on_drag(self, event):
        """Mouse dragging - update selection rectangle."""
        if self.current_rect:
            self.canvas.delete(self.current_rect)
        self.current_rect = self.canvas.create_rectangle(
            self.start_x, self.start_y,
            event.x, event.y,
            outline='red',
            width=2
        )

    def _on_release(self, event):
        """Mouse released - finalize selection."""
        x1, y1 = min(self.start_x, event.x), min(self.start_y, event.y)
        x2, y2 = max(self.start_x, event.x), max(self.start_y, event.y)

        width = x2 - x1
        height = y2 - y1

        if width > 10 and height > 10:  # Minimum size check
            # Coordinates are already in screen pixels after DPI awareness is set
            region = CaptureRegion(x=int(x1), y=int(y1), width=int(width), height=int(height))
            self.root.destroy()
            self.on_select(region)
        else:
            self.root.destroy()


class ScreenCapture:
    """Handles screen capture operations."""

    def __init__(self):
        self.region: Optional[CaptureRegion] = None
        self.last_screenshot: Optional[Image.Image] = None

    def select_region(self, callback: Callable[[CaptureRegion], None]):
        """Open region selector overlay."""
        def on_select(region: CaptureRegion):
            self.region = region
            callback(region)

        selector = RegionSelector(on_select)
        selector.start()

    def capture(self, region: Optional[CaptureRegion] = None) -> Optional[Image.Image]:
        """Capture screenshot of the specified region."""
        target_region = region or self.region

        if not target_region:
            return None

        with mss.mss() as sct:
            monitor = {
                "left": target_region.x,
                "top": target_region.y,
                "width": target_region.width,
                "height": target_region.height
            }
            screenshot = sct.grab(monitor)

            # Convert to PIL Image
            self.last_screenshot = Image.frombytes(
                'RGB',
                (screenshot.width, screenshot.height),
                screenshot.rgb
            )
            return self.last_screenshot

    def get_base64(self, image: Optional[Image.Image] = None) -> Optional[str]:
        """Convert image to base64 string for API."""
        target_image = image or self.last_screenshot

        if not target_image:
            return None

        buffer = io.BytesIO()
        target_image.save(buffer, format='PNG')
        buffer.seek(0)
        return base64.standard_b64encode(buffer.read()).decode('utf-8')

    def capture_full_screen(self) -> Image.Image:
        """Capture entire primary screen."""
        with mss.mss() as sct:
            monitor = sct.monitors[1]  # Primary monitor
            screenshot = sct.grab(monitor)
            self.last_screenshot = Image.frombytes(
                'RGB',
                (screenshot.width, screenshot.height),
                screenshot.rgb
            )
            return self.last_screenshot
