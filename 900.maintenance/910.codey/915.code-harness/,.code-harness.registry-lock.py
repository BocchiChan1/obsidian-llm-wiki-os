"""
,.code-harness.registry-lock.py — shared registry lock + atomic write (PROPOSAL / mock copy).

One lock for every writer of ,.md.registry.id.md and .file-id-index.cache.json.

Exports:
  LOCK_PATH                         919.logs/.registry.lock (one file, shared)
  RegistryLockTimeout               TimeoutError subclass
  registry_lock(timeout=None, lock_path=None)
                                    cross-process lock (msvcrt.locking on Windows,
                                    fcntl.flock elsewhere). Re-entrant per thread and
                                    shared across every module instance in the process.
  lock_depth(lock_path=None) -> int depth held by the calling thread (0 = not held)
  atomic_write_text(path, text, encoding="utf-8", newline="\\n")
                                    temp file in same dir -> flush -> fsync -> os.replace
                                    (v2fix) first sweeps ".<name>.*.tmp" left by a hard-killed
                                    writer, only while the calling thread holds registry_lock
  locked_write_text(path, text, timeout=None)
  locked_update_text(path, fn, timeout=None) -> bool
                                    read-modify-write under the lock
"""
# @spec-list:start
# - plane: kernel
# - archetype: gate
# - mechanics: circuit-guard, command
# - resource: vault-md, os-proc
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write
# - contract: cooldown-lock, anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import contextlib
import ctypes
import os
import re
import socket
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            cand = Path(env_val).expanduser()
            if cand.is_dir() and (
                (cand / "VAULT.md").is_file()
                or (cand / "space.md").is_file()
                or (cand / "900.maintenance").is_dir()  # file-id-bootstrap
                or (cand / ".obsidian").is_dir()
                or ((cand / "AGENTS.md").is_file() and (cand / "900.maintenance").is_dir())  # file-id-bootstrap
            ):
                return cand.resolve()
    for p in Path(__file__).resolve().parents:
        if (
            (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((p / "900.maintenance").is_dir() and (p / "AGENTS.md").is_file())  # file-id-bootstrap
            or (p / "900.maintenance" / "910.codey").is_dir()  # file-id-bootstrap
        ):
            return p
    return Path(__file__).resolve().parents[3]


def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = _resolve_vault_root()
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    if not _fr_p.is_file():
        _fr_p = _fid_Path(__file__).resolve().parent / ",.code-harness.folder-resolver.py"
    _sp = _fid_iu.spec_from_file_location("hrn_folder_resolver", _fr_p)
    if _sp is None or _sp.loader is None:
        raise RuntimeError("folder-resolver spec missing")
    _m = _fid_iu.module_from_spec(_sp)
    _fid_sys.modules[_sp.name] = _m
    _sp.loader.exec_module(_m)
    return _m


def _fid_rel(fid: str, fallback: str, vault=None) -> str:
    return _load_fid_resolver_mod().rel_dir_by_id(fid, fallback=fallback, vault=vault)


_VAULT_ROOT = _resolve_vault_root()
# [[919.logs]] - 실행 로그 (VAULT_ROOT 하위 919.logs 고정 — 모의 볼트 테스트 시 레포 오염 차단)
LOCK_PATH = _VAULT_ROOT / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs", vault=_VAULT_ROOT) / ".registry.lock"
DEFAULT_TIMEOUT = float(os.environ.get("VAULT_REGISTRY_LOCK_TIMEOUT", "30"))
STALE_HOLDER_MAX_AGE = float(os.environ.get("VAULT_REGISTRY_LOCK_STALE_SEC", "90"))
_POLL_SEC = 0.05
_REPLACE_TRIES = 60          # Windows: os.replace fails while a reader has the target open
_STATE_KEY = "__vault_registry_lock_state__"
_OWNER_RE = re.compile(r"p?id=(\d+)\s+host=\S+\s+t=([\d.]+)")


class RegistryLockTimeout(TimeoutError):
    pass


def _state() -> types.ModuleType:
    """Process-wide state. The harness loads modules by spec_from_file_location,
    so this helper can exist as several module objects in one process; the state
    lives in sys.modules so nested locking across those instances stays re-entrant."""
    st = sys.modules.get(_STATE_KEY)
    if st is None:
        new = types.ModuleType(_STATE_KEY)
        new.guard = threading.Lock()
        new.rlocks = {}
        new.depth = {}
        new.handles = {}
        new.owner = {}
        st = sys.modules.setdefault(_STATE_KEY, new)
    return st


def _key(lock_path=None) -> str:
    return os.path.normcase(os.path.abspath(str(lock_path or LOCK_PATH)))


if os.name == "nt":
    import msvcrt

    def _try_os_lock(fh) -> bool:
        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def _os_unlock(fh) -> None:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _try_os_lock(fh) -> bool:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def _os_unlock(fh) -> None:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _write_owner(fh) -> None:
    """Byte 0 is locked by msvcrt; leading space at byte 0 lets waiters read bytes 1..128."""
    try:
        fh.seek(0)
        fh.truncate()
        fh.write(f" pid={os.getpid()} host={socket.gethostname()} t={time.time():.3f}\n".encode("ascii"))
        fh.flush()
    except OSError:
        pass


def _reap_stale_holder_if_needed(fh) -> bool:
    """If a hung zombie process has held .registry.lock for > STALE_HOLDER_MAX_AGE seconds,
    terminate the hung holder so the OS releases the byte-0 lock immediately."""
    try:
        fh.seek(1)
        raw = fh.read(128).decode("ascii", errors="ignore")
        m = _OWNER_RE.search(raw)
        if not m:
            return False
        holder_pid = int(m.group(1))
        holder_t = float(m.group(2))
        if holder_pid <= 0 or holder_pid == os.getpid():
            return False
        age = time.time() - holder_t
        if age < STALE_HOLDER_MAX_AGE:
            return False
        if os.name == "nt":
            PROCESS_TERMINATE = 0x0001
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_TERMINATE, False, holder_pid)
            if handle:
                ctypes.windll.kernel32.TerminateProcess(handle, 1)
                ctypes.windll.kernel32.CloseHandle(handle)
                time.sleep(0.05)
                return True
        else:
            import signal
            os.kill(holder_pid, signal.SIGKILL)
            time.sleep(0.05)
            return True
    except Exception:
        pass
    return False


def lock_depth(lock_path=None) -> int:
    st = _state()
    k = _key(lock_path)
    if st.owner.get(k) != threading.get_ident():
        return 0
    return st.depth.get(k, 0)


@contextlib.contextmanager
def registry_lock(timeout: float | None = None, lock_path=None):
    """Exclusive cross-process lock. Raises RegistryLockTimeout after `timeout` seconds.

    A crashed holder needs no cleanup: the OS drops msvcrt/flock locks when the
    process (handle) dies, so a leftover .registry.lock file is never "held".
    If a hung process holds the lock longer than STALE_HOLDER_MAX_AGE (90s),
    _reap_stale_holder_if_needed automatically reaps the hung holder.
    """
    st = _state()
    k = _key(lock_path)
    with st.guard:
        rl = st.rlocks.setdefault(k, threading.RLock())
    limit = DEFAULT_TIMEOUT if timeout is None else max(float(timeout), 0.0)
    deadline = time.monotonic() + limit
    if not rl.acquire(timeout=limit):
        raise RegistryLockTimeout(f"registry lock busy in-process after {limit:.1f}s: {k}")
    try:
        if st.depth.get(k, 0) == 0:
            Path(k).parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(k, os.O_RDWR | os.O_CREAT, 0o666)
            fh = os.fdopen(fd, "r+b", buffering=0)
            reap_checked = False
            while not _try_os_lock(fh):
                if not reap_checked:
                    reap_checked = True
                    if _reap_stale_holder_if_needed(fh) and _try_os_lock(fh):
                        break
                if time.monotonic() >= deadline:
                    fh.close()
                    raise RegistryLockTimeout(f"registry lock busy after {limit:.1f}s: {k}")
                time.sleep(_POLL_SEC)
            _write_owner(fh)
            st.handles[k] = fh
            st.owner[k] = threading.get_ident()
        st.depth[k] = st.depth.get(k, 0) + 1
        try:
            yield
        finally:
            st.depth[k] -= 1
            if st.depth[k] == 0:
                fh = st.handles.pop(k)
                st.owner.pop(k, None)
                try:
                    _os_unlock(fh)
                except OSError:
                    pass
                finally:
                    fh.close()
    finally:
        rl.release()


def _replace_with_retry(src: str, dst: str) -> None:
    for attempt in range(_REPLACE_TRIES):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == _REPLACE_TRIES - 1:
                raise
            time.sleep(min(0.02 * (attempt + 1), 0.2))


def _sweep_stale_temps(path: Path) -> list:
    """Remove ".<name>.*.tmp" files next to `path` that a writer left behind when it was
    hard-killed (TerminateProcess / SIGKILL) between mkstemp and os.replace; no except or
    finally runs in that case. Only while this thread holds registry_lock: every locked writer
    of `path` creates its temp file inside the lock, so no live writer can own one now."""
    removed = []
    if lock_depth() <= 0:
        return removed
    prefix = f".{path.name}."
    try:
        entries = list(path.parent.iterdir())
    except OSError:
        return removed
    for p in entries:
        if p.name.startswith(prefix) and p.name.endswith(".tmp") and p.is_file():
            try:
                p.unlink()
                removed.append(p.name)
            except OSError:
                pass
    return removed


def atomic_write_text(path, text: str, encoding: str = "utf-8", newline: str = "\n") -> None:
    """Write `text` to a temp file next to `path`, flush + fsync, then os.replace.
    Readers see the old file or the new file, never a partial one. On any
    exception the temp file is removed and `path` is untouched."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _sweep_stale_temps(path)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline=newline) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        _replace_with_retry(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def locked_write_text(path, text: str, timeout: float | None = None, encoding: str = "utf-8") -> None:
    with registry_lock(timeout=timeout):
        atomic_write_text(path, text, encoding=encoding)


def locked_update_text(path, fn, timeout: float | None = None, encoding: str = "utf-8") -> bool:
    """fn(old_text) -> new_text | None. Runs read + fn + write under one lock."""
    path = Path(path)
    with registry_lock(timeout=timeout):
        old = path.read_text(encoding=encoding) if path.exists() else ""
        new = fn(old)
        if new is None or new == old:
            return False
        atomic_write_text(path, new, encoding=encoding)
        return True
