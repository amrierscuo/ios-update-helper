@echo off
rem Builds native\driverctl with MSVC (x64). Output: src\ios_update_helper\bin\iuh-driverctl.exe
setlocal
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if not exist "%VSWHERE%" goto novswhere
rem Not a for /f loop: the parentheses in "Program Files (x86)" break its quoting.
"%VSWHERE%" -latest -products * -property installationPath > "%TEMP%\iuh-vsdir.txt" 2>nul
set /p VSDIR=<"%TEMP%\iuh-vsdir.txt"
del "%TEMP%\iuh-vsdir.txt" >nul 2>&1
:novswhere
if not defined VSDIR set "VSDIR=%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools"
if not exist "%VSDIR%\Common7\Tools\VsDevCmd.bat" (echo Visual Studio C++ build tools not found & exit /b 1)
call "%VSDIR%\Common7\Tools\VsDevCmd.bat" -arch=amd64 -host_arch=amd64 -no_logo || exit /b 1
for %%r in ("%~dp0..\..") do set "ROOT=%%~fr"
set "OUT=%ROOT%\build\native"
if not exist "%OUT%" mkdir "%OUT%"
pushd "%OUT%"
rc /nologo /fo driverctl.res "%ROOT%\native\driverctl\driverctl.rc" || exit /b 1
cl /nologo /std:c++17 /O2 /W4 /permissive- /EHsc /DUNICODE /D_UNICODE "%ROOT%\native\driverctl\driverctl.cpp" driverctl.res /Fe:iuh-driverctl.exe /link /MANIFEST:EMBED "/MANIFESTINPUT:%ROOT%\native\driverctl\driverctl.manifest" || exit /b 1
popd
if not exist "%ROOT%\src\ios_update_helper\bin" mkdir "%ROOT%\src\ios_update_helper\bin"
copy /y "%OUT%\iuh-driverctl.exe" "%ROOT%\src\ios_update_helper\bin\" >nul
echo Built %ROOT%\src\ios_update_helper\bin\iuh-driverctl.exe
