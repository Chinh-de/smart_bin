"""Cập nhật firmware từ xa: web ra lệnh {"cmd": "update", "ref": "<nhánh>"}, Pi tự lấy code mới qua git.

Chỉ chạy khi máy rảnh (controller gọi lúc đang chờ vật). Các bước, lỗi ở bước nào thì quay lại bản cũ:
  1. git fetch origin --prune
  2. cất thay đổi riêng của máy (config/app.json, loadcell.json... đang sửa) vào git stash
  3. git checkout -B <nhánh> origin/<nhánh>
  4. requirements.txt đổi thì pip install -r
  5. tự kiểm tra: python main.py --selftest (nạp cấu hình, import module, không đụng phần cứng)
  6. trả lại thay đổi riêng (git stash pop)
  7. chạy lại chương trình (main.py bắt RestartRequested -> đóng thiết bị -> os.execv)
Nhánh phải có trên origin (chặn chuỗi lạ)."""
import logging
import re
import subprocess
import sys
import threading

from smartbin import ROOT

log = logging.getLogger(__name__)
REF_RE = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
STASH_MSG = "smartbin-update: cấu hình riêng của máy"


class RestartRequested(BaseException):
    """Cập nhật xong: thoát vòng điều khiển để main.py chạy lại chính nó (BaseException: không bị
    except Exception trong controller nuốt mất)."""


class UpdateError(Exception):
    pass


def git(*args, check=True, timeout=120):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    if check and r.returncode != 0:
        raise UpdateError(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def fetch_loop(stop, every_s=30):
    """Chạy ở luồng nền: git fetch định kỳ để version()["latest"] (sha mới nhất của nhánh trên origin) luôn mới,
    web dựa vào đó báo "có bản mới". Lỗi mạng bỏ qua."""
    wait = 10                         # lần đầu sớm, để web có số "mới nhất" ngay sau khi khởi động
    while not stop.wait(wait):
        wait = every_s
        try:
            git("fetch", "origin", "--prune", timeout=90)
        except Exception as e:
            log.debug("fetch định kỳ lỗi: %s", e)


_fetch_lock = threading.Lock()


def fetch_now(done=None):
    """Web vừa mở trang chủ: git fetch ngay (bỏ qua nếu đang có lần fetch chạy), xong gọi done() (gửi heartbeat)."""
    if not _fetch_lock.acquire(blocking=False):
        return
    try:
        git("fetch", "origin", "--prune", timeout=60)
    except Exception as e:
        log.debug("fetch theo yêu cầu lỗi: %s", e)
    finally:
        _fetch_lock.release()
    if done:
        done()


def version():
    """Phiên bản đang chạy + các nhánh có trên origin (theo lần fetch gần nhất)."""
    try:
        sha = git("rev-parse", "--short", "HEAD", timeout=20)
        branch = git("rev-parse", "--abbrev-ref", "HEAD", timeout=20)
        date, subject = git("log", "-1", "--format=%cI%n%s", timeout=20).split("\n", 1)
        remotes = [b.removeprefix("origin/") for b in
                   git("branch", "-r", "--format=%(refname:short)", timeout=20).split()
                   if b.startswith("origin/") and b != "origin/HEAD"]
        dirty = bool(git("status", "--porcelain", "--untracked-files=no", timeout=20))
        latest = git("rev-parse", "--short", f"origin/{branch}", check=False, timeout=20) if branch != "HEAD" else ""
        return {"sha": sha, "branch": branch, "date": date, "subject": subject, "branches": sorted(remotes),
                "dirty": dirty, "latest": latest or None}
    except Exception as e:
        return {"error": str(e)[:200]}


def update(ref, report):
    """report(step, ok, text): báo từng bước lên web. Thành công thì raise RestartRequested."""
    if not (isinstance(ref, str) and REF_RE.match(ref)) or ".." in ref or ref.startswith("-"):
        report("check", False, f"tên nhánh không hợp lệ: {ref!r}")
        return
    old_sha = git("rev-parse", "HEAD")
    old_branch = git("rev-parse", "--abbrev-ref", "HEAD")
    stashed = False
    try:
        report("fetch", None, "đang tải code mới (git fetch)")
        git("fetch", "origin", "--prune", timeout=180)
        if ref not in version().get("branches", []):
            raise UpdateError(f"không có nhánh origin/{ref}")
        new_sha = git("rev-parse", f"origin/{ref}")
        report("fetch", True, f"origin/{ref} = {new_sha[:7]} (đang chạy {old_sha[:7]})")

        if git("status", "--porcelain", "--untracked-files=no"):
            git("stash", "push", "-m", STASH_MSG)
            stashed = True
            report("stash", True, "đã cất thay đổi riêng của máy (cấu hình)")

        git("checkout", "-B", ref, f"origin/{ref}")
        subject = git("log", "-1", "--format=%s", "HEAD", check=False)[:120]
        report("checkout", True, f"đã chuyển sang {ref} {new_sha[:7]}" + (f": {subject}" if subject else ""))

        if git("diff", "--name-only", old_sha, new_sha, "--", "requirements.txt"):
            report("pip", None, "requirements.txt đổi, đang cài thư viện")
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], cwd=ROOT,
                               capture_output=True, text=True, timeout=900)
            if r.returncode != 0:
                raise UpdateError(f"pip install lỗi: {(r.stderr or r.stdout).strip()[-300:]}")
            report("pip", True, "đã cài thư viện")

        # bản cũ chưa có --selftest thì chỉ kiểm tra cú pháp
        has_selftest = "--selftest" in (ROOT / "main.py").read_text(encoding="utf-8")
        test = ["main.py", "--selftest"] if has_selftest else ["-m", "compileall", "-q", "main.py", "smartbin"]
        r = subprocess.run([sys.executable, *test], cwd=ROOT, capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise UpdateError(f"tự kiểm tra lỗi: {(r.stderr or r.stdout).strip()[-400:]}")
        report("selftest", True, "tự kiểm tra OK")

        if stashed:
            stashed = False
            if subprocess.run(["git", "stash", "pop"], cwd=ROOT, capture_output=True).returncode != 0:
                git("checkout", "--", ".", check=False)
                report("stash", False, "cấu hình riêng xung đột với bản mới, vẫn nằm trong git stash "
                                       "(xem: git stash list)")
            else:
                report("stash", True, "đã trả lại cấu hình riêng")
    except Exception as e:
        log.error("Cập nhật firmware lỗi: %s -> quay lại %s", e, old_sha[:7])
        report("rollback", None, f"lỗi: {e} -> quay lại {old_sha[:7]}")
        try:
            if old_branch != "HEAD":
                git("checkout", "-f", "-B", old_branch, old_sha)
            else:
                git("checkout", "-f", old_sha)
            if stashed:
                git("stash", "pop", check=False)
            report("rollback", False, f"đã quay lại {old_sha[:7]}, chương trình chạy tiếp bản cũ")
        except Exception as e2:
            report("rollback", False, f"quay lại cũng lỗi: {e2}. Vào Pi sửa tay (git status)")
        return
    report("restart", True, "đang khởi động lại chương trình")
    raise RestartRequested()
