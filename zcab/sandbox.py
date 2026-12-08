"""Sandbox init for zcab. Runs as PID 1 of fresh user, mount, network, PID, IPC and UTS namespaces.

The runner starts it with an empty environment:

    unshare --user --map-root-user --net --mount --pid --ipc --uts --fork --kill-child \\
        /usr/bin/python3 -I sandbox.py SPEC.json

It then:

1. joins a new anonymous session keyring, so no key from the operator's session is reachable;
2. builds a new root on a tmpfs from an allowlist: read-only, non-recursive binds of /usr (and the
   /bin and /lib links or directories), public CA certificates and a few named files from /etc, a
   handful of device nodes, a fresh /proc with sensitive entries masked, empty /tmp and /dev/shm,
   and the binds the spec names. Anything mounted below a bound directory (a data disk under
   /usr/local, driver stores under /usr/lib) is covered by an empty read-only tmpfs;
3. pivots into that root and detaches the old one, so no other host path (home directories, /mnt,
   /run, /var, /opt, /srv, ...) is reachable;
4. brings up loopback in the empty network namespace and, if the spec asks, relays 127.0.0.1:PORT
   to the runner's gateway socket, which is the only way out;
5. installs a seccomp filter that allows only Unix, IPv4, IPv6 and netlink sockets (so no
   AF_VSOCK, which network namespaces don't isolate), and refuses io_uring (which can open
   sockets without socket(2)), the key-management calls and foreign syscall ABIs;
6. runs the command as the invoking user's uid in a nested user namespace, with no
   capabilities, under util-linux prlimit for file-size, process-count and optional
   address-space limits, and exits with its status (124 on timeout, 125 if the sandbox could not
   be built).

Compatible with Python 3.8+, because it runs on the system interpreter.
"""
import ctypes
import fcntl
import json
import os
import platform
import re
import resource
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading

MS_RDONLY, MS_NOSUID, MS_NODEV, MS_NOEXEC = 1, 2, 4, 8
MS_REMOUNT, MS_BIND, MS_REC, MS_PRIVATE = 32, 4096, 16384, 1 << 18
MS_NOATIME, MS_NODIRATIME, MS_RELATIME = 1024, 2048, 1 << 21
MNT_DETACH = 2
PR_SET_DUMPABLE, PR_SET_NO_NEW_PRIVS, PR_SET_SECCOMP = 4, 38, 22
SECCOMP_MODE_FILTER = 2
# Mount flags the kernel locks on a bind mount made inside a user namespace; a read-only
# remount must repeat whichever of them the source mount carries.
LOCKED = ((os.ST_NOSUID, MS_NOSUID), (os.ST_NODEV, MS_NODEV), (os.ST_NOEXEC, MS_NOEXEC),
          (os.ST_NOATIME, MS_NOATIME), (os.ST_NODIRATIME, MS_NODIRATIME), (os.ST_RELATIME, MS_RELATIME))

SYSTEM = ("/usr", "/bin", "/sbin", "/lib", "/lib32", "/lib64", "/libx32")
# Public files only. /etc/ssl and /etc/pki as a whole can hold private keys.
ETC = ("alternatives", "ssl/certs", "ssl/openssl.cnf", "ca-certificates.conf", "pki/tls/certs",
       "pki/ca-trust/extracted", "crypto-policies", "passwd", "group", "hosts", "nsswitch.conf",
       "localtime", "ld.so.cache", "ld.so.conf", "ld.so.conf.d", "mime.types", "protocols", "services")
DEVICES = ("null", "zero", "full", "random", "urandom", "tty")
PROC_MASK_FILES = ("cmdline", "kcore", "keys", "key-users", "kallsyms", "timer_list", "sched_debug",
                   "sysrq-trigger", "config.gz", "modules")
PROC_MASK_DIRS = ("acpi", "scsi", "asound")
SBIN_PATH = "/usr/sbin:/usr/bin:/sbin:/bin"

# Syscall numbers and audit arch values for the seccomp filter.
ARCHES = {
    "x86_64": {"audit": 0xC000003E, "socket": 41, "keyctl": 250, "add_key": 248, "request_key": 249,
               "x32_bit": 0x40000000},
    "aarch64": {"audit": 0xC00000B7, "socket": 198, "keyctl": 219, "add_key": 217, "request_key": 218,
                "x32_bit": None},
}
IO_URING = (425, 426, 427)  # io_uring_setup, _enter, _register: the same number on every arch
KEYCTL_JOIN_SESSION_KEYRING = 1
SYS_KEYCTL = {"x86_64": 250, "aarch64": 219}
SOCKET_FAMILIES = (1, 2, 10, 16)  # AF_UNIX, AF_INET, AF_INET6, AF_NETLINK
MAX_RELAY_CONNECTIONS = 64
EPERM, EAFNOSUPPORT, ENOSYS = 1, 97, 38

libc = ctypes.CDLL(None, use_errno=True)
libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p]
libc.umount2.argtypes = [ctypes.c_char_p, ctypes.c_int]
libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
libc.syscall.restype = ctypes.c_long


class SandboxError(RuntimeError):
    pass


def log(msg):
    print("[sandbox] " + msg, file=sys.stderr, flush=True)


def _b(s):
    return None if s is None else os.fsencode(s)


def _check(rc, what):
    if rc != 0:
        err = ctypes.get_errno()
        raise SandboxError("%s: %s" % (what, os.strerror(err)))


def mount(src, dst, fstype, flags, data=None):
    _check(libc.mount(_b(src), _b(dst), _b(fstype), flags, _b(data)), "mount %s on %s" % (src, dst))


def mountpoint(path, like):
    if os.path.isdir(like):
        os.makedirs(path, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.lexists(path):
            open(path, "a").close()


def bind(src, dst, rw):
    """Bind SRC on DST, read-only unless RW, with every mount below SRC covered up.

    A user namespace may only bind a tree together with its submounts (binding without them
    would reveal what they cover), so the bind is recursive and each submount is then hidden
    under an empty read-only tmpfs, or /dev/null for a file. Nothing mounted below an allowed
    directory (a data disk under /usr/local, driver stores under /usr/lib) is reachable.
    """
    mountpoint(dst, src)
    mount(src, dst, None, MS_BIND | MS_REC)
    if not rw:
        remount_ro(dst)
    hidden = []
    for mp in submounts(dst):
        if any(mp.startswith(h + "/") for h in hidden):
            continue
        if os.path.isdir(mp):
            mount("tmpfs", mp, "tmpfs", MS_NOSUID | MS_NODEV | MS_NOEXEC | MS_RDONLY, "mode=0555,size=4k")
        else:
            mount("/dev/null", mp, None, MS_BIND)
            remount_ro(mp)
        hidden.append(mp)


def _unescape(field):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), field)


def submounts(path):
    """Mount points strictly below PATH, shallowest first."""
    prefix = path.rstrip("/") + "/"
    with open("/proc/self/mountinfo") as fh:
        points = {_unescape(line.split()[4]) for line in fh}
    return sorted((mp for mp in points if mp.startswith(prefix)), key=len)


def remount_ro(path):
    flags = MS_REMOUNT | MS_BIND | MS_RDONLY
    have = os.statvfs(path).f_flag
    for st, ms in LOCKED:
        if have & st:
            flags |= ms
    mount(None, path, None, flags)


def tmpfs(path, mode, size=None):
    os.makedirs(path, exist_ok=True)
    data = "mode=" + mode + (",size=" + size if size else "")
    mount("tmpfs", path, "tmpfs", MS_NOSUID | MS_NODEV, data)


def new_session_keyring():
    nr = SYS_KEYCTL.get(platform.machine())
    if nr is None:
        raise SandboxError("unsupported architecture %s" % platform.machine())
    if libc.syscall(nr, KEYCTL_JOIN_SESSION_KEYRING, None) < 0:
        raise SandboxError("keyctl(JOIN_SESSION_KEYRING): %s" % os.strerror(ctypes.get_errno()))


def build_root(spec):
    root = spec["root"]
    mount(None, "/", None, MS_REC | MS_PRIVATE)
    tmpfs(root, "0755")
    for p in SYSTEM:
        if os.path.islink(p):
            os.symlink(os.readlink(p), root + p)
        elif os.path.isdir(p):
            bind(p, root + p, rw=False)
    os.makedirs(root + "/etc")
    for name in ETC:
        src = "/etc/" + name
        if os.path.islink(src):
            os.makedirs(os.path.dirname(root + src), exist_ok=True)
            os.symlink(os.readlink(src), root + src)
        elif os.path.exists(src):
            bind(src, root + src, rw=False)
    tmpfs(root + "/dev", "0755")
    for name in DEVICES:
        if os.path.exists("/dev/" + name):
            bind("/dev/" + name, root + "/dev/" + name, rw=True)
    for name, target in (("fd", "/proc/self/fd"), ("stdin", "/proc/self/fd/0"),
                         ("stdout", "/proc/self/fd/1"), ("stderr", "/proc/self/fd/2")):
        os.symlink(target, root + "/dev/" + name)
    tmpfs(root + "/dev/shm", "1777", "256m")
    os.makedirs(root + "/proc")
    mount("proc", root + "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC)
    for name in PROC_MASK_FILES:
        if os.path.isfile(root + "/proc/" + name):
            mount("/dev/null", root + "/proc/" + name, None, MS_BIND)
            remount_ro(root + "/proc/" + name)
    for name in PROC_MASK_DIRS:
        if os.path.isdir(root + "/proc/" + name):
            mount("tmpfs", root + "/proc/" + name, "tmpfs", MS_NOSUID | MS_NODEV | MS_NOEXEC | MS_RDONLY,
                  "mode=0555,size=4k")
    tmpfs(root + "/tmp", "1777", spec.get("tmp_size", "1g"))
    for path in spec.get("tmpfs", []):
        tmpfs(root + path, "0755", spec.get("tmp_size", "1g"))
    for b in spec.get("binds", []):
        bind(b["src"], root + b["dst"], b.get("rw", False))
    for f in spec.get("files", []):
        with open(root + f["path"], "w") as fh:
            fh.write(f["content"])

    old = root + "/.old"
    os.makedirs(old)
    pivot = shutil.which("pivot_root", path=SBIN_PATH)
    if not pivot:
        raise SandboxError("pivot_root not found (util-linux)")
    subprocess.run([pivot, root, old], check=True)
    os.chdir("/")
    _check(libc.umount2(b"/.old", MNT_DETACH), "umount /.old")
    os.rmdir("/.old")
    remount_ro("/")


def loopback_up():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        req = struct.pack("16sH22x", b"lo", 0)
        flags = struct.unpack("16sH22x", fcntl.ioctl(s, 0x8913, req))[1]  # SIOCGIFFLAGS
        fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"lo", flags | 1))  # SIOCSIFFLAGS, IFF_UP
    finally:
        s.close()


def _pipe(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    try:
        dst.shutdown(socket.SHUT_WR)
    except OSError:
        pass


def start_relay(port, sock_path):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(64)

    slots = threading.BoundedSemaphore(MAX_RELAY_CONNECTIONS)

    def bridge(conn, up):
        try:
            t = threading.Thread(target=_pipe, args=(up, conn), daemon=True)
            t.start()
            _pipe(conn, up)
            t.join()
        finally:
            conn.close()
            up.close()
            slots.release()

    def serve():
        while True:
            conn, _ = srv.accept()
            if not slots.acquire(blocking=False):
                conn.close()
                continue
            up = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                up.connect(sock_path)
            except OSError:
                conn.close()
                up.close()
                slots.release()
                continue
            threading.Thread(target=bridge, args=(conn, up), daemon=True).start()

    threading.Thread(target=serve, daemon=True).start()


def _bpf(code, k, jt=0, jf=0):
    return struct.pack("HBBI", code, jt, jf, k)


def install_seccomp():
    """For everything started later: allow only SOCKET_FAMILIES, and refuse io_uring, key management
    and foreign ABIs. (Threads already running, like the relay, are not filtered.)"""
    a = ARCHES.get(platform.machine())
    if a is None:
        raise SandboxError("no seccomp filter for architecture %s" % platform.machine())
    LD, JEQ, JGE, RET = 0x20, 0x15, 0x35, 0x06
    ALLOW = 0x7FFF0000
    errno = lambda e: 0x00050000 | e  # noqa: E731  SECCOMP_RET_ERRNO
    prog = [_bpf(LD, 4), _bpf(JEQ, a["audit"], 1, 0), _bpf(RET, errno(ENOSYS)),  # foreign ABI
            _bpf(LD, 0)]
    if a["x32_bit"]:
        prog += [_bpf(JGE, a["x32_bit"], 0, 1), _bpf(RET, errno(ENOSYS))]
    for nr in IO_URING + (a["keyctl"], a["add_key"], a["request_key"]):
        prog += [_bpf(JEQ, nr, 0, 1), _bpf(RET, errno(EPERM))]
    # socket(domain, ...): domain (the low 32 bits of args[0], at offset 16) must be allowed.
    n = len(SOCKET_FAMILIES)
    prog += [_bpf(JEQ, a["socket"], 0, n + 2), _bpf(LD, 16)]
    prog += [_bpf(JEQ, fam, n - i, 0) for i, fam in enumerate(SOCKET_FAMILIES)]
    prog += [_bpf(RET, errno(EAFNOSUPPORT)), _bpf(RET, ALLOW)]
    filt = ctypes.create_string_buffer(b"".join(prog))
    fprog = struct.pack("HxxxxxxP", len(prog), ctypes.addressof(filt))
    fbuf = ctypes.create_string_buffer(fprog)
    _check(libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0), "prctl(NO_NEW_PRIVS)")
    _check(libc.prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.addressof(fbuf), 0, 0), "prctl(SECCOMP)")


def kernel_at_least(major, minor):
    try:
        parts = platform.release().split(".")
        return (int(parts[0]), int(parts[1].split("-")[0])) >= (major, minor)
    except (ValueError, IndexError):
        return False


def limit_args(spec):
    """prlimit options for the command, each capped at the hard limit this process inherited."""
    mb = 1024 * 1024
    want = [("core", resource.RLIMIT_CORE, 0), ("fsize", resource.RLIMIT_FSIZE, spec.get("file_size_mb", 1024) * mb)]
    # Address space is opt-in: wasmtime and some allocators reserve far more than they use.
    if spec.get("memory_mb"):
        want.append(("as", resource.RLIMIT_AS, spec["memory_mb"] * mb))
    # From 5.14 RLIMIT_NPROC counts per user namespace, so it limits only the sandbox's own tasks
    # (threads included, hence the generous default). Before that it would count every process
    # the user owns, so it is left off.
    if kernel_at_least(5, 14):
        want.append(("nproc", resource.RLIMIT_NPROC, spec.get("max_processes", 4096)))
    else:
        log("warning: kernel %s is older than 5.14; no process-count limit" % platform.release())
    args = []
    for name, which, value in want:
        hard = resource.getrlimit(which)[1]
        if hard != resource.RLIM_INFINITY:
            value = min(value, hard)
        args.append("--%s=%d:%d" % (name, value, value))
    return args


def map_user_supported(unshare):
    out = subprocess.run([unshare, "--help"], capture_output=True, text=True).stdout
    return "--map-user" in out


def run(spec):
    unshare = shutil.which("unshare", path=SBIN_PATH)
    prlimit = shutil.which("prlimit", path=SBIN_PATH)
    if not unshare or not map_user_supported(unshare):
        raise SandboxError("unshare --map-user is required (util-linux 2.38+); refusing to run as uid 0")
    if not prlimit:
        raise SandboxError("prlimit (util-linux) not found; refusing to run without resource limits")
    # No preexec_fn: this process has relay threads, and only exec-time setup is fork-safe here.
    cmd = ([unshare, "--user", "--map-user=%d" % spec["uid"], "--map-group=%d" % spec["gid"], "--", prlimit]
           + limit_args(spec) + ["--"] + list(spec["cmd"]))
    proc = subprocess.Popen(cmd, env=spec["env"], cwd=spec.get("cwd", "/"), stdin=subprocess.DEVNULL,
                            start_new_session=True)
    try:
        return proc.wait(timeout=spec["timeout"])
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        log("timed out after %ss" % spec["timeout"])
        return 124


def main():
    # As PID 1, ignore signals from inside the namespace that have no handler: undo Python's SIGINT handler.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    with open(sys.argv[1]) as fh:
        spec = json.load(fh)
    try:
        # Nothing in the sandbox may read this process's memory or /proc/1/environ.
        _check(libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0), "prctl(DUMPABLE)")
        new_session_keyring()
        build_root(spec)
        loopback_up()
        relay = spec.get("relay")
        if relay:
            start_relay(relay["port"], relay["socket"])
        install_seccomp()
        rc = run(spec)
    except Exception as e:  # noqa: BLE001 - report any setup failure and exit 125
        log("setup failed: %s" % e)
        sys.exit(125)
    sys.exit(rc)


if __name__ == "__main__":
    main()
