# UIPiezzo - Build Information

## Executable Information
- **File Name**: UIPiezzo.exe
- **File Size**: ~79.4 MB
- **Build Date**: October 16, 2025
- **Build Tool**: PyInstaller 6.15.0

## System Requirements
- Windows 10/11 (64-bit)
- No Python installation required (standalone executable)

## How to Use
1. Download the `UIPiezzo.exe` file
2. Double-click to run the application
3. The application will start with the same interface as the Python version

## Features Included
- Serial communication with Arduino/ESP32
- Real-time data plotting
- Data export to CSV
- Modern dark theme UI
- All dependencies bundled

## Distribution
The executable file is completely standalone and can be shared with others without requiring Python installation on their systems.

## Build Process
The executable was created using PyInstaller with the following configuration:
- Single file executable (--onefile equivalent)
- GUI application (no console window)
- All required dependencies included
- Optimized with UPX compression

## Troubleshooting
If the application doesn't start:
1. Check Windows Defender/Antivirus settings
2. Ensure you have administrator privileges if needed
3. Try running from command prompt to see error messages

## File Structure After Build
```
UIPiezzo/
├── dist/
│   └── UIPiezzo.exe          # Main executable file
├── build/                    # Build artifacts (can be deleted)
├── UIPiezzo.spec            # PyInstaller configuration
├── App.py                   # Original Python source
└── requirements.txt         # Python dependencies list
```