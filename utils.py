from PyQt5.QtWidgets import QPushButton
import re, subprocess

def remap(value, fromMin, fromMax, toMin=0, toMax=100):
    """Remap a value, used for the progress bar"""
    try:
        oldRange = fromMax - fromMin
        newRange = toMax - toMin
        ratio = (value-fromMin) / oldRange
        return int(toMin + (ratio*newRange))
    except:
        return toMax

def get_filename(file:str, max=40):
    """Returns the filename as '...filename' if the character number exceed 'max'"""
    filename = file[file.rfind('/')+1:file.rfind('.')]
    if len(filename) > max:
        filename = "..."+filename[-max:].strip()
    return filename

def change_convert_btn_label(convert_btn:QPushButton, file:str=None, default=False, cancel_btn:QPushButton=None):
    """Change the button 'Convert' label and the 'Cancel this task' button tooltip. If 'default' is true label is 'Convert', if 'file' is None label is 'Convert all'"""
    if default:
        label = "Convert"
        tooltip = "Start converting video to mp4 with ffmpeg"
    elif file is None:
        label = "Convert all"
        tooltip = "Convert all videos using the same parameters"
    else:
        label = "Convert   \""+get_filename(file)+"\""
        tooltip = file
        if cancel_btn:
            cancel_btn.setToolTip(get_filename(file))
    convert_btn.setToolTip(tooltip)
    convert_btn.setText(label)

def get_info(file:str):
    """Return (resolution, duration)"""
    info = subprocess.run(['ffmpeg', '-i', file], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    for pattern in [r"\d\d\d\dx\d\d\d\d", r"\d\d\dx\d\d\d\d", r"\d\d\d\dx\d\d\d", r"\d\d\dx\d\d\d"]:
        resolution = re.search(pattern, str(info.stderr))
        if resolution:
            resolution = resolution.group(0).strip()
            break

    duration = re.search(r"Duration: \d\d:\d\d:\d\d.\d\d", str(info.stderr))
    if duration is not None:
        duration = duration.group(0)[10:18].strip()

    return (resolution, duration)

def get_path(file:str):
    """Returns the path of a file"""
    file = file.replace('\\', '/')
    path = file[:file.rfind('/')]
    return path