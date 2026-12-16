from PyQt5.QtCore import QObject, pyqtSignal, QTimer
from data import Data
from utils import remap
import subprocess
import datetime
import re
import os

class CheckFFMPEG(QObject):
    """Check if ffmpeg is accessible"""
    finished = pyqtSignal(bool)
    def __init__(self):
        super().__init__()
    
    def run(self):
        def check_encode(encode):
            """Verify if the encoding is supported, True if yes, False if no"""
            cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1", "-c:v", encode, "-f", "null", "-"]
            return subprocess.run(cmd, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW).returncode == 0
        
        try:
            encode = ["h264_nvenc", "h264_qsv", "h264_amf", "libx264"]      #NVIDIA   INTEL   AMD   CPU
            cmd = [["-rc", "vbr", "-b:v", "0", "-cq"], ["-look_ahead", "1", "-global_quality"], ["-rc", "-qvbr", "-qvbr_quality_level"], ["-crf"]]       #Quality
            for i in encode:
                if check_encode(i):
                    Data().save("encode", i)
                    Data().save("quality_cmd", cmd[encode.index(i)])
                    break

            self.finished.emit(True)
        except FileNotFoundError:
            self.finished.emit(False)

class ConvertWorker(QObject):
    """Convert one video"""
    progress_signal = pyqtSignal(int)
    info_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()
    failed_signal = pyqtSignal(str)

    def __init__(self, file:str, duration:str):
        super().__init__()
        self.timer = QTimer()
        self.data = Data()
        self.file = file
        self.duration = duration
        self.new_name = ""
        self.killed = False
    
    def kill(self):
        """Cancel the task and delete the file"""
        self.proc.kill()
        self.killed = True
    
    def run(self):
        tries = 1

        def get_progress(time):

            time_fmt = "%H:%M:%S"
            current = datetime.datetime.strptime(time, time_fmt) - datetime.datetime.strptime('00:00:00', time_fmt)
            total = datetime.datetime.strptime(self.duration, time_fmt) - datetime.datetime.strptime('00:00:00', time_fmt)
            
            return remap(current.total_seconds(), 0, total.total_seconds())

        self.new_name = self.data.get('output') + self.file[self.file.rfind('/'):self.file.rfind('.')] + "_converted" + ".mp4"
        if os.path.isfile(self.new_name):
            i = 1
            while os.path.isfile(self.data.get('output') + self.file[self.file.rfind('/'):self.file.rfind('.')] + f"_converted-{i}" + ".mp4"):
                i += 1
            self.new_name = self.data.get('output') + self.file[self.file.rfind('/'):self.file.rfind('.')] + f"_converted-{i}" + ".mp4"
        
        command = ["ffmpeg", "-i", self.file, "-vf", "scale="+self.data.get('resolution').replace('x', ':'), "-c:v", Data().get("encode")]+self.data.get('quality_cmd')+[str(self.data.get('quality')), self.new_name]
        
        while tries < 3:
            self.proc = subprocess.Popen(command, stderr=subprocess.PIPE, text=True, bufsize=1, creationflags=subprocess.CREATE_NO_WINDOW)
            success = False
            log = ""
            while True:
                try:
                    for line in self.proc.stderr:
                        time = re.search(r"time=\d\d:\d\d:\d\d.\d\d", line)
                        fps = re.search(r"fps=......", line)
                        elapsed = re.search(r"elapsed=..........", line)
                        if None not in (time, fps):
                            time = time.group(0)[5:13].strip()
                            self.progress_signal.emit(get_progress(time))
                            fps = fps.group(0)[4:fps.group(0).find('q')-1].strip()
                            elapsed = elapsed.group(0)[8:]
                            self.info_signal.emit(f"fps: {fps}      elapsed: {elapsed}")
                            success = True
                        print(line)
                        log += line
                    break
                except UnicodeDecodeError:
                    continue
            if not success:
                if tries == 1:
                    command = ["ffmpeg", "-i", self.file, "-vf", "scale="+self.data.get('resolution').replace('x', ':'), "-c:v", Data().get("encode")]+self.data.get('quality_cmd')+[str(self.data.get('quality')), "-ac", "6", self.new_name]
                    self.proc.kill()
                    log = ""
                    try:
                        os.remove(self.new_name)
                    except FileNotFoundError:
                        pass
                elif tries == 2:
                    command = ["ffmpeg", "-i", self.file, "-vf", "scale="+self.data.get('resolution').replace('x', ':'), "-c:v", Data().get("encode")]+self.data.get('quality_cmd')+[str(self.data.get('quality')), "-channel_layout", "5.1", self.new_name]
                    self.proc.kill()
                    log = ""
                    try:
                        os.remove(self.new_name)
                    except FileNotFoundError:
                        pass
                tries += 1
            else:
                break

        if success and not self.killed:
            if self.data.get('replace'):
                try:
                    os.remove(self.file)
                except FileNotFoundError:
                    pass
                os.rename(self.new_name, self.file)
        elif success and self.killed:
            try:
                os.remove(self.new_name)
            except FileNotFoundError:
                pass
        else:
            self.failed_signal.emit(self.file)
            with open("ffmpeg_log.txt", "a") as log_file:
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                log_file.write(f"\n\n\n#-#-#-#-#-#-#-#-#-#-#-#-[{now}]-#-#-#-#-#-#-#-#-#-#-#-#\n\ncommand: {' '.join(command)}\n---------------------------------------------------------------------\n\n")
                log_file.write(log)
                log_file.write("\n#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#")
                try:
                    os.remove(self.new_name)
                except FileNotFoundError:
                    pass

        self.proc.wait()
        self.info_signal.emit(f"fps: 0      elapsed: 00:00:00.00")
        self.finished_signal.emit()
        self.progress_signal.emit(0)

        if self.killed:
            try:
                os.remove(self.new_name)
            except FileNotFoundError:
                pass