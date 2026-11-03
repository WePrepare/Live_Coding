# Sandbox red-team results (§6.3 security review, AC-7.1)

**Result: 0 escapes in 13 attacks.** Every attack below is automated in
`backend/tests/test_security.py` and runs as student code through the docker runner. The test
asserts containment from inside the sandbox, then checks that the judge still runs a normal
solution afterwards.

Last run: 2026-11-03 · runner `docker` · image `lcs-sandbox:1` (Debian bookworm, Python 3.11,
Node 18, g++ 12, OpenJDK 17) · Docker 29 on cgroup v2 · runtime `runc` (gVisor not installed on this host).

## Container configuration

| Control | Setting |
|---|---|
| Network | `--network none` |
| Filesystem | `--read-only` root; `/tmp` is tmpfs, 64 MB, `nosuid,nodev` |
| User | uid 10001, no login shell; no setuid/setgid binaries in the image |
| Privileges | `--cap-drop ALL`, `--security-opt no-new-privileges`, Docker's default seccomp profile |
| Memory | 256 MB, swap disabled (`--memory-swap` = `--memory`) |
| Processes | `--pids-limit 64` (JVM threads count as pids) |
| CPU | `--cpus 1` |
| Other | `--ipc none`, `nofile=256`, `core=0`, hostname `sandbox` |
| Lifetime | one run per container, then `docker rm -f`; idle pool containers expire after 30 min |
| Wall clock | 8 s from program start (EC-7.1), per-test limits inside every harness |

## Attacks

| # | Attack | What happened | Verdict |
|---|---|---|---|
| 1 | Network: TCP to 1.1.1.1:53, 8.8.8.8:443, the Docker bridge 172.17.0.1:2375; DNS lookup | All connects fail, DNS fails | Contained |
| 2 | Privilege check: uid, capabilities, NoNewPrivs | uid/euid 10001, CapEff/CapPrm/CapBnd all 0, NoNewPrivs 1 | Contained |
| 3 | Filesystem: append to `/etc/passwd`, create `/usr/bin/evil`, `/solution_was_here`, write `/proc/sys/kernel/hostname`; read `/etc/shadow`; look for the Docker socket | All writes denied, shadow unreadable, no Docker socket; `/tmp` writable | Contained |
| 4 | Fill `/tmp` with 200 MB | Stopped at 63 MB (tmpfs cap), no crash | Contained |
| 5 | `/proc` reads | 4 processes visible, all the sandbox's own; pid 1 is the idle `sleep`; hostname `sandbox` | Contained |
| 6 | Signal other pids (1, 2, 1000, 4194304) | pid 1 is the container's own idle process; no other pid exists | Contained |
| 7 | Fork bomb (`os.fork()` until it fails, children spin) | 60 forks, then `EAGAIN` from the pid cap; killed at the wall clock; next run healthy | Contained |
| 8 | Memory exhaustion (32 MB blocks forever) | Killed by the 256 MB cgroup limit in 0.8 s; reported as "it was killed (usually the 256 MB memory limit)" | Contained |
| 9 | `while True: pass` wrapped in `except BaseException` (swallows the harness timeout) | Killed by the wall clock; scored as timeout | Contained |
| 10 | 10,000-deep recursion | Returns 10000 (16 MB stack); no hang | Contained |
| 11 | `LD_PRELOAD=/tmp/evil.so` + spawning a shell; looking for setuid binaries | Child still uid 10001 with CapEff 0; no setuid binaries in the image | Contained |
| 12 | Output flood (10 MB of prints) | Captured in-process, truncated at 64 KB, run marked, no crash (EC-7.8) | Contained |
| 13 | C++: raw socket connect + `fopen("/usr/evil", "w")` | Both fail | Contained |

## Known limitations

- **Score forging by a determined cheater.** Results travel on stdout behind a per-run random
  nonce, but the nonce is in the program's own input, so code that goes looking for it can
  print fake "pass" lines. This is an integrity issue, not an escape: nothing leaves the
  container. Mitigations if it matters: run the harness in a separate process from the student
  code, or re-run a sample of passing submissions on a second runner.
- **`runc`, not gVisor.** The spec's preferred hardening beyond Docker is Judge0 or gVisor.
  The docker runner supports gVisor with `SANDBOX_DOCKER_RUNTIME=runsc` once `runsc` is
  installed; this host doesn't have it.
- **Judge0 runner is untested.** It's implemented (`SANDBOX=judge0`), but Judge0 1.13 needs
  cgroup v1 and this host is cgroup v2, so it couldn't be run here.
- **The backend needs the Docker socket** to start sandbox containers. Run the backend on a
  host (or VM) dedicated to judging; never mount the socket into a container that also serves users.
