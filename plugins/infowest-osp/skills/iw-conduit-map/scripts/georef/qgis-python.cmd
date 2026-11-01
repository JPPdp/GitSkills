@echo off
rem Run a script with the QGIS-bundled Python (sets the full OSGeo4W DLL env).
rem Calling apps\Python312\python.exe directly fails intermittently on pyproj DLLs.
rem Uses QGIS_HOME if set, else the newest "C:\Program Files\QGIS *" folder by
rem name (a plain name sort: set QGIS_HOME if two installs share a minor version,
rem since 3.44.2 sorts above 3.44.12). No labels/goto: this file is checked out
rem with LF endings, which breaks cmd's label lookup.
setlocal
if not defined QGIS_HOME for /f "delims=" %%D in ('dir /b /ad /o-n "%ProgramFiles%\QGIS *" 2^>nul') do if not defined QGIS_HOME set "QGIS_HOME=%ProgramFiles%\%%D"
if not defined QGIS_HOME (
  echo No "%ProgramFiles%\QGIS *" install found; set QGIS_HOME. 1>&2
  exit /b 1
)
set "PYQGIS=%QGIS_HOME%\bin\python-qgis-ltr.bat"
if not exist "%PYQGIS%" set "PYQGIS=%QGIS_HOME%\bin\python-qgis.bat"
if not exist "%PYQGIS%" (
  echo No python-qgis-ltr.bat or python-qgis.bat in "%QGIS_HOME%\bin" 1>&2
  exit /b 1
)
call "%PYQGIS%" %*
