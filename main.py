import gi
import json
import os
try:
    import pypandoc
    PANDOC_AVAILABLE = True
except ImportError:
    PANDOC_AVAILABLE = False
    print("UYARI: pypandoc kütüphanesi bulunamadı. Bazı formatlar çalışmayabilir.")

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, Pango, Gdk

# PDF Dışa aktarma kütüphanesi kontrolü
try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
except ImportError:
    canvas = None

class PardocWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.set_title("Pardoc - Yerli Belge Düzenleyici")
        self.set_default_size(1100, 850)
        
        self.toc_list = [] 

        # Ana Kutu
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_content(self.box)

        header = Adw.HeaderBar()
        self.box.append(header)

        # 1. ARAÇ ÇUBUĞU
        self.toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        for m in ["start", "end", "top", "bottom"]: 
            getattr(self.toolbar, f"set_margin_{m}")(10)
        self.box.append(self.toolbar)

        self.add_main_buttons()
        self.toolbar.append(Gtk.Separator())

        # Stil Butonları
        self.add_btn("format-text-bold-symbolic", "bold")
        self.add_btn("format-text-italic-symbolic", "italic")
        self.add_btn("format-text-underline-symbolic", "underline")

        # Stil Seçici
        self.style_combo = Gtk.ComboBoxText()
        self.style_combo.append("normal", "Normal Metin")
        self.style_combo.append("h1", "Başlık 1")
        self.style_combo.append("h2", "Başlık 2")
        self.style_combo.set_active_id("normal")
        self.style_combo.connect("changed", self.on_style_changed)
        self.toolbar.append(self.style_combo)

        self.toolbar.append(Gtk.Separator())

        # Hizalama
        self.add_align_btn("format-justify-left-symbolic", Gtk.Justification.LEFT)
        self.add_align_btn("format-justify-center-symbolic", Gtk.Justification.CENTER)
        self.add_align_btn("format-justify-right-symbolic", Gtk.Justification.RIGHT)

        # 2. EDİTÖR ALANI
        scrolled = Gtk.ScrolledWindow(vexpand=True)
        self.text_view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD)
        self.text_view.set_margin_start(40)
        self.text_view.set_margin_end(40)
        self.text_view.set_margin_top(20)
        
        self.buffer = self.text_view.get_buffer()
        self.setup_tags()
        
        scrolled.set_child(self.text_view)
        self.box.append(scrolled)

        # Ayarları Yükle
        self.load_config()

    def load_config(self):
        """pardoc.json dosyasından ayarları yükler"""
        config_path = "pardoc.json"
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                
                # Font ayarını uygula
                font_desc = Pango.FontDescription(config["settings"]["default_font"])
                self.text_view.set_font_description(font_desc)
                
                # Stilleri JSON'a göre güncelle
                h1_tag = self.buffer.get_tag_table().lookup("h1")
                if h1_tag:
                    h1_tag.set_property("size", config["styles"]["h1"]["font_size"] * Pango.SCALE)
                    
                print("Ayarlar pardoc.json'dan başarıyla yüklendi.")
            except Exception as e:
                print(f"Yapılandırma yükleme hatası: {e}")

    def setup_tags(self):
        self.buffer.create_tag("bold", weight=Pango.Weight.BOLD)
        self.buffer.create_tag("italic", style=Pango.Style.ITALIC)
        self.buffer.create_tag("underline", underline=Pango.Underline.SINGLE)
        self.buffer.create_tag("h1", size=22 * Pango.SCALE, weight=Pango.Weight.BOLD)
        self.buffer.create_tag("h2", size=18 * Pango.SCALE, weight=Pango.Weight.BOLD)

    def add_main_buttons(self):
        open_btn = Gtk.Button(icon_name="document-open-symbolic")
        self.toolbar.append(open_btn)

        save_menu_btn = Gtk.MenuButton(label="Farklı Kaydet")
        save_popover = Gtk.Popover()
        save_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        
        formats = [
            ("Pardoc (.pdoc)", "pdoc"), ("Word (.docx)", "docx"),
            ("LibreOffice (.odt)", "odt"), ("PDF (.pdf)", "pdf"), ("Metin (.txt)", "txt")
        ]
        
        for name, ext in formats:
            btn = Gtk.Button(label=name)
            btn.connect("clicked", self.on_export_requested, ext)
            save_vbox.append(btn)
            
        save_popover.set_child(save_vbox)
        save_menu_btn.set_popover(save_popover)
        self.toolbar.append(save_menu_btn)

    def add_btn(self, icon, tag):
        btn = Gtk.Button(icon_name=icon)
        btn.connect("clicked", self.apply_tag, tag)
        self.toolbar.append(btn)

    def add_align_btn(self, icon, align):
        btn = Gtk.Button(icon_name=icon)
        btn.connect("clicked", lambda x: self.text_view.set_justification(align))
        self.toolbar.append(btn)

    def apply_tag(self, btn, tag_name):
        bounds = self.buffer.get_selection_bounds()
        if bounds:
            start, end = bounds
            # Basit toggle mantığı
            tag = self.buffer.get_tag_table().lookup(tag_name)
            if start.has_tag(tag):
                self.buffer.remove_tag(tag, start, end)
            else:
                self.buffer.apply_tag(tag, start, end)

    def on_style_changed(self, combo):
        style = combo.get_active_id()
        bounds = self.buffer.get_selection_bounds()
        if not bounds: return
        start, end = bounds
        self.buffer.remove_tag_by_name("h1", start, end)
        self.buffer.remove_tag_by_name("h2", start, end)
        if style != "normal":
            self.buffer.apply_tag_by_name(style, start, end)

    def on_export_requested(self, btn, fmt):
        filename = f"belge.{fmt}"
        start, end = self.buffer.get_bounds()
        
        if fmt == "pdoc":
            content = []
            it = self.buffer.get_start_iter()
            while not it.is_end():
                tags = [t.get_property("name") for t in it.get_tags()]
                char = it.get_char()
                if char != '\0':
                    content.append({"c": char, "s": tags})
                it.forward_char()
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(content, f, ensure_ascii=False)
        elif fmt == "pdf":
            self.export_pdf(filename)
        else:
            # Pandoc ile dönüşüm (docx, odt, txt)
            plain_text = self.buffer.get_text(start, end, True)
            try:
                pypandoc.convert_text(plain_text, fmt, format='md', outputfile=filename)
            except Exception as e:
                print(f"Pandoc Hatası: {e}")

        print(f"Kaydedildi: {filename}")

    def export_pdf(self, filename):
        if not canvas:
            print("Reportlab kurulu değil.")
            return
        c = canvas.Canvas(filename, pagesize=A4)
        text = self.buffer.get_text(*self.buffer.get_bounds(), True)
        y = 800
        for line in text.split('\n'):
            c.drawString(50, y, line)
            y -= 20
        c.save()

class PardocApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="org.pardus.pardoc")
    def do_activate(self):
        win = PardocWindow(application=self)
        win.present()

if __name__ == "__main__":
    app = PardocApp()
    app.run(None)
