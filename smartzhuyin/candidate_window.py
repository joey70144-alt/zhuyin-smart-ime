"""A keyboard-only, nonactivating Windows candidate popup. No input hooks."""
import os
import threading


class MemoryPopup:
    """Non-Windows test adapter; never claims to create a native window."""
    def __init__(self):
        self.status='not-windows';self.owner=None;self.items=();self.selected=0
    def show(self,owner,items,selected,title):
        self.owner=owner;self.items=tuple(items);self.selected=selected
    def hide(self,owner):
        if self.owner==owner:self.items=();self.owner=None


class WindowsPopup:
    UPDATE=0x8001
    def __init__(self):
        self.lock=threading.Lock();self.hwnd=None;self.owner=None
        self.snapshot=((),0,'',(50,50));self.status='starting'
        threading.Thread(target=self.run,name='SmartZhuyinCandidates',daemon=True).start()

    def anchor(self):
        import ctypes as C
        from ctypes import wintypes as W
        class GUI(C.Structure):
            _fields_=[('cbSize',W.DWORD),('flags',W.DWORD),('active',W.HWND),('focus',W.HWND),
                      ('capture',W.HWND),('menu',W.HWND),('move',W.HWND),('caret',W.HWND),('rect',W.RECT)]
        user=C.WinDLL('user32',use_last_error=True)
        user.GetGUIThreadInfo.argtypes=[W.DWORD,C.POINTER(GUI)]
        user.ClientToScreen.argtypes=[W.HWND,C.POINTER(W.POINT)]
        user.GetCursorPos.argtypes=[C.POINTER(W.POINT)]
        info=GUI();info.cbSize=C.sizeof(info)
        point=W.POINT()
        if user.GetGUIThreadInfo(0,C.byref(info)) and info.caret:
            point.x,point.y=info.rect.left,info.rect.bottom+4
            if user.ClientToScreen(info.caret,C.byref(point)):return (point.x,point.y)
        user.GetCursorPos(C.byref(point))
        return (point.x+12,point.y+18)

    def show(self,owner,items,selected,title):
        try:point=self.anchor()
        except Exception:point=(50,50)
        with self.lock:
            self.owner=owner;self.snapshot=(tuple(items),selected,title,point)
        self.post()
    def hide(self,owner):
        with self.lock:
            if self.owner!=owner:return
            self.owner=None;self.snapshot=((),0,'',(50,50))
        self.post()
    def post(self):
        if self.hwnd:
            self.user.PostMessageW(self.hwnd,self.UPDATE,0,0)

    def run(self):
        import ctypes as C
        from ctypes import wintypes as W
        try:
            user=C.WinDLL('user32',use_last_error=True);gdi=C.WinDLL('gdi32',use_last_error=True)
            kernel=C.WinDLL('kernel32',use_last_error=True);self.user=user
            PTR=C.c_void_p;RESULT=C.c_ssize_t
            PROC=C.WINFUNCTYPE(RESULT,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
            class WC(C.Structure):
                _fields_=[('style',W.UINT),('proc',PROC),('clsExtra',C.c_int),('wndExtra',C.c_int),
                          ('instance',W.HINSTANCE),('icon',W.HICON),('cursor',W.HANDLE),
                          ('background',W.HBRUSH),('menu',W.LPCWSTR),('name',W.LPCWSTR)]
            class PAINT(C.Structure):
                _fields_=[('dc',W.HDC),('erase',W.BOOL),('rect',W.RECT),('restore',W.BOOL),('update',W.BOOL),('reserved',C.c_byte*32)]
            class MONITOR(C.Structure):
                _fields_=[('size',W.DWORD),('monitor',W.RECT),('work',W.RECT),('flags',W.DWORD)]
            kernel.GetModuleHandleW.argtypes=[W.LPCWSTR];kernel.GetModuleHandleW.restype=W.HMODULE
            user.RegisterClassW.argtypes=[C.POINTER(WC)];user.RegisterClassW.restype=W.WORD
            user.CreateWindowExW.argtypes=[W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,W.HMENU,W.HINSTANCE,PTR]
            user.CreateWindowExW.restype=W.HWND
            user.DefWindowProcW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM];user.DefWindowProcW.restype=RESULT
            user.PostMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
            user.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
            user.ShowWindow.argtypes=[W.HWND,C.c_int]
            user.InvalidateRect.argtypes=[W.HWND,C.POINTER(W.RECT),W.BOOL]
            user.GetClientRect.argtypes=[W.HWND,C.POINTER(W.RECT)]
            user.BeginPaint.argtypes=[W.HWND,C.POINTER(PAINT)];user.BeginPaint.restype=W.HDC
            user.EndPaint.argtypes=[W.HWND,C.POINTER(PAINT)]
            user.FillRect.argtypes=[W.HDC,C.POINTER(W.RECT),W.HBRUSH]
            user.GetMessageW.argtypes=[C.POINTER(W.MSG),W.HWND,W.UINT,W.UINT];user.GetMessageW.restype=W.BOOL
            user.TranslateMessage.argtypes=[C.POINTER(W.MSG)]
            user.DispatchMessageW.argtypes=[C.POINTER(W.MSG)];user.DispatchMessageW.restype=RESULT
            user.MonitorFromPoint.argtypes=[W.POINT,W.DWORD];user.MonitorFromPoint.restype=W.HANDLE
            user.GetMonitorInfoW.argtypes=[W.HANDLE,C.POINTER(MONITOR)]
            gdi.CreateSolidBrush.argtypes=[W.DWORD];gdi.CreateSolidBrush.restype=W.HBRUSH
            gdi.DeleteObject.argtypes=[W.HANDLE]
            gdi.SelectObject.argtypes=[W.HDC,W.HANDLE];gdi.SelectObject.restype=W.HANDLE
            gdi.SetTextColor.argtypes=[W.HDC,W.DWORD];gdi.SetBkMode.argtypes=[W.HDC,C.c_int]
            gdi.TextOutW.argtypes=[W.HDC,C.c_int,C.c_int,W.LPCWSTR,C.c_int]
            gdi.CreateFontW.argtypes=[C.c_int]*5+[W.DWORD]*8+[W.LPCWSTR];gdi.CreateFontW.restype=W.HANDLE
            white=gdi.CreateSolidBrush(0x00FFFFFF);blue=gdi.CreateSolidBrush(0x00B8752D)
            font=gdi.CreateFontW(-20,0,0,0,400,0,0,0,1,0,0,5,0,'Microsoft JhengHei')
            def text(dc,x,y,value):gdi.TextOutW(dc,x,y,value,len(value.encode('utf-16-le'))//2)
            def update(hwnd):
                with self.lock:items,selected,title,point=self.snapshot
                if not items:
                    user.ShowWindow(hwnd,0);return
                width=min(640,max(360,max(len(v) for v in items)*22+90))
                height=40+len(items)*30
                x,y=point;monitor=MONITOR();monitor.size=C.sizeof(monitor)
                handle=user.MonitorFromPoint(W.POINT(x,y),2)
                if user.GetMonitorInfoW(handle,C.byref(monitor)):
                    work=monitor.work
                    x=max(work.left,min(x,work.right-width))
                    if y+height>work.bottom:y=max(work.top,y-height-28)
                    y=max(work.top,min(y,work.bottom-height))
                user.SetWindowPos(hwnd,W.HWND(-1),x,y,width,height,0x0010|0x0040)
                user.InvalidateRect(hwnd,None,True)
            def callback(hwnd,msg,wp,lp):
                try:
                    if msg==self.UPDATE:update(hwnd);return 0
                    if msg==0x0021:return 3  # MA_NOACTIVATE
                    if msg==0x0014:return 1
                    if msg==0x000F:
                        paint=PAINT();dc=user.BeginPaint(hwnd,C.byref(paint))
                        try:
                            rect=W.RECT();user.GetClientRect(hwnd,C.byref(rect));user.FillRect(dc,C.byref(rect),white)
                            previous=gdi.SelectObject(dc,font);gdi.SetBkMode(dc,1)
                            with self.lock:items,selected,title,point=self.snapshot
                            gdi.SetTextColor(dc,0x00555555);text(dc,10,7,title)
                            for i,value in enumerate(items):
                                top=36+i*30;row=W.RECT(4,top-2,rect.right-4,top+27)
                                if i==selected:user.FillRect(dc,C.byref(row),blue)
                                gdi.SetTextColor(dc,0x00FFFFFF if i==selected else 0x00222222)
                                text(dc,10,top,'F'+str(i+1)+'  '+value)
                            gdi.SelectObject(dc,previous)
                        finally:user.EndPaint(hwnd,C.byref(paint))
                        return 0
                except Exception:
                    self.status='paint-error'
                return user.DefWindowProcW(hwnd,msg,wp,lp)
            self.callback=PROC(callback)
            name='SmartZhuyinCandidates_'+str(os.getpid())
            instance=kernel.GetModuleHandleW(None)
            wc=WC();wc.proc=self.callback;wc.instance=instance;wc.background=white;wc.name=name
            if not user.RegisterClassW(C.byref(wc)):raise C.WinError(C.get_last_error())
            # WS_EX_NOACTIVATE | TOOLWINDOW | TOPMOST, WS_POPUP | WS_BORDER.
            self.hwnd=user.CreateWindowExW(0x08000000|0x80|0x8,name,'智慧注音選字',0x80000000|0x00800000,0,0,360,100,None,None,instance,None)
            if not self.hwnd:raise C.WinError(C.get_last_error())
            self.status='ready';self.post()
            msg=W.MSG()
            while user.GetMessageW(C.byref(msg),None,0,0)>0:
                user.TranslateMessage(C.byref(msg));user.DispatchMessageW(C.byref(msg))
            for obj in [font,white,blue]:gdi.DeleteObject(obj)
        except Exception as error:
            self.status='error:'+type(error).__name__+':'+str(error)

_popup=None
_lock=threading.Lock()
def get_popup():
    global _popup
    with _lock:
        if _popup is None:_popup=WindowsPopup() if os.name=='nt' else MemoryPopup()
        return _popup


if __name__=='__main__':
    import time
    popup=get_popup()
    if os.name!='nt':
        print('此視窗測試僅適用 Windows。')
        raise SystemExit(1)
    popup.show('demo',['電子','靛紫','點子'],0,'選字視窗測試（約 8 秒）')
    time.sleep(1)
    print('候選視窗狀態：'+popup.status,flush=True)
    time.sleep(7)
    popup.hide('demo')
    if popup.status!='ready':raise SystemExit(1)
