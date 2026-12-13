from pathlib import Path
from .desktop import create

if __name__ == '__main__':
    data=Path.home()/'.voiceland'
    data.mkdir(exist_ok=True)
    app,window=create(data)
    raise SystemExit(app.exec())
