# ⚙️ Social Sherlock / ScrapeFleet Commander v3.5
## Exhaustive Engineering Manual: Concurrency, Deduplication, Storage, Data Validation, Retry Resilience & Operational Management

---

# 📑 TABLE OF CONTENTS
1. [Executive Systems Architecture](#1-executive-systems-architecture)
2. [🔄 Deduplication Engine (Multi-Tiered Mechanisms)](#2--deduplication-engine-multi-tiered-mechanisms)
   - 2.1 Incremental Post Caching & Skip Logic
   - 2.2 Shortcode & Snowflake ID In-Memory Set Filtering
   - 2.3 Media Download Task Deduplication
   - 2.4 Stale / Conflicting File Variant Purging
   - 2.5 Relational Dossier & UID Deduplication
3. [⚡ Parallel & Concurrent Execution Architecture](#3--parallel--concurrent-execution-architecture)
   - 3.1 Fleet Level: Multi-Subprocess Management & Capping
   - 3.2 Job Level: Producer-Consumer Thread Queue (`queue.Queue`)
   - 3.3 Worker Level: Isolated Browser Sessions & Thread Mutexes
   - 3.4 Media Level: Asynchronous Semaphore Concurrency (`asyncio.Semaphore`)
   - 3.5 Network Level: WebSocket Multiplexing & Cross-Thread Dispatch
4. [💾 Storage Engine & Atomic Serialization](#4--storage-engine--atomic-serialization)
   - 4.1 Level-3 Isolated Folder Hierarchy
   - 4.2 Atomic Temporary-File Swap Mechanics (`.tmp` ➔ `os.replace`)
   - 4.3 Tabular Flattening & CSV Stream Writers
   - 4.4 Media Asset Storage & Relative Path Resolvers
5. [🛡️ Data Validation, Sanitization & Normalization](#5-️-data-validation-sanitization--normalization)
   - 5.1 Pydantic v2 Canonical Model Enforcement
   - 5.2 Numeric & Count String Parsers (`parse_count_str`)
   - 5.3 Timestamp Normalization & UTC ISO 8601 Enforcers
   - 5.4 Path Traversal & Segment Sanitization (`safe_target_dir`)
   - 5.5 Dual-Stack Fail-Closed SSRF IP Resolver (`is_safe_media_url`)
   - 5.6 Frontend XSS Neutralization & Protocol Enforcers (`safeUrl`, `escapeHtml`)
6. [🔄 Retry Loops, Fault Tolerance & Recovery Pipelines](#6--retry-loops-fault-tolerance--recovery-pipelines)
   - 6.1 Media Download HTTP Exponential Backoff Pipeline
   - 6.2 Browser Navigation & DOM Execution Context Retries (`safe_evaluate`)
   - 6.3 Anti-Detection & Scraper Pacing Profiles
   - 6.4 Cookie Pool Mutex Leases & Rate-Limit Cooldown Penalties
   - 6.5 Proxy Hub Health Monitoring & Gateway Rotation
7. [🛑 Process Lifecycle, Graceful Termination & Cleanup](#7--process-lifecycle-graceful-termination--cleanup)
   - 7.1 Cross-Platform Process Tree Killing (Windows `taskkill` vs POSIX `killpg`)
   - 7.2 Memory Bounds & Historical Job Pruning
8. [📊 Comprehensive Systems Architecture Flowchart](#8--comprehensive-systems-architecture-flowchart)

---

# 1. Executive Systems Architecture

The **Social Sherlock / ScrapeFleet Commander** architecture operates across **4 distinct concurrent tiers**:
1. **Fleet Tier (FastAPI Backend)**: Manages subprocess spawning, API rate-limiting, job registries, and WebSocket multiplexing.
2. **Worker Tier (Thread Pool & Queue)**: Distributes post scraping across consumer threads with dedicated account cookies and browser contexts.
3. **Download Tier (Async IO)**: Manages concurrent, SSRF-filtered, chunked media streaming with exponential backoff retries.
4. **Storage Tier (Atomic File System)**: Serializes Pydantic v2 normalized JSON and CSV data using atomic temporary-file swaps.

---

# 2. 🔄 Deduplication Engine (Multi-Tiered Mechanisms)

Deduplication occurs at **5 distinct levels** to eliminate redundant network calls, prevent disk write race conditions, and guarantee idempotency.

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          5-TIER DEDUPLICATION ENGINE                     │
└──────────────────────────────────────────────────────────────────────────┘
  Tier 1: Incremental Cache Check (is_post_scraped - Skip existing JSONs)
  Tier 2: In-Memory Set Filtering (seen_ids, seen_shortcodes during discovery)
  Tier 3: Download Task Deduplication (seen_dests set before asyncio.gather)
  Tier 4: File Conflict Purging (glob.glob stale extension variant cleanup)
  Tier 5: Relational Dossier Deduplication (seen_uids set for Likers/Retweeters)
```

---

### 2.1 Incremental Post Caching & Skip Logic ([`utils/storage.py`](file:///D:/Osam/utils/storage.py))

* **Function**: `is_post_scraped(platform, username, post_id_or_shortcode, base_output_dir)`
* **Operation**:
  1. Resolves target directory: `safe_target_dir(base_output_dir, platform, username)`.
  2. Sanitizes post identifier: `sanitize_path_segment(str(post_id_or_shortcode))`.
  3. Checks if `post_details.json` exists within `data/<platform>/<username>/<post_id>/` and verify `os.path.getsize(details_path) > 0`.
  4. If true and the operator did not supply `-f / --force`, the engine skips post detail and comment extraction immediately, incrementing `posts_skipped`.

---

### 2.2 Shortcode & Snowflake ID In-Memory Set Filtering

During timeline scrolling and pagination in [`scrapers/x.py`](file:///D:/Osam/scrapers/x.py), [`scrapers/instagram.py`](file:///D:/Osam/scrapers/instagram.py), and [`scrapers/reddit.py`](file:///D:/Osam/scrapers/reddit.py):
* Every discovered ID is inserted into an in-memory `seen_ids = set()`.
* Infinite scroll feeds frequently re-render previously seen posts; the set filter guarantees that duplicate DOM nodes or paginated GraphQL responses are discarded before reaching the task queue.

---

### 2.3 Media Download Task Deduplication ([`main.py`](file:///D:/Osam/main.py))

* **Problem**: When scraping carousels, quoted tweets, or user avatars, multiple posts or comments may reference the exact same thumbnail, avatar, or video stream URL. If passed directly to concurrent download workers, multiple threads attempt to write to the same file path simultaneously, causing `PermissionError` or truncated files.
* **Mechanism**:
  ```python
  unique_tasks = []
  seen_dests = set()
  for url, dest in download_tasks:
      if dest not in seen_dests:
          seen_dests.add(dest)
          unique_tasks.append((url, dest))
  ```
* Applied to both asynchronous batch downloads (`download_all_media_async`) and synchronous per-post downloads (`download_post_media_isolated_sync`).

---

### 2.4 Stale / Conflicting File Variant Purging

* When media is re-downloaded or scraped with updated resolution (e.g., transitioning from `.webp` thumbnail to `.jpg` original or `.mp4` video):
  ```python
  for old_file in glob.glob(os.path.join(media_dir, f"{post.post_id}_{media_item.media_index}.*")):
      if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
          try:
              os.remove(old_file)
          except Exception:
              pass
  ```
* Prevents the accumulation of multiple mismatched file extensions for the same media index.

---

### 2.5 Relational Dossier & UID Deduplication

* For Likers, Retweeters, and Commenters:
  - User REST IDs are tracked via `seen_uids = set()`.
  - Even if a user appears multiple times in timeline mentions or comment threads, their profile dossier is recorded only once per list.

---

# 3. ⚡ Parallel & Concurrent Execution Architecture

The system achieves high throughput through a **4-level concurrency pyramid**:

```mermaid
graph TD
    subgraph Level 1: Subprocess Fleet
        S1[FastAPI Server Engine] -->|Popen| P1[Job 1: Instagram Subprocess]
        S1 -->|Popen| P2[Job 2: X Subprocess]
        S1 -->|Popen| P3[Job 3: Telegram Subprocess]
    end

    subgraph Level 2: Producer-Consumer Thread Queue
        P1 --> Prod[Producer Thread: Timeline Discovery]
        Prod --> Q[(Thread-Safe Task Queue)]
        Q --> W1[Worker Thread 1]
        Q --> W2[Worker Thread 2]
        Q --> W3[Worker Thread 3]
    end

    subgraph Level 3: Async Media Engine
        W1 --> AsyncSem[asyncio.Semaphore: 5 Concurrent Downloads]
        AsyncSem --> DL1[Async HTTP Stream 1]
        AsyncSem --> DL2[Async HTTP Stream 2]
        AsyncSem --> DL3[Async HTTP Stream 3]
    end

    subgraph Level 4: Multiplexed WebSockets
        P1 --> WS[WebSocket Event Loop Streamer]
        WS --> UI[Command Center GUI]
    end
```

---

### 3.1 Fleet Level: Multi-Subprocess Management & Capping ([`gui/server.py`](file:///D:/Osam/gui/server.py))

* **Process Isolation**: Each mission launched via `POST /api/scrape` runs in its own independent Python interpreter instance:
  ```python
  subprocess.Popen(
      [PYTHON_EXE, "-u", MAIN_PY, ...],
      stdout=subprocess.PIPE,
      stderr=subprocess.STDOUT,
      cwd=str(BASE_DIR),
      env=env,
      text=True,
      bufsize=1,  # Line-buffered
  )
  ```
* **Concurrency Cap**: Active running jobs are capped at **20 concurrent missions**. If an operator attempts to launch more, the API returns `HTTP 429 Too Many Requests`.
* **Non-Blocking Background Thread**: A dedicated daemon thread `_reader_thread` reads `process.stdout.readline` line-by-line, parses structured log messages, updates live telemetry counters, and schedules WebSocket broadcasts.

---

### 3.2 Job Level: Producer-Consumer Thread Queue (`queue.Queue`) ([`main.py`](file:///D:/Osam/main.py))

Inside each individual scraper run:
1. **Producer**: The primary discovery engine scrolls the profile/channel timeline, extracting post IDs and pushing them into a Python standard library thread-safe `queue.Queue`.
2. **Task Items**: Items are formatted as `(shortcode, retry_count)`.
3. **Consumer Workers**: $N$ worker threads (`MAX_CONCURRENT_WORKERS`, default: 3, max: 10) are spawned concurrently.
4. **Queue Depletion Timeout**: Workers pull items using `task_queue.get(block=True, timeout=15.0)`. The 15-second timeout ensures workers do not prematurely terminate while other workers are processing heavy multi-comment posts.

---

### 3.3 Worker Level: Isolated Browser Sessions & Thread Mutexes

* **Browser Context Isolation**: Every worker initializes its own isolated Playwright browser context (`DynamicSession`), separate cookie container, and independent viewport.
* **Thread Telemetry Mutex**: Thread-safe progress counters (`thread_stats`) are protected by a `threading.Lock()`:
  ```python
  with stats_lock:
      thread_stats["posts_scraped"] += 1
      thread_stats["comments_scraped"] += comment_count
      thread_stats["media_downloaded"] += media_count
  ```

---

### 3.4 Media Level: Asynchronous Semaphore Concurrency (`asyncio.Semaphore`) ([`utils/media.py`](file:///D:/Osam/utils/media.py))

* Downloads are executed asynchronously using `httpx.AsyncClient` with connection pooling:
  ```python
  sem = asyncio.Semaphore(5)  # Max 5 simultaneous network downloads per job
  async def worker(url, dest):
      async with sem:
          return await download_file(url, dest, proxy)
  results = await asyncio.gather(*(worker(url, dest) for url, dest in unique_tasks))
  ```
* Limits network saturation and prevents operating system file-handle exhaustion (`EMFILE`).

---

### 3.5 Network Level: WebSocket Multiplexing & Cross-Thread Dispatch

* The FastAPI server maintains a global asyncio loop reference `_loop`.
* When the background reader thread parses a new log line or metric change, it bridges from the synchronous worker thread onto the asynchronous event loop:
  ```python
  def _schedule_broadcast(self, payload: dict):
      if _loop and not _loop.is_closed():
          asyncio.run_coroutine_threadsafe(self._broadcast(payload), _loop)
  ```
* Broadcasts are delivered over `/ws/{job_id}` with dead-socket pruning.

---

# 4. 💾 Storage Engine & Atomic Serialization

---

### 4.1 Level-3 Isolated Folder Hierarchy

```
data/
└── <platform>/
    └── <target_handle>/
        ├── profile.json           # UserProfile metadata
        ├── profile_photo.jpg      # High-res profile avatar
        ├── profile_banner.jpg     # Profile header banner
        ├── posts.csv              # Flattened tabular CSV
        ├── network/               # Followers & following network graphs
        │   ├── followers.json
        │   └── following.json
        ├── likes.json             # Target liked posts archive
        └── <post_id>/             # Isolated Post Archive
            ├── post_details.json  # Complete Post schema JSON
            ├── comments.json      # Array of Comment objects
            ├── reposters.json     # Retweeters profile dossiers
            ├── likers.json        # Likers profile dossiers
            ├── documents/         # Native attached files (.pdf, .apk)
            ├── comment_media/     # Images & GIFs in comments
            └── media/             # Photos & Videos (.jpg, .mp4)
```

---

### 4.2 Atomic Temporary-File Swap Mechanics (`.tmp` ➔ `os.replace`) ([`utils/storage.py`](file:///D:/Osam/utils/storage.py))

* **Vulnerability Mitigated**: In standard file operations, if a process crashes, runs out of memory, or is killed midway through writing a JSON file, the file on disk becomes corrupted (half-written JSON syntax error).
* **Implementation**:
  ```python
  def _atomic_write_text(filepath: str, text: str, encoding: str = "utf-8"):
      parent = os.path.dirname(filepath)
      if parent:
          os.makedirs(parent, exist_ok=True)
      
      temp_path = filepath + f".{uuid.uuid4().hex[:8]}.tmp"
      try:
          with open(temp_path, "w", encoding=encoding) as f:
              f.write(text)
              f.flush()
              os.fsync(f.fileno())  # Force OS write buffer flush to disk
          
          if os.path.exists(filepath):
              try:
                  os.remove(filepath)
              except Exception:
                  pass
          os.replace(temp_path, filepath)  # Atomic POSIX/NT filesystem swap
      finally:
          if os.path.exists(temp_path):
              try:
                  os.remove(temp_path)
              except Exception:
                  pass
  ```
* Guarantees that readers never encounter a corrupted or partial file.

---

### 4.3 Tabular Flattening & CSV Stream Writers

* In addition to nested JSON, [`save_posts_csv`](file:///D:/Osam/utils/storage.py#L125) and [`save_comments_csv`](file:///D:/Osam/utils/storage.py#L170) generate flat CSV files with UTF-8 BOM encoding for seamless opening in Microsoft Excel and automated data pipelines.
* JSON complex entities (media lists, poll options, reaction maps) are serialized into clean inline JSON strings inside CSV columns.

---

# 5. 🛡️ Data Validation, Sanitization & Normalization

---

### 5.1 Pydantic v2 Canonical Model Enforcement

* All raw dictionaries are coerced through strict Pydantic v2 models ([`models/profile.py`](file:///D:/Osam/models/profile.py), [`models/post.py`](file:///D:/Osam/models/post.py), [`models/comment.py`](file:///D:/Osam/models/comment.py), [`models/network.py`](file:///D:/Osam/models/network.py)).
* **Validation Rules**:
  - Missing integers default to `0` rather than `None` (e.g. `like_count: int = 0`).
  - Missing text fields default to `""` or `None`.
  - Numeric ranges: `concurrency` bounded between `1` and `10`, `max_posts` bounded between `1` and `100000`.
  - Export: Custom `.to_dict()` methods ensure seamless, clean JSON serialization without internal Pydantic metadata artifacts.

---

### 5.2 Numeric & Count String Parsers (`parse_count_str`)

* Social networks render numbers in localized, human-formatted shorthand strings (`"2.4M"`, `"850K"`, `"12,500"`, `"1.1B"`).
* The parser converts these reliably into exact integer representations:
  ```python
  def parse_count_str(val_str: Any) -> int:
      if not val_str: return 0
      raw = str(val_str).replace(',', '').strip()
      m = re.search(r'([\d.]+)', raw)
      if not m: return 0
      num = float(m.group(1))
      unit_match = re.search(r'[\d.]+\s*([KMBkmb])(?:\b|\s|$)', raw)
      unit = unit_match.group(1).upper() if unit_match else ''
      if unit == 'M': return int(num * 1_000_000)
      if unit == 'K': return int(num * 1_000)
      if unit == 'B': return int(num * 1_000_000_000)
      return int(num)
  ```

---

### 5.3 Timestamp Normalization & UTC ISO 8601 Enforcers

* Timestamps across platforms originate as Unix integer epochs (Reddit), relative strings (`"2 hours ago"`), or localized datetime strings.
* [`format_iso_timestamp`](file:///D:/Osam/scrapers/reddit.py#L39) converts all timestamps into standardized UTC ISO 8601 strings:
  `YYYY-MM-DDTHH:MM:SSZ` (e.g. `2026-08-31T11:00:00Z`).

---

### 5.4 Path Traversal & Segment Sanitization (`safe_target_dir`) ([`utils/storage.py`](file:///D:/Osam/utils/storage.py))

* Prevents Directory Traversal (`../../etc/passwd` or `C:\Windows`) by sanitizing path components:
  ```python
  def sanitize_path_segment(name: str) -> str:
      cleaned = re.sub(r'[<>:"/\\|?*]', '_', str(name))
      cleaned = cleaned.strip('. ')
      return cleaned or "unnamed"
  ```
* All resolved directory paths are strictly verified using `Path.is_relative_to(BASE_DIR.resolve())`.

---

### 5.5 Dual-Stack Fail-Closed SSRF IP Resolver (`is_safe_media_url`) ([`utils/media.py`](file:///D:/Osam/utils/media.py))

* Before initiating any download, every media/document URL is audited:
  1. Validates `http://` or `https://` protocol.
  2. Resolves dual-stack `AF_UNSPEC` DNS records across IPv4 and IPv6.
  3. Fails closed: If DNS resolution fails, the download is rejected.
  4. Audits resolved IP address using Python `ipaddress.ip_address(ip_str)`:
     - Rejects `is_private` (RFC 1918: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`).
     - Rejects `is_loopback` (`127.0.0.0/8`, `::1`).
     - Rejects `is_link_local` (`169.254.0.0/16`, `fe80::/10`).
     - Rejects `is_multicast` (`224.0.0.0/4`, `ff00::/8`).
     - Rejects `is_reserved` and `is_unspecified`.
     - Blocks cloud metadata identifiers (`metadata.google.internal`, `instance-data`).

---

### 5.6 Frontend XSS Neutralization & Protocol Enforcers ([`gui/static/js/app.js`](file:///D:/Osam/gui/static/js/app.js))

* **Context-Aware Escaping**: All dynamic strings rendered in the DOM pass through `escapeHtml()`:
  `& ➔ &amp;`, `< ➔ &lt;`, `> ➔ &gt;`, `" ➔ &quot;`, `' ➔ &#039;`.
* **URL Sanitization**: All hyperlinks pass through `safeUrl()`:
  - Enforces `http://`, `https://`, or relative paths starting with `/`.
  - Rejects `javascript:`, `data:`, `vbscript:`, and protocol-relative `//` vectors.
* **Security Headers**: FastAPIs `/api/media/{path}` injects:
  - `X-Content-Type-Options: nosniff`
  - `Content-Security-Policy: default-src 'none'`

---

# 6. 🔄 Retry Loops, Fault Tolerance & Recovery Pipelines

---

### 6.1 Media Download HTTP Exponential Backoff Pipeline ([`utils/media.py`](file:///D:/Osam/utils/media.py))

* Network asset streaming uses a 5-attempt retry loop with progressive backoff delays:
  `backoff_delays = [2, 5, 8, 12, 16]` seconds.
* **Chunk Streaming**: Ingests bytes in 64KB chunks (`aiter_bytes(chunk_size=65536)`).
* **Integrity Auditing**: Verifies `content-length` against `received_bytes`. If the download is truncated, raises `RemoteProtocolError` and retries from scratch.
* **Terminal Errors**: If the server returns `HTTP 404` or `HTTP 410`, the downloader aborts immediately without wasteful retries.

---

### 6.2 Browser Navigation & DOM Execution Context Retries (`safe_evaluate`) ([`scrapers/reddit.py`](file:///D:/Osam/scrapers/reddit.py))

* When scraping Single Page Applications (SPAs), page evaluations frequently collide with client-side route changes (`"Execution context was destroyed"`, `"Frame was detached"`, `"Target closed"`).
* `safe_evaluate` wraps every `page.evaluate()` in a 3-attempt recovery loop:
  ```python
  def safe_evaluate(page, script: str, arg: Any = None, max_retries: int = 3, delay: float = 1.0):
      for attempt in range(1, max_retries + 1):
          try:
              return page.evaluate(script, arg) if arg is not None else page.evaluate(script)
          except Exception as e:
              err_str = str(e).lower()
              if any(t in err_str for t in ("execution context was destroyed", "navigating", "frame was detached")):
                  if attempt < max_retries:
                      page.wait_for_load_state("domcontentloaded", timeout=4000)
                      page.wait_for_timeout(int(delay * 1000 * attempt))
                      continue
              raise
  ```

---

### 6.3 Anti-Detection & Scraper Pacing Profiles

To prevent platform heuristic bot detection:
1. **`stealth`**: 5.0–10.0s random Gaussian jitter between page actions (recommended for low-reputation accounts).
2. **`balanced`**: 2.0–5.0s random delay (recommended default).
3. **`turbo`**: 0.5–1.5s delay (recommended when routing through high-volume rotating residential proxy pools).

---

### 6.4 Cookie Pool Mutex Leases & Rate-Limit Cooldown Penalties ([`utils/cookie_pool.py`](file:///D:/Osam/utils/cookie_pool.py))

* **Exclusive Mutex Lease**: When worker threads acquire an account session, `acquire_lease(platform)` marks the cookie file as `in_use = True` with thread ID ownership.
* **Rate-Limit Penalties**: When a worker catches an HTTP 429 or checkpoint error, the lease is released with a penalty:
  - Enters exponential cooldown ($30\text{s} \to 60\text{s} \to 120\text{s} \to 300\text{s}$).
  - Other workers automatically skip the locked cookie and lease the next available healthy session in the pool.

---

### 6.5 Proxy Hub Health Monitoring & Gateway Rotation ([`utils/proxies.py`](file:///D:/Osam/utils/proxies.py))

* **Round-Robin Allocation**: Thread-safe index pointer assigns proxy gateways across workers.
* **Asynchronous Latency Testing**: `POST /api/proxies/test-all` dispatches non-blocking health checks against `http://httpbin.org/ip` with an 8-second timeout.
* **Classification Matrix**:
  - 🟢 **Online**: Latency $\le 800\text{ms}$
  - 🟡 **Slow**: Latency $> 800\text{ms}$
  - 🔴 **Offline**: Connection timeout, connection reset, or proxy authentication failure.

---

# 7. 🛑 Process Lifecycle, Graceful Termination & Cleanup

---

### 7.1 Cross-Platform Process Tree Killing ([`gui/server.py`](file:///D:/Osam/gui/server.py))

* **Problem**: Killing a parent Python scraper process directly can leave child Playwright Chromium browser instances orphaned in memory as zombie processes.
* **Implementation**:
  ```python
  def stop(self):
      if self.process:
          try:
              if os.name == "nt":  # Windows
                  subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.process.pid)], capture_output=True)
              else:                # POSIX / Linux / macOS
                  import signal
                  os.killpg(os.getpgid(self.process.pid), signal.SIGKILL)
          except Exception:
              try:
                  self.process.kill()
              except Exception:
                  pass
  ```
* Eliminates memory leaks and closes all browser child processes instantaneously.

---

### 7.2 Memory Bounds & Historical Job Pruning

* The server maintains a bounded job log buffer (last 2,000 log lines per job, pruned to 1,500 when exceeded).
* Inactive finished jobs are automatically pruned once the job registry exceeds 100 historical records, keeping server memory footprint strictly bounded.

---

# 8. 📊 Comprehensive Systems Architecture Flowchart

```mermaid
sequenceDiagram
    autonumber
    actor Operator as Operator (Command Center GUI)
    participant Server as FastAPI Server Engine
    participant Fleet as ScrapeFleet Subprocess
    participant CookiePool as Cookie Pool Mutex Manager
    participant ProxyHub as Proxy Hub Rotator
    participant Scraper as Platform Scraper Worker
    participant Storage as Atomic Storage Engine
    participant Target as Social Media CDN / API

    Operator->>Server: POST /api/scrape (Platform, Targets, Concurrency, Pacing)
    Server->>Server: Validate Input & Check Rate Limit (<= 20 active jobs)
    Server->>Fleet: Launch Subprocess (PYTHONUNBUFFERED=1, Line-buffered)
    Server-->>Operator: Return Job ID & Open WebSocket /ws/{job_id}
    
    Fleet->>CookiePool: Acquire Exclusive Cookie Lease
    CookiePool-->>Fleet: Grant Account Session
    Fleet->>ProxyHub: Resolve Healthy Proxy Gateway
    ProxyHub-->>Fleet: Assign SOCKS5 / HTTP Proxy
    
    Fleet->>Scraper: Spawn N Worker Threads (queue.Queue)
    Scraper->>Target: Ingest Profile Info & Timeline Discovery
    Target-->>Scraper: Return GraphQL / JSON / DOM Stream
    
    loop Post Extraction Loop
        Scraper->>Storage: Check is_post_scraped (Incremental Cache)
        alt Post Not Scraped
            Scraper->>Target: Fetch Details, Comments, Polls, Documents, Likers
            Target-->>Scraper: Return Full Payload
            Scraper->>Scraper: Validate & Normalize (Pydantic v2 Models)
            Scraper->>Storage: Atomic Write post_details.json (.tmp -> os.replace)
            Scraper->>Target: Stream Media Assets (Async Semaphore + SSRF Check)
            Target-->>Scraper: Return Asset Bytes
            Scraper->>Storage: Atomic Save media/{post_id}_{idx}.jpg
        else Post Already Scraped
            Scraper->>Fleet: Increment posts_skipped
        end
        Scraper->>Server: Emit Log Line & Telemetry Update (stdout)
        Server->>Operator: WebSocket Broadcast (Progress, Log Feed, Metrics)
    end
    
    Fleet->>CookiePool: Release Account Lease
    Fleet-->>Server: Subprocess Exit (Code 0)
    Server->>Operator: WebSocket Broadcast (complete: status=completed)
```
