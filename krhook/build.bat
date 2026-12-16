@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars32.bat" >nul || exit /b 1
cd /d "%~dp0"
cl /nologo /LD /O2 /EHa /MT /std:c++17 /W3 krhook.cpp /Fe:version.dll /link /DEF:krhook.def user32.lib || exit /b 1
