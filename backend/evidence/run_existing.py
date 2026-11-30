from __future__ import annotations

import contextlib
import io
import shutil
import sys
from datetime import datetime
from pathlib import Path

from common import API, BACKEND, DB, OUT, WEB
from fixtures import guard

sys.path.insert(0, str(BACKEND))
LOGS = OUT / "07_existing_test_results"
LOGS.mkdir(parents=True, exist_ok=True)


class Tee(io.TextIOBase):
    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            st.write(s)
        return len(s)

    def reconfigure(self, **kw):
        return None

    def flush(self):
        for st in self.streams:
            st.flush()


def offline_home() -> Path:
    home = Path(DB).resolve().parent / "offline_eval"
    (home / "db").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DB, home / "db" / "website.db")
    return home


def run(name: str) -> None:
    guard()
    log = LOGS / f"{name}_{datetime.now():%Y%m%d_%H%M}.log"
    with log.open("w", encoding="utf-8") as f, contextlib.redirect_stdout(Tee(sys.stdout, f)):
        print(f"# Chạy lại {name} lúc {datetime.now().isoformat(timespec='seconds')} trên bản sao cơ sở dữ liệu kiểm thử")
        if name == "journey":
            import eval_full_journey as m

            m.API, m.WEB, m.DB = API, WEB, Path(DB)
            sys.argv = [sys.argv[0]]
            m.main()
        elif name == "student_bot":
            import eval_student_bot as m

            m.HERE = offline_home()
            sys.argv = [sys.argv[0], "all"]
            m.main()
        elif name == "admission_bot":
            import eval_admission_bot as m

            home = offline_home()
            shutil.copytree(BACKEND / "data", home / "data", dirs_exist_ok=True)
            m.HERE = home
            m.main()
        else:
            raise SystemExit(f"Không biết bộ {name}")
    print(f"Đã ghi {log}")


if __name__ == "__main__":
    run(sys.argv[1])
