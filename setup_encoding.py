"""
Windows Unicode encoding fix - run this once to configure your environment
"""
import sys
import os
import locale

def fix_windows_encoding():
    """Configure Windows for proper Unicode handling"""
    
    # Set environment variables
    os.environ['PYTHONUTF8'] = '1'
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    
    # Try to set console encoding
    try:
        import codecs
        sys.stdout = codecs.getwriter('utf-8')(sys.stdout.detach())
        sys.stderr = codecs.getwriter('utf-8')(sys.stderr.detach())
        sys.stdin = codecs.getreader('utf-8')(sys.stdin.detach())
        print("✓ UTF-8 encoding configured successfully")
    except Exception as e:
        print(f"⚠ Warning: Could not configure UTF-8 encoding: {e}")
    
    # Print current configuration
    print(f"System encoding: {sys.getdefaultencoding()}")
    print(f"Filesystem encoding: {sys.getfilesystemencoding()}")
    print(f"Locale: {locale.getlocale()}")

if __name__ == "__main__":
    fix_windows_encoding()
