# main.py — Kivy 2.3.0 — Android APK via Buildozer
# النيترو جنيريتور بواجهة رسومية كاملة

import os, sys, string, random, json, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup
from kivy.uix.switch import Switch
from kivy.clock import Clock, mainthread
from kivy.core.window import Window
from kivy.metrics import dp

Window.clearcolor = (0.07, 0.07, 0.09, 1)

# ═══ ثوابت ═══
VALID_FILE  = "/sdcard/nitro_valid.txt"
PROXY_FILE  = "/sdcard/nitro_proxies.txt"
CONFIG_FILE = "/sdcard/nitro_config.json"
CHARS       = string.ascii_letters + string.digits
CODE_LENGTH = 16

URL_TEMPLATES = {
    "discord.gift":    "https://discord.gift/{}",
    "discord.com/gifts": "https://discord.com/gifts/{}",
    "promos.discord.gg": "https://promos.discord.gg/{}",
}

API_BASE = "https://discordapp.com/api/v9/entitlements/gift-codes/{}?with_application=false&with_subscription_plan=true"

# ═══ Config ═══
def load_config():
    d = {"url_key": "discord.gift", "webhook": "", "threads": "10"}
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE) as f:
                d.update(json.load(f))
    except Exception:
        pass
    return d

def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f)
    except Exception:
        pass

# ═══ Proxies ═══
def load_proxies():
    if not os.path.exists(PROXY_FILE):
        return []
    with open(PROXY_FILE) as f:
        lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]
    result = []
    for line in lines:
        p = line if "://" in line else f"http://{line}"
        result.append({"http": p, "https": p})
    return result

class ProxyRotator:
    def __init__(self, proxies):
        self.proxies = proxies
        self._idx    = 0
        self._lock   = threading.Lock()
    def next(self):
        if not self.proxies:
            return None
        with self._lock:
            p = self.proxies[self._idx % len(self.proxies)]
            self._idx += 1
            return p

# ═══ Checker ═══
class NitroChecker:
    def __init__(self, url_template, webhook, rotator,
                 on_result, on_done):
        self.url_template = url_template
        self.webhook      = webhook
        self.rotator      = rotator
        self.on_result    = on_result   # fn(msg, color)
        self.on_done      = on_done     # fn(valid, invalid, errors)
        self.valid        = 0
        self.invalid      = 0
        self.errors       = 0
        self._lock        = threading.Lock()
        self._stop        = False

    def stop(self): self._stop = True

    def _notify(self, url):
        if not self.webhook: return
        try:
            import requests as r
            r.post(self.webhook, json={"content": f"✅ Valid Nitro!\n{url}"}, timeout=5)
        except Exception: pass

    def check_one(self, code):
        if self._stop: return
        import requests as req
        full_url = self.url_template.format(code)
        api_url  = API_BASE.format(code)
        proxy    = self.rotator.next()
        try:
            resp = req.get(api_url, proxies=proxy, timeout=8)
        except Exception as e:
            with self._lock: self.errors += 1
            self.on_result(f"[!] خطأ | {code[:8]}...", (1, 0.8, 0.2, 1))
            return
        if resp.status_code == 200:
            with self._lock: self.valid += 1
            with open(VALID_FILE, "a") as f:
                f.write(full_url + "\n")
            self._notify(full_url)
            self.on_result(f"[✓] VALID → {full_url}", (0.2, 1, 0.4, 1))
        else:
            with self._lock: self.invalid += 1
            self.on_result(f"[✗] Invalid | {code[:8]}...", (0.5, 0.5, 0.5, 1))

    def run(self, count, threads):
        codes = [
            "".join(random.choices(CHARS, k=CODE_LENGTH))
            for _ in range(count)
        ]
        with ThreadPoolExecutor(max_workers=threads) as pool:
            futures = [pool.submit(self.check_one, c) for c in codes]
            try:
                for _ in as_completed(futures):
                    if self._stop:
                        pool.shutdown(wait=False, cancel_futures=True)
                        break
            except Exception: pass
        self.on_done(self.valid, self.invalid, self.errors)

# ═══ Widgets ═══
def mk_btn(text, bg=(0.15, 0.15, 0.20, 1), color=(1,1,1,1)):
    b = Button(
        text=text,
        background_normal="",
        background_color=bg,
        color=color,
        font_size=dp(14),
        bold=True,
        size_hint_y=None,
        height=dp(44),
    )
    return b

def mk_label(text, color=(0.9,0.9,0.9,1), size=dp(13), bold=False):
    return Label(
        text=text, color=color,
        font_size=size, bold=bold,
        size_hint_y=None, height=dp(30),
        halign="left", valign="middle",
        text_size=(None, None),
    )

def mk_input(hint="", text="", password=False):
    return TextInput(
        hint_text=hint, text=text,
        background_color=(0.12, 0.12, 0.16, 1),
        foreground_color=(1, 1, 1, 1),
        cursor_color=(0.4, 0.8, 1, 1),
        hint_text_color=(0.4, 0.4, 0.5, 1),
        font_size=dp(13),
        size_hint_y=None, height=dp(40),
        multiline=False, password=password,
        padding=[dp(8), dp(10)],
    )

# ═══ Tabs ═══
class MainTab(BoxLayout):
    def __init__(self, app, **kw):
        super().__init__(orientation="vertical", padding=dp(12),
                         spacing=dp(8), **kw)
        self.app = app

        # Header
        hdr = mk_label("🎯  NitroGen", color=(0.6,0.3,1,1),
                        size=dp(20), bold=True)
        hdr.height = dp(40)
        self.add_widget(hdr)

        # Count
        self.add_widget(mk_label("عدد الأكواد:"))
        self.count_inp = mk_input(hint="مثال: 500", text="500")
        self.add_widget(self.count_inp)

        # URL spinner
        self.add_widget(mk_label("نوع الرابط:"))
        self.url_spin = Spinner(
            text=app.cfg["url_key"],
            values=list(URL_TEMPLATES.keys()),
            background_normal="",
            background_color=(0.15, 0.15, 0.22, 1),
            color=(1, 1, 1, 1),
            font_size=dp(13),
            size_hint_y=None, height=dp(44),
        )
        self.add_widget(self.url_spin)

        # Buttons row
        btn_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.start_btn = mk_btn("▶ تشغيل", bg=(0.2, 0.6, 0.3, 1))
        self.stop_btn  = mk_btn("■ إيقاف", bg=(0.6, 0.2, 0.2, 1))
        self.stop_btn.disabled = True
        self.start_btn.bind(on_press=self.start)
        self.stop_btn.bind(on_press=self.stop)
        btn_row.add_widget(self.start_btn)
        btn_row.add_widget(self.stop_btn)
        self.add_widget(btn_row)

        # Stats row
        stats = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(6))
        self.lbl_valid   = mk_label("✓ 0", color=(0.2,1,0.4,1))
        self.lbl_invalid = mk_label("✗ 0", color=(1,0.3,0.3,1))
        self.lbl_errors  = mk_label("! 0", color=(1,0.8,0.2,1))
        stats.add_widget(self.lbl_valid)
        stats.add_widget(self.lbl_invalid)
        stats.add_widget(self.lbl_errors)
        self.add_widget(stats)

        # Log
        self.add_widget(mk_label("السجل:"))
        sv = ScrollView(size_hint=(1, 1))
        self.log_box = BoxLayout(
            orientation="vertical", spacing=dp(2),
            size_hint_y=None, padding=[dp(4), dp(4)],
        )
        self.log_box.bind(minimum_height=self.log_box.setter("height"))
        sv.add_widget(self.log_box)
        self.add_widget(sv)
        self._sv = sv

        self._checker = None

    def start(self, *a):
        try:
            count = int(self.count_inp.text.strip())
        except ValueError:
            self._add_log("[!] أدخل رقم صحيح", (1,0.8,0.2,1))
            return

        cfg     = self.app.cfg
        cfg["url_key"] = self.url_spin.text
        save_config(cfg)

        proxies  = load_proxies()
        rotator  = ProxyRotator(proxies)
        template = URL_TEMPLATES[self.url_spin.text]
        threads  = int(cfg.get("threads", "10"))

        self._checker = NitroChecker(
            template, cfg.get("webhook",""), rotator,
            on_result=self._on_result,
            on_done=self._on_done,
        )

        self.start_btn.disabled = True
        self.stop_btn.disabled  = False
        self._add_log(f"[+] بدء | {count} كود | {len(proxies)} بروكسي | {threads} ثريد",
                      (0.4, 0.8, 1, 1))

        threading.Thread(
            target=self._checker.run,
            args=(count, threads),
            daemon=True,
        ).start()

    def stop(self, *a):
        if self._checker:
            self._checker.stop()
        self.start_btn.disabled = False
        self.stop_btn.disabled  = True

    @mainthread
    def _on_result(self, msg, color):
        self._add_log(msg, color)
        if self._checker:
            self.lbl_valid.text   = f"✓ {self._checker.valid}"
            self.lbl_invalid.text = f"✗ {self._checker.invalid}"
            self.lbl_errors.text  = f"! {self._checker.errors}"

    @mainthread
    def _on_done(self, valid, invalid, errors):
        self._add_log(
            f"[✓] انتهى — Valid:{valid} Invalid:{invalid} Errors:{errors}",
            (0.6, 0.3, 1, 1),
        )
        self.start_btn.disabled = False
        self.stop_btn.disabled  = True

    def _add_log(self, msg, color=(0.8,0.8,0.8,1)):
        lbl = Label(
            text=msg, color=color,
            font_size=dp(11),
            size_hint_y=None, height=dp(22),
            halign="left", valign="middle",
            text_size=(Window.width - dp(24), None),
        )
        self.log_box.add_widget(lbl)
        Clock.schedule_once(
            lambda *a: setattr(self._sv, "scroll_y", 0), 0.05
        )


class SettingsTab(BoxLayout):
    def __init__(self, app, **kw):
        super().__init__(orientation="vertical", padding=dp(12),
                         spacing=dp(10), **kw)
        self.app = app

        self.add_widget(mk_label("⚙  الإعدادات", color=(0.6,0.3,1,1),
                                  size=dp(16), bold=True))

        self.add_widget(mk_label("Discord Webhook (اختياري):"))
        self.wh_inp = mk_input(hint="https://discord.com/api/webhooks/...",
                               text=app.cfg.get("webhook",""))
        self.add_widget(self.wh_inp)

        self.add_widget(mk_label("عدد الثريدات (1-50):"))
        self.th_inp = mk_input(hint="10", text=app.cfg.get("threads","10"))
        self.add_widget(self.th_inp)

        save_btn = mk_btn("💾 حفظ الإعدادات", bg=(0.2,0.5,0.8,1))
        save_btn.bind(on_press=self.save)
        self.add_widget(save_btn)

        self.status = mk_label("", color=(0.2,1,0.4,1))
        self.add_widget(self.status)
        self.add_widget(Label())  # spacer

    def save(self, *a):
        cfg = self.app.cfg
        cfg["webhook"] = self.wh_inp.text.strip()
        t = self.th_inp.text.strip()
        cfg["threads"] = t if t.isdigit() and 1 <= int(t) <= 50 else "10"
        save_config(cfg)
        self.status.text = "✓ تم الحفظ"
        Clock.schedule_once(lambda *a: setattr(self.status, "text", ""), 2)


class ProxyTab(BoxLayout):
    def __init__(self, app, **kw):
        super().__init__(orientation="vertical", padding=dp(12),
                         spacing=dp(8), **kw)
        self.app = app

        self.add_widget(mk_label("🌐  البروكسيات", color=(0.6,0.3,1,1),
                                  size=dp(16), bold=True))
        self.add_widget(mk_label(
            f"الملف: {PROXY_FILE}", color=(0.5,0.5,0.6,1)))

        self.count_lbl = mk_label("", color=(0.2,1,0.4,1))
        self.add_widget(self.count_lbl)

        self.add_widget(mk_label("إضافة بروكسي:"))
        self.proxy_inp = mk_input(
            hint="http://ip:port  أو  socks5://ip:port")
        self.add_widget(self.proxy_inp)

        btn_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        add_btn = mk_btn("+ إضافة", bg=(0.2,0.5,0.3,1))
        clr_btn = mk_btn("🗑 مسح الكل", bg=(0.5,0.2,0.2,1))
        add_btn.bind(on_press=self.add_proxy)
        clr_btn.bind(on_press=self.clear_proxies)
        btn_row.add_widget(add_btn)
        btn_row.add_widget(clr_btn)
        self.add_widget(btn_row)

        # قائمة البروكسيات
        sv = ScrollView(size_hint=(1,1))
        self.list_box = BoxLayout(
            orientation="vertical", spacing=dp(2),
            size_hint_y=None, padding=[dp(4),dp(4)],
        )
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        sv.add_widget(self.list_box)
        self.add_widget(sv)

        self.refresh()

    def refresh(self):
        self.list_box.clear_widgets()
        proxies = load_proxies()
        self.count_lbl.text = f"محملة: {len(proxies)} بروكسي"
        for p in proxies:
            lbl = mk_label(list(p.values())[0], color=(0.7,0.9,1,1))
            self.list_box.add_widget(lbl)

    def add_proxy(self, *a):
        p = self.proxy_inp.text.strip()
        if not p: return
        with open(PROXY_FILE, "a") as f:
            f.write(p + "\n")
        self.proxy_inp.text = ""
        self.refresh()

    def clear_proxies(self, *a):
        if os.path.exists(PROXY_FILE):
            os.remove(PROXY_FILE)
        self.refresh()


# ═══ App ═══
class NitroGenApp(App):
    def build(self):
        self.cfg = load_config()
        self.title = "NitroGen"

        # Bottom nav
        root = BoxLayout(orientation="vertical")
        self.content = BoxLayout()

        nav = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(2),
                        padding=[dp(4), dp(4)])

        self.tabs = {
            "main":     MainTab(self),
            "settings": SettingsTab(self),
            "proxy":    ProxyTab(self),
        }
        self._active = "main"
        self.content.add_widget(self.tabs["main"])

        def nav_btn(text, key, color):
            b = Button(
                text=text,
                background_normal="",
                background_color=(0.12, 0.12, 0.18, 1),
                color=color,
                font_size=dp(12), bold=True,
            )
            b.bind(on_press=lambda *a: self.switch_tab(key))
            return b

        nav.add_widget(nav_btn("🎯 تشغيل",    "main",     (0.2,1,0.5,1)))
        nav.add_widget(nav_btn("⚙ إعدادات", "settings", (0.4,0.7,1,1)))
        nav.add_widget(nav_btn("🌐 بروكسي",  "proxy",    (1,0.6,0.2,1)))

        root.add_widget(self.content)
        root.add_widget(nav)
        return root

    def switch_tab(self, key):
        if key == self._active: return
        self.content.clear_widgets()
        self.content.add_widget(self.tabs[key])
        self._active = key

if __name__ == "__main__":
    NitroGenApp().run()

