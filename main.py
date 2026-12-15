from PyQt5.QtWidgets import (QApplication, QWidget, QLineEdit, QLabel, QPushButton, QComboBox,
                             QHBoxLayout, QVBoxLayout, QProgressBar, QSpinBox, QCheckBox, QFileDialog)
from PyQt5.QtCore import QThread, Qt, QTimer
from PyQt5.QtGui import QIcon
from worker import CheckFFMPEG, ConvertWorker
from data import Data
from utils import *
import sys
import os


class Tool(QWidget):
    def __init__(self):
        super().__init__()
        self.initData()
        self.apply_style()
        self.resize(300, 410)
        self.spalsh_screen()
        self.setWindowTitle("Video converter")
        self.setWindowIcon(QIcon("images/icon.ico"))
    
    def initData(self):
        """Create variables and default data"""
        self.data = Data()
        self.data.get('input', os.path.join('C:/Users', os.getlogin(), 'Videos/').replace('\\', '/'))
        self.data.get('output', os.path.join('C:/Users', os.getlogin(), 'Videos/').replace('\\', '/'))
        self.data.get('replace', False)
        self.files_selected = []
        self.failed_files = []
        self.has_error = False
        self.converting = False
    
    def initUI(self):
        def keep_resolution(state):
            """When self.keep_resolution_chb is toggled"""
            self.resolution_cbx.setDisabled(bool(state))
            self.data.save('keep_resolution', bool(state))

        def use_same_parameter(state):
            """When self.reuse_settings_chb is toggled"""
            self.data.save('reuse_parameters', state)
            if self.files_selected:
                if state:
                    change_convert_btn_label(self.convert_btn)
                else:
                    change_convert_btn_label(self.convert_btn, self.files_selected[0], cancel_btn=self.cancel_btn)

        def replace_file(state):
            """When replace_file_chx is toggled"""
            self.data.save('replace', state)

        layout = QVBoxLayout(self)

        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setText("0 files selected")
        self.input_field.setReadOnly(True)
        input_btn = QPushButton("Open")
        input_btn.setToolTip("Select a video file")
        input_btn.clicked.connect(self.open)
        input_layout.addWidget(self.input_field)
        input_layout.addWidget(input_btn)

        replace_file_chx = QCheckBox("Replace file")
        replace_file_chx.setChecked(False)
        replace_file_chx.toggled.connect(replace_file)
        replace_file_chx.setToolTip("Delete the original file, no undo, USE WITH PRECAUTION")
        output_layout = QHBoxLayout()
        self.output_field = QLineEdit()
        self.output_field.setText(self.data.get('output'))
        self.output_field.setToolTip(self.data.get('output'))
        self.output_field.setReadOnly(True)
        output_btn = QPushButton("Change")
        output_btn.clicked.connect(self.change_output)
        output_layout.addWidget(self.output_field)
        output_layout.addWidget(output_btn)

        quality_cbx = QSpinBox()
        quality_cbx.setRange(1, 51)
        quality_cbx.setValue(self.data.get('quality', 30))
        quality_cbx.setToolTip("Higher quality outputs smaller files\n28 good, 51 worst")
        quality_cbx.valueChanged.connect(lambda x: self.data.save('quality', x))
        self.resolution_cbx = QComboBox()
        self.resolution_opt = ["1920x1080", "1366x768", "1280x720", "960x540", "850x480", "640x360", "426x240", "256x144"]
        self.resolution_cbx.addItems(self.resolution_opt)
        self.resolution_cbx.setCurrentText(self.data.get('resolution', '1280x720'))
        self.resolution_cbx.currentTextChanged.connect(lambda x: self.data.save('resolution', x))
        self.resolution_cbx.setToolTip("Resolution of the video")
        self.resolution_cbx.setDisabled(self.data.get('keep_resolution', False))
        self.keep_resolution_chb = QCheckBox("Keep resolution")
        self.keep_resolution_chb.setChecked(self.data.get('keep_resolution', False))
        self.keep_resolution_chb.toggled.connect(keep_resolution)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setValue(0)
        self.status_lb = QLabel("fps: 0      elapsed: 0:00:00.00")
        self.reuse_settings_chb = QCheckBox("Use the same parameters for every videos")
        self.reuse_settings_chb.setChecked(self.data.get('reuse_parameters', True))
        self.reuse_settings_chb.toggled.connect(use_same_parameter)
        self.convert_btn = QPushButton("Convert")
        self.convert_btn.setToolTip("Start converting video to mp4 with ffmpeg")
        self.convert_btn.clicked.connect(self.convert)
        self.cancel_btn = QPushButton("Cancel this task")
        self.cancel_btn.setObjectName("cancel_btn")
        self.cancel_btn.clicked.connect(self.cancel_task)
        self.info = QPushButton("")
        self.info.setObjectName("error")
        self.info.clicked.connect(self.open_log)
        self.info.hide()

        layout.addWidget(QLabel("File:"))
        layout.addLayout(input_layout)
        layout.addWidget(QLabel("Quality:"))
        layout.addWidget(quality_cbx)
        layout.addWidget(QLabel("Resolution:"))
        layout.addWidget(self.keep_resolution_chb)
        layout.addWidget(self.resolution_cbx)
        layout.addWidget(QLabel("Output:"))
        layout.addWidget(replace_file_chx)
        layout.addLayout(output_layout)
        layout.addWidget(self.status_lb)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.reuse_settings_chb)
        layout.addWidget(self.convert_btn)
        layout.addWidget(self.cancel_btn)
        layout.addWidget(self.info)

        self.cancel_btn.hide()
    
    def spalsh_screen(self):
        """Show loading screen and show error message if ffmpeg is not found"""
        def checked(ffmpeg):
            """When self.checking_worker finished its task"""
            self.timer.stop()
            QWidget().setLayout(self.layout())
            if not ffmpeg:
                layout = QVBoxLayout(self)
                label = QLabel("ffmpeg is not installed or not in PATH\n\nDownload it at https://ffmpeg.org/download.html")
                label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                button = QPushButton("OK")
                button.clicked.connect(self.close)
                layout.addWidget(label)
                layout.addWidget(button)
            else:
                self.initUI()
        
        def loading():
            """Animate 'Loading...' text"""
            if self.checking_label.text() == "Loading ...":
                self.checking_label.setText("Loading .")
                self.checking_label.show()
            elif self.checking_label.text() == "Loading ..":
                self.checking_label.setText("Loading ...")
            elif self.checking_label.text() == "Loading .":
                self.checking_label.setText("Loading ..")

        layout = QVBoxLayout(self)
        self.checking_label = QLabel("Loading ...")
        self.timer = QTimer()
        self.timer.timeout.connect(loading)
        self.timer.start(500)
        layout.addWidget(self.checking_label, alignment=Qt.AlignmentFlag.AlignCenter)
        self.show()

        self.checking_thread = QThread()
        self.checking_worker = CheckFFMPEG()
        self.checking_worker.moveToThread(self.checking_thread)
        self.checking_thread.started.connect(self.checking_worker.run)
        self.checking_worker.finished.connect(checked)
        self.checking_thread.start()

    def set_resolution_duration(self, file):
        resolution, self.duration = get_info(file)
        if resolution not in self.resolution_opt:
            self.resolution_cbx.addItem(resolution)
        self.resolution_cbx.setCurrentText(resolution)

    def open(self):
        if not self.converting:
            files = QFileDialog.getOpenFileNames(self, "Open files", self.data.get('input'), """Video files (*.mp4;*.avi;*.mkv;*.3gp)""")[0]
            if files:
                self.data.save('input', get_path(files[0]))
                self.data.save('output', get_path(files[0]))
                self.output_field.setText(get_path(files[0]))
                self.input_field.setText(f"{len(files)} files selected")
                self.input_field.setToolTip(get_path(files[0]))
                self.files_selected = files
                self.set_resolution_duration(files[0])
                if self.reuse_settings_chb.isChecked():
                    change_convert_btn_label(self.convert_btn)
                else:
                    change_convert_btn_label(self.convert_btn, files[0], cancel_btn=self.cancel_btn)
            else:
                self.files_selected = []
                self.input_field.setText("0 files selected")
    
    def change_output(self):
        path = QFileDialog.getExistingDirectory(self, "Change output", self.data.get('output'))
        if path:
            self.data.save('output', path)
            self.output_field.setText(path)
            self.output_field.setToolTip(path)
    
    def show_error(self):
        """Show how many files failed"""
        if len(self.failed_files) > 0:
            self.info.show()
            self.has_error = True
            self.info.setText(f"Failed to convert {len(self.failed_files)} files")
            files = ""
            if len(self.failed_files) == 1:
                self.info.setToolTip(self.failed_files[0])
            elif len(self.failed_files) > 1:
                for file in self.failed_files[:-1]:
                    files += file + "\n"
                files += self.failed_files[-1]
                self.info.setToolTip(files)
        else:
            self.info.hide()
            self.has_error = False
            self.info.setText("")
            self.info.setToolTip(None)
        self.failed_files = []
    
    def open_log(self):
        if self.has_error:
            os.startfile(os.path.join(os.getcwd(), "ffmpeg_log.txt"))
            self.show_error()

    def convert(self):
        def finished():
            self.cancel_btn.hide()
            self.convert_btn.show()
            self.convert_btn.setEnabled(1)
            change_convert_btn_label(self.convert_btn, default=True)
            self.convert_thread.started.disconnect()
            self.worker.progress_signal.disconnect()
            self.worker.info_signal.disconnect()
            self.worker.finished_signal.disconnect()
            self.worker.deleteLater()
            self.convert_thread.quit()
            if not self.convert_thread.wait(250):
                self.convert_thread.terminate()
                self.convert_thread.wait()
            self.convert_thread.deleteLater()
            self.convert()
        
        try:
            if self.converting:
                self.input_field.setText(f"{len(self.files_selected)} files remaining")
                file = self.files_selected[0]
                change_convert_btn_label(self.convert_btn, file, cancel_btn=self.cancel_btn)
                if self.keep_resolution_chb.isChecked():
                    self.set_resolution_duration(file)
                if self.reuse_settings_chb.isChecked():
                    self.files_selected.pop(0)
                    self.converting = True
                else:
                    self.converting = False
                    return 0
            else:
                self.input_field.setText(f"{len(self.files_selected)} files remaining")
                file = self.files_selected.pop(0)
                self.converting = True
        except IndexError:
            self.input_field.setText("0 files selected")
            self.show_error()
            change_convert_btn_label(self.convert_btn, default=True)
            self.files_selected = []
            self.converting = False
            return 0
        self.convert_btn.hide()
        self.cancel_btn.show()
        self.convert_btn.setDisabled(1)
        self.convert_thread = QThread()
        self.worker = ConvertWorker(file, self.duration)
        self.worker.moveToThread(self.convert_thread)

        self.worker.progress_signal.connect(self.progress_bar.setValue)
        self.worker.info_signal.connect(self.status_lb.setText)
        self.worker.finished_signal.connect(finished)
        self.worker.failed_signal.connect(self.failed_files.append)
        self.convert_thread.started.connect(self.worker.run)

        self.convert_thread.start()
        self.input_field.deselect()
    
    def cancel_task(self):
        self.worker.kill()
        self.convert_btn.show()
        self.cancel_btn.hide()

    def closeEvent(self, event):
        if self.converting:
            try:
                self.worker.kill()
            except ValueError:
                pass
        self.data.save('replace', False)
        self.close()

    def apply_style(self):
        try:
            with open("style.qss", "r") as file:
                self.setStyleSheet(file.read())
        except:
            pass


app = QApplication(sys.argv)
window = Tool()
window.show()
sys.exit(app.exec())