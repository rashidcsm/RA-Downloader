"""RA Downloader (Android) - Kivy + yt-dlp."""
import os
import threading
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

RESOLUTIONS = ["Best available", "1080p", "720p", "480p", "360p", "240p", "Audio only"]
APP_VERSION = "V1.01.12.26"
ABOUT_TEXT = (
    "RA Downloader\n\n"
    "Developed By\nMd Rashidul Alam\n"
    "Station Master Gr-3,\nChattogram.\n\n"
    "Version: " + APP_VERSION
)


class Cancelled(Exception):
    pass


def writable(path):
    try:
        os.makedirs(path, exist_ok=True)
        test = os.path.join(path, ".ra_test")
        with open(test, "w") as f:
            f.write("x")
        os.remove(test)
        return True
    except Exception:
        return False


def default_folder():
    if platform == "android":
        try:
            from android.storage import primary_external_storage_path
            base = os.path.join(primary_external_storage_path(), "Download", "RA Downloader")
            if writable(base):
                return base
        except Exception:
            pass
        try:
            from jnius import autoclass
            act = autoclass("org.kivy.android.PythonActivity").mActivity
            return act.getExternalFilesDir(None).getAbsolutePath()
        except Exception:
            return os.getcwd()
    return os.path.join(os.path.expanduser("~"), "Downloads", "RA Downloader")


def fmt_bytes(n):
    return f"{(n or 0) / 1024 / 1024:.2f} MB"


def fmt_time(sec):
    if sec is None:
        return "--:--"
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class RADownloader(App):
    title = "RA Downloader"

    def build(self):
        self.cancel_flag = False
        self.start_time = 0
        self.custom_folder = None
        self.silent_cancel = False

        if platform == "android":
            try:
                from android.permissions import Permission, request_permissions
                request_permissions([Permission.WRITE_EXTERNAL_STORAGE, Permission.READ_EXTERNAL_STORAGE])
            except Exception:
                pass

        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        root.add_widget(Label(text="RA Downloader", font_size=sp(24), bold=True,
                              size_hint_y=None, height=dp(48)))

        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        self.url = TextInput(hint_text="Paste video link", multiline=False)
        row.add_widget(self.url)
        row.add_widget(Button(text="Paste", size_hint_x=None, width=dp(80), on_release=self.paste))
        root.add_widget(row)

        self.spinner = Spinner(text=RESOLUTIONS[0], values=RESOLUTIONS,
                               size_hint_y=None, height=dp(46))
        root.add_widget(self.spinner)

        frow = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(6))
        self.folder_lbl = Label(text="", font_size=sp(12), halign="left", valign="middle")
        self.folder_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        frow.add_widget(self.folder_lbl)
        frow.add_widget(Button(text="Folder", size_hint_x=None, width=dp(90), on_release=self.choose_folder))
        root.add_widget(frow)
        self.refresh_folder_label()

        self.title_lbl = Label(text="", font_size=sp(13), size_hint_y=None, height=dp(40))
        self.title_lbl.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))
        root.add_widget(self.title_lbl)

        self.bar = ProgressBar(max=100, size_hint_y=None, height=dp(20))
        root.add_widget(self.bar)
        self.pct = Label(text="0%", size_hint_y=None, height=dp(24))
        root.add_widget(self.pct)

        self.l_speed = Label(text="Speed: --", size_hint_y=None, height=dp(26))
        self.l_size = Label(text="Downloaded: --", size_hint_y=None, height=dp(26))
        self.l_elapsed = Label(text="Time elapsed: --", size_hint_y=None, height=dp(26))
        self.l_eta = Label(text="Time left: --", size_hint_y=None, height=dp(26))
        for w in (self.l_speed, self.l_size, self.l_elapsed, self.l_eta):
            root.add_widget(w)

        self.status = Label(text="Ready", size_hint_y=None, height=dp(40))
        self.status.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))
        root.add_widget(self.status)

        brow = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        self.dl_btn = Button(text="Download", on_release=self.start)
        self.cancel_btn = Button(text="Cancel", disabled=True, on_release=self.cancel)
        brow.add_widget(self.dl_btn)
        brow.add_widget(self.cancel_btn)
        brow.add_widget(Button(text="Refresh", on_release=self.refresh))
        root.add_widget(brow)

        footer = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        footer.add_widget(Button(text="About", size_hint_x=None, width=dp(100), on_release=self.show_about))
        footer.add_widget(Label(text="Version: " + APP_VERSION, font_size=sp(13)))
        root.add_widget(footer)
        root.add_widget(Label())  # spacer
        return root

    # ---------- helpers ----------
    def current_folder(self):
        return self.custom_folder or default_folder()

    def refresh_folder_label(self):
        self.folder_lbl.text = "Save to: " + self.current_folder()

    def paste(self, *a):
        try:
            self.url.text = (Clipboard.paste() or "").strip()
        except Exception:
            pass

    def choose_folder(self, *a):
        start = self.current_folder()
        if not os.path.isdir(start):
            start = "/storage/emulated/0" if platform == "android" else os.path.expanduser("~")
        chooser = FileChooserListView(path=start, dirselect=True)
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        box.add_widget(chooser)
        pop = Popup(title="Choose download folder", content=box, size_hint=(0.95, 0.9))

        def pick(*_):
            sel = chooser.selection[0] if chooser.selection else chooser.path
            path = sel if os.path.isdir(sel) else chooser.path
            if writable(path):
                self.custom_folder = path
                self.refresh_folder_label()
                pop.dismiss()
            else:
                self.status.text = "Cannot write to that folder. Choose another."
                pop.dismiss()

        box.add_widget(Button(text="Use this folder", size_hint_y=None, height=dp(48), on_release=pick))
        pop.open()

    # ---------- download ----------
    def start(self, *a):
        url = self.url.text.strip()
        if not url:
            self.status.text = "Please paste a video link first."
            return
        folder = self.current_folder()
        if not writable(folder):
            self.status.text = "Cannot write to folder. Allow storage permission or choose another folder."
            return
        self.refresh_folder_label()
        self.cancel_flag = False
        self.start_time = time.time()
        self.bar.value = 0
        self.dl_btn.disabled = True
        self.cancel_btn.disabled = False
        self.status.text = "Starting..."
        threading.Thread(target=self.worker, args=(url, folder, self.spinner.text), daemon=True).start()

    def cancel(self, *a):
        self.cancel_flag = True
        self.status.text = "Cancelling..."

    def show_about(self, *a):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        lbl = Label(text=ABOUT_TEXT, halign="center", valign="middle", font_size=sp(17))
        lbl.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))
        box.add_widget(lbl)
        close = Button(text="Close", size_hint_y=None, height=dp(48))
        box.add_widget(close)
        pop = Popup(title="About", content=box, size_hint=(0.9, 0.55))
        close.bind(on_release=pop.dismiss)
        pop.open()

    def refresh(self, *a):
        """Reset everything back to the initial state."""
        running = self.dl_btn.disabled
        if running:
            # stop the running download; buttons re-enable when it has stopped
            self.silent_cancel = True
            self.cancel_flag = True
        self.url.text = ""
        self.spinner.text = RESOLUTIONS[0]
        self.custom_folder = None
        self.refresh_folder_label()
        self.title_lbl.text = ""
        self.bar.value = 0
        self.pct.text = "0%"
        self.l_speed.text = "Speed: --"
        self.l_size.text = "Downloaded: --"
        self.l_elapsed.text = "Time elapsed: --"
        self.l_eta.text = "Time left: --"
        self.status.text = "Stopping download..." if running else "Ready"

    def build_format(self, choice):
        # No ffmpeg on Android build: use single-file (progressive) formats.
        if choice == "Audio only":
            return "bestaudio[ext=m4a]/bestaudio/best"
        if choice[0].isdigit():
            h = int(choice.split("p")[0])
            return f"best[height<={h}][ext=mp4]/best[height<={h}]/best"
        return "best[ext=mp4]/best"

    def worker(self, url, folder, choice):
        ui = lambda fn, *args: Clock.schedule_once(lambda dt: fn(*args))
        try:
            import yt_dlp
        except Exception as ex:
            ui(self.fail, f"yt-dlp not available: {ex}")
            return

        def hook(d):
            if self.cancel_flag:
                raise Cancelled()
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                ui(self.update, d.get("downloaded_bytes", 0), total, d.get("speed"), d.get("eta"))

        opts = {
            "format": self.build_format(choice),
            "outtmpl": os.path.join(folder, "%(title).120B [%(id)s].%(ext)s"),
            "noplaylist": True,
            "progress_hooks": [hook],
            "quiet": True,
            "no_warnings": True,
            "windowsfilenames": True,
        }
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                info = y.extract_info(url, download=True)
            ui(self.done, info.get("title", ""), folder)
        except Cancelled:
            ui(self.cancelled)
        except Exception as ex:
            if self.cancel_flag:
                ui(self.cancelled)
            else:
                ui(self.fail, str(ex)[:300])

    # ---------- UI updates ----------
    def update(self, done, total, speed, eta):
        pct = (done / total * 100) if total else 0
        self.bar.value = pct
        self.pct.text = f"{pct:.1f}%"
        self.l_speed.text = "Speed: " + (f"{speed / 1024 / 1024:.2f} MB/s" if speed else "--")
        self.l_size.text = "Downloaded: " + (f"{fmt_bytes(done)} / {fmt_bytes(total)}" if total else fmt_bytes(done))
        self.l_elapsed.text = "Time elapsed: " + fmt_time(time.time() - self.start_time)
        self.l_eta.text = "Time left: " + fmt_time(eta)
        self.status.text = "Downloading..."

    def done(self, title, folder):
        self.bar.value = 100
        self.pct.text = "100%"
        self.l_elapsed.text = "Time elapsed: " + fmt_time(time.time() - self.start_time)
        self.l_eta.text = "Time left: 00:00"
        self.title_lbl.text = title
        self.status.text = "Download complete! Saved in: " + folder
        self.reset_buttons()

    def cancelled(self):
        if self.silent_cancel:
            self.silent_cancel = False
            self.status.text = "Ready"
        else:
            self.status.text = "Cancelled."
        self.reset_buttons()

    def fail(self, msg):
        self.status.text = "Error: " + msg
        self.reset_buttons()

    def reset_buttons(self):
        self.dl_btn.disabled = False
        self.cancel_btn.disabled = True


if __name__ == "__main__":
    RADownloader().run()
