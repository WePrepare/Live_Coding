"""Self-contained Python reference functions for the practice bank."""


def pivot_index(a):
    right = sum(a)
    left = 0
    for i in range(len(a)):
        right -= a[i]
        if left == right:
            return i
        left += a[i]
    return -1


def equal_pairs(a):
    counts = [0] * 101
    total = 0
    for x in a:
        total += counts[x]
        counts[x] += 1
    return total


def first_unique(a):
    counts = [0] * 101
    for x in a:
        counts[x] += 1
    for i in range(len(a)):
        if counts[a[i]] == 1:
            return i
    return -1


def longest_run(a):
    best = 1
    run = 1
    for i in range(1, len(a)):
        if a[i] == a[i - 1]:
            run += 1
        else:
            run = 1
        best = max(best, run)
    return best


def missing_positive(a):
    seen = [0] * 101
    for x in a:
        seen[x] = 1
    for j in range(1, 101):
        if seen[j] == 0:
            return j
    return 101


def split_count(a):
    right = sum(a)
    left = 0
    ans = 0
    for i in range(len(a) - 1):
        left += a[i]
        right -= a[i]
        if left >= right:
            ans += 1
    return ans


def closest_repeat(a):
    last = [0] * 101
    best = len(a) + 1
    for i in range(len(a)):
        if last[a[i]] > 0:
            best = min(best, i + 1 - last[a[i]])
        last[a[i]] = i + 1
    if best > len(a):
        return -1
    return best


def divisible_pairs(a, k):
    counts = [0] * k
    ans = 0
    for x in a:
        r = x % k
        ans += counts[(k - r) % k]
        counts[r] += 1
    return ans


def shortest_degree(a):
    counts = [0] * 101
    start = [0] * 101
    degree = 0
    best = len(a)
    for i in range(len(a)):
        x = a[i]
        if counts[x] == 0:
            start[x] = i
        counts[x] += 1
        if counts[x] > degree:
            degree = counts[x]
            best = i - start[x] + 1
        elif counts[x] == degree:
            best = min(best, i - start[x] + 1)
    return best


def peak_window(a, k):
    total = 0
    best = 0
    for i in range(len(a)):
        total += a[i]
        if i >= k:
            total -= a[i - k]
        best = max(best, total)
    return best


def shortest_sum(a, k):
    left = 0
    total = 0
    best = len(a) + 1
    for i in range(len(a)):
        total += a[i]
        while total >= k:
            best = min(best, i - left + 1)
            total -= a[left]
            left += 1
    if best > len(a):
        return 0
    return best


def bounded_distinct(a, k):
    freq = [0] * 101
    left = 0
    kinds = 0
    ans = 0
    for i in range(len(a)):
        if freq[a[i]] == 0:
            kinds += 1
        freq[a[i]] += 1
        while kinds > k:
            freq[a[left]] -= 1
            if freq[a[left]] == 0:
                kinds -= 1
            left += 1
        ans += i - left + 1
    return ans


def sorted_pair_count(a, k):
    i = 0
    j = len(a) - 1
    ans = 0
    while i < j:
        if a[i] + a[j] <= k:
            ans += j - i
            i += 1
        else:
            j -= 1
    return ans


def zero_budget(a, k):
    left = 0
    best = 0
    for i in range(len(a)):
        if a[i] == 0:
            k -= 1
        while k < 0:
            if a[left] == 0:
                k += 1
            left += 1
        best = max(best, i - left + 1)
    return best


def exact_sum_ranges(a, k):
    ans = 0
    for limit in range(k - 1, k + 1):
        left = 0
        total = 0
        for i in range(len(a)):
            total += a[i]
            while total > limit:
                total -= a[left]
                left += 1
            if limit == k:
                ans += i - left + 1
            else:
                ans -= i - left + 1
    return ans


def insertion_point(a, k):
    lo = 0
    hi = len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < k:
            lo = mid + 1
        else:
            hi = mid
    return lo


def last_match(a, k):
    lo = 0
    hi = len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] <= k:
            lo = mid + 1
        else:
            hi = mid
    if lo > 0 and a[lo - 1] == k:
        return lo - 1
    return -1


def citation_index(a):
    lo = 0
    hi = len(a)
    while lo < hi:
        m = (lo + hi) // 2
        if a[m] >= len(a) - m:
            hi = m
        else:
            lo = m + 1
    return len(a) - lo


def shipping_capacity(a, k):
    lo = 1
    hi = sum(a) + 1
    while lo < hi:
        m = (lo + hi) // 2
        days = 1
        used = 0
        for x in a:
            if x > m:
                days = k + 1
                break
            if used + x > m:
                used = 0
                days += 1
            used += x
        if days <= k:
            hi = m
        else:
            lo = m + 1
    return lo


def batch_speed(a, k):
    lo = 1
    hi = 100
    while lo < hi:
        m = (lo + hi) // 2
        hours = 0
        for x in a:
            hours += (x + m - 1) // m
        if hours <= k:
            hi = m
        else:
            lo = m + 1
    return lo


def cancel_neighbors(a):
    stack = [0] * len(a)
    size = 0
    for x in a:
        if size > 0 and stack[size - 1] == x:
            size -= 1
        else:
            stack[size] = x
            size += 1
    return size


def skyline_blocks(a):
    stack = [0] * len(a)
    size = 0
    blocks = 0
    for x in a:
        while size > 0 and stack[size - 1] > x:
            size -= 1
        if x > 0 and (size == 0 or stack[size - 1] < x):
            stack[size] = x
            size += 1
            blocks += 1
    return blocks


def histogram_area(a):
    stack = [0] * len(a)
    size = 0
    best = 0
    for i in range(len(a) + 1):
        while size > 0 and (i == len(a) or a[stack[size - 1]] >= a[i]):
            size -= 1
            left = 0
            if size > 0:
                left = stack[size - 1] + 1
            best = max(best, a[stack[size]] * (i - left))
        if i < len(a):
            stack[size] = i
            size += 1
    return best


def window_max_total(a, k):
    q = [0] * len(a)
    head = 0
    end = 0
    total = 0
    for i in range(len(a)):
        if head < end and q[head] <= i - k:
            head += 1
        while head < end and a[q[end - 1]] <= a[i]:
            end -= 1
        q[end] = i
        end += 1
        if i >= k - 1:
            total += a[q[head]]
    return total


def span_total(a):
    stack = [0] * len(a)
    size = 0
    ans = 0
    for i in range(len(a)):
        while size > 0 and a[stack[size - 1]] <= a[i]:
            size -= 1
        ans += i + 1
        if size > 0:
            ans -= stack[size - 1] + 1
        stack[size] = i
        size += 1
    return ans


def queue_peak(a):
    pending = 0
    best = 0
    for x in a:
        pending = max(0, pending - 1) + x
        best = max(best, pending)
    return best


def chain_length(a):
    seen = [0] * len(a)
    node = 0
    count = 0
    while node != -1 and seen[node] == 0:
        seen[node] = 1
        count += 1
        node = a[node]
    return count


def loop_entry(a):
    seen = [0] * len(a)
    node = 0
    while node != -1 and seen[node] == 0:
        seen[node] = 1
        node = a[node]
    return node


def loop_size(a):
    step = [0] * len(a)
    node = 0
    pos = 1
    while node != -1 and step[node] == 0:
        step[node] = pos
        pos += 1
        node = a[node]
    if node == -1:
        return 0
    return pos - step[node]


def first_merge(a, k):
    seen = [0] * len(a)
    node = 0
    while node != -1:
        seen[node] = 1
        node = a[node]
    while k != -1 and seen[k] == 0:
        k = a[k]
    return k


def middle_node(a):
    slow = 0
    fast = 0
    while fast != -1 and a[fast] != -1:
        slow = a[slow]
        fast = a[a[fast]]
    return slow


def kth_from_tail(a, k):
    lead = 0
    for i in range(k):
        if lead == -1:
            return -1
        lead = a[lead]
    node = 0
    while lead != -1:
        lead = a[lead]
        node = a[node]
    return node


def reverse_link(a, k):
    prev = -1
    node = 0
    while node != -1:
        if node == k:
            return prev
        prev = node
        node = a[node]
    return a[k]


def jump_links(a, k):
    seen = [0] * len(a)
    node = 0
    pos = 1
    while node != -1 and k > 0:
        if seen[node] > 0:
            k = k % (pos - seen[node])
            break
        seen[node] = pos
        node = a[node]
        pos += 1
        k -= 1
    while node != -1 and k > 0:
        k -= 1
        node = a[node]
    return node


def tree_height(a):
    depth = [0] * len(a)
    best = 0
    for i in range(1, len(a)):
        depth[i] = depth[a[i]] + 1
        best = max(best, depth[i])
    return best


def leaf_count(a):
    parent = [0] * len(a)
    for i in range(1, len(a)):
        parent[a[i]] = 1
    return len(a) - sum(parent)


def widest_level(a):
    depth = [0] * len(a)
    counts = [0] * len(a)
    best = 0
    for i in range(len(a)):
        if i > 0:
            depth[i] = depth[a[i]] + 1
        counts[depth[i]] += 1
        best = max(best, counts[depth[i]])
    return best


def common_ancestor(a, k):
    node = len(a) - 1
    while node != k:
        if node > k:
            node = a[node]
        else:
            k = a[k]
    return node


def subtree_size(a, k):
    sizes = [1] * len(a)
    for i in range(len(a) - 1, 0, -1):
        sizes[a[i]] += sizes[i]
    return sizes[k]


def depth_total(a):
    depth = [0] * len(a)
    for i in range(1, len(a)):
        depth[i] = depth[a[i]] + 1
    return sum(depth)


def tree_diameter(a):
    height = [0] * len(a)
    best = 0
    for i in range(len(a) - 1, 0, -1):
        p = a[i]
        best = max(best, height[p] + height[i] + 1)
        height[p] = max(height[p], height[i] + 1)
    return best


def even_cuts(a):
    sizes = [1] * len(a)
    cuts = 0
    if len(a) % 2:
        return -1
    for i in range(len(a) - 1, 0, -1):
        if sizes[i] % 2 == 0:
            cuts += 1
        sizes[a[i]] += sizes[i]
    return cuts


def independent_nodes(a):
    take = [1] * len(a)
    skip = [0] * len(a)
    for i in range(len(a) - 1, 0, -1):
        take[a[i]] += skip[i]
        skip[a[i]] += max(skip[i], take[i])
    return max(take[0], skip[0])


def tree_center(a):
    sizes = [1] * len(a)
    largest = [0] * len(a)
    best = len(a)
    for i in range(len(a) - 1, 0, -1):
        sizes[a[i]] += sizes[i]
        largest[a[i]] = max(largest[a[i]], sizes[i])
    for j in range(len(a)):
        best = min(best, max(largest[j], len(a) - sizes[j]))
    return best


def bst_search_cost(a, k):
    node = 0
    checks = 0
    while node < len(a):
        checks += 1
        if a[node] == k:
            return checks
        if a[node] > k:
            node = 2 * node + 1
        else:
            node = 2 * node + 2
    return -1


def bst_min_gap(a):
    stack = [0] * len(a)
    size = 0
    node = 0
    prev = -1000000
    best = 1000000
    while size > 0 or node < len(a):
        while node < len(a):
            stack[size] = node
            size += 1
            node = 2 * node + 1
        size -= 1
        node = stack[size]
        best = min(best, a[node] - prev)
        prev = a[node]
        node = 2 * node + 2
    if len(a) == 1:
        return -1
    return best


def component_count(a):
    n = len(a)
    seen = [0] * n
    q = [0] * n
    ans = 0
    for i in range(n):
        if seen[i]:
            continue
        ans += 1
        seen[i] = 1
        q[0] = i
        head = 0
        end = 1
        while head < end:
            u = q[head]
            head += 1
            for j in range(n):
                if a[u][j] and seen[j] == 0:
                    seen[j] = 1
                    q[end] = j
                    end += 1
    return ans


def shortest_route(a):
    n = len(a)
    dist = [0] * n
    q = [0] * n
    head = 0
    end = 1
    dist[0] = 1
    while head < end:
        u = q[head]
        head += 1
        for i in range(n):
            if a[u][i] and dist[i] == 0:
                dist[i] = dist[u] + 1
                q[end] = i
                end += 1
    return dist[n - 1] - 1


def two_teams(a):
    n = len(a)
    color = [0] * n
    q = [0] * n
    for i in range(n):
        if color[i]:
            continue
        color[i] = 1
        head = 0
        end = 1
        q[0] = i
        while head < end:
            u = q[head]
            head += 1
            for j in range(n):
                if a[u][j] == 0:
                    continue
                if color[j] == color[u]:
                    return 0
                if color[j] == 0:
                    color[j] = 3 - color[u]
                    q[end] = j
                    end += 1
    return 1


def triangle_count(a):
    ans = 0
    for i in range(len(a)):
        for j in range(i):
            if a[i][j]:
                for k in range(j):
                    ans += a[i][k] * a[j][k]
    return ans


def complete_hubs(a):
    ans = 0
    for i in range(len(a)):
        degree = 0
        for j in range(len(a)):
            degree += a[i][j]
        if degree == len(a) - 1:
            ans += 1
    return ans


def spanning_excess(a):
    n = len(a)
    parent = [0] * n
    for i in range(n):
        parent[i] = i
    ans = 0
    for u in range(n):
        for v in range(u):
            if a[u][v] == 0:
                continue
            x = parent[u]
            y = parent[v]
            if x == y:
                ans += 1
            else:
                for j in range(n):
                    if parent[j] == y:
                        parent[j] = x
    return ans


def prerequisite_rounds(a):
    n = len(a)
    degree = [0] * n
    depth = [1] * n
    q = [0] * n
    end = 0
    for i in range(n):
        for j in range(n):
            degree[i] += a[j][i]
        if degree[i] == 0:
            q[end] = i
            end += 1
    head = 0
    ans = 0
    while head < end:
        u = q[head]
        head += 1
        ans = max(ans, depth[u])
        for v in range(n):
            if a[u][v]:
                degree[v] -= 1
                depth[v] = max(depth[v], depth[u] + 1)
                if degree[v] == 0:
                    q[end] = v
                    end += 1
    if end < n:
        return -1
    return ans


def terminal_vertex(a):
    candidate = 0
    for i in range(1, len(a)):
        if a[candidate][i]:
            candidate = i
    for j in range(len(a)):
        if j != candidate and (a[candidate][j] or a[j][candidate] == 0):
            return -1
    return candidate


def mutual_links(a):
    ans = 0
    for i in range(len(a)):
        for j in range(i):
            ans += a[i][j] * a[j][i]
    return ans


def stair_cost(a):
    prev = 0
    curr = 0
    for x in a:
        cost = min(prev, curr) + x
        prev = curr
        curr = cost
    return min(prev, curr)


def increasing_length(a):
    tails = [0] * len(a)
    size = 0
    for x in a:
        lo = 0
        hi = size
        while lo < hi:
            m = (lo + hi) // 2
            if tails[m] < x:
                lo = m + 1
            else:
                hi = m
        tails[lo] = x
        if lo == size:
            size += 1
    return size


def balanced_partition(a):
    total = sum(a)
    if total % 2:
        return 0
    target = total // 2
    dp = [0] * (target + 1)
    dp[0] = 1
    for x in a:
        for j in range(target, x - 1, -1):
            dp[j] = max(dp[j], dp[j - x])
    return dp[target]


def frog_energy(a):
    dp = [0] * len(a)
    for i in range(1, len(a)):
        dp[i] = dp[i - 1] + abs(a[i] - a[i - 1])
        if i >= 2:
            dp[i] = min(dp[i], dp[i - 2] + abs(a[i] - a[i - 2]))
    return dp[len(a) - 1]


def palindrome_removals(a):
    n = len(a)
    dp = [0] * n
    for i in range(n - 2, -1, -1):
        diagonal = 0
        for j in range(i + 1, n):
            old = dp[j]
            if a[i] == a[j]:
                dp[j] = diagonal
            else:
                dp[j] = 1 + min(dp[j], dp[j - 1])
            diagonal = old
    return dp[n - 1]


def arithmetic_slices(a):
    ans = 0
    run = 0
    for i in range(2, len(a)):
        if a[i] + a[i - 2] == 2 * a[i - 1]:
            run += 1
        else:
            run = 0
        ans += run
    return ans


def cooldown_profit(a):
    free = 0
    sold = 0
    hold = -10000
    for x in a:
        new_sold = hold + x
        hold = max(hold, free - x)
        free = max(free, sold)
        sold = new_sold
    return max(free, sold)


def end_game(a):
    dp = [0] * len(a)
    for i in range(len(a) - 1, -1, -1):
        dp[i] = a[i]
        for j in range(i + 1, len(a)):
            dp[j] = max(a[i] - dp[j], a[j] - dp[j - 1])
    return dp[len(a) - 1]


def jump_count(a):
    dp = [0] * len(a)
    dp[0] = 1
    for i in range(len(a)):
        for j in range(i + 1, min(len(a), i + a[i] + 1)):
            dp[j] = (dp[j] + dp[i]) % 1000000007
    return dp[len(a) - 1]


def subset_target(a, k):
    n = len(a)
    values = [0] * (n + 2)
    phase = [0] * (n + 2)
    best = 0
    i = 0
    while i >= 0:
        value = values[i]
        if i >= n:
            if value == k:
                best += 1
            i -= 1
            continue
        if phase[i] == 0:
            phase[i] = 1
            if value + a[i] > k:
                continue
            values[i + 1] = value + a[i]
            i += 1
            phase[i] = 0
        elif phase[i] == 1:
            phase[i] = 2
            values[i + 1] = value
            i += 1
            phase[i] = 0
        else:
            i -= 1
    return best


def sign_assignments(a, k):
    n = len(a)
    values = [0] * (n + 2)
    phase = [0] * (n + 2)
    best = 0
    i = 0
    while i >= 0:
        value = values[i]
        if i >= n:
            if value == k:
                best += 1
            i -= 1
            continue
        if phase[i] == 0:
            phase[i] = 1
            values[i + 1] = value + a[i]
            i += 1
            phase[i] = 0
        elif phase[i] == 1:
            phase[i] = 2
            values[i + 1] = value - a[i]
            i += 1
            phase[i] = 0
        else:
            i -= 1
    return best


def best_packing(a, k):
    n = len(a)
    values = [0] * (n + 2)
    phase = [0] * (n + 2)
    best = 0
    i = 0
    while i >= 0:
        value = values[i]
        if i >= n:
            best = max(best, value)
            i -= 1
            continue
        if phase[i] == 0:
            phase[i] = 1
            if value + a[i] > k:
                continue
            values[i + 1] = value + a[i]
            i += 1
            phase[i] = 0
        elif phase[i] == 1:
            phase[i] = 2
            values[i + 1] = value
            i += 1
            phase[i] = 0
        else:
            i -= 1
    return best


def independent_picks(a, k):
    n = len(a)
    values = [0] * (n + 2)
    phase = [0] * (n + 2)
    best = 0
    i = 0
    while i >= 0:
        value = values[i]
        if i >= n:
            if value == k:
                best += 1
            i -= 1
            continue
        if phase[i] == 0:
            phase[i] = 1
            if value + a[i] > k:
                continue
            values[i + 1] = value + a[i]
            if i + 1 < n:
                phase[i + 1] = 2
                values[i + 2] = values[i + 1]
                i += 1
            i += 1
            phase[i] = 0
        elif phase[i] == 1:
            phase[i] = 2
            values[i + 1] = value
            i += 1
            phase[i] = 0
        else:
            i -= 1
    return best


def equal_teams(a):
    n = len(a)
    values = [0] * (n + 2)
    phase = [0] * (n + 2)
    counts = [0] * (n + 2)
    total = sum(a)
    best = total
    i = 0
    while i >= 0:
        value = values[i]
        count = counts[i]
        if i >= n:
            if count == n // 2:
                best = min(best, abs(total - 2 * value))
            i -= 1
            continue
        if phase[i] == 0:
            phase[i] = 1
            if count >= n // 2:
                continue
            counts[i + 1] = count + 1
            values[i + 1] = value + a[i]
            i += 1
            phase[i] = 0
        elif phase[i] == 1:
            phase[i] = 2
            counts[i + 1] = count
            values[i + 1] = value
            i += 1
            phase[i] = 0
        else:
            i -= 1
    return best


def increasing_picks(a, k):
    n = len(a)
    values = [0] * (n + 2)
    phase = [0] * (n + 2)
    counts = [0] * (n + 2)
    values[0] = -1
    best = 0
    i = 0
    while i >= 0:
        value = values[i]
        count = counts[i]
        if i >= n:
            if count == k:
                best += 1
            i -= 1
            continue
        if phase[i] == 0:
            phase[i] = 1
            if a[i] <= value or count >= k:
                continue
            counts[i + 1] = count + 1
            values[i + 1] = a[i]
            i += 1
            phase[i] = 0
        elif phase[i] == 1:
            phase[i] = 2
            counts[i + 1] = count
            values[i + 1] = value
            i += 1
            phase[i] = 0
        else:
            i -= 1
    return best


def xor_target(a, k):
    n = len(a)
    values = [0] * (n + 2)
    phase = [0] * (n + 2)
    best = 0
    i = 0
    while i >= 0:
        value = values[i]
        if i >= n:
            if value == k:
                best += 1
            i -= 1
            continue
        if phase[i] == 0:
            phase[i] = 1
            values[i + 1] = value ^ a[i]
            i += 1
            phase[i] = 0
        elif phase[i] == 1:
            phase[i] = 2
            values[i + 1] = value
            i += 1
            phase[i] = 0
        else:
            i -= 1
    return best


def merge_cost(a):
    import heapq

    heapq.heapify(a)
    cost = 0
    while len(a) > 1:
        first = heapq.heappop(a)
        pair = first + heapq.heappop(a)
        cost += pair
        heapq.heappush(a, pair)
    return cost


def stone_remainder(a):
    import heapq

    for i in range(len(a)):
        a[i] = -a[i]
    heapq.heapify(a)
    while len(a) > 1:
        first = heapq.heappop(a)
        diff = first - heapq.heappop(a)
        heapq.heappush(a, diff)
    return -heapq.heappop(a)


def minimum_jumps(a):
    end = 0
    far = 0
    jumps = 0
    for i in range(len(a) - 1):
        far = max(far, i + a[i])
        if i == end:
            if far == end:
                return -1
            jumps += 1
            end = far
    return jumps


def candy_total(a):
    candies = [1] * len(a)
    for i in range(1, len(a)):
        if a[i] > a[i - 1]:
            candies[i] = candies[i - 1] + 1
    for j in range(len(a) - 2, -1, -1):
        if a[j] > a[j + 1]:
            candies[j] = max(candies[j], candies[j + 1] + 1)
    return sum(candies)


def rescue_boats(a):
    a.sort()
    i = 0
    j = len(a) - 1
    boats = 0
    while i <= j:
        if a[i] + a[j] <= 100:
            i += 1
        j -= 1
        boats += 1
    return boats


def bit_total(a):
    total = 0
    for x in a:
        while x > 0:
            x = x & (x - 1)
            total += 1
    return total


def bit_distance(a):
    ans = 0
    for i in range(7):
        ones = 0
        for x in a:
            ones += (x >> i) & 1
        ans += ones * (len(a) - ones)
    return ans


def maximum_and(a):
    if len(a) < 2:
        return -1
    ans = 0
    for i in range(6, -1, -1):
        trial = ans | (1 << i)
        count = 0
        for x in a:
            if (x & trial) == trial:
                count += 1
        if count >= 2:
            ans = trial
    return ans


def odd_frequencies(a):
    flags = [0] * 101
    for x in a:
        flags[x] ^= 1
    ans = 0
    for i in range(101):
        if flags[i]:
            ans ^= i
    return ans


def palindrome_capacity(a):
    counts = [0] * 26
    for i in range(len(a)):
        counts[ord(a[i]) - 97] += 1
    pairs = 0
    for j in range(26):
        pairs += counts[j] // 2
    return min(len(a), 2 * pairs + 1)


def partition_labels_count(a):
    last = [0] * 26
    for i in range(len(a)):
        last[ord(a[i]) - 97] = i
    end = 0
    parts = 0
    for j in range(len(a)):
        end = max(end, last[ord(a[j]) - 97])
        if end == j:
            parts += 1
    return parts


def prefix_border(a):
    fail = [0] * len(a)
    for i in range(1, len(a)):
        j = fail[i - 1]
        while j > 0 and a[i] != a[j]:
            j = fail[j - 1]
        if a[i] == a[j]:
            j += 1
        fail[i] = j
    return fail[len(a) - 1]


def distinct_subsequences(a):
    last = [0] * 26
    ways = 1
    for i in range(len(a)):
        c = ord(a[i]) - 97
        prev = ways
        ways = (ways + ways - last[c]) % 1000000007
        if ways < 0:
            ways += 1000000007
        last[c] = prev
    return (ways + 1000000006) % 1000000007


def alphabet_wrap(a):
    best = [0] * 26
    run = 0
    prev = -2
    for i in range(len(a)):
        c = ord(a[i]) - 97
        if c == (prev + 1) % 26:
            run += 1
        else:
            run = 1
        best[c] = max(best[c], run)
        prev = c
    return sum(best)


def uniform_replacements(a, k):
    freq = [0] * 26
    left = 0
    peak = 0
    best = 0
    for i in range(len(a)):
        c = ord(a[i]) - 97
        freq[c] += 1
        peak = max(peak, freq[c])
        if i - left + 1 > peak + k:
            freq[ord(a[left]) - 97] -= 1
            left += 1
        best = max(best, i - left + 1)
    return best


def ordered_triples(a):
    first = 0
    pairs = 0
    triples = 0
    for i in range(len(a)):
        c = ord(a[i]) - 97
        if c == 0:
            first += 1
        if c == 1:
            pairs = (pairs + first) % 1000000007
        if c == 2:
            triples = (triples + pairs) % 1000000007
    return triples


def unique_letter_total(a):
    prev = [0] * 26
    older = [0] * 26
    end = 0
    total = 0
    for i in range(len(a)):
        c = ord(a[i]) - 97
        end += i + 1 - prev[c] - (prev[c] - older[c])
        total = (total + end) % 1000000007
        older[c] = prev[c]
        prev[c] = i + 1
    return total


def reachable_pairs(a):
    n = len(a)
    ans = 0
    q = [0] * n
    seen = [0] * n
    for i in range(n):
        head = 0
        end = 1
        q[0] = i
        seen[i] = i + 1
        while head < end:
            u = q[head]
            head += 1
            for j in range(n):
                if a[u][j] and seen[j] != i + 1:
                    seen[j] = i + 1
                    q[end] = j
                    end += 1
        ans += end - 1
    return ans


def safe_vertices(a):
    n = len(a)
    degree = [0] * n
    q = [0] * n
    end = 0
    for i in range(n):
        for j in range(n):
            degree[i] += a[i][j]
        if degree[i] == 0:
            q[end] = i
            end += 1
    head = 0
    while head < end:
        v = q[head]
        head += 1
        for u in range(n):
            if a[u][v]:
                degree[u] -= 1
                if degree[u] == 0:
                    q[end] = u
                    end += 1
    return end


def shortest_path_count(a):
    n = len(a)
    q = [0] * n
    depth = [0] * n
    ways = [0] * n
    ways[0] = 1
    depth[0] = 1
    head = 0
    end = 1
    while head < end:
        u = q[head]
        head += 1
        for i in range(n):
            if a[u][i] == 0:
                continue
            if depth[i] == 0:
                depth[i] = depth[u] + 1
                q[end] = i
                end += 1
            if depth[i] == depth[u] + 1:
                ways[i] = (ways[i] + ways[u]) % 1000000007
    return ways[n - 1]


def network_radius(a):
    n = len(a)
    best = n
    q = [0] * n
    for i in range(n):
        distance = [0] * n
        distance[i] = 1
        q[0] = i
        head = 0
        end = 1
        while head < end:
            v = q[head]
            head += 1
            for j in range(n):
                if a[v][j] and distance[j] == 0:
                    distance[j] = distance[v] + 1
                    q[end] = j
                    end += 1
        if end < n:
            return -1
        best = min(best, distance[q[n - 1]] - 1)
    return best


def euler_trail(a):
    n = len(a)
    odd = 0
    start = 0
    active = 0
    for i in range(n):
        degree = 0
        for j in range(n):
            degree += a[i][j]
        if degree > 0:
            start = i
            active += 1
        odd += degree % 2
    if active == 0:
        return 1
    if odd > 2:
        return 0
    q = [0] * n
    seen = [0] * n
    seen[start] = 1
    q[0] = start
    head = 0
    end = 1
    while head < end:
        u = q[head]
        head += 1
        for v in range(n):
            if a[u][v] and seen[v] == 0:
                q[end] = v
                end += 1
                seen[v] = 1
    if end == active:
        return 1
    return 0


def tree_distance_sum(a, k):
    n = len(a)
    sizes = [1] * n
    dist = [0] * n
    total = 0
    for i in range(n - 1, 0, -1):
        sizes[a[i]] += sizes[i]
        total += sizes[i]
    dist[0] = total
    for j in range(1, n):
        dist[j] = dist[a[j]] + n - 2 * sizes[j]
    return dist[k]


def matching_edges(a):
    n = len(a)
    free = [0] * n
    gain = [0] * n
    for i in range(n - 1, 0, -1):
        p = a[i]
        free[p] += free[i] + gain[i]
        gain[p] = max(gain[p], 1 - gain[i])
    return free[0] + gain[0]


def leaf_pairs(a):
    n = len(a)
    leaves = [0] * n
    ans = 0
    for i in range(n - 1, 0, -1):
        if leaves[i] == 0:
            leaves[i] = 1
        if a[i] == 0:
            ans += leaves[0] * leaves[i]
        leaves[a[i]] += leaves[i]
    return ans


def bst_floor(a, k):
    node = 0
    best = -1
    while node < len(a):
        if a[node] <= k:
            best = a[node]
            node = node * 2 + 2
        else:
            node = node * 2 + 1
    return best


def tree_balance(a):
    n = len(a)
    total = 0
    size = [1] * n
    for i in range(n - 1, 0, -1):
        total += abs(n - 2 * size[i])
        size[a[i]] += size[i]
    return total


def circular_loot(a):
    n = len(a)
    best = a[0]
    for start in range(2):
        prev = 0
        curr = 0
        for i in range(start, n - 1 + start):
            value = max(curr, prev + a[i])
            prev = curr
            curr = value
        best = max(best, curr)
    return best


def wiggle_length(a):
    up = 1
    down = 1
    for i in range(1, len(a)):
        if a[i] > a[i - 1]:
            up = down + 1
        if a[i] < a[i - 1]:
            down = up + 1
    return max(up, down)


def balloon_score(a):
    n = len(a)
    size = n + 2
    v = [1] * size
    dp = [0] * (size * size)
    for i in range(n):
        v[i + 1] = a[i]
    for gap in range(2, size):
        for left in range(size - gap):
            right = left + gap
            for j in range(left + 1, right):
                score = (
                    dp[left * size + j]
                    + dp[j * size + right]
                    + v[left] * v[j] * v[right]
                )
                dp[left * size + right] = max(dp[left * size + right], score)
    return dp[size - 1]


def longest_mountain(a):
    up = 0
    down = 0
    best = 0
    for i in range(1, len(a)):
        if a[i] == a[i - 1] or (down > 0 and a[i] > a[i - 1]):
            up = 0
            down = 0
        if a[i] > a[i - 1]:
            up += 1
        if a[i] < a[i - 1] and up > 0:
            down += 1
            best = max(best, up + down + 1)
    return best


def erase_groups(a):
    n = len(a)
    dp = [0] * (n * n)
    for i in range(n - 1, -1, -1):
        dp[i * n + i] = 1
        for j in range(i + 1, n):
            best = 1 + dp[(i + 1) * n + j]
            for m in range(i + 1, j + 1):
                if a[i] == a[m]:
                    best = min(best, dp[(i + 1) * n + m - 1] + dp[m * n + j])
            dp[i * n + j] = best
    return dp[n - 1]


def noncrossing_chords(a):
    n = len(a)
    dp = [0] * (n * n)
    for i in range(n - 1, -1, -1):
        for j in range(i + 1, n):
            best = dp[(i + 1) * n + j]
            for m in range(i + 1, j + 1):
                if a[i] == a[m]:
                    count = 1 + dp[(i + 1) * n + m - 1]
                    if m < j:
                        count += dp[(m + 1) * n + j]
                    best = max(best, count)
            dp[i * n + j] = best
    return dp[n - 1]


def nearest_key(a, k):
    lo = 0
    hi = len(a)
    while lo < hi:
        m = (lo + hi) // 2
        if a[m] < k:
            lo = m + 1
        else:
            hi = m
    if lo == len(a) or (lo > 0 and k - a[lo - 1] <= a[lo] - k):
        return a[lo - 1]
    return a[lo]


def placement_gap(a, k):
    if k == 1:
        return 0
    lo = 0
    hi = 101
    while lo + 1 < hi:
        m = (lo + hi) // 2
        count = 1
        last = a[0]
        for i in range(1, len(a)):
            if a[i] - last >= m:
                count += 1
                last = a[i]
        if count >= k:
            lo = m
        else:
            hi = m
    return lo


def production_time(a, k):
    lo = 0
    hi = 101 * k
    while lo < hi:
        m = (lo + hi) // 2
        count = 0
        for x in a:
            count += m // (x + 1)
        if count >= k:
            hi = m
        else:
            lo = m + 1
    return lo


def pair_difference(a, k):
    counts = [0] * 101
    ans = 0
    for x in a:
        if x >= k:
            ans += counts[x - k]
        if x + k <= 100:
            ans += counts[x + k]
        counts[x] += 1
    return ans


def majority_vote(a):
    count = 0
    candidate = 0
    for x in a:
        if count == 0:
            candidate = x
        if candidate == x:
            count += 1
        else:
            count -= 1
    matches = 0
    for y in range(len(a)):
        if a[y] == candidate:
            matches += 1
    if 2 * matches > len(a):
        return candidate
    return -1


def circular_peak_sum(a):
    total = 0
    high = a[0] - 50
    low = a[0] - 50
    maxend = 0
    minend = 0
    for x in a:
        value = x - 50
        total += value
        maxend = max(value, maxend + value)
        minend = min(value, minend + value)
        high = max(high, maxend)
        low = min(low, minend)
    if high < 0:
        return high
    return max(high, total - low)


def inversion_count(a):
    freq = [0] * 102
    ans = 0
    for seen, x in enumerate(a):
        i = x + 1
        ans += seen
        while i > 0:
            ans -= freq[i]
            i -= i & (-i)
        j = x + 1
        while j <= 101:
            freq[j] += 1
            j += j & (-j)
    return ans


def equal_parity_span(a):
    n = len(a)
    first = [0] * (2 * n + 1)
    balance = n
    first[n] = 1
    best = 0
    for i in range(n):
        if a[i] % 2:
            balance += 1
        else:
            balance -= 1
        if first[balance] == 0:
            first[balance] = i + 2
        else:
            best = max(best, i + 2 - first[balance])
    return best


def longest_bit_disjoint(a):
    mask = 0
    left = 0
    best = 0
    for i in range(len(a)):
        while mask & a[i]:
            mask ^= a[left]
            left += 1
        mask = mask | a[i]
        best = max(best, i - left + 1)
    return best


def xor_ranges(a, k):
    freq = [0] * 128
    freq[0] = 1
    prefix = 0
    ans = 0
    for x in a:
        prefix ^= x
        ans += freq[prefix ^ k]
        freq[prefix] += 1
    return ans


def or_subsets(a):
    target = 0
    dp = [0] * 128
    dp[0] = 1
    for x in a:
        target = target | x
        for j in range(127, -1, -1):
            dest = j | x
            dp[dest] = (dp[dest] + dp[j]) % 1000000007
    if target == 0:
        return (dp[0] + 1000000006) % 1000000007
    return dp[target]


def maximum_courses(a, k):
    a.sort()
    total = 0
    count = 0
    for x in a:
        total += x
        if total > k:
            break
        count += 1
    return count


def minimum_arrows(a, k):
    a.sort()
    arrows = 0
    last = -1
    for x in a:
        if x > last:
            arrows += 1
            last = x + k
    return arrows


def fuel_stops(a):
    reach = 0
    count = 0
    fuel = [0] * 101
    for i in range(len(a)):
        if i > reach:
            return -1
        fuel[a[i]] += 1
        if i == reach:
            j = 100
            while j > 0 and fuel[j] == 0:
                j -= 1
            if j == 0:
                return -1
            fuel[j] -= 1
            reach += j
            count += 1
    return count


def patch_coverage(a, k):
    reach = 0
    i = 0
    count = 0
    while reach < k:
        if i < len(a) and a[i] <= reach + 1:
            reach += a[i]
            i += 1
        else:
            reach += reach + 1
            count += 1
    return count


def sum_minima(a):
    stack = [0] * len(a)
    ending = [0] * len(a)
    size = 0
    ans = 0
    for i in range(len(a)):
        while size > 0 and a[stack[size - 1]] >= a[i]:
            size -= 1
        if size == 0:
            ending[i] = (i + 1) * a[i]
        else:
            j = stack[size - 1]
            ending[i] = ending[j] + (i - j) * a[i]
        ans = (ans + ending[i]) % 1000000007
        stack[size] = i
        size += 1
    return ans


def token_collisions(a):
    stack = [0] * len(a)
    size = 0
    for x in a:
        alive = 1
        while alive and x % 2 == 1 and size > 0 and stack[size - 1] % 2 == 0:
            top = stack[size - 1] // 2
            power = x // 2
            if top <= power:
                size -= 1
            if top >= power:
                alive = 0
        if alive:
            stack[size] = x
            size += 1
    return size


def widest_ramp(a):
    stack = [0] * len(a)
    size = 0
    for i in range(len(a)):
        if size == 0 or a[i] < a[stack[size - 1]]:
            stack[size] = i
            size += 1
    best = 0
    for j in range(len(a) - 1, -1, -1):
        while size > 0 and a[stack[size - 1]] <= a[j]:
            size -= 1
            best = max(best, j - stack[size])
    return best


def next_recovery_total(a):
    stack = [0] * len(a)
    size = 0
    ans = 0
    for i in range(len(a)):
        while size > 0 and a[stack[size - 1]] <= a[i]:
            size -= 1
            ans += i - stack[size]
        stack[size] = i
        size += 1
    return ans


def odd_windows(a, k):
    total = 0
    freq = [0] * (len(a) + 1)
    freq[0] = 1
    count = 0
    for x in a:
        count += x % 2
        if count >= k:
            total += freq[count - k]
        freq[count] += 1
    return total


def balanced_window(a, k):
    n = len(a)
    lo = [0] * n
    hi = [0] * n
    l = 0
    r = 0
    u = 0
    v = 0
    left = 0
    best = 0
    for i in range(n):
        while l < r and a[lo[r - 1]] >= a[i]:
            r -= 1
        while u < v and a[hi[v - 1]] <= a[i]:
            v -= 1
        lo[r] = i
        hi[v] = i
        r += 1
        v += 1
        while a[hi[u]] - a[lo[l]] > k:
            if lo[l] == left:
                l += 1
            if hi[u] == left:
                u += 1
            left += 1
        best = max(best, i - left + 1)
    return best


def distinct_window_sum(a, k):
    freq = [0] * 101
    total = 0
    repeated = 0
    best = -1
    for i in range(len(a)):
        total += a[i]
        freq[a[i]] += 1
        if freq[a[i]] == 2:
            repeated += 1
        if i >= k:
            x = a[i - k]
            total -= x
            if freq[x] == 2:
                repeated -= 1
            freq[x] -= 1
        if i >= k - 1 and repeated == 0:
            best = max(best, total)
    return best


def end_picks(a, k):
    width = len(a) - k
    total = sum(a)
    low = total
    window = 0
    for i in range(len(a)):
        window += a[i]
        if i >= width:
            window -= a[i - width]
        if i + 1 >= width:
            low = min(low, window)
    return total - low


def swapped_pair_link(a, k):
    node = 0
    prev = -1
    while node != -1:
        other = a[node]
        if other == -1:
            break
        after = a[other]
        a[other] = node
        a[node] = after
        if prev != -1:
            a[prev] = other
        prev = node
        node = after
    return a[k]


def list_rotation(a, k):
    length = 0
    u = 0
    while u != -1:
        length += 1
        u = a[u]
    moves = (length - k % length) % length
    v = 0
    for i in range(moves):
        v = a[v]
    return v


def odd_even_link(a, k):
    tails = [0] * 2
    first = -1
    node = 0
    index = 0
    while node != -1:
        group = index % 2
        after = a[node]
        if index == 1:
            first = node
        if index >= 2:
            a[tails[group]] = node
        tails[group] = node
        index += 1
        node = after
    a[tails[0]] = first
    if first != -1:
        a[tails[1]] = -1
    return a[k]
