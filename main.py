import kivy
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.checkbox import CheckBox
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup
# ListView and ListItemButton removed - using Button instead
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.core.window import Window
import threading
import socket
import os
import json
from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.handlers import FTPHandler
from pyftpdlib.servers import FTPServer
from pyftpdlib.filesystems import AbstractedFS
from kivy.graphics import Color, Ellipse, Rectangle, Line, RoundedRectangle
from kivy.utils import get_color_from_hex as hx
import re
import sys
from kivy.uix.anchorlayout import AnchorLayout

kivy.require("2.1.0")

# App themes
LIGHT_THEME = {
    'bg': hx('#f3f4f6'),            # Soft light gray
    'surface': hx('#ffffff'),       # Pure white for cards/panels
    'text': hx('#1a202c'),         # Deep gray/blue for strong contrast
    'muted_text': hx('#64748b'),   # Muted blue-gray for secondary text
    'primary': hx('#2563eb'),      # Vivid blue for primary actions
    'secondary': hx('#7c3aed'),    # Vibrant purple for accents
    'info': hx('#0891b2'),         # Cyan for info
    'success': hx('#16a34a'),      # Green for success
    'warning': hx('#f59e0b'),      # Amber for warnings
    'danger': hx('#dc2626'),       # Red for errors
    'on_dark': hx('#ffffff'),      # Text on dark backgrounds
    'on_light': hx('#1a202c'),     # Text on light backgrounds
    'log_bg': hx('#f9fafb'),       # Slightly off-white for logs
    'log_fg': hx('#334155'),       # Dark blue-gray for log text
    'tab_active': hx('#2563eb'),   # Blue for active tab
    'tab_inactive': hx('#e5e7eb'), # Light gray for inactive tab
}

DARK_THEME = {
    'bg': hx('#0f172a'),           # Deep navy blue
    'surface': hx('#1e293b'),      # Slightly lighter navy for cards/panels
    'text': hx('#f1f5f9'),         # Near white for strong contrast
    'muted_text': hx('#94a3b8'),   # Muted blue-gray for secondary text
    'primary': hx('#60a5fa'),      # Soft blue for primary actions
    'secondary': hx('#a78bfa'),    # Soft purple for accents
    'info': hx('#38bdf8'),         # Bright cyan for info
    'success': hx('#4ade80'),      # Light green for success
    'warning': hx('#fbbf24'),      # Amber for warnings
    'danger': hx('#f87171'),       # Red for errors
    'on_dark': hx('#f1f5f9'),      # Text on dark backgrounds
    'on_light': hx('#0f172a'),     # Text on light backgrounds
    'log_bg': hx('#1e293b'),       # Panel navy for logs
    'log_fg': hx('#f1f5f9'),       # Near white for log text
    'tab_active': hx('#60a5fa'),   # Blue for active tab
    'tab_inactive': hx('#334155'), # Dark blue-gray for inactive tab
}

THEME = LIGHT_THEME

Window.clearcolor = THEME['bg']

class FTPServerUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.padding = dp(10)
        self.spacing = dp(10)
        
        # Server state
        self.server_thread = None
        self.ftp_server = None
        self.server_running = False
        
        # Settings storage
        self.settings = self.load_settings()
        # Theme state and background registry
        self._bg_widgets = []
        self.current_theme_name = self.settings.get('theme', 'light')
        self.set_theme(self.current_theme_name)
        
        # Create main interface
        self.create_header()
        self.create_tabbed_interface()
        self.create_status_bar()
        
        # Update IP address
        self.update_ip_address()
        # Apply theme to all created widgets
        self.apply_theme()

    def create_header(self):
        """Create the header section with IP and server status"""
        header = BoxLayout(orientation="horizontal", size_hint_y=0.15, padding=dp(15))
        self._add_bg(header, 'surface')
        
        # IP Address display
        self.ip_label = Label(
            text="IP Address: Fetching...", 
            font_size="20sp", 
            bold=True,
            size_hint_x=0.5,
            color=THEME['text']
        )
        header.add_widget(self.ip_label)
        
        # Server status indicator
        self.status_label = Label(
            text="● STOPPED", 
            color=THEME['danger'],
            font_size="18sp",
            bold=True,
            size_hint_x=0.3
        )
        header.add_widget(self.status_label)
        
        # Theme toggle button
        btn_text = '🌙 Dark' if self.current_theme_name == 'light' else '☀️ Light'
        self.theme_btn = Button(
            text=btn_text,
            size_hint_x=0.2,
            font_size="14sp",
            bold=True
        )
        self.style_button(self.theme_btn, 'secondary')
        self.theme_btn.bind(on_press=self.toggle_theme)
        header.add_widget(self.theme_btn)
        
        self.add_widget(header)

    def create_tabbed_interface(self):
        """Create tabbed interface for different settings sections"""
        tab_container = BoxLayout(orientation="vertical")
        self._add_bg(tab_container, 'surface')  # Add a solid background behind the tab panel
        self.tab_panel = TabbedPanel(
            size_hint=(1, 0.85),  # Make tab panel take full horizontal width
            pos_hint={'center_x': 0.5},
            tab_pos='top_left',
            tab_width=dp(120),  # Initial width; will be overridden to fill available width
            tab_height=52,
            do_default_tab=False,
            padding=[0, dp(4), 0, 0],
        )
        # Hide the dark separator/strip over the tab bar
        try:
            self.tab_panel.strip_image = ''
        except Exception:
            pass
        # Set tab color styles
        self.tab_panel.tab_border = 0
        self.tab_panel.background_color = THEME['surface']
        self.tab_panel.background_disabled = THEME['surface']
        self.tab_panel.background_tab = THEME['tab_inactive']
        self.tab_panel.background_tab_active = THEME['tab_active']
        self.tab_panel.tab_text_color = THEME['muted_text']
        self.tab_panel.tab_text_color_active = THEME['on_dark' if self.current_theme_name == 'dark' else 'on_light']
        
        # Server Settings Tab
        server_tab = TabbedPanelItem(text="Server Settings", padding=[dp(16), dp(8), dp(16), dp(8)])
        server_tab.add_widget(self.create_server_settings())
        self.tab_panel.add_widget(server_tab)
        
        # User Management Tab
        users_tab = TabbedPanelItem(text="User Management", padding=dp(15))
        users_tab.add_widget(self.create_user_management())
        self.tab_panel.add_widget(users_tab)
        
        # Security Settings Tab
        security_tab = TabbedPanelItem(text="Security & Permissions", padding=dp(15))
        security_tab.add_widget(self.create_security_settings())
        self.tab_panel.add_widget(security_tab)
        
        # Logs Tab
        logs_tab = TabbedPanelItem(text="Server Logs", padding=dp(15))
        logs_tab.add_widget(self.create_logs_view())
        self.tab_panel.add_widget(logs_tab)
        
        tab_container.add_widget(self.tab_panel)
        self.add_widget(tab_container)
        
        # Make tab headers fill the full width uniformly on all platforms
        def _sync_tab_width(*args):
            tabs = [h for h in getattr(self.tab_panel, 'tab_list', []) if h.parent]
            if not tabs:
                return
            self.tab_panel.tab_width = max(1, int(self.tab_panel.width / len(tabs)))
        
        # Recompute when the panel resizes or when scheduled after creation
        self.tab_panel.bind(size=_sync_tab_width)
        Clock.schedule_once(_sync_tab_width, 0)

    def create_server_settings(self):
        """Create server configuration settings"""
        # Scroll container so content doesn't overlap or get cut when window is small
        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        content = BoxLayout(orientation="vertical", padding=[dp(24), dp(8), dp(24), dp(12)], spacing=dp(16), size_hint_y=None)
        content.bind(minimum_height=lambda w, val: setattr(w, 'height', val))
        self._add_bg(content, 'surface')
         
        # Port configuration
        port_layout = BoxLayout(orientation="horizontal", size_hint=(0.7, None), height=dp(56), pos_hint={'center_x': 0.5})
        port_layout.add_widget(Label(text="Port:", size_hint_x=0.3, color=THEME['text']))
        self.port_input = TextInput(
            text=str(self.settings.get('port', 2121)),
            multiline=False,
            size_hint_x=0.7,
            hint_text="e.g., 2121"
        )
        self.style_text_input(self.port_input)
        self._add_input_border(self.port_input, radius=dp(8))
        port_layout.add_widget(self.port_input)
        content.add_widget(port_layout)
        # Live port value label
        self._port_value_label = Label(text=f"Current: {self.port_input.text}", size_hint_y=None, height=dp(20), color=THEME['muted_text'])
        content.add_widget(self._port_value_label)
        self.port_input.bind(text=lambda w, v: setattr(self._port_value_label, 'text', f"Current: {v}"))
         
        # Root directory
        dir_layout = BoxLayout(orientation="horizontal", size_hint=(0.7, None), height=dp(56), pos_hint={'center_x': 0.5})
        dir_layout.add_widget(Label(text="Root Directory:", size_hint_x=0.3, color=THEME['text']))
        self.root_dir_input = TextInput(
            text=self.settings.get('root_dir', "C:\\"),
            hint_text="e.g., C:\\ or /storage/emulated/0",
            multiline=False,
            size_hint_x=0.7
        )
        self.style_text_input(self.root_dir_input)
        self._add_input_border(self.root_dir_input, radius=dp(8))
        dir_layout.add_widget(self.root_dir_input)
        content.add_widget(dir_layout)
        # Live root dir value label
        self._root_value_label = Label(text=f"Current: {self.root_dir_input.text}", size_hint_y=None, height=dp(20), color=THEME['muted_text'])
        content.add_widget(self._root_value_label)
        self.root_dir_input.bind(text=lambda w, v: setattr(self._root_value_label, 'text', f"Current: {v}"))
 
        # Windows Quick Access
        win_label = Label(text="Windows Quick Access:", size_hint=(1, None), height=dp(20), color=THEME['muted_text'], halign='center', valign='middle')
        win_label.bind(size=win_label.setter('text_size'))
        content.add_widget(win_label)
        win_row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(48), spacing=dp(8))
        
        desktop_path = self._first_existing([
            os.path.join(os.path.expanduser('~'), 'OneDrive', 'Desktop'),
            os.path.join(os.path.expanduser('~'), 'Desktop'),
        ])
        documents_path = self._first_existing([
            os.path.join(os.path.expanduser('~'), 'OneDrive', 'Documents'),
            os.path.join(os.path.expanduser('~'), 'Documents'),
        ])
        for lbl, p in [("\U0001F4C1 C:", "C:\\"), ("\U0001F5A5\uFE0F Desktop", desktop_path), ("\U0001F4C4 Documents", documents_path)]:
            btn = Button(text=lbl, size_hint_x=1, font_size="12sp", disabled=False)
            self.style_button(btn, 'secondary')
            btn.bind(on_release=lambda x, path=p: self._set_root_dir(path))
            win_row.add_widget(btn)
        win_row.opacity = 1.0
        content.add_widget(win_row)

        # Android Quick Access
        and_label = Label(text="Android Quick Access:", size_hint=(1, None), height=dp(20), color=THEME['muted_text'], halign='center', valign='middle')
        and_label.bind(size=and_label.setter('text_size'))
        content.add_widget(and_label)
        and_row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(48), spacing=dp(8))
        android_pairs = [
            ("\U0001F4F1 Internal", "/storage/emulated/0"),
            ("\u2B07\uFE0F Download", "/storage/emulated/0/Download"),
            ("\U0001F5BC\uFE0F Pictures", "/storage/emulated/0/Pictures"),
            ("\U0001F4F7 DCIM", "/storage/emulated/0/DCIM"),
        ]
        for lbl, p in android_pairs:
            btn = Button(text=lbl, size_hint_x=1, font_size="12sp", disabled=False)
            self.style_button(btn, 'secondary')
            btn.bind(on_release=lambda x, path=p: self._set_root_dir(path))
            and_row.add_widget(btn)
        and_row.opacity = 1.0
        content.add_widget(and_row)
        
        # Max connections
        conn_layout = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48))
        conn_layout.add_widget(Label(text="Max Connections:", size_hint_x=0.3, color=THEME['text']))
        self.max_conn_input = TextInput(
            text=str(self.settings.get('max_connections', 5)),
            multiline=False,
            size_hint_x=0.7
        )
        self.style_text_input(self.max_conn_input)
        conn_layout.add_widget(self.max_conn_input)
        content.add_widget(conn_layout)
 
        # Timeout
        timeout_layout = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48))
        timeout_layout.add_widget(Label(text="Timeout (seconds):", size_hint_x=0.3, color=THEME['text']))
        self.timeout_input = TextInput(
            text=str(self.settings.get('timeout', 300)),
            multiline=False,
            size_hint_x=0.7
        )
        self.style_text_input(self.timeout_input)
        timeout_layout.add_widget(self.timeout_input)
        content.add_widget(timeout_layout)
 
        anon_layout = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36))
        anon_layout.add_widget(Label(text="Allow Anonymous:", size_hint_x=0.3, color=THEME['text']))
        self.allow_anonymous = CheckBox(active=self.settings.get('allow_anonymous', True), size_hint_x=0.7)
        anon_layout.add_widget(self.allow_anonymous)
        content.add_widget(anon_layout)
 
        if self.settings.get('allow_full_access_warning', True):
            warning_layout = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(28), spacing=dp(8))
            warning_layout.add_widget(Label(
                text="WARNING: Full system access enabled! Use with caution.",
                color=THEME['warning'],
                size_hint_x=0.9,
                bold=True
            ))
            content.add_widget(warning_layout)
         
        # Server control buttons (larger)
        btn_layout = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(90), spacing=dp(16), padding=[0, dp(4), 0, 0])
         
        self.start_btn = Button(
            text="▶ START SERVER",
            font_size="20sp",
            bold=True,
            size_hint_x=0.5,
            size_hint_y=None,
            height=dp(56)
        )
        self.style_button(self.start_btn, 'success')
        self.start_btn.bind(on_press=self.start_server)
        btn_layout.add_widget(self.start_btn)
         
        self.stop_btn = Button(
            text="⏹ STOP SERVER",
            font_size="20sp",
            bold=True,
            disabled=True,
            size_hint_x=0.5,
            size_hint_y=None,
            height=dp(56)
        )
        self.style_button(self.stop_btn, 'danger')
        self.stop_btn.bind(on_press=self.stop_server)
        btn_layout.add_widget(self.stop_btn)
         
        content.add_widget(btn_layout)
        scroll.add_widget(content)
        return scroll

    def create_user_management(self):
        """Create user management interface"""
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        self._add_bg(layout, 'surface')
        
        # User list
        layout.add_widget(Label(text="Current Users:", size_hint_y=0.1, color=THEME['text']))
        
        self.user_list = GridLayout(cols=1, spacing=dp(5), size_hint_y=0.4)
        self.refresh_user_list()
        layout.add_widget(self.user_list)
        
        # Add user section inside a full-width card container
        card_container = BoxLayout(orientation="vertical", size_hint=(1, None), padding=dp(12), spacing=dp(10))
        card_container.bind(minimum_height=lambda w, val: setattr(w, 'height', val))
        self._add_card(card_container, 'surface', radius=dp(10))
        add_user_layout = BoxLayout(orientation="vertical", size_hint=(1, None), spacing=dp(10))
        add_user_layout.bind(minimum_height=lambda w, val: setattr(w, 'height', val))
        title = Label(text="Add New User:", size_hint_y=None, height=dp(24), color=THEME['text'], bold=True)
        add_user_layout.add_widget(title)
         
        # Username
        username_layout = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(70))
        username_label = Label(text="Username:", size_hint_x=0.35, color=THEME['text'], halign='right', valign='middle')
        username_label.bind(size=lambda l, *_: setattr(l, 'text_size', l.size))
        username_layout.add_widget(username_label)
        username_right = BoxLayout(orientation='vertical', size_hint_x=0.65, size_hint_y=None)
        username_right.bind(minimum_height=lambda w, val: setattr(w, 'height', val))
        self.new_username = TextInput(multiline=False, size_hint_y=None, height=dp(44), font_size="16sp", halign='left', hint_text="3-20 chars. Letters, numbers, _ . - (start with a letter)")
        self.new_username._touched = False
        self.style_text_input(self.new_username)
        self._add_input_border(self.new_username, radius=dp(8))
        username_right.add_widget(self.new_username)
        # Username hint/error directly under input, left-aligned
        self.username_msg = Label(text="3-20 chars. Letters, numbers, _ . - (start with a letter)", size_hint_y=None, height=dp(18), halign='left', valign='middle')
        self.username_msg.bind(size=lambda l, *_: setattr(l, 'text_size', l.size))
        self.username_msg._is_hint = True
        self.username_msg.color = THEME['muted_text']
        username_right.add_widget(self.username_msg)
        username_layout.add_widget(username_right)
        add_user_layout.add_widget(username_layout)
         
        # Password
        password_layout = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(70))
        password_label = Label(text="Password:", size_hint_x=0.35, color=THEME['text'], halign='right', valign='middle')
        password_label.bind(size=lambda l, *_: setattr(l, 'text_size', l.size))
        password_layout.add_widget(password_label)
        password_right = BoxLayout(orientation='vertical', size_hint_x=0.65, size_hint_y=None)
        password_right.bind(minimum_height=lambda w, val: setattr(w, 'height', val))
        self.new_password = TextInput(multiline=False, password=True, size_hint_y=None, height=dp(44), font_size="16sp", halign='left', hint_text="Min 6 chars with letters and numbers")
        self.new_password._touched = False
        self.style_text_input(self.new_password)
        self._add_input_border(self.new_password, radius=dp(8))
        password_right.add_widget(self.new_password)
        # Password hint/error under input
        self.password_msg = Label(text="Min 6 chars with letters and numbers", size_hint_y=None, height=dp(18), halign='left', valign='middle')
        self.password_msg.bind(size=lambda l, *_: setattr(l, 'text_size', l.size))
        self.password_msg._is_hint = True
        self.password_msg.color = THEME['muted_text']
        password_right.add_widget(self.password_msg)
        password_layout.add_widget(password_right)
        add_user_layout.add_widget(password_layout)
         
        # Add user button
        self.add_user_btn = Button(
            text="➕ ADD USER",
            font_size="14sp",
            bold=True,
            size_hint_y=None,
            height=dp(44)
        )
        self.style_button(self.add_user_btn, 'primary')
        self.add_user_btn.disabled = True
        self.add_user_btn.bind(disabled=lambda b, v: self.style_button(b, getattr(b, '_variant', 'primary')))
        self.add_user_btn.bind(on_press=self.add_user)
        add_user_layout.add_widget(self.add_user_btn)
         
        # Live validation bindings
        self.new_username.bind(text=lambda *_: self.update_auth_validation(show_errors=False))
        self.new_password.bind(text=lambda *_: self.update_auth_validation(show_errors=False))
         
        # mount form inside card, then add to page layout (ensure card computes its min height)
        card_container.add_widget(add_user_layout)
        card_container.height = card_container.minimum_height
        layout.add_widget(card_container)
        
        return layout

    def create_security_settings(self):
        """Create security and permission settings"""
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        self._add_bg(layout, 'surface')
        
        # Permission presets
        layout.add_widget(Label(text="Permission Presets:", size_hint_y=0.1, color=THEME['text']))
        
        preset_layout = BoxLayout(orientation="horizontal", size_hint_y=0.15, spacing=dp(10))
        
        read_only_btn = Button(
            text="Read Only",
            size_hint_x=0.33,
            font_size="12sp"
        )
        self.style_button(read_only_btn, 'muted')
        read_only_btn.bind(on_press=lambda x: self.set_permissions("elr"))
        preset_layout.add_widget(read_only_btn)
        
        read_write_btn = Button(
            text="Read & Write",
            size_hint_x=0.33,
            font_size="12sp"
        )
        self.style_button(read_write_btn, 'primary')
        read_write_btn.bind(on_press=lambda x: self.set_permissions("elradfmw"))
        preset_layout.add_widget(read_write_btn)
        
        custom_btn = Button(
            text="Custom",
            size_hint_x=0.33,
            font_size="12sp"
        )
        self.style_button(custom_btn, 'info')
        custom_btn.bind(on_press=self.show_custom_permissions)
        preset_layout.add_widget(custom_btn)
        
        layout.add_widget(preset_layout)
        
        # Current permissions display
        layout.add_widget(Label(text="Current Permissions:", size_hint_y=0.1, color=THEME['text']))
        
        # Create permissions display with colored background
        perm_container = BoxLayout(size_hint_y=0.1)
        self._add_bg(perm_container, 'bg')
         
        self.permissions_label = Label(
            text="elr (Read Only)",
            size_hint_y=1,
            color=THEME['text']
        )
        perm_container.add_widget(self.permissions_label)
        layout.add_widget(perm_container)
        
        # Security options
        layout.add_widget(Label(text="Security Options:", size_hint_y=0.1, color=THEME['text']))
        
        # TLS/SSL
        tls_layout = BoxLayout(orientation="horizontal", size_hint_y=0.1)
        tls_layout.add_widget(Label(text="Enable TLS/SSL:", size_hint_x=0.5, color=THEME['text']))
        self.enable_tls = CheckBox(active=self.settings.get('enable_tls', False), size_hint_x=0.5)
        tls_layout.add_widget(self.enable_tls)
        layout.add_widget(tls_layout)
        
        # Rate limiting
        rate_layout = BoxLayout(orientation="horizontal", size_hint_y=0.1)
        rate_layout.add_widget(Label(text="Rate Limit (KB/s):", size_hint_x=0.5, color=THEME['text']))
        self.rate_limit = TextInput(text=str(self.settings.get('rate_limit', 0)), multiline=False, size_hint_x=0.5)
        self.style_text_input(self.rate_limit)
        rate_layout.add_widget(self.rate_limit)
        layout.add_widget(rate_layout)
        
        # IP restrictions
        ip_layout = BoxLayout(orientation="horizontal", size_hint_y=0.1)
        ip_layout.add_widget(Label(text="Allowed IPs:", size_hint_x=0.5, color=THEME['text']))
        self.allowed_ips = TextInput(text=self.settings.get('allowed_ips', '*'), multiline=False, size_hint_x=0.5)
        self.style_text_input(self.allowed_ips)
        ip_layout.add_widget(self.allowed_ips)
        layout.add_widget(ip_layout)
        
        return layout

    def create_logs_view(self):
        """Create server logs view"""
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        self._add_bg(layout, 'surface')
        
        # Log controls
        controls = BoxLayout(orientation="horizontal", size_hint_y=0.1, spacing=dp(10))
        
        clear_btn = Button(
            text="🗑️ CLEAR",
            font_size="12sp",
            bold=True
        )
        self.style_button(clear_btn, 'warning')
        clear_btn.bind(on_press=self.clear_logs)
        controls.add_widget(clear_btn)
        
        export_btn = Button(
            text="📤 EXPORT",
            font_size="12sp",
            bold=True
        )
        self.style_button(export_btn, 'primary')
        export_btn.bind(on_press=self.export_logs)
        controls.add_widget(export_btn)
        
        refresh_btn = Button(
            text="🔄 REFRESH",
            font_size="12sp",
            bold=True
        )
        self.style_button(refresh_btn, 'success')
        refresh_btn.bind(on_press=self.refresh_logs)
        controls.add_widget(refresh_btn)
        
        layout.add_widget(controls)
        
        # Log display
        self.log_display = TextInput(
            text="Server Logs:\n",
            readonly=True,
            background_color=THEME['log_bg'],
            foreground_color=THEME['log_fg'],
            font_size="12sp"
        )
        
        log_scroll = ScrollView(size_hint_y=0.9)
        log_scroll.add_widget(self.log_display)
        layout.add_widget(log_scroll)
        
        return layout

    def create_status_bar(self):
        """Create status bar at the bottom"""
        status_bar = BoxLayout(orientation="horizontal", size_hint_y=0.1)
        self._add_bg(status_bar, 'surface')
        
        # Connection count
        self.connection_label = Label(
            text="Connections: 0",
            size_hint_x=0.3,
            color=THEME['muted_text']
        )
        status_bar.add_widget(self.connection_label)
        
        # Transfer status
        self.transfer_label = Label(
            text="No active transfers",
            size_hint_x=0.4,
            color=THEME['muted_text']
        )
        status_bar.add_widget(self.transfer_label)
        
        # Settings save button
        save_btn = Button(
            text="💾 SAVE",
            font_size="14sp",
            bold=True
        )
        self.style_button(save_btn, 'primary')
        save_btn.bind(on_press=self.save_settings)
        status_bar.add_widget(save_btn)
        
        self.add_widget(status_bar)

    def update_ip_address(self):
        """Fetch and display local IP address"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip_address = s.getsockname()[0]
            s.close()
        except Exception:
            ip_address = "Unable to get IP"
        
        self.ip_label.text = f"IP Address: {ip_address}"

    def refresh_user_list(self):
        """Refresh the user list display"""
        self.user_list.clear_widgets()
        users = self.settings.get('users', {})
        
        for username in users:
            user_btn = Button(
                text=f"{username} ({users[username]['permissions']})",
                size_hint_y=None,
                height=dp(40),
                font_size="12sp"
            )
            self.style_button(user_btn, 'muted')
            user_btn.bind(on_press=lambda btn, u=username: self.remove_user(u))
            self.user_list.add_widget(user_btn)

    def add_user(self, instance):
        """Add a new user"""
        username = self.new_username.text.strip()
        password = self.new_password.text.strip()
        
        # Validate before adding
        u_ok, u_msg = self.validate_username(username) if username else (False, "Username is required")
        p_ok, p_msg = self.validate_password(password) if password else (False, "Password is required")
        if username in self.settings.get('users', {}):
            u_ok = False
            u_msg = "Username already exists"
        if not u_ok or not p_ok:
            self.set_input_state(self.new_username, self.username_msg, u_ok, u_msg or "3-20 chars. Letters, numbers, _ . - (start with a letter)")
            self.set_input_state(self.new_password, self.password_msg, p_ok, p_msg or "Min 6 chars with letters and numbers")
            self.add_user_btn.disabled = True
            self.log_message("Please fix username/password errors before adding.")
            return
        
        if username in self.settings.get('users', {}):
            self.log_message(f"User {username} already exists!")
            self.set_input_state(self.new_username, self.username_msg, False, "Username already exists")
            return
        
        # Initialize users dict if it doesn't exist
        if 'users' not in self.settings:
            self.settings['users'] = {}
        
        self.settings['users'][username] = {
            'password': password,
            'permissions': 'elradfmw',  # Full access by default
            'home_dir': '.'
        }
        
        self.new_username.text = ""
        self.new_password.text = ""
        self.refresh_user_list()
        self.log_message(f"User {username} added successfully!")
        self.save_settings_to_file()
        # Reset validation hints
        self.set_input_state(self.new_username, self.username_msg, True, "3-20 chars. Letters, numbers, _ . - (start with a letter)")
        self.set_input_state(self.new_password, self.password_msg, True, "Min 6 chars with letters and numbers")
        self.add_user_btn.disabled = True

    def remove_user(self, username):
        """Remove a user"""
        if username in self.settings.get('users', {}):
            del self.settings['users'][username]
            self.refresh_user_list()
            self.log_message(f"User {username} removed!")
        self.save_settings_to_file()

    def set_permissions(self, permissions):
        """Set permissions for all users"""
        self.settings['default_permissions'] = permissions
        self.permissions_label.text = f"{permissions} ({self.get_permission_description(permissions)})"
        self.log_message(f"Permissions set to: {permissions}")

    def get_permission_description(self, permissions):
        """Get human-readable permission description"""
        perm_map = {
            'e': 'Execute',
            'l': 'List',
            'r': 'Read',
            'a': 'Append',
            'd': 'Delete',
            'f': 'Create',
            'm': 'Modify',
            'w': 'Write'
        }
        
        desc = []
        for perm in permissions:
            if perm in perm_map:
                desc.append(perm_map[perm])
        
        return ", ".join(desc)

    def show_custom_permissions(self, instance):
        """Show custom permissions popup"""
        content = BoxLayout(orientation="vertical", padding=dp(20))
        self._add_bg(content, 'surface')
        content.add_widget(Label(text="Select Custom Permissions:", color=THEME['text']))
        
        # Permission checkboxes
        permissions = ['e', 'l', 'r', 'a', 'd', 'f', 'm', 'w']
        perm_labels = ['Execute', 'List', 'Read', 'Append', 'Delete', 'Create', 'Modify', 'Write']
        
        perm_layout = GridLayout(cols=2, spacing=dp(10))
        perm_checkboxes = {}
        
        for i, perm in enumerate(permissions):
            cb = CheckBox(active=perm in self.settings.get('default_permissions', 'elr'))
            perm_checkboxes[perm] = cb
            perm_layout.add_widget(Label(text=perm_labels[i], color=THEME['text']))
            perm_layout.add_widget(cb)
        
        content.add_widget(perm_layout)
        
        # Apply button
        apply_btn = Button(text="Apply", size_hint_y=0.2)
        self.style_button(apply_btn, 'primary')
        apply_btn.bind(on_press=lambda x: self.apply_custom_permissions(perm_checkboxes, popup))
        content.add_widget(apply_btn)
        
        popup = Popup(
            title="Custom Permissions",
            content=content,
            size_hint=(0.8, 0.8)
        )
        popup.open()

    def apply_custom_permissions(self, checkboxes, popup):
        """Apply custom permissions from checkboxes"""
        permissions = ""
        for perm, cb in checkboxes.items():
            if cb.active:
                permissions += perm
        
        if permissions:
            self.set_permissions(permissions)
            popup.dismiss()
        else:
            self.log_message("Please select at least one permission!")

    def start_server(self, instance):
        """Start the FTP server"""
        try:
            port = int(self.port_input.text)
            current_root = None
            if hasattr(self, 'root_dir_input'):
                current_root = self.root_dir_input.text
            elif hasattr(self, 'root_dir'):
                current_root = self.root_dir.text
            max_connections = int(self.max_conn_input.text)
            timeout = int(self.timeout_input.text)
            
            print(f"Starting FTP Server on port {port}...")  # Console output
            self.log_message("Starting FTP Server...")
            
            # Update UI to show starting status
            self.status_label.text = "● STARTING..."
            self.status_label.color = THEME['warning']  # Yellow color
            self.start_btn.disabled = True  # Disable button while starting
            
            # Set up authorizer
            authorizer = DummyAuthorizer()
            
            # Add configured users
            users = self.settings.get('users', {})
            for username, user_data in users.items():
                authorizer.add_user(
                    username,
                    user_data['password'],
                    user_data.get('home_dir', current_root),
                    perm=user_data.get('permissions', self.settings.get('default_permissions', 'elr'))
                )
                self.log_message(f"User {username} configured")
            
            # Add anonymous access if enabled
            if self.allow_anonymous.active:
                anon_perms = self.settings.get('default_permissions', 'elr')
                authorizer.add_anonymous(current_root, perm=anon_perms)
                self.log_message("Anonymous access enabled")
            
            # Create handler
            handler = FTPHandler
            handler.authorizer = authorizer
            
            # Create server
            self.ftp_server = FTPServer(("0.0.0.0", port), handler)
            self.ftp_server.max_cons = max_connections  # Set max connections
            
            # Start server in thread
            self.server_thread = threading.Thread(target=self.ftp_server.serve_forever)
            self.server_thread.daemon = True
            self.server_thread.start()
            
            # Wait a moment to ensure server starts, then update UI
            def update_ui_after_start(dt):
                if self.server_thread and self.server_thread.is_alive():
                    self.server_running = True
                    self.start_btn.disabled = True
                    self.stop_btn.disabled = False
                    self.status_label.text = "● RUNNING"
                    self._apply_status_label_color()
                    
                    ip = self.ip_label.text.split(': ')[1]
                    self.log_message(f"Server started at ftp://{ip}:{port}")
                    print(f"✅ FTP Server successfully started at ftp://{ip}:{port}")
                else:
                    self.log_message("Failed to start server thread")
                    print("❌ Failed to start server thread")
            
            # Schedule UI update after 0.5 seconds
            Clock.schedule_once(update_ui_after_start, 0.5)
            
        except Exception as e:
            error_msg = f"Error starting server: {str(e)}"
            self.log_message(error_msg)
            print(f"❌ {error_msg}")
            
            # Reset UI on error
            self.status_label.text = "● ERROR"
            self._apply_status_label_color()
            self.start_btn.disabled = False
            self.stop_btn.disabled = True

    def stop_server(self, instance):
        """Stop the FTP server"""
        if self.ftp_server:
            self.ftp_server.close_all()
            self.log_message("Server stopped")
            print("🛑 FTP Server stopped")
        
        self.server_running = False
        self.start_btn.disabled = False
        self.stop_btn.disabled = True
        self.status_label.text = "● STOPPED"
        self._apply_status_label_color()

    def log_message(self, message):
        """Add message to log display"""
        def update_log(dt):
            if hasattr(self, 'log_display') and self.log_display:
                self.log_display.text += f"[{Clock.get_time():.1f}s] {message}\n"
            else:
                print(f"LOG: {message}")  # Fallback to console
        Clock.schedule_once(update_log)

    def clear_logs(self, instance):
        """Clear the log display"""
        self.log_display.text = "Server Logs:\n"

    def export_logs(self, instance):
        """Export logs to file"""
        try:
            with open("ftp_server_logs.txt", "w") as f:
                f.write(self.log_display.text)
            self.log_message("Logs exported to ftp_server_logs.txt")
        except Exception as e:
            self.log_message(f"Error exporting logs: {str(e)}")

    def refresh_logs(self, instance):
        """Refresh the log display"""
        # This could be enhanced to read from actual log files
        pass

    def save_settings(self, instance):
        """Save current settings"""
        try:
            current_root = None
            if hasattr(self, 'root_dir_input'):
                current_root = self.root_dir_input.text
            elif hasattr(self, 'root_dir'):
                current_root = self.root_dir.text
            # Update settings from UI
            self.settings.update({
                'port': int(self.port_input.text),
                'root_dir': current_root,
                'max_connections': int(self.max_conn_input.text),
                'timeout': int(self.timeout_input.text),
                'allow_anonymous': self.allow_anonymous.active,
                'enable_tls': self.enable_tls.active,
                'rate_limit': int(self.rate_limit.text) if self.rate_limit.text.isdigit() else 0,
                'allowed_ips': self.allowed_ips.text,
                'theme': self.current_theme_name
            })
            
            self.save_settings_to_file()
            self.log_message("Settings saved successfully!")
        except Exception as e:
            self.log_message(f"Error saving settings: {str(e)}")

    def load_settings(self):
        """Load settings from file"""
        default_settings = {
            'port': 2121,
            'root_dir': 'C:\\',  # Changed to C: drive root for complete access
            'max_connections': 10,
            'timeout': 300,
            'allow_anonymous': True,
            'enable_tls': False,
            'rate_limit': 0,
            'allowed_ips': '*',
            'default_permissions': 'elr',
            'users': {},
            'theme': 'light'
        }
        
        try:
            if os.path.exists('ftp_settings.json'):
                with open('ftp_settings.json', 'r') as f:
                    loaded = json.load(f)
                    default_settings.update(loaded)
        except Exception as e:
            print(f"Error loading settings: {e}")
        
        return default_settings

    # Theming helpers
    def _add_bg(self, widget, role='surface'):
        # role refers to a key in THEME, e.g., 'surface', 'bg'
        with widget.canvas.before:
            color_instr = Color(*THEME[role])
            rect = Rectangle(pos=widget.pos, size=widget.size)
        widget._bg_widgets = []
        widget._bg_color_instr = color_instr
        widget._bg_role = role
        # Track with role so we can re-apply on theme changes
        self._bg_widgets.append((widget, role))
        widget.bind(pos=lambda w, *_: self._update_rect(rect, w),
                    size=lambda w, *_: self._update_rect(rect, w))
        return rect
 
    def _update_rect(self, rect, widget):
        rect.pos = widget.pos
        rect.size = widget.size

    def _update_bg(self, widget, role='surface'):
        """Update a widget's background color instruction to the current theme color for the given role."""
        if hasattr(widget, '_bg_color_instr'):
            widget._bg_color_instr.rgba = THEME.get(role, THEME['surface'])

    def apply_theme(self):
        """Apply the current theme to all registered widgets and tab content"""
        # Update all widgets in the background registry (support both tuple and plain widget entries)
        for item in getattr(self, '_bg_widgets', []):
            if isinstance(item, (list, tuple)) and len(item) == 2:
                widget, color_key = item
            else:
                widget, color_key = item, 'surface'
            if hasattr(widget, 'canvas'):
                self._update_bg(widget, color_key)
        # Update all tab content recursively
        if hasattr(self, 'tab_panel'):
            for tab in self.tab_panel.tab_list:
                if hasattr(tab, 'content') and tab.content:
                    self._apply_theme_recursive(tab.content)
        # Update tab bar colors
        if hasattr(self, 'tab_panel'):
            self.tab_panel.background_color = THEME['surface']
            self.tab_panel.background_disabled = THEME['surface']
            self.tab_panel.background_tab = THEME['tab_inactive']
            self.tab_panel.background_tab_active = THEME['tab_active']
            self.tab_panel.tab_text_color = THEME['muted_text']
            self.tab_panel.tab_text_color_active = THEME['on_dark' if self.current_theme_name == 'dark' else 'on_light']
        # Update any card widgets tracked
        for w in getattr(self, '_cards', []):
            if hasattr(w, '_card_bg_color'):
                w._card_bg_color.rgba = THEME['surface']
            if hasattr(w, '_card_border_color'):
                base = THEME['secondary']
                w._card_border_color.rgba = (base[0], base[1], base[2], 0.25)

    def _apply_theme_recursive(self, widget):
        # Recursively apply theme to all children
        if hasattr(widget, 'children'):
            for child in widget.children:
                self._apply_theme_recursive(child)
        # Update label, button, textinput, etc.
        if isinstance(widget, Label):
            widget.color = THEME['text'] if not hasattr(widget, '_is_hint') else THEME['muted_text']
        elif isinstance(widget, Button):
            self.style_button(widget, getattr(widget, '_variant', 'primary'))
        elif isinstance(widget, TextInput):
            if widget is getattr(self, 'log_display', None):
                widget.background_color = THEME['log_bg']
                widget.foreground_color = THEME['log_fg']
                widget.cursor_color = THEME['primary']
            else:
                self.style_text_input(widget)
        elif isinstance(widget, CheckBox):
            pass  # Optionally style CheckBox
        # Add more widget types as needed

    def style_button(self, btn, variant='primary'):
        """Style a button according to the current theme and variant"""
        colors = {
            'primary': (THEME['primary'], THEME['on_dark']),
            'secondary': (THEME['secondary'], THEME['on_dark']),
            'success': (THEME['success'], THEME['on_dark']),
            'danger': (THEME['danger'], THEME['on_dark']),
            'warning': (THEME['warning'], THEME['on_dark']),
            'info': (THEME['info'], THEME['on_dark']),
            'muted': (THEME['muted_text'], THEME['on_dark']),
        }
        bg, fg = colors.get(variant, (THEME['primary'], THEME['on_dark']))
        btn.background_color = bg
        btn.color = fg
        btn._variant = variant
        btn.background_normal = ''
        btn.background_down = ''
        btn.border = (0, 0, 0, 0)
        btn.font_name = 'Roboto'
        btn.bold = True
        btn.font_size = btn.font_size if hasattr(btn, 'font_size') else '14sp'

    def style_text_input(self, ti):
        ti.background_normal = ''
        ti.background_active = ''
        ti.background_color = THEME['surface']
        ti.foreground_color = THEME['text']
        ti.cursor_color = THEME['primary']
        ti.hint_text_color = THEME['muted_text']
        ti.padding = [dp(10), dp(8), dp(10), dp(8)]
        ti.font_size = ti.font_size if hasattr(ti, 'font_size') else '15sp'
        ti.font_name = 'Roboto'

    # Input border helpers
    def _add_input_border(self, ti: TextInput, radius=0):
        with ti.canvas.after:
            color = Color(*THEME['secondary'])
            if radius and radius > 0:
                line = Line(rounded_rectangle=(ti.x, ti.y, ti.width, ti.height, radius), width=dp(1.2))
            else:
                line = Line(rectangle=(ti.x, ti.y, ti.width, ti.height), width=dp(1.2))
        ti._border_color = color
        ti._border_line = line
        ti.bind(pos=lambda w, *_: self._update_input_border_geometry(w),
                size=lambda w, *_: self._update_input_border_geometry(w),
                focus=lambda w, val: self._on_input_focus(w, val))
        self._update_input_border_style(ti)

    def _update_input_border_geometry(self, ti: TextInput):
        if hasattr(ti, '_border_line'):
            if hasattr(ti._border_line, 'rounded_rectangle') and ti._border_line.rounded_rectangle:
                x, y, w, h, r = ti._border_line.rounded_rectangle
                ti._border_line.rounded_rectangle = (ti.x, ti.y, ti.width, ti.height, r)
            else:
                ti._border_line.rectangle = (ti.x, ti.y, ti.width, ti.height)

    def _on_input_focus(self, ti: TextInput, value: bool):
        # Mark as touched on focus; on blur, validate and show errors
        if value:
            setattr(ti, '_touched', True)
        else:
            # On blur, show errors if any
            try:
                self.update_auth_validation(show_errors=True)
            except Exception:
                pass
        # Re-style on focus change
        self.style_text_input(ti)

    def _update_input_border_style(self, ti: TextInput):
        # Color priority: invalid -> primary on focus -> secondary default
        if getattr(ti, '_invalid', False):
            rgba = (*THEME['danger'][:3], 1)
            width = dp(1.6)
        elif getattr(ti, 'focus', False):
            rgba = (*THEME['primary'][:3], 1)
            width = dp(1.6)
        else:
            base = THEME['secondary']
            rgba = (base[0], base[1], base[2], 0.8)
            width = dp(1.2)
        if hasattr(ti, '_border_color'):
            ti._border_color.rgba = rgba
        if hasattr(ti, '_border_line'):
            ti._border_line.width = width

    # Card helper
    def _add_card(self, widget, role='surface', radius=dp(10)):
        with widget.canvas.before:
            bg_color = Color(*THEME[role])
            if radius and radius > 0:
                bg_rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
            else:
                bg_rect = Rectangle(pos=widget.pos, size=widget.size)
            border_color = Color(*(THEME['secondary'][0], THEME['secondary'][1], THEME['secondary'][2], 0.25))
            if radius and radius > 0:
                border = Line(rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, radius), width=dp(1))
            else:
                border = Line(rectangle=(widget.x, widget.y, widget.width, widget.height), width=dp(1))
        widget._card_bg_color = bg_color
        widget._card_bg_rect = bg_rect
        widget._card_border_color = border_color
        widget._card_border_line = border
        widget.bind(pos=lambda w, *_: self._update_card_geometry(w), size=lambda w, *_: self._update_card_geometry(w))
        # Track cards for theme refreshes
        if not hasattr(self, '_cards'):
            self._cards = []
        self._cards.append(widget)
        return bg_rect

    def _update_card_geometry(self, w):
        if hasattr(w, '_card_bg_rect'):
            w._card_bg_rect.pos = w.pos
            w._card_bg_rect.size = w.size
        if hasattr(w, '_card_border_line'):
            if hasattr(w._card_border_line, 'rounded_rectangle') and w._card_border_line.rounded_rectangle:
                x, y, wd, ht, r = w._card_border_line.rounded_rectangle
                w._card_border_line.rounded_rectangle = (w.x, w.y, w.width, w.height, r)
            else:
                w._card_border_line.rectangle = (w.x, w.y, w.width, w.height)

    # Validation helpers
    def validate_username(self, username: str):
        if not username:
            return False, "Username is required"
        if not re.match(r'^[A-Za-z][A-Za-z0-9_.-]{2,19}$', username):
            return False, "3-20 chars. Start with letter; allowed: 0-9 _ . -"
        return True, ""

    def validate_password(self, password: str):
        if not password:
            return False, "Password is required"
        if len(password) < 6:
            return False, "Min 6 characters"
        if not re.search(r'[A-Za-z]', password) or not re.search(r'[0-9]', password):
            return False, "Use letters and numbers"
        return True, ""

    def set_input_state(self, ti: TextInput, msg_label: Label, is_valid: bool, message: str):
        ti._invalid = not is_valid
        # Update input style
        self.style_text_input(ti)
        # Update label style/message
        msg_label.text = message if message else msg_label.text
        if is_valid:
            msg_label._is_error = False
            msg_label._is_hint = True
            msg_label.color = THEME['muted_text']
        else:
            msg_label._is_error = True
            msg_label._is_hint = False
            msg_label.color = THEME['danger']

    def update_auth_validation(self, show_errors: bool = False):
        username = self.new_username.text.strip()
        password = self.new_password.text.strip()

        # Compute validity regardless of visuals (button state uses real validity)
        u_valid, u_msg = self.validate_username(username) if username else (False, "Username is required")
        p_valid, p_msg = self.validate_password(password) if password else (False, "Password is required")
        if username in self.settings.get('users', {}):
            u_valid = False
            u_msg = "Username already exists"

        # Visuals: show hint until touched+blurred or if explicitly asked to show errors
        u_show_error = (show_errors or not self.new_username.focus) and getattr(self.new_username, '_touched', False) and not u_valid
        p_show_error = (show_errors or not self.new_password.focus) and getattr(self.new_password, '_touched', False) and not p_valid

        # Username visuals
        if not username and not show_errors:
            # empty + no forced errors: keep hint
            self.set_input_state(self.new_username, self.username_msg, True, "3-20 chars. Letters, numbers, _ . - (start with a letter)")
        else:
            self.set_input_state(self.new_username, self.username_msg, not u_show_error, ("3-20 chars. Letters, numbers, _ . - (start with a letter)" if not u_show_error else u_msg))

        # Password visuals
        if not password and not show_errors:
            self.set_input_state(self.new_password, self.password_msg, True, "Min 6 chars with letters and numbers")
        else:
            self.set_input_state(self.new_password, self.password_msg, not p_show_error, ("Min 6 chars with letters and numbers" if not p_show_error else p_msg))

        # Button enabled only if both valid
        self.add_user_btn.disabled = not (u_valid and p_valid)

    def save_settings_to_file(self):
        """Save settings to file"""
        try:
            with open('ftp_settings.json', 'w') as f:
                json.dump(self.settings, f, indent=2)
        except Exception as e:
            print(f"Error saving settings: {e}")

    # Helpers
    def _first_existing(self, candidates):
        for p in candidates:
            try:
                if p and os.path.isdir(p):
                    return p
            except Exception:
                pass
        # Fallback to first item (may not exist); caller should validate before use
        return candidates[0] if candidates else ''

    def _set_root_dir(self, path):
        try:
            self.root_dir_input.text = path
            # Visual feedback + validation
            exists = os.path.isdir(path)
            self.root_dir_input._invalid = not exists
            self.style_text_input(self.root_dir_input)
            if exists:
                self.log_message(f"Root directory set: {path}")
            else:
                self.log_message(f"Path not found (you can still edit): {path}")
        except Exception as e:
            self.log_message(f"Failed to set root dir: {e}")

    def _apply_status_label_color(self):
        if not hasattr(self, 'status_label'):
            return
        txt = self.status_label.text.upper()
        if 'RUNNING' in txt:
            self.status_label.color = THEME['success']
        elif 'STARTING' in txt:
            self.status_label.color = THEME['warning']  # Yellow color
        elif 'ERROR' in txt:
            self.status_label.color = THEME['danger']
        else:
            self.status_label.color = THEME['danger']

    def set_theme(self, name):
        global THEME
        THEME = DARK_THEME if name == 'dark' else LIGHT_THEME
        self.current_theme_name = name
        Window.clearcolor = THEME['bg']

    def toggle_theme(self, instance):
        new_name = 'dark' if self.current_theme_name == 'light' else 'light'
        self.set_theme(new_name)
        self.apply_theme()
        # persist setting
        self.settings['theme'] = new_name
        self.save_settings_to_file()
        if hasattr(self, 'theme_btn'):
            self.theme_btn.text = '🌙 Dark' if self.current_theme_name == 'light' else '☀️ Light'
            self.style_button(self.theme_btn, 'secondary')


class ServerApp(App):
    def build(self):
        return FTPServerUI()

if __name__ == "__main__":
    ServerApp().run()
