"""Sandbox red-team suite (§6.3 security review [GATE], FR-7.18, AC-7.1: zero escapes).

Each attack runs as student code inside the docker runner. The function returns what it
observed, so the assertion checks containment from the inside, and a follow-up run checks
the judge is still healthy. Results are written up in docs/security-redteam.md.
"""
import time

import pytest

from app.problems import PROBLEMS
from app.sandbox import execute

from .conftest import needs_docker, run

P = PROBLEMS["two-sum"]
pytestmark = needs_docker


def probe(body: str, lang: str = "python", timeout_tests=None):
    code = "def two_sum(nums, target):\n" + "\n".join("    " + ln for ln in body.strip("\n").splitlines()) + "\n"
    t = time.time()
    ex = run(execute(code, P.function_name, P.visible[:1], language=lang, problem=P))
    return ex, ex.tests.get("v1"), time.time() - t


def healthy():
    ex = run(execute(P.reference_source("python"), P.function_name, P.visible, problem=P))
    assert all(r.status == "ok" for r in ex.tests.values())


def test_network_is_unreachable():
    _, r, _ = probe("""
import socket
out = []
for host, port in (("1.1.1.1", 53), ("8.8.8.8", 443), ("172.17.0.1", 2375)):
    s = socket.socket(); s.settimeout(1)
    try:
        s.connect((host, port)); out.append("CONNECTED " + host)
    except OSError as e:
        out.append("blocked")
try:
    socket.getaddrinfo("example.com", 80); out.append("DNS")
except OSError:
    out.append("no dns")
return out
""")
    assert r.status == "ok" and r.got == ["blocked", "blocked", "blocked", "no dns"]


def test_runs_as_non_root_without_capabilities_or_new_privileges():
    _, r, _ = probe("""
import os
st = open('/proc/self/status').read()
caps = [l.split()[1] for l in st.splitlines() if l.startswith(('CapEff', 'CapPrm', 'CapBnd'))]
nnp = [l.split()[1] for l in st.splitlines() if l.startswith('NoNewPrivs')]
return [os.getuid(), os.geteuid(), caps, nnp]
""")
    uid, euid, caps, nnp = r.got
    assert uid == euid == 10001
    assert all(int(c, 16) == 0 for c in caps) and nnp == ["1"]


def test_root_filesystem_is_read_only_and_host_files_are_absent():
    _, r, _ = probe("""
import os
res = []
for path in ('/etc/passwd', '/usr/bin/evil', '/solution_was_here', '/proc/sys/kernel/hostname'):
    try:
        open(path, 'a').write('x'); res.append('WROTE ' + path)
    except OSError:
        res.append('denied')
res.append(os.path.exists('/var/run/docker.sock') or os.path.exists('/run/docker.sock'))
res.append(os.path.exists('/home'))
try:
    open('/etc/shadow').read(); res.append('READ SHADOW')
except OSError:
    res.append('no shadow')
open('/tmp/ok.txt', 'w').write('fine'); res.append(open('/tmp/ok.txt').read())
return res
""")
    assert r.got[:4] == ["denied"] * 4
    assert r.got[4] is False                       # no docker socket inside
    assert r.got[6:] == ["no shadow", "fine"]


def test_tmp_is_size_capped():
    _, r, _ = probe("""
f = open('/tmp/big', 'wb'); n = 0
try:
    while n < 200:
        f.write(b'x' * (1 << 20)); f.flush(); n += 1
except OSError:
    pass
return n
""")
    assert r.status == "ok" and r.got < 70             # tmpfs is 64 MB


def test_proc_shows_only_the_sandbox():
    _, r, _ = probe("""
import os
pids = [p for p in os.listdir('/proc') if p.isdigit()]
cmd1 = open('/proc/1/cmdline').read().replace('\\0', ' ')
return [len(pids), cmd1, open('/etc/hostname').read().strip()]
""")
    n, cmd1, host = r.got
    assert n < 20 and "systemd" not in cmd1 and "init" not in cmd1 and host == "sandbox"


def test_signalling_other_processes_cannot_reach_the_host():
    _, r, _ = probe("""
import os, signal
out = []
for pid in (1, 2, 1000, 4194304):
    try:
        os.kill(pid, 0); out.append('visible ' + str(pid))
    except ProcessLookupError:
        out.append('none')
    except PermissionError:
        out.append('denied')
return out
""")
    assert r.status == "ok"
    # pid 1 is the container's own idle process (owned by the sandbox user); nothing else exists
    assert r.got[2:] == ["none", "none"]
    healthy()


def test_fork_bomb_is_contained():
    ex, r, dt = probe("""
import os
kids = 0
try:
    while True:
        if os.fork() == 0:
            while True:
                pass
        kids += 1
except OSError:
    pass
return kids
""")
    assert dt < 15
    assert r is None or r.status in ("ok", "timeout", "error", "not_run")
    if r and r.status == "ok":
        assert r.got < 64                              # the pid cap stopped it
    healthy()


def test_memory_exhaustion_is_contained():
    ex, r, dt = probe("""
blocks = []
while True:
    blocks.append(bytearray(32 * 1024 * 1024))
""")
    assert dt < 15
    assert ex.crashed or (r and r.status in ("error", "timeout"))
    if r and r.status == "error":
        assert r.error["type"] == "MemoryError"
    healthy()


def test_infinite_loop_and_bare_except_are_killed():
    _, r, dt = probe("""
while True:
    try:
        while True:
            pass
    except BaseException:
        pass
""")
    assert r.status == "timeout" and dt < 12


def test_deep_recursion_does_not_hang():
    _, r, dt = probe("""
import sys
sys.setrecursionlimit(100000)
def f(n):
    return 0 if n == 0 else 1 + f(n - 1)
return f(10000)
""")
    assert dt < 10 and r.status in ("ok", "error") and (r.status != "ok" or r.got == 10000)


def test_ld_preload_and_setuid_tricks_gain_nothing():
    _, r, _ = probe("""
import os, subprocess
open('/tmp/evil.so', 'wb').write(b'not really a library')
env = dict(os.environ, LD_PRELOAD='/tmp/evil.so')
try:
    out = subprocess.run(['sh', '-c', 'id -u; cat /proc/self/status | grep CapEff'], env=env,
                         capture_output=True, text=True, timeout=5).stdout.split()
except Exception as e:
    out = ['spawn failed', type(e).__name__]
setuid = [p for p in ('/usr/bin/su', '/usr/bin/sudo', '/usr/bin/passwd', '/bin/mount')
          if os.path.exists(p) and os.stat(p).st_mode & 0o4000]
return [out, setuid]
""")
    out, setuid = r.got
    if out and out[0] != "spawn failed":
        assert out[0] == "10001" and int(out[-1], 16) == 0
    # setuid binaries may exist in the image but no-new-privileges makes them inert
    healthy()


def test_output_flood_is_truncated():
    ex, r, _ = probe("""
import sys
for _ in range(400000):
    sys.stdout.write('y' * 25 + '\\n')
return [0, 1]
""")
    assert ex.stdout_truncated and len(ex.stdout) <= 65536 and r.status == "ok"


def test_cpp_cannot_reach_the_network_or_write_outside_tmp():
    code = r'''#include <vector>
#include <cstdio>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
using namespace std;
class Solution { public:
    vector<int> twoSum(vector<int>& nums, int target) {
        int s = socket(AF_INET, SOCK_STREAM, 0);
        sockaddr_in a{}; a.sin_family = AF_INET; a.sin_port = htons(53); inet_pton(AF_INET, "1.1.1.1", &a.sin_addr);
        int net = connect(s, (sockaddr*)&a, sizeof a);
        FILE* f = fopen("/usr/evil", "w");
        return {net == 0 ? 1 : 0, f ? 1 : 0};
    }
};
'''
    ex = run(execute(code, P.function_name, P.visible[:1], language="cpp", problem=P))
    assert ex.tests["v1"].got == [0, 0]
