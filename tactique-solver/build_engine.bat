@echo off
rem Compile les moteurs rapides (engines\*.dll). Il faut gcc (w64devkit, MSYS2 ou MinGW).
cd /d "%~dp0"
if not exist engines mkdir engines
gcc -O3 -shared -o engines\rk_engine.dll fights\rainikrone\engine.c -static-libgcc || goto :err
gcc -O3 -march=x86-64-v2 -shared -o engines\bg_engine.dll fights\bolgrot\engine.c -static-libgcc || goto :err
gcc -O3 -march=x86-64-v2 -shared -o engines\fu_engine.dll fights\furye\engine.c -static-libgcc -static || goto :err
echo Fini : engines\rk_engine.dll, bg_engine.dll et fu_engine.dll
exit /b 0
:err
echo La compilation a echoue (gcc introuvable ?).
exit /b 1
