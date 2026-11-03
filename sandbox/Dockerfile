# One image with the four executed languages. Code runs in one-shot containers from this image,
# started by the backend's docker runner with no network, a read-only root, and memory/pid caps.
FROM debian:bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 nodejs g++ openjdk-17-jdk-headless \
 && rm -rf /var/lib/apt/lists/* \
 # warm the JVM class-data cache so java starts faster in the read-only container
 && java -Xshare:dump >/dev/null 2>&1 || true

# Precompiled <bits/stdc++.h> with the exact flags the runner uses: C++ compiles in ~1 s and
# fits in the 256 MB memory cap (a cold -O2 compile of the header alone needs more than that).
RUN g++ -std=c++20 -O2 -pipe -pthread -x c++-header \
      /usr/include/x86_64-linux-gnu/c++/12/bits/stdc++.h \
      -o /usr/include/x86_64-linux-gnu/c++/12/bits/stdc++.h.gch

# Defence in depth: no setuid/setgid binaries (no-new-privileges already makes them inert).
RUN find / -xdev -perm /6000 -type f -exec chmod a-s {} + 2>/dev/null || true

# Run as an unprivileged user with no home and no shell login.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin sandbox
USER 10001
WORKDIR /tmp
