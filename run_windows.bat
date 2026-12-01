@echo off
cd /d "%~dp0"
REM Optional plug-ins (after setup_windows.ps1 -Models):
REM set SPASHT_ENABLE_NER=1
REM set SPASHT_ENABLE_HF_QA=1
.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py --server.headless false --browser.gatherUsageStats false
