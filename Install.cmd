@echo off
setlocal
pushd "%~dp0" || exit /b 1
echo Session Shelf 16 Source - Windows setup
py -3 -I -c "import sys; assert (3,12) <= sys.version_info[:2] <= (3,14)" >nul 2>&1
if not errorlevel 1 (
    py -3 -I -B install.py %*
    goto done
)
python -I -c "import sys; assert (3,12) <= sys.version_info[:2] <= (3,14)" >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.14 from https://www.python.org/downloads/windows/ and reopen this file.
    popd
    pause
    exit /b 1
)
python -I -B install.py %*
:done
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" pause
exit /b %rc%
