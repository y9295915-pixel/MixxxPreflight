from pathlib import Path
import os, subprocess, time, shutil
import win32api,win32con,win32gui,win32process

def verify(exe,db):
    folder=db.parent/'Mixxx'
    folder.mkdir()
    shutil.copy2(db,folder/db.name)

    def windows():
        items=[]
        def visit(h,_):
            if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h)=='演出前检查 · Mixxx':
                pid=win32process.GetWindowThreadProcessId(h)[1]
                handle=win32api.OpenProcess(0x410,False,pid)
                if Path(win32process.GetModuleFileNameEx(handle,0)).samefile(exe):items.append(h)
        win32gui.EnumWindows(visit,None)
        return items
    assert not windows(), 'Close existing test executable before running'
    proc=subprocess.Popen([str(exe)],env=dict(os.environ,LOCALAPPDATA=str(db.parent)))
    try:
        for _ in range(100):
            handles=windows()
            if handles:break
            time.sleep(.1)
        assert len(handles)==1
        window=handles[0]
        time.sleep(.5)
        def key(vk):
            frame=win32gui.GetWindow(window,win32con.GW_CHILD)
            win32gui.PostMessage(frame,win32con.WM_KEYDOWN,vk,1)
            win32gui.PostMessage(frame,win32con.WM_KEYUP,vk,0xC0000001)
            time.sleep(.15)
        for i in range(3):key(9)
        key(32)
        time.sleep(1)
        key(9)
        key(32)
        for _ in range(40):
            popups=[]
            def popup(h,_):
                if win32process.GetWindowThreadProcessId(h)[1]==win32process.GetWindowThreadProcessId(window)[1] and win32gui.GetClassName(h)=='#32770':
                    popups.append(h)
            win32gui.EnumWindows(popup,None)
            dialog=popups[0] if popups else window
            if dialog!=window and win32gui.GetWindowText(dialog)=='导出前提醒':break
            time.sleep(.1)
        print(win32gui.GetWindowText(dialog))
        assert dialog!=window and win32gui.GetWindowText(dialog)=='导出前提醒'
        texts=[]
        win32gui.EnumChildWindows(dialog,lambda h,_:texts.append(win32gui.GetWindowText(h)),None)
        assert any("有 4 首" in text for text in texts),texts
        win32gui.PostMessage(dialog,win32con.WM_COMMAND,win32con.IDNO,0)
        time.sleep(.3)
        assert not win32gui.IsWindow(dialog)
        assert not list(folder.glob('Mixxx-*'))
        print('PASS Windows release scan, warning and cancel')
    finally:
        for h in windows():win32gui.PostMessage(h,win32con.WM_CLOSE,0,0)
        try:proc.wait(timeout=6)
        except subprocess.TimeoutExpired:proc.terminate()

