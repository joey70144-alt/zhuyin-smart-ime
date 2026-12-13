"""AI-assisted experimental TSF profile registration for installed PIME.
No DLL registration, default input method change, or PIME-wide unregister.
"""
import argparse
import ctypes as C
import json
import os
from pathlib import Path
import sys
import uuid

PIME_CLSID = '35F67E9D-A54D-4177-9697-8B0AB71A9E04'
PROFILE_GUID = 'B015D695-188F-4DAB-9E48-B47B650B8CF7'
PROFILES_CLSID = '33C53A50-F456-4884-B049-85FD643ECFED'
PROFILES_IID = '1F02B6C5-7842-4EE6-8A0B-9A24183A95CA'
LANGID = 0x0404
# Indices verified against Microsoft's msctf.h ITfInputProcessorProfilesVtbl.
ADD_PROFILE, REMOVE_PROFILE, ENABLE_PROFILE, IS_ENABLED = 5, 6, 17, 18

class GUID(C.Structure):
    _fields_ = [('data', C.c_ubyte * 16)]
    def __init__(self, text):
        super().__init__()
        C.memmove(C.addressof(self), uuid.UUID(text).bytes_le, 16)

def check(hr, operation):
    if hr < 0:
        raise OSError(f'{operation} 失敗：HRESULT 0x{hr & 0xffffffff:08X}')
    return hr

def pime_root():
    for name in ('ProgramFiles(x86)', 'ProgramFiles'):
        value = os.environ.get(name)
        if value and (Path(value)/'PIME'/'PIMELauncher.exe').is_file():
            return Path(value)/'PIME'
    raise RuntimeError('找不到預設位置的 PIME；請確認已安裝官方 beta6。')

class Profiles:
    def __enter__(self):
        if os.name != 'nt':
            raise RuntimeError('此工具僅能在 Windows 執行。')
        self.ole = C.WinDLL('ole32')
        self.ole.CoInitializeEx.argtypes = [C.c_void_p,C.c_uint32]
        self.ole.CoInitializeEx.restype = C.c_int32
        hr = self.ole.CoInitializeEx(None,2)
        self.uninitialize = hr in (0,1)
        if hr != -2147417850:
            check(hr,'初始化 COM')
        self.pointer = C.c_void_p()
        pg = C.POINTER(GUID)
        self.ole.CoCreateInstance.argtypes = [pg,C.c_void_p,C.c_uint32,pg,C.POINTER(C.c_void_p)]
        self.ole.CoCreateInstance.restype = C.c_int32
        try:
            check(self.ole.CoCreateInstance(C.byref(GUID(PROFILES_CLSID)),None,1,
                C.byref(GUID(PROFILES_IID)),C.byref(self.pointer)), '取得 TSF 設定介面')
        except Exception:
            if self.uninitialize:self.ole.CoUninitialize()
            raise
        return self
    def call(self,index,types,*args):
        table=C.cast(self.pointer,C.POINTER(C.POINTER(C.c_void_p))).contents
        fn=C.WINFUNCTYPE(C.c_int32,C.c_void_p,*types)(table[index])
        return fn(self.pointer,*args)
    def __exit__(self,*args):
        table=C.cast(self.pointer,C.POINTER(C.POINTER(C.c_void_p))).contents
        C.WINFUNCTYPE(C.c_uint32,C.c_void_p)(table[2])(self.pointer)
        if self.uninitialize:self.ole.CoUninitialize()
    def common(self):
        return [C.POINTER(GUID),C.c_uint16,C.POINTER(GUID)], [C.byref(GUID(PIME_CLSID)),LANGID,C.byref(GUID(PROFILE_GUID))]
    def enabled(self):
        types,args=self.common();out=C.c_int32()
        hr=self.call(IS_ENABLED,types+[C.POINTER(C.c_int32)],*args,C.byref(out))
        return hr>=0 and bool(out.value)
    def exists(self):
        types,args=self.common(); out=C.c_void_p()
        hr=self.call(12,types+[C.POINTER(C.c_void_p)],*args,C.byref(out))
        if out.value:
            oleaut=C.WinDLL('oleaut32')
            oleaut.SysFreeString.argtypes=[C.c_void_p]
            oleaut.SysFreeString(out)
        return hr >= 0
    def add(self,name,icon):
        types,args=self.common()
        check(self.call(ADD_PROFILE,types+[C.c_wchar_p,C.c_uint32,C.c_wchar_p,C.c_uint32,C.c_uint32],
            *args,name,len(name.encode('utf-16-le'))//2,icon,len(icon.encode('utf-16-le'))//2,0),'加入智慧注音設定檔')
    def enable(self,value):
        types,args=self.common()
        check(self.call(ENABLE_PROFILE,types+[C.c_int32],*args,int(value)),'啟用／停用智慧注音')
    def remove(self):
        types,args=self.common()
        check(self.call(REMOVE_PROFILE,types,*args),'移除智慧注音設定檔')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['register','remove','check','probe','add-machine','remove-machine','diagnose'])
    args=parser.parse_args()
    if args.action=='probe':
        with Profiles() as p:
            language=C.c_uint16()
            check(p.call(13,[C.POINTER(C.c_uint16)],C.byref(language)),'讀取目前 TSF 語言')
            print(f'TSF COM probe OK; language=0x{language.value:04X}')
        return
    if os.name != 'nt':
        raise RuntimeError('此工具僅能在 Windows 執行。')
    import winreg
    root=pime_root()
    admin=bool(C.windll.shell32.IsUserAnAdmin())
    if args.action=='diagnose':
        print('智慧注音註冊診斷 0.3.1（不修改任何設定）')
        print('管理員權限：'+str(admin))
        print('Python 位元數：'+str(C.sizeof(C.c_void_p)*8))
        folder=root/'python'/'input_methods'/'smartzhuyin'
        for name in ['ime.json','core.py','service.py','icon.ico','__init__.py']:
            print('模組 '+name+'：'+str((folder/name).is_file()))
        for view,label in [(winreg.KEY_WOW64_32KEY,'32'),(winreg.KEY_WOW64_64KEY,'64')]:
            for hive,hive_label in [(winreg.HKEY_LOCAL_MACHINE,'HKLM'),(winreg.HKEY_CURRENT_USER,'HKCU')]:
                for tail in ['',r'\LanguageProfile\0x00000404\{'+PROFILE_GUID+'}']:
                    key=r'SOFTWARE\Microsoft\CTF\TIP\{'+PIME_CLSID+'}'+tail
                    try:
                        with winreg.OpenKey(hive,key,0,winreg.KEY_READ|view):pass
                        exists=True
                    except FileNotFoundError:exists=False
                    except OSError as e:
                        print(label+' '+hive_label+' 查詢錯誤：'+str(e));continue
                    print(label+' '+hive_label+(' 智慧注音設定檔：' if tail else ' PIME TSF：')+str(exists))
        with Profiles() as profiles:
            print('目前使用者啟用狀態：'+str(profiles.enabled()))
        return
    if args.action in ('add-machine','register'):
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, 'CLSID\\{'+PIME_CLSID+'}\\InprocServer32'):
            pass
        folder=root/'python'/'input_methods'/'smartzhuyin'
        info=json.loads((folder/'ime.json').read_text(encoding='utf-8'))
        if uuid.UUID(info['guid']) != uuid.UUID(PROFILE_GUID):
            raise RuntimeError('模組 GUID 不符，已停止。')
        if not all((folder/f).is_file() for f in ['service.py','core.py','icon.ico','__init__.py']):
            raise RuntimeError('模組檔案不完整，請先複製整個 smartzhuyin 資料夾。')
        if args.action=='add-machine':
            if not admin:
                raise RuntimeError('請對 admin-add-profile.cmd 按右鍵，選擇「以系統管理員身分執行」。')
            with Profiles() as profiles:
                if not profiles.exists():
                    profiles.add(info['name'],str(folder/'icon.ico'))
            print('新增設定檔成功。此步驟未改動任何帳戶的預設輸入法。')
            print('請關閉此視窗，雙擊 register.cmd，以一般權限啟用目前使用者設定。')
        else:
            if admin:
                raise RuntimeError('啟用個人設定請以一般權限雙擊 register.cmd，不要使用系統管理員帳戶。')
            with Profiles() as profiles:
                profiles.enable(True)
                if not profiles.enabled():raise RuntimeError('無法驗證目前使用者啟用狀態。')
            print('智慧注音（實驗版）已為目前使用者啟用。請登出 Windows 再登入。')
    elif args.action=='remove':
        if admin:raise RuntimeError('請以一般權限執行 remove-profile.cmd。')
        with Profiles() as profiles:profiles.enable(False)
        print('已停用目前使用者的智慧注音；原有輸入法與個人詞庫保留。')
        print('若要移除新增的機器設定檔，再以管理員執行 admin-remove-profile.cmd。')
    elif args.action=='remove-machine':
        if not admin:raise RuntimeError('請以系統管理員身分執行 admin-remove-profile.cmd。')
        with Profiles() as profiles:
            if profiles.exists():profiles.remove()
        print('已移除智慧注音專屬設定檔；原有 PIME、新酷音與個人詞庫保留。')
    else:
        with Profiles() as profiles:print('智慧注音啟用狀態：'+str(profiles.enabled()))

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('未完成：'+str(e))
        print('請保留完整訊息回報；此工具不會以 DLL 註冊作為替代方案。')
        sys.exit(1)
