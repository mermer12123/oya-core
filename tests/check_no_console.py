"""
PyInstaller 'console=False' derlemesinin gercekten bir CONSOLE SUBSYSTEM
degil, WINDOWS (GUI) SUBSYSTEM .exe uretip uretmedigini PE basligindan
objektif olarak dogrular. Bu, "CMD/siyah terminal penceresi acilmiyor"
iddiasini insan gozlemine bagli kalmadan otomatik test eder.

IMAGE_SUBSYSTEM_WINDOWS_GUI = 2   -> konsol acmaz (istenen)
IMAGE_SUBSYSTEM_WINDOWS_CUI = 3   -> konsol acar (istenmeyen)
"""
import sys
import pefile

path = sys.argv[1]
pe = pefile.PE(path, fast_load=True)
subsystem = pe.OPTIONAL_HEADER.Subsystem
pe.close()

names = {2: "WINDOWS_GUI (konsol acmaz)", 3: "WINDOWS_CUI (konsol acar)"}
print(f"{path}: Subsystem={subsystem} ({names.get(subsystem, 'bilinmeyen')})")
if subsystem != 2:
    print("FAIL: exe konsol penceresi acacak sekilde derlenmis (CUI).")
    sys.exit(1)
print("PASS: exe GUI subsystem - konsol penceresi acmaz.")
