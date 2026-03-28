@echo off
echo ======================================
echo   AI Housing Market Insights - Quick Start
echo ======================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed. Please install Python 3.8 or higher.
    pause
    exit /b 1
)

echo [OK] Python found
echo.

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

echo [OK] Dependencies installed successfully
echo.

REM Start the application
echo Starting the application...
echo.
echo The app will open in your browser at http://localhost:8501
echo.
echo Don't forget to:
echo   1. Get your Gemini API key from: https://makersuite.google.com/app/apikey
echo   2. Enter it in the sidebar
echo   3. Click 'Configure API'
echo.
echo Press Ctrl+C to stop the server
echo.

streamlit run app.py

pause
