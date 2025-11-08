import sys
import re
import json
import os
from datetime import datetime
from PyQt6.QtWidgets import (
  QApplication, QWidget, QVBoxLayout, QPushButton, QFileDialog,
  QTextEdit, QLabel, QLineEdit, QHBoxLayout, QTabWidget,
  QScrollArea, QFrame, QMessageBox, QProgressBar, QSplitter,
  QListWidget, QListWidgetItem, QGroupBox, QGridLayout, QStackedWidget,
  QMainWindow, QToolBar, QStatusBar, QMenu, QMenuBar, QComboBox
)
from PyQt6.QtGui import QFont, QPixmap, QIcon, QAction, QPainter, QLinearGradient, QColor
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize, QRect, QSettings

# Import the enhanced AI system
try:
  from aichat import AIChatHandler
  from ai_chat_widget import EnhancedChatWidget
except ImportError:
  print("Enhanced AI chat modules not found - using fallback")
  AIChatHandler = None
  EnhancedChatWidget = None

# Import the enhanced analyzer (using the enhanced BSOD analyzer)
try:
  from fixed_enhanced_bsod_analyzer import EnhancedBSODAnalyzer as BSODAnalyzer
except ImportError:
  try:
      from bsod_analyzer import BSODAnalyzer
  except ImportError:
      class BSODAnalyzer:
          def analyze_error_code(self, code):
              return {"error": "BSOD analyzer not implemented", "code": code, "category": "bsod"}

          def chat_query(self, message):
              return {"type": "chat", "response": "BSOD analysis not available"}

          def analyze_log_file(self, file_path):
              return {"error": "BSOD log analysis not implemented"}

          def get_ai_status(self):
              return {"ai_enabled": False, "ai_handler_available": False, "database_entries": 0}

# Import other analyzers (fallback versions) - REMOVED: apps, performance, security
try:
  from hardware_analyzer import HardwareAnalyzer
except ImportError:
  class HardwareAnalyzer:
      def analyze_error_code(self, code):
          return {"error": "Hardware analyzer not implemented", "code": code, "category": "hardware"}

      def chat_query(self, message):
          return {"type": "chat", "response": "Hardware analysis not available"}

      def analyze_log_file(self, file_path):
          return {"error": "Hardware log analysis not implemented"}

      def get_ai_status(self):
          return {"ai_enabled": False, "ai_handler_available": False, "database_entries": 0}

try:
  from network_analyzer import NetworkAnalyzer
except ImportError:
  class NetworkAnalyzer:
      def analyze_error_code(self, code):
          return {"error": "Network analyzer not implemented", "code": code, "category": "network"}

      def chat_query(self, message):
          return {"type": "chat", "response": "Network analysis not available"}

      def analyze_log_file(self, file_path):
          return {"error": "Network log analysis not implemented"}

      def get_ai_status(self):
          return {"ai_enabled": False, "ai_handler_available": False, "database_entries": 0}


class AnalysisWorker(QThread):
  """Worker thread for background analysis to prevent UI freezing"""
  analysis_complete = pyqtSignal(dict)
  error_occurred = pyqtSignal(str)

  def __init__(self, analyzer, task_type, data):
      super().__init__()
      self.analyzer = analyzer
      self.task_type = task_type
      self.data = data

  def run(self):
      try:
          if self.task_type == "code":
              if hasattr(self.analyzer, 'analyze_stop_code'):
                  result = self.analyzer.analyze_stop_code(self.data)
              else:
                  result = self.analyzer.analyze_error_code(self.data)
          elif self.task_type == "file":
              result = self.analyzer.analyze_log_file(self.data)
          elif self.task_type == "chat":
              result = self.analyzer.chat_query(self.data)

          self.analysis_complete.emit(result)
      except Exception as e:
          self.error_occurred.emit(str(e))


class DiagnosticSuite(QMainWindow):
  def __init__(self):
      super().__init__()

      # Theme management
      self.settings = QSettings("DiagnosticSuite", "PCDiagnosticSuite")
      self.is_dark_mode = self.settings.value("dark_mode", False, type=bool)

      # Initialize enhanced AI chat handler
      try:
          if AIChatHandler:
              self.enhanced_chat_handler = AIChatHandler()
              self.ai_chat_available = True
          else:
              raise ImportError("AIChatHandler not available")
      except Exception as e:
          print(f"Enhanced AI chat not available: {e}")
          self.enhanced_chat_handler = None
          self.ai_chat_available = False

      # Initialize analyzers - REMOVED: apps, performance, security
      self.analyzers = {
          'bsod': BSODAnalyzer(),
          'hardware': HardwareAnalyzer(),
          'network': NetworkAnalyzer()
      }

      self.current_analyzer = self.analyzers['bsod']  # Default to BSOD
      self.analysis_history = []
      self.current_analysis = None

      # Store references to input widgets for each page
      self.page_widgets = {}

      self.setWindowTitle("🔧 PC Diagnostic Suite Pro - Enhanced AI Edition")
      self.setGeometry(100, 100, 1400, 900)
      self.setMinimumSize(1200, 800)

      self.init_ui()
      self.load_analysis_history()
      self.apply_theme()

  def init_ui(self):
      # Create central widget
      self.central_widget = QWidget()
      self.setCentralWidget(self.central_widget)

      # Main layout
      main_layout = QVBoxLayout(self.central_widget)
      main_layout.setContentsMargins(0, 0, 0, 0)

      # Create stacked widget for different pages
      self.stacked_widget = QStackedWidget()

      # Create pages - REMOVED: app_crash_page, performance_page, security_page
      self.home_page = self.create_enhanced_home_page()
      self.bsod_page = self.create_analysis_page("BSOD Error Analysis", "🛑", 'bsod')
      self.hardware_page = self.create_analysis_page("Hardware Diagnostics", "🔌", 'hardware')
      self.network_page = self.create_analysis_page("Network Troubleshooting", "🌐", 'network')

      # Add pages to stacked widget - REMOVED: app_crash_page, performance_page, security_page
      self.stacked_widget.addWidget(self.home_page)
      self.stacked_widget.addWidget(self.bsod_page)
      self.stacked_widget.addWidget(self.hardware_page)
      self.stacked_widget.addWidget(self.network_page)

      # Create sidebar navigation
      self.sidebar = self.create_sidebar()

      # Create horizontal layout for sidebar and stacked widget
      h_layout = QHBoxLayout()
      h_layout.setContentsMargins(0, 0, 0, 0)
      h_layout.setSpacing(0)
      h_layout.addWidget(self.sidebar, 0)
      h_layout.addWidget(self.stacked_widget, 1)

      main_layout.addLayout(h_layout)

      # Create status bar
      self.status_bar = QStatusBar()
      self.setStatusBar(self.status_bar)

      # Show enhanced AI status in status bar
      if self.ai_chat_available:
          self.status_bar.showMessage("Ready - Enhanced AI Chat System Active 🤖")
      else:
          ai_status = self.analyzers['bsod'].get_ai_status()
          if ai_status['ai_enabled']:
              self.status_bar.showMessage("Ready - Basic AI Mode Active")
          else:
              self.status_bar.showMessage("Ready - Basic Mode (AI not available)")

      # Create menu bar
      self.create_menu_bar()

      # Show home page by default
      self.stacked_widget.setCurrentIndex(0)

  def create_enhanced_home_page(self):
      # Create main container widget
      container = QWidget()
      main_layout = QVBoxLayout(container)
      main_layout.setContentsMargins(20, 20, 20, 20)
      main_layout.setSpacing(20)

      # Welcome Hero Section
      hero_frame = QFrame()
      hero_frame.setFixedHeight(180)
      hero_frame.setStyleSheet("""
          QFrame {
              background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                  stop:0 rgba(30, 58, 138, 1.0), stop:1 rgba(59, 130, 246, 0.8));
              border-radius: 15px;
              border: 1px solid rgba(255, 255, 255, 0.1);
          }
      """)

      hero_layout = QVBoxLayout(hero_frame)
      hero_layout.setContentsMargins(30, 20, 30, 20)
      hero_layout.setSpacing(10)

      # Main title
      title_label = QLabel("🔧 PC Diagnostic Suite Pro")
      title_label.setFont(QFont("Segoe UI", 28, QFont.Weight.Bold))
      title_label.setStyleSheet("color: white; background: transparent;")
      title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

      # Enhanced subtitle based on AI availability
      if self.ai_chat_available:
          subtitle_text = "Enhanced AI Edition • Advanced Conversational Diagnostics"
      else:
          ai_status = self.analyzers['bsod'].get_ai_status()
          subtitle_text = "AI-Enhanced Edition" if ai_status['ai_enabled'] else "Standard Edition"

      subtitle_label = QLabel(f"Professional Computer Diagnostics & Troubleshooting • {subtitle_text}")
      subtitle_label.setFont(QFont("Segoe UI", 14))
      subtitle_label.setStyleSheet("color: rgba(255, 255, 255, 0.9); background: transparent;")
      subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

      # Welcome message
      if self.ai_chat_available:
          welcome_msg = QLabel(
              "Welcome! Now featuring Alex, your AI technician with advanced conversation abilities and diagnostic wizards.")
      else:
          welcome_msg = QLabel("Welcome! Your comprehensive solution for diagnosing and resolving computer issues.")

      welcome_msg.setFont(QFont("Segoe UI", 12))
      welcome_msg.setStyleSheet("color: rgba(255, 255, 255, 0.8); background: transparent;")
      welcome_msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
      welcome_msg.setWordWrap(True)

      hero_layout.addWidget(title_label)
      hero_layout.addWidget(subtitle_label)
      hero_layout.addWidget(welcome_msg)

      # Enhanced features section
      features_frame = QFrame()
      features_frame.setStyleSheet("""
          QFrame {
              background-color: rgba(30, 58, 138, 0.05);
              border-radius: 12px;
              border: 1px solid rgba(30, 58, 138, 0.1);
          }
      """)
      features_layout = QVBoxLayout(features_frame)
      features_layout.setContentsMargins(25, 20, 25, 20)
      features_layout.setSpacing(15)

      # Features title
      features_title = QLabel(
          "🚀 Enhanced AI Features" if self.ai_chat_available else "🚀 What This App Can Help You With")
      features_title.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
      features_title.setStyleSheet("color: #1e3a8a; margin-bottom: 10px;")
      features_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

      # Create features list - UPDATED: Removed app crashes, performance, security
      if self.ai_chat_available:
          features = [
              "🤖 **Alex AI Technician** - Natural conversation with 15+ years of simulated experience",
              "🧙 **Diagnostic Wizards** - Step-by-step guided troubleshooting for complex issues",
              "🧠 **Conversation Memory** - AI remembers your previous questions and solutions tried",
              "⚡ **Quick Actions** - Smart follow-up suggestions and instant help buttons",
              "🎯 **Skill Level Adaptation** - Explanations tailored to beginner, intermediate, or expert level",
              "📊 **Rich Responses** - Structured answers with clear sections and formatting"
          ]
      else:
          features = [
              "🛑 Blue Screen Analysis - Decode BSOD error codes and get step-by-step solutions",
              "🔌 Hardware Issues - Identify failing components like RAM, hard drives, overheating",
              "🌐 Network Problems - Resolve internet connectivity and network configuration issues"
          ]

      for feature in features:
          feature_label = QLabel(feature)
          feature_label.setFont(QFont("Segoe UI", 12))
          feature_label.setStyleSheet("color: #374151; margin: 5px 0; padding: 8px;")
          feature_label.setWordWrap(True)
          features_layout.addWidget(feature_label)

      # Stats section
      stats_frame = QFrame()
      stats_layout = QHBoxLayout(stats_frame)
      stats_layout.setSpacing(15)

      # Create stats labels
      total_analyses = len(self.analysis_history)

      # Calculate database entries safely
      total_database_entries = 0
      try:
          if hasattr(self.analyzers['bsod'], 'bsod_database'):
              total_database_entries = len(self.analyzers['bsod'].bsod_database)
      except:
          total_database_entries = 0

      # Enhanced stats based on AI availability - UPDATED: Changed module count to 3
      if self.ai_chat_available:
          stats_info = [
              f"📊 Analyses Run: {total_analyses}",
              f"🗄️ Database Entries: {total_database_entries}",
              f"🤖 Enhanced AI: Active",
              f"🧙 Diagnostic Wizards: Ready"
          ]
      else:
          ai_status = self.analyzers['bsod'].get_ai_status()
          stats_info = [
              f"📊 Analyses Run: {total_analyses}",
              f"🗄️ Database Entries: {total_database_entries}",
              f"🤖 AI Status: {'Active' if ai_status['ai_enabled'] else 'Offline'}",
              f"🔧 Modules Ready: 3"
          ]

      for stat in stats_info:
          stat_label = QLabel(stat)
          stat_label.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
          stat_label.setStyleSheet("""
              QLabel {
                  background-color: rgba(30, 58, 138, 0.1);
                  color: #1e3a8a;
                  padding: 15px;
                  border-radius: 8px;
                  border: 1px solid rgba(30, 58, 138, 0.2);
              }
          """)
          stat_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
          stats_layout.addWidget(stat_label)

      # Quick start section
      quick_frame = QFrame()
      quick_frame.setStyleSheet("""
          QFrame {
              background-color: rgba(16, 185, 129, 0.05);
              border-radius: 12px;
              border: 1px solid rgba(16, 185, 129, 0.2);
          }
      """)
      quick_layout = QVBoxLayout(quick_frame)
      quick_layout.setContentsMargins(25, 20, 25, 20)
      quick_layout.setSpacing(15)

      quick_title = QLabel("⚡ Quick Start Guide")
      quick_title.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
      quick_title.setStyleSheet("color: #065f46; margin-bottom: 10px;")

      # Enhanced quick steps based on AI availability
      if self.ai_chat_available:
          quick_steps = [
              "1. 💬 **Chat with Alex** - Just describe your problem in plain English",
              "2. 🧙 **Start a Diagnostic Wizard** - Get guided step-by-step troubleshooting for complex issues",
              "3. 🎯 **Set Your Skill Level** - Get explanations tailored to your expertise",
              "4. 🔍 **Analyze Error Codes** - Enter specific codes for detailed solutions"
          ]
      else:
          quick_steps = [
              "1. 🎯 Select a diagnostic module from the sidebar based on your issue",
              "2. 📝 Enter an error code or upload a log file for analysis",
              "3. 🔍 Click 'Analyze' to get detailed solutions and recommendations",
              "4. 💬 Use the AI Chat feature for additional help and questions"
          ]

      for step in quick_steps:
          step_label = QLabel(step)
          step_label.setFont(QFont("Segoe UI", 12))
          step_label.setStyleSheet("color: #047857; margin: 3px 0;")
          step_label.setWordWrap(True)
          quick_layout.addWidget(step_label)

      # Action buttons
      buttons_layout = QHBoxLayout()
      buttons_layout.setSpacing(15)

      if self.ai_chat_available:
          chat_btn = QPushButton("💬 Chat with Alex")
          chat_btn.setFixedHeight(40)
          chat_btn.clicked.connect(lambda: self.open_enhanced_chat())
          buttons_layout.addWidget(chat_btn)

      start_btn = QPushButton("🛑 Start BSOD Analysis")
      start_btn.setFixedHeight(40)
      start_btn.clicked.connect(lambda: self.change_page(1))

      upload_btn = QPushButton("📁 Upload Log File")
      upload_btn.setFixedHeight(40)
      upload_btn.clicked.connect(self.quick_file_upload)

      help_btn = QPushButton("❓ View Help")
      help_btn.setFixedHeight(40)
      help_btn.clicked.connect(self.show_help)

      buttons_layout.addWidget(start_btn)
      buttons_layout.addWidget(upload_btn)
      buttons_layout.addWidget(help_btn)

      quick_layout.addWidget(quick_title)
      quick_layout.addLayout(buttons_layout)

      # Add all sections to main layout
      main_layout.addWidget(hero_frame)
      main_layout.addWidget(features_frame)
      main_layout.addWidget(stats_frame)
      main_layout.addWidget(quick_frame)
      main_layout.addStretch()

      # Create scroll area
      scroll_area = QScrollArea()
      scroll_area.setWidget(container)
      scroll_area.setWidgetResizable(True)
      scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
      scroll_area.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")

      return scroll_area

  def open_enhanced_chat(self):
      """Open enhanced AI chat in a new window or tab"""
      if not self.ai_chat_available:
          QMessageBox.information(self, "Enhanced Chat",
                                  "Enhanced AI chat is not available. Please check your API key configuration.")
          return

      # Create enhanced chat window
      self.chat_window = QMainWindow(self)
      self.chat_window.setWindowTitle("💬 Chat with Alex - AI Technician")
      self.chat_window.setGeometry(200, 200, 800, 600)

      # Create enhanced chat widget
      if EnhancedChatWidget:
          chat_widget = EnhancedChatWidget(self.enhanced_chat_handler, is_dark_mode=self.is_dark_mode)
          chat_widget.current_module = "enhanced_chat"
          self.chat_window.setCentralWidget(chat_widget)
      else:
          # Fallback chat widget
          fallback_widget = QWidget()
          layout = QVBoxLayout()
          layout.addWidget(QLabel("Enhanced chat widget not available"))
          fallback_widget.setLayout(layout)
          self.chat_window.setCentralWidget(fallback_widget)

      self.chat_window.show()

  def create_analysis_page(self, title, icon, analyzer_type):
      # AI-first pages for hardware and network: preset bar + full chat, no code/log UI
      if analyzer_type in ("hardware", "network"):
          page = QWidget()
          layout = QVBoxLayout(page)
          layout.setContentsMargins(0, 0, 0, 0)
          layout.setSpacing(0)

          # Compact title/header
          header = QFrame()
          header.setStyleSheet("""
              QFrame { border-bottom: 1px solid rgba(59,130,246,0.20); }
          """)
          header_layout = QHBoxLayout(header)
          header_layout.setContentsMargins(16, 8, 16, 8)
          header_layout.setSpacing(8)

          title_icon = QLabel(icon)
          title_icon.setFont(QFont("Segoe UI", 20))
          title_icon.setStyleSheet("color: #1e3a8a;")

          title_label = QLabel(title)
          title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
          title_label.setStyleSheet("color: #1e3a8a;")

          header_layout.addWidget(title_icon)
          header_layout.addWidget(title_label)
          header_layout.addStretch()
          layout.addWidget(header)

          # Presets
          if analyzer_type == "hardware":
              presets = ["PC overheating", "Disk making noises", "RAM errors", "PC won't boot", "High CPU usage"]
          else:
              presets = ["No internet connection", "Slow internet", "Frequent disconnects", "Can't access some sites", "Wi‑Fi keeps dropping"]

          def build_presets_bar(send_text_fn):
              bar = QFrame()
              # subtle background and bottom border
              bar.setStyleSheet("""
                  QFrame {
                      background-color: rgba(59,130,246,0.03);
                      border-bottom: 1px solid rgba(59,130,246,0.18);
                  }
              """)
              hl = QHBoxLayout(bar)
              hl.setContentsMargins(12, 8, 12, 8)
              hl.setSpacing(6)
              for p in presets:
                  btn = QPushButton(p)
                  btn.setCursor(Qt.CursorShape.PointingHandCursor)
                  btn.setStyleSheet("""
                      QPushButton {
                          background-color: rgba(59,130,246,0.10);
                          color: #1e40af;
                          border: 1px solid rgba(59,130,246,0.30);
                          border-radius: 14px;
                          padding: 4px 10px;
                          font-size: 12px;
                      }
                      QPushButton:hover {
                          background-color: rgba(59,130,246,0.16);
                          border-color: rgba(59,130,246,0.45);
                      }
                  """)
                  btn.clicked.connect(lambda _=False, t=p: send_text_fn(t))
                  hl.addWidget(btn)
              hl.addStretch()
              return bar

          if self.ai_chat_available and EnhancedChatWidget:
              # Enhanced chat
              chat_widget = EnhancedChatWidget(self.enhanced_chat_handler, is_dark_mode=self.is_dark_mode)
              chat_widget.current_module = analyzer_type

              def send_text_enhanced(t: str):
                  # Programmatically send into EnhancedChatWidget
                  chat_widget.input.setPlainText(t)
                  chat_widget.send_message()

              presets_bar = build_presets_bar(send_text_enhanced)
              layout.addWidget(presets_bar)
              layout.addWidget(chat_widget)

              # Track ref (optional)
              page_index = self.get_page_index_for_analyzer(analyzer_type)
              if page_index not in self.page_widgets:
                  self.page_widgets[page_index] = {}
              self.page_widgets[page_index].update({'chat_widget': chat_widget})

          else:
              # Fallback to basic chat UI embedded directly
              basic_chat = self.create_basic_chat_tab(analyzer_type)

              # Capture page index and refs for fallback
              page_index = self.get_page_index_for_analyzer(analyzer_type)
              def send_text_basic(t: str):
                  widgets = self.page_widgets.get(page_index, {})
                  chat_input = widgets.get('chat_input')
                  if chat_input:
                      chat_input.setText(t)
                      self.send_basic_chat(analyzer_type)

              presets_bar = build_presets_bar(send_text_basic)
              layout.addWidget(presets_bar)
              layout.addWidget(basic_chat)

          return page

      # Default (BSOD): preserve existing split UI
      page = QWidget()
      layout = QVBoxLayout()

      # Page title with icon
      title_layout = QHBoxLayout()
      title_icon = QLabel(icon)
      title_icon.setFont(QFont("Segoe UI", 24))
      title_icon.setStyleSheet("color: #1e3a8a;")

      title_label = QLabel(title)
      title_label.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
      title_label.setStyleSheet("color: #1e3a8a; margin-bottom: 20px;")

      title_layout.addWidget(title_icon)
      title_layout.addWidget(title_label)
      title_layout.addStretch()

      # Create splitter for left and right panels
      splitter = QSplitter(Qt.Orientation.Horizontal)

      # Left panel - Input and controls
      left_panel = self.create_analysis_left_panel(analyzer_type)
      splitter.addWidget(left_panel)

      # Right panel - Results and enhanced chat
      right_panel = self.create_analysis_right_panel(analyzer_type)
      splitter.addWidget(right_panel)

      # Set splitter proportions
      splitter.setSizes([400, 800])

      layout.addLayout(title_layout)
      layout.addWidget(splitter)

      page.setLayout(layout)
      return page

  def create_analysis_right_panel(self, analyzer_type):
      right_widget = QWidget()
      right_layout = QVBoxLayout()

      # Create tab widget for results and chat
      tab_widget = QTabWidget()

      # Results tab (existing functionality)
      results_tab = QWidget()
      results_layout = QVBoxLayout()

      # Results display
      results_area = QScrollArea()
      results_content = QWidget()
      results_layout_inner = QVBoxLayout()
      results_content.setLayout(results_layout_inner)
      results_area.setWidget(results_content)
      results_area.setWidgetResizable(True)

      # Export button
      export_layout = QHBoxLayout()
      export_btn = QPushButton("💾 Export Report")
      export_btn.clicked.connect(self.export_report)
      export_btn.setEnabled(False)
      export_layout.addStretch()
      export_layout.addWidget(export_btn)

      results_layout.addWidget(results_area)
      results_layout.addLayout(export_layout)
      results_tab.setLayout(results_layout)

      # Enhanced Chat tab
      if self.ai_chat_available and EnhancedChatWidget:
          chat_widget = EnhancedChatWidget(self.enhanced_chat_handler, is_dark_mode=self.is_dark_mode)
          chat_widget.current_module = analyzer_type
          tab_widget.addTab(results_tab, "📊 Analysis Results")
          tab_widget.addTab(chat_widget, "💬 Enhanced AI Chat")
      else:
          # Fallback to basic chat
          chat_tab = self.create_basic_chat_tab(analyzer_type)
          tab_widget.addTab(results_tab, "📊 Analysis Results")
          tab_widget.addTab(chat_tab, "💬 AI Chat")

      # Store widget references for this page
      page_index = self.get_page_index_for_analyzer(analyzer_type)
      if page_index not in self.page_widgets:
          self.page_widgets[page_index] = {}

      self.page_widgets[page_index].update({
          'tab_widget': tab_widget,
          'results_area': results_area,
          'results_content': results_content,
          'results_layout': results_layout_inner,
          'export_btn': export_btn
      })

      right_layout.addWidget(tab_widget)
      right_widget.setLayout(right_layout)
      return right_widget

  def create_basic_chat_tab(self, analyzer_type):
      """Create basic chat tab for fallback"""
      chat_tab = QWidget()
      chat_layout = QVBoxLayout()

      chat_display = QTextEdit()
      chat_display.setReadOnly(True)

      # Add welcome message
      if hasattr(self.analyzers.get(analyzer_type, None), 'get_ai_status'):
          ai_status = self.analyzers[analyzer_type].get_ai_status()
          if ai_status.get('ai_enabled', False):
              welcome_msg = f"<b>🤖 AI Assistant:</b> Hello! I can help you with {analyzer_type.upper()} analysis. I have access to a database with {ai_status.get('database_entries', 0)} entries. Ask me about error codes or troubleshooting steps!"
          else:
              welcome_msg = "<b>Assistant:</b> Hello! I can help you with basic troubleshooting. Enhanced AI features are currently unavailable."
          chat_display.setHtml(welcome_msg)

      chat_input_layout = QHBoxLayout()
      chat_input = QLineEdit()
      if self.is_dark_mode:
          chat_input.setStyleSheet("QLineEdit { color: #e2e8f0; background-color: #374151; border: 2px solid rgba(59,130,246,0.3); border-radius: 8px; padding: 10px 12px; } QLineEdit:focus { border-color: rgba(59,130,246,0.6); }")
      else:
          chat_input.setStyleSheet("QLineEdit { color: #1e293b; background-color: #ffffff; border: 2px solid rgba(30,58,138,0.2); border-radius: 8px; padding: 10px 12px; } QLineEdit:focus { border-color: rgba(59,130,246,0.6); }")
      chat_input.setPlaceholderText("Ask about errors and issues...")
      chat_input.returnPressed.connect(lambda: self.send_basic_chat(analyzer_type))

      chat_send_btn = QPushButton("Send")
      chat_send_btn.clicked.connect(lambda: self.send_basic_chat(analyzer_type))

      chat_input_layout.addWidget(chat_input)
      chat_input_layout.addWidget(chat_send_btn)

      chat_layout.addWidget(QLabel("AI Assistant:"))
      chat_layout.addWidget(chat_display)
      chat_layout.addLayout(chat_input_layout)
      chat_tab.setLayout(chat_layout)

      # Store references
      page_index = self.get_page_index_for_analyzer(analyzer_type)
      if page_index not in self.page_widgets:
          self.page_widgets[page_index] = {}

      self.page_widgets[page_index].update({
          'chat_display': chat_display,
          'chat_input': chat_input,
          'chat_send_btn': chat_send_btn
      })

      return chat_tab

  def send_basic_chat(self, analyzer_type):
      """Send basic chat message (fallback)"""
      page_index = self.get_page_index_for_analyzer(analyzer_type)
      widgets = self.page_widgets.get(page_index, {})

      if 'chat_input' not in widgets or 'chat_display' not in widgets:
          return

      message = widgets['chat_input'].text().strip()
      if not message:
          return

      widgets['chat_display'].append(f"<b>You:</b> {message}")
      widgets['chat_input'].clear()

      # Set current analyzer and get basic response
      self.current_analyzer = self.analyzers[analyzer_type]
      self.start_analysis("chat", message)

  def create_analysis_left_panel(self, analyzer_type):
      left_widget = QWidget()
      left_layout = QVBoxLayout()

      # Quick Analysis Group
      quick_group = QGroupBox("Quick Analysis")
      quick_layout = QVBoxLayout()

      # Input field label changes based on analyzer type - UPDATED: Removed apps, performance, security
      input_labels = {
          'bsod': 'STOP Code (e.g., 0x0000001A):',
          'hardware': 'Hardware Error (e.g., CPU_OVER_TEMPERATURE):',
          'network': 'Network Error (e.g., DNS_PROBE_FINISHED_NO_INTERNET):'
      }

      placeholders = {
          'bsod': 'Enter STOP code (e.g., 0x0000001A)',
          'hardware': 'Enter hardware error (e.g., CPU_OVER_TEMPERATURE)',
          'network': 'Enter network error (e.g., DNS_PROBE_FINISHED_NO_INTERNET)'
      }

      code_input = QLineEdit()
      if self.is_dark_mode:
          code_input.setStyleSheet("QLineEdit { color: #e2e8f0; background-color: #374151; border: 2px solid rgba(59,130,246,0.3); border-radius: 8px; padding: 10px 12px; } QLineEdit:focus { border-color: rgba(59,130,246,0.6); }")
      else:
          code_input.setStyleSheet("QLineEdit { color: #1e293b; background-color: #ffffff; border: 2px solid rgba(30,58,138,0.2); border-radius: 8px; padding: 10px 12px; } QLineEdit:focus { border-color: rgba(59,130,246,0.6); }")
      code_input.setPlaceholderText(placeholders.get(analyzer_type, 'Enter error code'))
      code_input.returnPressed.connect(lambda: self.analyze_code_for_page(analyzer_type))

      analyze_btn = QPushButton("🔍 Analyze Code")
      analyze_btn.clicked.connect(lambda: self.analyze_code_for_page(analyzer_type))

      quick_layout.addWidget(QLabel(input_labels.get(analyzer_type, 'Error Code:')))
      quick_layout.addWidget(code_input)
      quick_layout.addWidget(analyze_btn)
      quick_group.setLayout(quick_layout)

      # File Analysis Group
      file_group = QGroupBox("File Analysis")
      file_layout = QVBoxLayout()

      file_label = QLabel("No file selected")
      file_label.setStyleSheet("color: #888; font-style: italic;")

      load_file_btn = QPushButton("📁 Load Log File")
      load_file_btn.clicked.connect(lambda: self.load_file_for_page(analyzer_type))

      file_layout.addWidget(file_label)
      file_layout.addWidget(load_file_btn)
      file_group.setLayout(file_layout)

      # Analysis History
      history_group = QGroupBox("Analysis History")
      history_layout = QVBoxLayout()

      history_list = QListWidget()
      history_list.itemClicked.connect(self.load_from_history)

      clear_history_btn = QPushButton("🗑️ Clear History")
      clear_history_btn.clicked.connect(self.clear_history)

      history_layout.addWidget(history_list)
      history_layout.addWidget(clear_history_btn)
      history_group.setLayout(history_layout)

      # Progress bar
      progress_bar = QProgressBar()
      progress_bar.setVisible(False)

      # Store widget references for this page
      page_index = self.get_page_index_for_analyzer(analyzer_type)
      self.page_widgets[page_index] = {
          'code_input': code_input,
          'analyze_btn': analyze_btn,
          'file_label': file_label,
          'load_file_btn': load_file_btn,
          'history_list': history_list,
          'progress_bar': progress_bar
      }

      # Add all groups to left panel
      left_layout.addWidget(quick_group)
      left_layout.addWidget(file_group)
      left_layout.addWidget(history_group)
      left_layout.addWidget(progress_bar)
      left_layout.addStretch()

      left_widget.setLayout(left_layout)
      return left_widget

  def create_sidebar(self):
      sidebar = QWidget()
      sidebar.setFixedWidth(220)
      sidebar.setStyleSheet("""
          QWidget {
              background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                  stop:0 rgba(15, 23, 42, 1.0), stop:1 rgba(30, 41, 59, 1.0));
              border-right: 1px solid rgba(59, 130, 246, 0.3);
          }
          QPushButton {
              text-align: left;
              padding: 15px 20px;
              border: none;
              border-radius: 0;
              background-color: transparent;
              color: rgba(255, 255, 255, 0.8);
              font-size: 14px;
              font-weight: 500;
          }
          QPushButton:hover {
              background-color: rgba(59, 130, 246, 0.2);
              color: white;
          }
          QPushButton:checked {
              background-color: rgba(59, 130, 246, 0.3);
              color: white;
              font-weight: bold;
              border-left: 3px solid #3b82f6;
          }
      """)

      layout = QVBoxLayout()
      layout.setContentsMargins(0, 0, 0, 0)
      layout.setSpacing(0)

      # App logo/title section
      title_frame = QFrame()
      title_frame.setFixedHeight(80)
      title_frame.setStyleSheet("""
          QFrame {
              background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                  stop:0 rgba(30, 58, 138, 1.0), stop:1 rgba(59, 130, 246, 0.8));
              border-bottom: 1px solid rgba(59, 130, 246, 0.3);
          }
      """)

      title_layout = QVBoxLayout(title_frame)
      title_layout.setContentsMargins(20, 15, 20, 15)

      app_title = QLabel("PC Diagnostic")
      app_title.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
      app_title.setStyleSheet("color: white; background: transparent;")

      app_subtitle = QLabel("Suite Pro")
      app_subtitle.setFont(QFont("Segoe UI", 14))
      app_subtitle.setStyleSheet("color: rgba(255, 255, 255, 0.8); background: transparent;")

      title_layout.addWidget(app_title)
      title_layout.addWidget(app_subtitle)

      # Navigation buttons - REMOVED: app_crash_btn, performance_btn, security_btn
      self.home_btn = QPushButton("🏠  Dashboard")
      self.home_btn.setCheckable(True)
      self.home_btn.setChecked(True)
      self.home_btn.clicked.connect(lambda: self.change_page(0))

      # Enhanced chat button if available
      nav_buttons = [self.home_btn]

      if self.ai_chat_available:
          self.chat_btn = QPushButton("💬  Chat with Alex")
          self.chat_btn.setCheckable(True)
          self.chat_btn.clicked.connect(self.open_enhanced_chat)
          nav_buttons.append(self.chat_btn)

      self.bsod_btn = QPushButton("🛑  BSOD Analysis")
      self.bsod_btn.setCheckable(True)
      self.bsod_btn.clicked.connect(lambda: self.change_page(1))

      self.hardware_btn = QPushButton("🔌  Hardware")
      self.hardware_btn.setCheckable(True)
      self.hardware_btn.clicked.connect(lambda: self.change_page(2))

      self.network_btn = QPushButton("🌐  Network")
      self.network_btn.setCheckable(True)
      self.network_btn.clicked.connect(lambda: self.change_page(3))

      # Group buttons for exclusive selection - UPDATED: Removed removed modules
      nav_buttons.extend([self.bsod_btn, self.hardware_btn, self.network_btn])
      self.nav_buttons = nav_buttons

      # Add widgets to layout - REMOVED: app_crash_btn, performance_btn, security_btn
      layout.addWidget(title_frame)
      layout.addWidget(self.home_btn)
      if self.ai_chat_available:
          layout.addWidget(self.chat_btn)
      layout.addWidget(self.bsod_btn)
      layout.addWidget(self.hardware_btn)
      layout.addWidget(self.network_btn)
      layout.addStretch()

      # Footer section with enhanced AI status
      footer_frame = QFrame()
      footer_frame.setFixedHeight(80)
      footer_frame.setStyleSheet("""
          QFrame {
              background-color: rgba(15, 23, 42, 0.8);
              border-top: 1px solid rgba(59, 130, 246, 0.3);
          }
      """)

      footer_layout = QVBoxLayout(footer_frame)
      footer_layout.setContentsMargins(20, 10, 20, 10)

      version_label = QLabel("Version 2.1.0")
      version_label.setFont(QFont("Segoe UI", 10))
      version_label.setStyleSheet("color: rgba(255, 255, 255, 0.6); background: transparent;")
      version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

      # Enhanced AI status indicator
      if self.ai_chat_available:
          status_label = QLabel("🤖 Enhanced AI")
          status_label.setStyleSheet("color: #10b981; background: transparent;")
      else:
          ai_status = self.analyzers['bsod'].get_ai_status()
          if ai_status['ai_enabled']:
              status_label = QLabel("🤖 Basic AI")
              status_label.setStyleSheet("color: #3b82f6; background: transparent;")
          else:
              status_label = QLabel("● Basic Mode")
              status_label.setStyleSheet("color: #f59e0b; background: transparent;")

      status_label.setFont(QFont("Segoe UI", 9))
      status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

      footer_layout.addWidget(version_label)
      footer_layout.addWidget(status_label)

      layout.addWidget(footer_frame)

      sidebar.setLayout(layout)
      return sidebar

  def toggle_theme(self):
      """Toggle between light and dark mode"""
      self.is_dark_mode = not self.is_dark_mode
      self.settings.setValue("dark_mode", self.is_dark_mode)
      self.apply_theme()

      # Update theme toggle action text
      theme_text = "🌙 Switch to Light Mode" if self.is_dark_mode else "🌞 Switch to Dark Mode"
      self.theme_action.setText(theme_text)

      # Show notification
      mode_name = "Dark Mode" if self.is_dark_mode else "Light Mode"
      self.status_bar.showMessage(f"Switched to {mode_name}", 2000)

      # Refresh current analysis display if there is one
      if self.current_analysis:
          self.display_analysis_result(self.current_analysis)

  def apply_theme(self):
      """Apply the current theme to all widgets"""
      if self.is_dark_mode:
          self.setStyleSheet(self.get_dark_theme())
      else:
          self.setStyleSheet(self.get_navy_theme())

  def change_page(self, index):
      # Update button states
      for i, btn in enumerate(self.nav_buttons):
          btn.setChecked(i == index)

      # Change page and set current analyzer
      self.stacked_widget.setCurrentIndex(index)

      # Map page index to analyzer - UPDATED: Removed removed modules
      analyzer_map = {
          1: 'bsod',
          2: 'hardware',
          3: 'network'
      }

      if index in analyzer_map:
          self.current_analyzer = self.analyzers[analyzer_map[index]]

      # Update status bar - UPDATED: Removed removed modules
      page_names = ["Dashboard", "BSOD Analysis", "Hardware Diagnostics", "Network Troubleshooting"]

      if self.ai_chat_available:
          ai_status = " (Enhanced AI)"
      else:
          ai_status = ""
          if index > 0 and hasattr(self.current_analyzer, 'get_ai_status'):
              ai_status_info = self.current_analyzer.get_ai_status()
              ai_status = " (AI Enhanced)" if ai_status_info.get('ai_enabled', False) else " (Basic Mode)"

      self.status_bar.showMessage(f"Current module: {page_names[index]}{ai_status}")

  def get_page_index_for_analyzer(self, analyzer_type):
      """Get page index for analyzer type - UPDATED: Removed removed modules"""
      analyzer_to_page = {
          'bsod': 1,
          'hardware': 2,
          'network': 3
      }
      return analyzer_to_page.get(analyzer_type, 1)

  def analyze_code_for_page(self, analyzer_type):
      """Analyze code for specific page"""
      page_index = self.get_page_index_for_analyzer(analyzer_type)
      widgets = self.page_widgets.get(page_index, {})

      if 'code_input' not in widgets:
          QMessageBox.warning(self, "Error", "Page widgets not found")
          return

      code = widgets['code_input'].text().strip()
      if not code:
          QMessageBox.warning(self, "Warning", "Please enter an error code")
          return

      # Set current analyzer
      self.current_analyzer = self.analyzers[analyzer_type]
      self.start_analysis("code", code)

  def quick_file_upload(self):
      """Quick file upload from homepage"""
      file_path, _ = QFileDialog.getOpenFileName(
          self, "Select Log File", "",
          "Log Files (*.txt *.log *.dmp);;All Files (*)"
      )

      if file_path:
          # Switch to BSOD page and start analysis
          self.change_page(1)
          # Get the current page widgets
          current_widgets = self.page_widgets.get(1, {})
          if 'file_label' in current_widgets:
              current_widgets['file_label'].setText(f"Selected: {os.path.basename(file_path)}")
          self.start_analysis("file", file_path)

  def start_analysis(self, task_type, data):
      # Get current page index
      current_page = self.stacked_widget.currentIndex()
      widgets = self.page_widgets.get(current_page, {})

      if 'progress_bar' in widgets:
          widgets['progress_bar'].setVisible(True)
          widgets['progress_bar'].setRange(0, 0)  # Indeterminate progress

      # Disable UI elements during analysis
      if 'analyze_btn' in widgets:
          widgets['analyze_btn'].setEnabled(False)
      if 'load_file_btn' in widgets:
          widgets['load_file_btn'].setEnabled(False)
      if 'chat_send_btn' in widgets:
          widgets['chat_send_btn'].setEnabled(False)

      # Start worker thread
      self.worker = AnalysisWorker(self.current_analyzer, task_type, data)
      self.worker.analysis_complete.connect(self.on_analysis_complete)
      self.worker.error_occurred.connect(self.on_analysis_error)
      self.worker.start()

  def on_analysis_complete(self, result):
      # Get current page index
      current_page = self.stacked_widget.currentIndex()
      widgets = self.page_widgets.get(current_page, {})

      if 'progress_bar' in widgets:
          widgets['progress_bar'].setVisible(False)

      # Re-enable UI elements
      if 'analyze_btn' in widgets:
          widgets['analyze_btn'].setEnabled(True)
      if 'load_file_btn' in widgets:
          widgets['load_file_btn'].setEnabled(True)
      if 'chat_send_btn' in widgets:
          widgets['chat_send_btn'].setEnabled(True)

      if result.get('type') == 'chat':
          if 'chat_display' in widgets:
              response = result.get('response', 'No response')
              ai_indicator = "🤖 AI:" if result.get('has_database_info', False) else "Assistant:"
              widgets['chat_display'].append(f"<b>{ai_indicator}</b> {response}")
      else:
          self.display_analysis_result(result)
          self.add_to_history(result)

      self.current_analysis = result
      if 'export_btn' in widgets:
          widgets['export_btn'].setEnabled(True)

  def on_analysis_error(self, error_msg):
      # Get current page index
      current_page = self.stacked_widget.currentIndex()
      widgets = self.page_widgets.get(current_page, {})

      if 'progress_bar' in widgets:
          widgets['progress_bar'].setVisible(False)

      # Re-enable UI elements
      if 'analyze_btn' in widgets:
          widgets['analyze_btn'].setEnabled(True)
      if 'load_file_btn' in widgets:
          widgets['load_file_btn'].setEnabled(True)
      if 'chat_send_btn' in widgets:
          widgets['chat_send_btn'].setEnabled(True)

      QMessageBox.critical(self, "Analysis Error", f"An error occurred: {error_msg}")

  def display_analysis_result(self, result):
      # Get current page index
      current_page = self.stacked_widget.currentIndex()
      widgets = self.page_widgets.get(current_page, {})

      if 'results_layout' not in widgets:
          return

      results_layout = widgets['results_layout']

      # Clear previous results
      for i in reversed(range(results_layout.count())):
          widget = results_layout.itemAt(i).widget()
          if widget:
              widget.setParent(None)

      if not result or result.get('error'):
          error_label = QLabel(f"❌ {result.get('error', 'Unknown error')}")
          if self.is_dark_mode:
              error_label.setStyleSheet("color: #f87171; font-size: 14px; padding: 20px; background: transparent;")
          else:
              error_label.setStyleSheet("color: #f44336; font-size: 14px; padding: 20px; background: transparent;")
          results_layout.addWidget(error_label)
          return

      # Get appropriate icon based on category - UPDATED: Removed removed categories
      category_icons = {
          'bsod': '🛑',
          'hardware': '🔌',
          'network': '🌐'
      }

      icon = category_icons.get(result.get('category', 'unknown'), '❓')

      # Title
      title_label = QLabel(f"{icon} {result.get('name', 'Unknown Error')}")
      title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
      if self.is_dark_mode:
          title_label.setStyleSheet("color: #e5e7eb; margin: 10px 0; background: transparent;")
      else:
          title_label.setStyleSheet("color: #1e3a8a; margin: 10px 0; background: transparent;")

      # Error Code
      code_label = QLabel(f"Error Code: {result.get('code', 'N/A')}")
      if self.is_dark_mode:
          code_label.setStyleSheet(
              "background: #4b5563; color: #fff; padding: 5px 10px; border-radius: 3px; font-family: monospace;")
      else:
          code_label.setStyleSheet(
              "background: #333; color: #fff; padding: 5px 10px; border-radius: 3px; font-family: monospace;")

      # Category badge
      category = result.get('category', 'unknown').title()
      category_label = QLabel(f"Category: {category}")
      if self.is_dark_mode:
          category_label.setStyleSheet(
              "background: #1e3a8a; color: #e5e7eb; padding: 4px 8px; border-radius: 12px; font-size: 12px; font-weight: bold;")
      else:
          category_label.setStyleSheet(
              "background: #e3f2fd; color: #1565c0; padding: 4px 8px; border-radius: 12px; font-size: 12px; font-weight: bold;")

      # AI Enhancement indicator
      if result.get('ai_enhanced', False):
          ai_label = QLabel("🤖 AI Enhanced Analysis")
          if self.is_dark_mode:
              ai_label.setStyleSheet(
                  "background: #065f46; color: #10b981; padding: 4px 8px; border-radius: 12px; font-size: 12px; font-weight: bold;")
          else:
              ai_label.setStyleSheet(
                  "background: #e8f5e8; color: #2e7d32; padding: 4px 8px; border-radius: 12px; font-size: 12px; font-weight: bold;")

      # Description
      desc_frame = self.create_info_frame("📝 Description", result.get('description', 'No description available'))

      # Causes
      causes_list = result.get('causes', [])
      if causes_list:
          causes_text = "\n".join([f"• {cause}" for cause in causes_list])
      else:
          causes_text = "No specific causes identified."
      causes_frame = self.create_info_frame("⚠️ Possible Causes", causes_text)

      # Fixes
      fixes_list = result.get('fixes', [])
      if fixes_list:
          fixes_text = "\n".join([f"{i + 1}. {fix}" for i, fix in enumerate(fixes_list)])
      else:
          fixes_text = "No specific fixes available."
      fixes_frame = self.create_info_frame("🔧 Recommended Fixes", fixes_text)

      # Add all elements
      results_layout.addWidget(title_label)

      # Code and category in horizontal layout
      info_layout = QHBoxLayout()
      info_layout.addWidget(code_label)
      info_layout.addWidget(category_label)
      if result.get('ai_enhanced', False):
          info_layout.addWidget(ai_label)
      info_layout.addStretch()

      info_widget = QWidget()
      info_widget.setLayout(info_layout)
      results_layout.addWidget(info_widget)

      results_layout.addWidget(desc_frame)
      results_layout.addWidget(causes_frame)
      results_layout.addWidget(fixes_frame)

      # Add AI analysis if available
      if result.get('ai_analysis'):
          ai_frame = self.create_info_frame("🤖 AI Analysis", result['ai_analysis'])
          results_layout.addWidget(ai_frame)

      # Add log context if available
      if 'log_context' in result:
          context_text = ""
          for key, values in result['log_context'].items():
              context_text += f"{key.capitalize()}: {', '.join(values)}\n"

          if context_text:
              context_frame = self.create_info_frame("📋 Log Context", context_text)
              results_layout.addWidget(context_frame)

      results_layout.addStretch()

      # Switch to results tab
      if 'tab_widget' in widgets:
          widgets['tab_widget'].setCurrentIndex(0)

  def create_info_frame(self, title, content):
      frame = QFrame()
      frame.setFrameStyle(QFrame.Shape.Box)

      # Theme-aware styling
      if self.is_dark_mode:
          frame.setStyleSheet("""
              QFrame { 
                  border: 1px solid #4b5563; 
                  border-radius: 8px; 
                  margin: 5px 0; 
                  background-color: #374151; 
              }
          """)
      else:
          frame.setStyleSheet("""
              QFrame { 
                  border: 1px solid #ddd; 
                  border-radius: 8px; 
                  margin: 5px 0; 
                  background-color: white; 
              }
          """)

      layout = QVBoxLayout()

      title_label = QLabel(title)
      title_label.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
      if self.is_dark_mode:
          title_label.setStyleSheet("color: #e5e7eb; margin: 8px; background-color: transparent;")
      else:
          title_label.setStyleSheet("color: #1e3a8a; margin: 8px; background-color: transparent;")

      content_label = QLabel(content)
      content_label.setWordWrap(True)
      if self.is_dark_mode:
          content_label.setStyleSheet(
              "margin: 5px 10px; line-height: 1.4; background-color: transparent; color: #d1d5db;")
      else:
          content_label.setStyleSheet(
              "margin: 5px 10px; line-height: 1.4; background-color: transparent; color: #374151;")

      layout.addWidget(title_label)
      layout.addWidget(content_label)
      frame.setLayout(layout)

      return frame

  def add_to_history(self, result):
      timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
      history_item = {
          'timestamp': timestamp,
          'result': result
      }

      self.analysis_history.append(history_item)

      # Add to all history lists
      for page_index, widgets in self.page_widgets.items():
          if 'history_list' in widgets:
              category = result.get('category', 'unknown').title()
              item_text = f"{timestamp} - [{category}] {result.get('name', 'Unknown')}"
              list_item = QListWidgetItem(item_text)
              list_item.setData(Qt.ItemDataRole.UserRole, history_item)
              widgets['history_list'].addItem(list_item)

      # Save to file
      self.save_analysis_history()

  def load_from_history(self, item):
      history_data = item.data(Qt.ItemDataRole.UserRole)
      if history_data and 'result' in history_data:
          self.display_analysis_result(history_data['result'])
          self.current_analysis = history_data['result']

          # Get current page widgets and enable export
          current_page = self.stacked_widget.currentIndex()
          widgets = self.page_widgets.get(current_page, {})
          if 'export_btn' in widgets:
              widgets['export_btn'].setEnabled(True)

  def clear_history(self):
      reply = QMessageBox.question(self, "Clear History",
                                   "Are you sure you want to clear all analysis history?")
      if reply == QMessageBox.StandardButton.Yes:
          self.analysis_history.clear()

          # Clear all history lists
          for widgets in self.page_widgets.values():
              if 'history_list' in widgets:
                  widgets['history_list'].clear()

          self.save_analysis_history()

  def export_report(self):
      if not self.current_analysis:
          return

      file_path, _ = QFileDialog.getSaveFileName(
          self, "Export Report", f"Diagnostic_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
          "Text Files (*.txt);;All Files (*)"
      )

      if file_path:
          try:
              with open(file_path, 'w', encoding='utf-8') as f:
                  f.write("PC DIAGNOSTIC REPORT\n")
                  f.write("=" * 50 + "\n\n")
                  f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

                  result = self.current_analysis
                  f.write(f"Category: {result.get('category', 'Unknown').title()}\n")
                  f.write(f"Error Code: {result.get('code', 'N/A')}\n")
                  f.write(f"Error Name: {result.get('name', 'Unknown')}\n")

                  if result.get('ai_enhanced', False):
                      f.write("Analysis Type: AI Enhanced\n")

                  f.write(f"\nDescription:\n{result.get('description', 'No description')}\n\n")

                  f.write("Possible Causes:\n")
                  for cause in result.get('causes', []):
                      f.write(f"• {cause}\n")

                  f.write("\nRecommended Fixes:\n")
                  for i, fix in enumerate(result.get('fixes', []), 1):
                      f.write(f"{i}. {fix}\n")

                  # Add AI analysis if available
                  if result.get('ai_analysis'):
                      f.write(f"\nAI Analysis:\n{result['ai_analysis']}\n")

                  # Add log context if available
                  if 'log_context' in result:
                      f.write("\nLog Context:\n")
                      for key, values in result['log_context'].items():
                          f.write(f"{key.capitalize()}: {', '.join(values)}\n")

              QMessageBox.information(self, "Export Complete", f"Report saved to:\n{file_path}")
          except Exception as e:
              QMessageBox.critical(self, "Export Error", f"Failed to save report:\n{str(e)}")

  def save_analysis_history(self):
      try:
          with open("analysis_history.json", "w", encoding='utf-8') as f:
              json.dump(self.analysis_history, f, indent=2, default=str)
      except Exception as e:
          print(f"Failed to save history: {e}")

  def load_analysis_history(self):
      try:
          if os.path.exists("analysis_history.json"):
              with open("analysis_history.json", "r", encoding='utf-8') as f:
                  self.analysis_history = json.load(f)

              # Populate history lists for all pages
              for item in self.analysis_history:
                  if 'result' in item:
                      category = item['result'].get('category', 'unknown').title()
                      item_text = f"{item['timestamp']} - [{category}] {item['result'].get('name', 'Unknown')}"

                      # Add to all history lists
                      for widgets in self.page_widgets.values():
                          if 'history_list' in widgets:
                              list_item = QListWidgetItem(item_text)
                              list_item.setData(Qt.ItemDataRole.UserRole, item)
                              widgets['history_list'].addItem(list_item)
      except Exception as e:
          print(f"Failed to load history: {e}")

  def create_menu_bar(self):
      menu_bar = self.menuBar()

      # File menu
      file_menu = menu_bar.addMenu("File")

      export_action = QAction("Export Report", self)
      export_action.triggered.connect(self.export_report)
      file_menu.addAction(export_action)

      file_menu.addSeparator()

      exit_action = QAction("Exit", self)
      exit_action.triggered.connect(self.close)
      file_menu.addAction(exit_action)

      # View menu
      view_menu = menu_bar.addMenu("View")

      # Theme toggle action
      theme_text = "🌙 Switch to Light Mode" if self.is_dark_mode else "🌞 Switch to Dark Mode"
      self.theme_action = QAction(theme_text, self)
      self.theme_action.triggered.connect(self.toggle_theme)
      self.theme_action.setShortcut("Ctrl+T")
      view_menu.addAction(self.theme_action)

      # Enhanced Chat menu
      if self.ai_chat_available:
          chat_menu = menu_bar.addMenu("AI Chat")

          open_chat_action = QAction("💬 Open Enhanced Chat", self)
          open_chat_action.triggered.connect(self.open_enhanced_chat)
          open_chat_action.setShortcut("Ctrl+C")
          chat_menu.addAction(open_chat_action)

          chat_status_action = QAction("🤖 Chat Status", self)
          chat_status_action.triggered.connect(self.show_enhanced_chat_status)
          chat_menu.addAction(chat_status_action)

      # Tools menu
      tools_menu = menu_bar.addMenu("Tools")

      settings_action = QAction("Settings", self)
      settings_action.triggered.connect(self.show_settings)
      tools_menu.addAction(settings_action)

      # AI menu
      ai_menu = menu_bar.addMenu("AI")

      ai_status_action = QAction("AI Status", self)
      ai_status_action.triggered.connect(self.show_ai_status)
      ai_menu.addAction(ai_status_action)

      # Help menu
      help_menu = menu_bar.addMenu("Help")

      about_action = QAction("About", self)
      about_action.triggered.connect(self.show_about)
      help_menu.addAction(about_action)

      help_action = QAction("Help", self)
      help_action.triggered.connect(self.show_help)
      help_menu.addAction(help_action)

  def show_enhanced_chat_status(self):
      """Show enhanced chat status"""
      if self.ai_chat_available:
          try:
              summary = self.enhanced_chat_handler.get_conversation_summary()
              status_text = f"""
              <h2>Enhanced AI Chat Status</h2>
              <p><b>Status:</b> Active and Ready</p>
              <p><b>AI Technician:</b> Alex (Simulated 15+ years experience)</p>
              <p><b>Messages in Current Session:</b> {summary['message_count']}</p>
              <p><b>User Skill Level:</b> {summary['user_skill_level'].title()}</p>
              <p><b>Solutions Attempted:</b> {len(summary['attempted_solutions'])}</p>

              <h3>Available Features:</h3>
              <ul>
              <li>🤖 Natural conversation with AI technician</li>
              <li>🧙 Diagnostic wizards for guided troubleshooting</li>
              <li>🧠 Conversation memory and context tracking</li>
              <li>⚡ Quick action buttons and smart suggestions</li>
              <li>🎯 Skill level adaptation (beginner/intermediate/expert)</li>
              </ul>
              """
          except Exception as e:
              status_text = f"""
              <h2>Enhanced AI Chat Status</h2>
              <p><b>Status:</b> Active but Error Occurred</p>
              <p><b>Error:</b> {str(e)}</p>
              """
      else:
          status_text = """
          <h2>Enhanced AI Chat Status</h2>
          <p><b>Status:</b> Not Available</p>
          <p>Enhanced AI chat requires a valid Gemini API key.</p>

          <p><b>To enable enhanced chat:</b></p>
          <ol>
          <li>Get a Gemini API key from Google AI Studio</li>
          <li>Set the GEMINI_API_KEY environment variable</li>
          <li>Restart the application</li>
          </ol>
          """

      QMessageBox.information(self, "Enhanced Chat Status", status_text)

  def show_ai_status(self):
      """Show comprehensive AI status"""
      ai_status = self.analyzers['bsod'].get_ai_status()

      status_text = f"""
      <h2>AI Integration Status</h2>

      <h3>Enhanced AI Chat:</h3>
      <p><b>Available:</b> {'Yes' if self.ai_chat_available else 'No'}</p>
      """

      if self.ai_chat_available:
          try:
              summary = self.enhanced_chat_handler.get_conversation_summary()
              status_text += f"""
              <p><b>Current Session Messages:</b> {summary['message_count']}</p>
              <p><b>User Skill Level:</b> {summary['user_skill_level'].title()}</p>
              """
          except:
              status_text += "<p><b>Session Info:</b> Unable to retrieve</p>"

      status_text += f"""

      <h3>Basic AI Analysis:</h3>
      <p><b>Enabled:</b> {'Yes' if ai_status['ai_enabled'] else 'No'}</p>
      <p><b>Database Entries:</b> {ai_status['database_entries']}</p>
      """

      if not ai_status['ai_enabled'] and not self.ai_chat_available:
          status_text += """
          <br>
          <p><b>To enable AI features:</b></p>
          <ol>
          <li>Get a Gemini API key from Google AI Studio</li>
          <li>Set the GEMINI_API_KEY environment variable</li>
          <li>Restart the application</li>
          </ol>
          """

      QMessageBox.information(self, "AI Status", status_text)

  def show_settings(self):
      QMessageBox.information(self, "Settings", "Settings dialog will be implemented in a future update.")

  def show_about(self):
      ai_text = ""
      if self.ai_chat_available:
          ai_text = "Enhanced AI Edition"
      else:
          ai_status = self.analyzers['bsod'].get_ai_status()
          ai_text = "with AI Enhancement" if ai_status['ai_enabled'] else ""

      theme_text = "Dark Mode" if self.is_dark_mode else "Light Mode"

      about_text = f"""
          <h2>PC Diagnostic Suite Pro {ai_text}</h2>
          <p>Version 2.1.0 - {theme_text}</p>
          <p>A comprehensive tool for diagnosing and fixing computer problems.</p>

          <p><b>Enhanced Features:</b></p>
          <ul>
          <li>💬 Enhanced AI Chat with Alex (conversational AI technician)</li>
          <li>🧙 Diagnostic Wizards for guided troubleshooting</li>
          <li>🧠 Conversation memory and context tracking</li>
          <li>⚡ Quick actions and smart suggestions</li>
          <li>🎯 Adaptive skill level explanations</li>
          </ul>

          <p><b>Diagnostic Modules:</b></p>
          <ul>
          <li>🛑 BSOD Error Analysis</li>
          <li>🔌 Hardware Diagnostics</li>
          <li>🌐 Network Troubleshooting</li>
          </ul>

          <p><b>Additional Features:</b></p>
          <ul>
          <li>🌙 Dark/Light Mode Toggle (Ctrl+T)</li>
          <li>📊 Comprehensive Error Database</li>
          <li>📋 Analysis History & Export</li>
          <li>🔧 Professional UI with theming</li>
          </ul>

          <p>© 2024 Your Company</p>
          """
      QMessageBox.about(self, "About PC Diagnostic Suite", about_text)

  def show_help(self):
      help_text = """
          <h2>PC Diagnostic Suite Pro - Enhanced AI Edition Help</h2>

          <h3>🚀 Getting Started:</h3>
          <p><b>Enhanced AI Chat:</b> Click "Chat with Alex" to start a natural conversation with your AI technician. Alex can help with any computer issue using plain English.</p>

          <p><b>Diagnostic Wizards:</b> Say "start diagnostic wizard" in chat to get step-by-step guided troubleshooting.</p>

          <p><b>Skill Level:</b> Set your technical skill level (beginner/intermediate/expert) to get appropriately detailed explanations.</p>

          <h3>📊 Analysis Modules:</h3>
          <p><b>BSOD Analysis:</b> Enter a STOP code or upload a crash dump file.</p>
          <p><b>Hardware Diagnostics:</b> Test and diagnose hardware components.</p>
          <p><b>Network Issues:</b> Troubleshoot network connectivity problems.</p>

          <h3>💡 Tips:</h3>
          <p><b>Quick Actions:</b> Use the suggested action buttons that appear after AI responses.</p>
          <p><b>Conversation Memory:</b> Alex remembers what you've tried, so you don't need to repeat yourself.</p>
          <p><b>Theme Toggle:</b> Press Ctrl+T to switch between light and dark modes.</p>
          <p><b>Enhanced Chat:</b> Press Ctrl+C to quickly open the enhanced chat window.</p>

          <h3>🔧 Advanced Features:</h3>
          <p><b>Export Reports:</b> Save detailed analysis reports for future reference.</p>
          <p><b>History:</b> Access your previous analyses and conversations.</p>
          <p><b>File Analysis:</b> Upload log files for automated analysis.</p>
          """
      QMessageBox.information(self, "Help", help_text)

  def get_navy_theme(self):
      """Light theme stylesheet"""
      return """
      QWidget {
          background-color: #f8fafc;
          color: #1e293b;
          font-family: 'Segoe UI', 'SF Pro Display', Arial, sans-serif;
      }

      QMainWindow {
          background-color: #f8fafc;
      }

      QMenuBar {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(30, 58, 138, 1.0), stop:1 rgba(59, 130, 246, 0.9));
          color: white;
          border-bottom: 1px solid rgba(59, 130, 246, 0.3);
          padding: 4px;
      }

      QMenuBar::item {
          background-color: transparent;
          padding: 8px 16px;
          border-radius: 4px;
      }

      QMenuBar::item:selected {
          background-color: rgba(255, 255, 255, 0.2);
      }

      QMenu {
          background-color: white;
          border: 1px solid rgba(30, 58, 138, 0.2);
          border-radius: 6px;
          padding: 4px;
      }

      QMenu::item {
          padding: 8px 20px;
          border-radius: 4px;
      }

      QMenu::item:selected {
          background-color: rgba(30, 58, 138, 0.1);
          color: #1e3a8a;
      }

      QStatusBar {
          background-color: white;
          color: #64748b;
          border-top: 1px solid rgba(30, 58, 138, 0.1);
          padding: 4px;
      }

      QGroupBox {
          font-weight: 600;
          border: 2px solid rgba(30, 58, 138, 0.2);
          border-radius: 8px;
          margin-top: 12px;
          padding-top: 12px;
          background-color: white;
      }

      QGroupBox::title {
          subcontrol-origin: margin;
          left: 15px;
          padding: 0 8px;
          color: #1e3a8a;
          background-color: white;
      }

      QPushButton {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(30, 58, 138, 1.0), stop:1 rgba(59, 130, 246, 0.9));
          border: none;
          border-radius: 8px;
          padding: 12px 20px;
          font-size: 14px;
          font-weight: 600;
          color: white;
      }

      QPushButton:hover {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(29, 78, 216, 1.0), stop:1 rgba(37, 99, 235, 0.9));
      }

      QPushButton:pressed {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(30, 64, 175, 1.0), stop:1 rgba(29, 78, 216, 0.9));
      }

      QPushButton:disabled {
          background-color: #e2e8f0;
          color: #94a3b8;
      }

      QLineEdit {
          background-color: white;
          border: 2px solid rgba(30, 58, 138, 0.2);
          border-radius: 8px;
          padding: 12px 16px;
          font-size: 14px;
          color: #1e293b;
      }

      QLineEdit:focus {
          border-color: rgba(59, 130, 246, 0.6);
      }

      QTextEdit {
          background-color: white;
          border: 2px solid rgba(30, 58, 138, 0.2);
          border-radius: 8px;
          padding: 12px;
          font-size: 14px;
          color: #1e293b;
      }

      QListWidget {
          background-color: white;
          border: 2px solid rgba(30, 58, 138, 0.2);
          border-radius: 8px;
          padding: 4px;
      }

      QListWidget::item {
          padding: 12px;
          border-bottom: 1px solid rgba(30, 58, 138, 0.1);
          border-radius: 4px;
          margin: 2px;
      }

      QListWidget::item:selected {
          background-color: rgba(30, 58, 138, 0.1);
          color: #1e3a8a;
      }

      QTabWidget::pane {
          border: 2px solid rgba(30, 58, 138, 0.2);
          border-radius: 8px;
          background-color: white;
      }

      QTabBar::tab {
          background-color: rgba(30, 58, 138, 0.1);
          border: 1px solid rgba(30, 58, 138, 0.2);
          padding: 12px 20px;
          margin-right: 2px;
          border-top-left-radius: 8px;
          border-top-right-radius: 8px;
      }

      QTabBar::tab:selected {
          background-color: white;
          border-bottom-color: white;
      }

      QTabBar::tab:hover {
          background-color: rgba(30, 58, 138, 0.15);
      }

      QProgressBar {
          border: 2px solid rgba(30, 58, 138, 0.2);
          border-radius: 8px;
          text-align: center;
          background-color: white;
      }

      QProgressBar::chunk {
          background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
              stop:0 rgba(30, 58, 138, 1.0), stop:1 rgba(59, 130, 246, 0.8));
          border-radius: 6px;
      }

      QScrollArea {
          border: none;
          background-color: transparent;
      }

      QScrollBar:vertical {
          background-color: rgba(30, 58, 138, 0.1);
          width: 12px;
          border-radius: 6px;
      }

      QScrollBar::handle:vertical {
          background-color: rgba(30, 58, 138, 0.3);
          border-radius: 6px;
          min-height: 20px;
      }

      QScrollBar::handle:vertical:hover {
          background-color: rgba(30, 58, 138, 0.5);
      }
      """

  def get_dark_theme(self):
      """Dark theme stylesheet"""
      return """
      QWidget {
          background-color: #0f172a;
          color: #e2e8f0;
          font-family: 'Segoe UI', 'SF Pro Display', Arial, sans-serif;
      }

      QMainWindow {
          background-color: #0f172a;
      }

      QMenuBar {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(15, 23, 42, 1.0), stop:1 rgba(30, 41, 59, 0.9));
          color: #e2e8f0;
          border-bottom: 1px solid rgba(59, 130, 246, 0.3);
          padding: 4px;
      }

      QMenuBar::item {
          background-color: transparent;
          padding: 8px 16px;
          border-radius: 4px;
      }

      QMenuBar::item:selected {
          background-color: rgba(59, 130, 246, 0.2);
      }

      QMenu {
          background-color: #1e293b;
          border: 1px solid rgba(59, 130, 246, 0.3);
          border-radius: 6px;
          padding: 4px;
      }

      QMenu::item {
          padding: 8px 20px;
          border-radius: 4px;
          color: #e2e8f0;
      }

      QMenu::item:selected {
          background-color: rgba(59, 130, 246, 0.2);
          color: #ffffff;
      }

      QStatusBar {
          background-color: #1e293b;
          color: #94a3b8;
          border-top: 1px solid rgba(59, 130, 246, 0.2);
          padding: 4px;
      }

      QGroupBox {
          font-weight: 600;
          border: 2px solid rgba(59, 130, 246, 0.3);
          border-radius: 8px;
          margin-top: 12px;
          padding-top: 12px;
          background-color: #1e293b;
      }

      QGroupBox::title {
          subcontrol-origin: margin;
          left: 15px;
          padding: 0 8px;
          color: #60a5fa;
          background-color: #1e293b;
      }

      QPushButton {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(59, 130, 246, 1.0), stop:1 rgba(37, 99, 235, 0.9));
          border: none;
          border-radius: 8px;
          padding: 12px 20px;
          font-size: 14px;
          font-weight: 600;
          color: white;
      }

      QPushButton:hover {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(37, 99, 235, 1.0), stop:1 rgba(29, 78, 216, 0.9));
      }

      QPushButton:pressed {
          background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
              stop:0 rgba(29, 78, 216, 1.0), stop:1 rgba(30, 64, 175, 0.9));
      }

      QPushButton:disabled {
          background-color: #374151;
          color: #6b7280;
      }

      QLineEdit {
          background-color: #374151;
          border: 2px solid rgba(59, 130, 246, 0.3);
          border-radius: 8px;
          padding: 12px 16px;
          font-size: 14px;
          color: #e2e8f0;
      }

      QLineEdit:focus {
          border-color: rgba(59, 130, 246, 0.6);
          background-color: #4b5563;
      }

      QTextEdit {
          background-color: #374151;
          border: 2px solid rgba(59, 130, 246, 0.3);
          border-radius: 8px;
          padding: 12px;
          font-size: 14px;
          color: #e2e8f0;
      }

      QListWidget {
          background-color: #374151;
          border: 2px solid rgba(59, 130, 246, 0.3);
          border-radius: 8px;
          padding: 4px;
      }

      QListWidget::item {
          padding: 12px;
          border-bottom: 1px solid rgba(59, 130, 246, 0.2);
          border-radius: 4px;
          margin: 2px;
          color: #e2e8f0;
      }

      QListWidget::item:selected {
          background-color: rgba(59, 130, 246, 0.2);
          color: #ffffff;
      }

      QTabWidget::pane {
          border: 2px solid rgba(59, 130, 246, 0.3);
          border-radius: 8px;
          background-color: #1e293b;
      }

      QTabBar::tab {
          background-color: #374151;
          border: 1px solid rgba(59, 130, 246, 0.3);
          padding: 12px 20px;
          margin-right: 2px;
          border-top-left-radius: 8px;
          border-top-right-radius: 8px;
          color: #e2e8f0;
      }

      QTabBar::tab:selected {
          background-color: #1e293b;
          border-bottom-color: #1e293b;
          color: #ffffff;
      }

      QTabBar::tab:hover {
          background-color: #4b5563;
      }

      QProgressBar {
          border: 2px solid rgba(59, 130, 246, 0.3);
          border-radius: 8px;
          text-align: center;
          background-color: #374151;
          color: #e2e8f0;
      }

      QProgressBar::chunk {
          background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
              stop:0 rgba(59, 130, 246, 1.0), stop:1 rgba(37, 99, 235, 0.8));
          border-radius: 6px;
      }

      QScrollArea {
          border: none;
          background-color: transparent;
      }

      QScrollBar:vertical {
          background-color: #374151;
          width: 12px;
          border-radius: 6px;
      }     

      QScrollBar::handle:vertical {
          background-color: #6b7280;
          border-radius: 6px;
          min-height: 20px;
      }

      QScrollBar::handle:vertical:hover {
          background-color: #9ca3af;
      }
      """

  def load_file_for_page(self, analyzer_type):
      """Load file for specific page"""
      file_path, _ = QFileDialog.getOpenFileName(
          self, "Select Log File", "",
          "Log Files (*.txt *.log *.dmp);;All Files (*)"
      )

      if file_path:
          page_index = self.get_page_index_for_analyzer(analyzer_type)
          widgets = self.page_widgets.get(page_index, {})

          if 'file_label' in widgets:
              widgets['file_label'].setText(f"Selected: {os.path.basename(file_path)}")
              widgets['file_label'].setStyleSheet("color: #059669; font-weight: bold;")

          # Set current analyzer and start analysis
          self.current_analyzer = self.analyzers[analyzer_type]
          self.start_analysis("file", file_path)

  def closeEvent(self, event):
      """Handle application close event"""
      # Save settings
      self.settings.setValue("dark_mode", self.is_dark_mode)

      # Close any open chat windows
      if hasattr(self, 'chat_window'):
          self.chat_window.close()

      event.accept()


def main():
  app = QApplication(sys.argv)
  app.setApplicationName("PC Diagnostic Suite Pro")
  app.setApplicationVersion("2.1.0")

  # Set application icon if available
  try:
      app.setWindowIcon(QIcon("icon.ico"))
  except:
      pass

  # Create and show the main window
  window = DiagnosticSuite()
  window.show()

  sys.exit(app.exec())


if __name__ == "__main__":
  main()
