# 🌐 Deep-Dive Technical Manual: Social Media Scraping Architecture
## Comprehensive Extraction Mechanics, Network Protocols, Data Fields & Pipelines

---

# 📑 TABLE OF CONTENTS
1. [Architectural Overview & Shared Data Layer](#1-architectural-overview--shared-data-layer)
2. [📷 Platform 1: Instagram Deep Dive](#2--platform-1-instagram-deep-dive)
   - 2.1 Extraction Mechanics & Network Protocols
   - 2.2 Execution Workflow (Step-by-Step)
   - 2.3 Exhaustive Extracted Data Fields
   - 2.4 Anti-Detection & Rate-Limit Bypass Strategies
   - 2.5 Storage Output Hierarchy & Sample Schemas
3. [🐦 Platform 2: X (Twitter) Deep Dive](#3--platform-2-x-twitter-deep-dive)
   - 3.1 Extraction Mechanics & Network Protocols
   - 3.2 Execution Workflow (Step-by-Step)
   - 3.3 Exhaustive Extracted Data Fields
   - 3.4 Anti-Detection & Rate-Limit Bypass Strategies
   - 3.5 Storage Output Hierarchy & Sample Schemas
4. [✈️ Platform 3: Telegram Deep Dive](#4-️-platform-3-telegram-deep-dive)
   - 4.1 Extraction Mechanics & Network Protocols
   - 4.2 Execution Workflow (Step-by-Step)
   - 4.3 Exhaustive Extracted Data Fields
   - 4.4 Anti-Detection & Rate-Limit Bypass Strategies
   - 4.5 Storage Output Hierarchy & Sample Schemas
5. [🤖 Platform 4: Reddit Deep Dive](#5--platform-4-reddit-deep-dive)
   - 5.1 Extraction Mechanics & Network Protocols
   - 5.2 Execution Workflow (Step-by-Step)
   - 5.3 Exhaustive Extracted Data Fields
   - 5.4 Anti-Detection & Quarantine Bypass Strategies
   - 5.5 Storage Output Hierarchy & Sample Schemas
6. [📘 Platform 5: Facebook Deep Dive](#6--platform-5-facebook-deep-dive)
   - 6.1 Extraction Mechanics & Network Protocols
   - 6.2 Execution Workflow (Step-by-Step)
   - 6.3 Exhaustive Extracted Data Fields
   - 6.4 Anti-Detection & Dynamic Obfuscation Strategies
   - 6.5 Storage Output Hierarchy & Sample Schemas
7. [📊 Unified Comparative Platform Matrix](#7--unified-comparative-platform-matrix)

---

# 1. Architectural Overview & Shared Data Layer

All 5 platform scraping engines inherit from [`BaseScraper`](file:///D:/Osam/scrapers/base.py) and output into normalized **Pydantic v2** data structures. Regardless of whether data originates from GraphQL JSON payloads, private mobile REST APIs, embedded web preview widgets, or complex DOM trees, every extracted entity is mapped into:
* **`UserProfile`** (`Identity` + `BioStats`)
* **`Post`** (`Engagement` + `MediaItem` + `PollData` + `DocumentItem` + `CommunityNote`)
* **`Comment`** & **`Reply`**
* **`Liker`** & **`UserNetworkItem`**

```mermaid
graph TD
    subgraph Ingestion Engines
        IG[Instagram Engine: GraphQL + Private API]
        TW[X / Twitter Engine: GraphQL Timelines]
        TG[Telegram Engine: Web Preview + Widget Embeds]
        RD[Reddit Engine: In-Page JSON + Forest Trees]
        FB[Facebook Engine: Desktop/Mobile DOM Traversal]
    end

    subgraph Canonical Data Normalization
        IG --> Normalizer[Pydantic v2 Schema Normalizer]
        TW --> Normalizer
        TG --> Normalizer
        RD --> Normalizer
        FB --> Normalizer
    end

    subgraph Storage & Media Engine
        Normalizer --> AtomicStorage[Atomic File Swapper (.tmp -> os.replace)]
        AtomicStorage --> Vault[(Level-3 Data Vault)]
        Normalizer --> MediaDownloader[Dual-Stack SSRF Media Downloader]
        MediaDownloader --> Vault
    end
```

---

# 2. 📷 Platform 1: Instagram Deep Dive

[`scrapers/instagram.py`](file:///D:/Osam/scrapers/instagram.py)

```
                       ┌───────────────────────────────────────────────┐
                       │           INSTAGRAM EXTRACTION ENGINE         │
                       └───────────────────────┬───────────────────────┘
            ┌─────────────────────┬────────────┴───────────┬─────────────────────┐
            ▼                     ▼                        ▼                     ▼
┌───────────────────────┐ ┌───────────────┐ ┌──────────────────────┐ ┌───────────────────┐
│ Web Profile Info API  │ │ GraphQL Posts │ │ Private Media API    │ │ Comments Parent   │
│ (?__a=1&__d=dis)      │ │ Query (Hash)  │ │ (/api/v1/media/...)  │ │ API (Threaded)    │
└───────────────────────┘ └───────────────┘ └──────────────────────┘ └───────────────────┘
```

## 2.1 Extraction Mechanics & Network Protocols

Instagram uses a hybrid ingestion approach combining **Web Profile REST endpoints**, **Internal GraphQL Hashes**, and **Mobile Private API endpoints**:

1. **Authentication Mode**:
   - Supports anonymous guest mode for public profile headers, but utilizes **Authenticated Netscape Cookies** (`cookies/instagram/*.txt`) with session cookies (`sessionid`, `ds_user_id`, `csrftoken`, `mid`, `ig_did`) to bypass login walls, access full timelines, inspect reels, and fetch comments.
2. **Key Endpoints & Query Hashes**:
   - **Profile Ingestion**: `https://www.instagram.com/{username}/?__a=1&__d=dis` or fallback HTML `window._sharedData`.
   - **Timeline Discovery**: GraphQL `ProfilePostsQuery` with query hash `69cba40317214236af40e7efa697781d` passing variables `{"id": user_id, "first": 50, "after": end_cursor}`.
   - **Post Details**: `https://www.instagram.com/api/v1/media/{media_id}/info/`.
   - **Post Likers**: `https://www.instagram.com/api/v1/media/{media_id}/likers/`.
   - **Comments & Replies**: `https://www.instagram.com/api/v1/comments/{media_id}/parent/?can_support_threading=true&min_id={cursor}`.

---

## 2.2 Execution Workflow (Step-by-Step)

```
Step 1: Acquire exclusive account lease from Cookie Pool.
Step 2: Initialize Playwright stealth context with human-like viewport and randomized navigator properties.
Step 3: Fetch Target Profile Metadata (Bio, Follower count, Avatar, Verification, Category).
Step 4: Execute Timeline Discovery Loop:
        - Query GraphQL timeline endpoint.
        - Extract post shortcodes (e.g. "C8xY7zqJklM") and numeric media IDs.
        - Check incremental cache (skip already scraped posts unless --force is set).
Step 5: Push shortcodes into task queue.
Step 6: Worker threads pull tasks and execute:
        - Fetch detailed post JSON (/api/v1/media/{id}/info/).
        - Extract carousel media URLs (photos, videos, audio tracks).
        - Fetch likers list (/api/v1/media/{id}/likers/).
        - Fetch comment threads with recursive reply traversal.
Step 7: Atomically save `post_details.json` and `comments.json`.
Step 8: Download HD media assets into `media/` folder via dual-stack SSRF-safe downloader.
```

---

## 2.3 Exhaustive Extracted Data Fields

### A. Profile & Identity Fields (`UserProfile`)
* `username`: Instagram handle without `@`.
* `full_name`: Profile display name.
* `user_id`: Numeric REST ID (e.g. `25025320`).
* `profile_pic_url`: High-resolution avatar direct URL.
* `profile_pic_local`: Local disk path (`profile_photo.jpg`).
* `is_verified`: Boolean blue badge status.
* `verified_type`: `"Blue"` / `"Verified"`.
* `account_type`: `"personal"`, `"creator"`, `"business"`.
* `external_url`: Bio link (e.g. Linktree, website).
* `bio`: Full bio text including linebreaks and emoji.
* `follower_count`: Exact total followers count.
* `following_count`: Exact total following count.
* `post_count`: Lifetime published posts/reels count.
* `is_private`: Boolean account privacy status.
* `is_business`: Boolean business account flag.
* `category`: Business category label (e.g. `"Musician/band"`, `"Entrepreneur"`).

### B. Post & Content Fields (`Post`)
* `post_id`: Shortcode (e.g. `C9xPq1A_yz0`) or numeric Instagram PK.
* `post_url`: `https://www.instagram.com/p/{shortcode}/` or `/reel/{shortcode}/`.
* `post_type`: `"photo"`, `"video"`, `"carousel"`, `"reel"`.
* `caption`: Full caption text with original formatting.
* `posted_at`: ISO 8601 UTC timestamp.
* `hashtags`: List of extracted `#hashtag` strings.
* `mentions`: List of tagged `@usernames`.
* `is_repost`: True if post is a collaborative share / repost.

### C. Engagement Metrics (`Post.engagement`)
* `like_count`: Exact total likes on post.
* `comment_count`: Total comments count.
* `view_count` / `video_view_count`: Play count / impressions for reels and videos.

### D. Media Assets (`Post.media[]`)
* `media_index`: 0-based carousel order index.
* `media_type`: `"photo"` or `"video"`.
* `media_url`: Highest-resolution CDN asset URL (`scontent.cdninstagram.com/...`).
* `local_path`: `media/{post_id}_{index}.{jpg|mp4}`.
* `width` & `height`: Pixel dimensions.
* `duration_sec`: Video duration in seconds.

### E. Comments & Threaded Replies (`Post.comments[]`)
* `comment_id`: Numerical comment PK.
* `username`: Commenter's `@handle`.
* `user_id`: Commenter's numeric ID.
* `profile_pic_url`: Commenter's avatar thumbnail URL.
* `is_verified`: Verified badge flag.
* `is_author`: True if comment was made by the post author.
* `text`: Comment body text.
* `posted_at`: ISO 8601 UTC comment timestamp.
* `like_count`: Likes on comment.
* `reply_count`: Number of replies to this comment.
* `replies[]`: Recursive array of child `Reply` objects.

### F. Likers Dossiers (`Post.likers[]`)
* `username`, `full_name`, `user_id`, `profile_pic_url`, `is_verified`.

---

## 2.4 Anti-Detection & Rate-Limit Bypass Strategies
1. **Cookie Pool Mutex**: Never allows multiple concurrent workers to use the same `sessionid`.
2. **Exponential Backoff**: If Instagram returns HTTP 429 or checkpoint request, session is placed in a 30s–300s cooldown.
3. **Pacing Modes**:
   - `stealth`: 5.0–10.0s random delay between requests.
   - `balanced`: 2.0–5.0s random delay.
   - `turbo`: 0.5–1.5s delay (for high-volume proxy pools).

---

## 2.5 Storage Output Hierarchy & Sample Schemas

```
data/instagram/nasa/
├── profile.json
├── profile_photo.jpg
├── posts.csv
└── C9xPq1A_yz0/
    ├── post_details.json
    ├── comments.json
    ├── likers.json
    └── media/
        ├── C9xPq1A_yz0_0.jpg
        └── C9xPq1A_yz0_1.mp4
```

---

# 3. 🐦 Platform 2: X (Twitter) Deep Dive

[`scrapers/x.py`](file:///D:/Osam/scrapers/x.py)

```
                       ┌───────────────────────────────────────────────┐
                       │             X (TWITTER) ENGINE                │
                       └───────────────────────┬───────────────────────┘
            ┌─────────────────────┬────────────┴───────────┬─────────────────────┐
            ▼                     ▼                        ▼                     ▼
┌───────────────────────┐ ┌───────────────┐ ┌──────────────────────┐ ┌───────────────────┐
│ UserByScreenName      │ │ UserTweets    │ │ TweetDetail          │ │ Retweeters &      │
│ GraphQL Endpoint      │ │ Timeline      │ │ (Threads & Replies)  │ │ Favoriters API    │
└───────────────────────┘ └───────────────┘ └──────────────────────┘ └───────────────────┘
```

## 3.1 Extraction Mechanics & Network Protocols

X utilizes an advanced **GraphQL API Architecture** over HTTPS with client transaction authorization tokens (`ct0`, `auth_token`, bearer token headers):

1. **Authentication Mode**:
   - Requires authenticated cookies (`cookies/x/*.txt`) containing `auth_token` and `ct0` (CSRF token).
2. **Key Endpoints & Operations**:
   - **Profile Lookup**: `https://x.com/i/api/graphql/.../UserByScreenName?variables={"screen_name":"..."}`.
   - **User Timeline**: `https://x.com/i/api/graphql/.../UserTweets?variables={"userId":"...","count":20}`.
   - **Tweet Details & Replies**: `https://x.com/i/api/graphql/.../TweetDetail?variables={"focalTweetId":"..."}`.
   - **Retweeters**: `https://x.com/i/api/graphql/.../Retweeters?variables={"tweetId":"..."}`.
   - **Favoriters (Likers)**: `https://x.com/i/api/graphql/.../Favoriters?variables={"tweetId":"..."}`.
   - **Network Graph**: `https://x.com/i/api/graphql/.../Followers` and `/Following`.
   - **Liked Tweets**: `https://x.com/i/api/graphql/.../Likes`.
   - **Search Timeline**: `https://x.com/i/api/graphql/.../SearchTimeline?variables={"rawQuery":"..."}`.

---

## 3.2 Execution Workflow (Step-by-Step)

```
Step 1: Lease X cookie and configure Playwright browser session with bearer auth & ct0 header.
Step 2: Intercept network responses via page.on("response", on_response).
Step 3: Query target user profile -> Extract numeric REST ID, bio, follower counts, verified tier.
Step 4: Execute timeline pagination -> Intercept UserTweets GraphQL responses:
        - Extract Tweet Snowflake IDs.
        - Parse full tweet text, mentions, hashtags, and client source ("Twitter for iPhone").
        - Intercept attached media (photo variants, highest bitrate MP4 videos, animated GIFs).
        - Intercept Card bindings -> Extract interactive Polls (question, choices, percentages).
        - Intercept Birdwatch notes -> Extract Community Notes fact-checks.
Step 5: For each Tweet:
        - Query TweetDetail -> Ingest conversation reply thread.
        - Query Retweeters -> Ingest profile dossiers of accounts that reposted.
        - Query Favoriters -> Ingest profile dossiers of accounts that liked.
Step 6: Atomically serialize `post_details.json`, `comments.json`, `reposters.json`, `likers.json`.
Step 7: Download high-resolution media into `media/` folder.
```

---

## 3.3 Exhaustive Extracted Data Fields

### A. Profile & Identity Fields (`UserProfile`)
* `username`: Handle without `@`.
* `full_name`: Display name.
* `user_id`: Numeric REST ID (e.g. `44196397`).
* `profile_pic_url`: High-res avatar direct URL (rewritten to `_400x400` / original).
* `profile_pic_local`: `profile_photo.jpg`.
* `profile_banner_url`: Header banner URL.
* `profile_banner_local`: `profile_banner.jpg`.
* `is_verified`: Boolean verification badge status.
* `verified_type`: `"Blue"`, `"Gold/Business"`, `"Grey/Government"`.
* `account_type`: `"personal"`, `"creator"`, `"business"`.
* `external_url`: Unshortened website URL (resolved from `t.co`).
* `location`: Location string.
* `pinned_tweet_id`: Snowflake ID of pinned tweet.
* `created_at`: Exact account creation timestamp in ISO 8601 UTC.
* `bio`: Full profile description text.
* `follower_count`: Followers count.
* `following_count`: Friends / following count.
* `post_count`: Total lifetime statuses/tweets count.
* `media_count`: Total media tweets count.
* `listed_count`: Public lists count.
* `is_private`: Protected account flag.

### B. Tweet / Post Fields (`Post`)
* `post_id`: Unique Tweet Snowflake ID (e.g. `1829472910384729102`).
* `post_url`: `https://x.com/{username}/status/{post_id}`.
* `post_type`: `"text"`, `"photo"`, `"video"`, `"animated_gif"`, `"quote"`, `"reply"`, `"poll"`.
* `caption`: Complete untruncated text (`full_text`).
* `lang`: BCP-47 language code (e.g. `en`, `es`, `ja`).
* `source`: Client application string (e.g. `"Twitter for iPhone"`).
* `posted_at`: ISO 8601 UTC timestamp.
* `conversation_id`: Root conversation ID.
* `in_reply_to_tweet_id`: Parent tweet ID.
* `is_reply`: True if tweet is part of a reply chain.
* `is_quote_status`: True if tweet quotes another post.
* `is_repost`: True if tweet is a Retweet.
* `original_post_url`: Direct link to original tweet if retweeted or quoted.
* `hashtags`: List of `#hashtags`.
* `mentions`: List of `@usernames`.

### C. Engagement Metrics (`Post.engagement`)
* `like_count`: Total favorites count.
* `comment_count`: Total replies count.
* `share_count` / `retweet_count`: Total retweets count.
* `quote_count`: Total quote tweets count.
* `bookmark_count`: Bookmarks count.
* `view_count`: Total views / impressions count.

### D. Media Assets (`Post.media[]`)
* `media_index`: 0-based index.
* `media_type`: `"photo"`, `"video"`, `"animated_gif"`.
* `media_url`: Highest-resolution image or highest-bitrate MP4 URL.
* `local_path`: `media/{post_id}_{index}.{jpg|mp4|gif}`.
* `width` & `height`: Dimensions.
* `duration_sec`: Video duration.
* `media_view_count`: Video view count.
* `alt_text`: Accessibility image description.
* `video_info`: Aspect ratio, bitrates array, HLS `.m3u8` master playlist.

### E. Interactive Polls (`Post.poll`)
* `question`: Poll question title.
* `poll_type`: `"POLL"`.
* `total_votes`: Total votes tally.
* `is_closed`: True if voting ended.
* `end_time`: Expiration timestamp.
* `options[]`: Array of `PollOption` (`option_id`, `label`, `votes`, `percentage`).

### F. Community Notes / Fact-Checks (`Post.community_notes[]`)
* `note_id`: Note ID.
* `text`: Fact-check text explanation.
* `state`: Display state (`"displayed"`).

### G. Quoted Posts (`Post.quote_tweets[]`)
* `post_id`, `author_username`, `post_url`, `caption`, `media[]`.

### H. Retweeters & Likers Profile Dossiers (`Post.reposters[]`, `Post.likers[]`)
* `username`, `full_name`, `user_id`, `profile_pic_url`, `description` (bio), `followers_count`, `is_verified`.

---

## 3.4 Anti-Detection & Rate-Limit Bypass Strategies
1. **Header Synchronization**: Injects `x-csrf-token` matching the `ct0` cookie value.
2. **Session Rotation**: Rotates through authenticated account pool to bypass 500-requests/15min GraphQL limits.
3. **Response Interception**: Reads JSON directly from background browser network traffic rather than querying standalone endpoints, eliminating extra request footprints.

---

## 3.5 Storage Output Hierarchy & Sample Schemas

```
data/x/elonmusk/
├── profile.json
├── profile_photo.jpg
├── profile_banner.jpg
├── posts.csv
├── network/
│   ├── followers.json
│   └── following.json
├── likes.json
└── 1829472910384729102/
    ├── post_details.json
    ├── comments.json
    ├── reposters.json
    ├── likers.json
    └── media/
        └── 1829472910384729102_0.jpg
```

---

# 4. ✈️ Platform 3: Telegram Deep Dive

[`scrapers/telegram.py`](file:///D:/Osam/scrapers/telegram.py)

```
                       ┌───────────────────────────────────────────────┐
                       │               TELEGRAM ENGINE                 │
                       └───────────────────────┬───────────────────────┘
            ┌─────────────────────┬────────────┴───────────┬─────────────────────┐
            ▼                     ▼                        ▼                     ▼
┌───────────────────────┐ ┌───────────────┐ ┌──────────────────────┐ ┌───────────────────┐
│ Public Web Preview    │ │ Message Embed │ │ Document / File      │ │ Poll & Quiz       │
│ (t.me/s/{channel})    │ │ (?embed=1)    │ │ Extraction Engine    │ │ Parser (.tgme_...)│
└───────────────────────┘ └───────────────┘ └──────────────────────┘ └───────────────────┘
```

## 4.1 Extraction Mechanics & Network Protocols

Telegram uses an efficient **Web Preview & Embed Architecture** that requires zero authentication for public broadcast channels:

1. **Authentication Mode**:
   - Anonymous Guest Mode for public broadcast channels.
2. **Key Endpoints**:
   - **Channel Discovery**: `https://t.me/s/{channel}` (renders the chronological message timeline).
   - **Message Embed Widget**: `https://t.me/{channel}/{message_id}?embed=1` (renders isolated message DOM with full document attachments, polls, and comments).

---

## 4.2 Execution Workflow (Step-by-Step)

```
Step 1: Fetch channel web preview (https://t.me/s/{channel}).
Step 2: Extract channel title, bio description, avatar, and subscriber count.
Step 3: Discover all message cards (.tgme_widget_message).
Step 4: For each message:
        - Ingest message text and formatting.
        - Extract emoji reaction breakdown (.tgme_widget_message_reactions).
        - Extract attached document/file cards (.tgme_widget_message_document) -> filename & file size.
        - Extract interactive polls & quizzes (.tgme_widget_message_poll) -> options & percentages.
        - Extract author signature (.tgme_widget_message_from_author) for multi-admin channels.
        - Extract forwarded attribution (.tgme_widget_message_forwarded_from).
        - Detect edit status (.tgme_widget_message_info_edited).
Step 5: Download photos, videos, and native documents (.pdf, .apk, .zip).
Step 6: Atomically save `post_details.json` and `comments.json`.
```

---

## 4.3 Exhaustive Extracted Data Fields

### A. Channel Profile & Metadata (`UserProfile`)
* `username`: Clean channel handle (e.g. `durov`, `telegram`).
* `full_name`: Channel title (e.g. `"Durov's Channel"`).
* `user_id`: Username handle used as channel ID.
* `profile_pic_url`: Direct high-res avatar CDN URL.
* `profile_pic_local`: `profile_photo.jpg`.
* `account_type`: `"channel"`.
* `external_url`: `https://t.me/{channel}`.
* `bio`: Full channel description text.
* `follower_count`: Subscriber count (parsed from `"2.4M"`, `"850K"`).

### B. Message Fields (`Post`)
* `post_id`: Numeric message ID (e.g. `93136`).
* `post_url`: `https://t.me/{channel}/{post_id}`.
* `post_type`: `"text"`, `"photo"`, `"video"`, `"document"`, `"poll"`.
* `caption`: Full message text with formatting.
* `posted_at`: ISO 8601 UTC timestamp.
* `hashtags`: Extracted hashtags.
* `mentions`: Extracted `@mentions`.
* `is_repost`: True if message was forwarded.
* `original_post_url`: Origin channel URL if forwarded.
* `author_signature`: Admin pseudonym (e.g. `✍️ Admin_Alex`).
* `is_edited`: True if edited.

### C. Engagement & Emoji Reactions (`Post.engagement`)
* `view_count`: Total views count per message.
* `like_count`: Total aggregated emoji reactions.
* `reactions_breakdown`: Map of individual emoji reactions (`{"👍": 1450, "🔥": 820, "❤️": 530}`).
* `comment_count`: Discussion comments count.

### D. Attached Documents & Native Files (`Post.documents[]`)
* `document_id`: Document identifier (`doc_{post_id}_{index}`).
* `file_name`: Original filename (e.g. `whitepaper.pdf`, `setup.apk`, `voice.ogg`).
* `file_size_formatted`: Formatted size string (`"14.2 MB"`, `"850 KB"`).
* `file_url`: Direct download stream URL.
* `local_path`: `documents/{post_id}_{index}.{ext}`.

### E. Interactive Polls & Quizzes (`Post.poll`)
* `question`: Poll question title.
* `poll_type`: `"Anonymous Poll"`, `"Public Poll"`, `"Quiz"`.
* `total_votes`: Total votes count.
* `options[]`: Array of `PollOption` (`option_id`, `label`, `percentage`).

---

## 4.4 Anti-Detection & Rate-Limit Bypass Strategies
* Telegram web preview endpoints do not enforce aggressive rate-limiting for public read traffic.
* Pacing delays (1.0s–3.0s) ensure continuous, stealthy archival without triggering IP throttles.

---

## 4.5 Storage Output Hierarchy & Sample Schemas

```
data/telegram/durov/
├── profile.json
├── profile_photo.jpg
├── posts.csv
└── 93136/
    ├── post_details.json
    ├── comments.json
    ├── documents/
    │   └── 93136_0_whitepaper.pdf
    └── media/
        └── 93136_0.jpg
```

---

# 5. 🤖 Platform 4: Reddit Deep Dive

[`scrapers/reddit.py`](file:///D:/Osam/scrapers/reddit.py)

```
                       ┌───────────────────────────────────────────────┐
                       │                REDDIT ENGINE                  │
                       └───────────────────────┬───────────────────────┘
            ┌─────────────────────┬────────────┴───────────┬─────────────────────┐
            ▼                     ▼                        ▼                     ▼
┌───────────────────────┐ ┌───────────────┐ ┌──────────────────────┐ ┌───────────────────┐
│ Subreddit JSON API    │ │ Post Detail   │ │ NSFW / 18+ &         │ │ Recursive Comment │
│ (/r/{sub}/new.json)   │ │ Comments JSON │ │ Quarantine Gate      │ │ Forest Parser     │
└───────────────────────┘ └───────────────┘ └──────────────────────┘ └───────────────────┘
```

## 5.1 Extraction Mechanics & Network Protocols

Reddit provides **In-Page JSON endpoints** combined with Playwright browser automation for age-gated and quarantined communities:

1. **Authentication Mode**:
   - Supports anonymous guest mode for public subreddits and authenticated cookie mode (`cookies/reddit/*.txt`) for private/quarantined communities.
2. **Key Endpoints**:
   - **Subreddit Submissions**: `https://www.reddit.com/r/{subreddit}/new.json?limit=100`.
   - **Post & Comment Forest**: `https://www.reddit.com/comments/{post_id}.json`.

---

## 5.2 Execution Workflow (Step-by-Step)

```
Step 1: Check community gate -> Detect and click "Yes, I am 18+" for NSFW / Quarantine interstitials.
Step 2: Query /r/{subreddit}/about.json -> Extract subscriber count, active users, rules, and icon.
Step 3: Query /r/{subreddit}/new.json -> Extract post IDs, titles, selftext, upvote ratios.
Step 4: For each post:
        - Query /comments/{id}.json.
        - Parse submission metadata (flair, author, score, permalink).
        - Execute recursive comment tree parser: traverses children and replies forest.
Step 5: Download images (i.redd.it), videos (v.redd.it with DASH audio merging), and gallery carousels.
Step 6: Atomically save `post_details.json` and `comments.json`.
```

---

## 5.3 Exhaustive Extracted Data Fields

### A. Subreddit Profile & Metadata (`UserProfile`)
* `username`: Subreddit name (e.g. `technology`, `python`).
* `full_name`: Subreddit display title (e.g. `"Technology Subreddit"`).
* `user_id`: Subreddit ID (e.g. `t5_2qqzc`).
* `profile_pic_url`: Community icon URL.
* `profile_banner_url`: Community header banner URL.
* `account_type`: `"subreddit"`.
* `external_url`: `https://www.reddit.com/r/{subreddit}`.
* `bio`: Subreddit description / sidebar text.
* `follower_count`: Subscribers / members count.
* `following_count`: Active online members count.

### B. Submission / Post Fields (`Post`)
* `post_id`: Reddit base36 ID (e.g. `1f4abcd`).
* `post_url`: `https://www.reddit.com/r/{sub}/comments/{id}/`.
* `post_type`: `"text"`, `"photo"`, `"video"`, `"gallery"`, `"link"`.
* `caption`: Post title + full markdown selftext.
* `posted_at`: ISO 8601 UTC timestamp (converted from Unix epoch).
* `is_repost`: True if post is a crosspost.
* `original_post_url`: Direct external link for link posts.

### C. Engagement Metrics (`Post.engagement`)
* `like_count`: Net upvotes score (`score = upvotes - downvotes`).
* `comment_count`: Total comments count (`num_comments`).
* `share_count`: Crossposts count.

### D. Comments & Recursive Reply Trees (`Post.comments[]`)
* `comment_id`: Comment base36 ID (e.g. `k9xy123`).
* `username`: Commenter username (`u/author`).
* `text`: Comment markdown text body.
* `posted_at`: ISO 8601 UTC timestamp.
* `like_count`: Comment upvote score.
* `is_author`: True if comment was made by the Original Poster (OP).
* `replies[]`: Nested recursive array of child `Reply` objects.

---

## 5.4 Anti-Detection & Quarantine Bypass Strategies
1. **Automated Interstitial Handlers**: Custom Playwright DOM hooks detect and clear Reddit's warning screens:
   - `"You must be 18+ to view this community"` -> clicks `.button-cta`.
   - `"This community is quarantined"` -> clicks `"Continue"`.
2. **User-Agent Randomization**: Emulates standard Chrome and Firefox browser headers.

---

## 5.5 Storage Output Hierarchy & Sample Schemas

```
data/reddit/technology/
├── profile.json
├── profile_photo.jpg
├── profile_banner.jpg
├── posts.csv
└── 1f4abcd/
    ├── post_details.json
    ├── comments.json
    └── media/
        └── 1f4abcd_0.jpg
```

---

# 6. 📘 Platform 5: Facebook Deep Dive

[`scrapers/facebook.py`](file:///D:/Osam/scrapers/facebook.py)

```
                       ┌───────────────────────────────────────────────┐
                       │               FACEBOOK ENGINE                 │
                       └───────────────────────┬───────────────────────┘
            ┌─────────────────────┬────────────┴───────────┬─────────────────────┐
            ▼                     ▼                        ▼                     ▼
┌───────────────────────┐ ┌───────────────┐ ┌──────────────────────┐ ┌───────────────────┐
│ Desktop DOM Parser    │ │ Mobile Web    │ │ Reaction Modal       │ │ Threaded Comment  │
│ (Dynamic Locators)    │ │ Fallback View │ │ Extraction Engine    │ │ Expansion Parser  │
└───────────────────────┘ └───────────────┘ └──────────────────────┘ └───────────────────┘
```

## 6.1 Extraction Mechanics & Network Protocols

Facebook uses a **DOM Traversal Architecture** across desktop and mobile endpoints with multi-tiered fallback selectors to bypass obfuscated CSS classnames:

1. **Authentication Mode**:
   - Supports anonymous guest mode for public pages and authenticated cookies (`cookies/facebook/*.txt`) with session cookies (`c_user`, `xs`, `fr`, `datr`).
2. **Key Endpoints**:
   - Desktop: `https://www.facebook.com/{page_name}/`
   - Mobile Web: `https://m.facebook.com/{page_name}/`

---

## 6.2 Execution Workflow (Step-by-Step)

```
Step 1: Lease Facebook cookie and initialize stealth browser session.
Step 2: Navigate to target page -> Dismiss cookie consent modals and login prompts.
Step 3: Extract page header metadata (Page title, Likes count, Followers count, Avatar).
Step 4: Execute scroll loop -> Locate post containers (div[role="feed"] > div, article).
Step 5: For each post:
        - Extract post text and timestamps.
        - Click reaction counter modal -> Extract breakdown of individual reactions (Like, Love, Care, Haha, Wow, Sad, Angry).
        - Click "View more comments" -> Ingest top-level comments and replies.
        - Ingest photo/video asset URLs.
Step 6: Atomically save `post_details.json` and `comments.json`.
Step 7: Download high-resolution media into `media/` folder.
```

---

## 6.3 Exhaustive Extracted Data Fields

### A. Page / Profile Fields (`UserProfile`)
* `username`: Page slug / handle.
* `full_name`: Page display title.
* `profile_pic_url`: Avatar URL.
* `account_type`: `"page"` or `"personal"`.
* `external_url`: `https://www.facebook.com/{page_name}`.
* `bio`: Page about description.
* `follower_count`: Total followers count.
* `following_count`: Total likes count for the page.

### B. Post Fields (`Post`)
* `post_id`: Facebook post ID / story fbid.
* `post_url`: Canonical post link.
* `post_type`: `"photo"`, `"video"`, `"text"`, `"link"`.
* `caption`: Full post message text.
* `posted_at`: ISO 8601 UTC timestamp.

### C. Engagement & Reaction Metrics (`Post.engagement`)
* `like_count`: Total likes count.
* `comment_count`: Total comments count.
* `share_count`: Total shares count.
* `reactions_breakdown`: Map of individual reaction tallies (`{"Like": 500, "Love": 250, "Haha": 40, "Wow": 15}`).

### D. Comments & Replies (`Post.comments[]`)
* `comment_id`: Comment fbid.
* `username`: Author display name / profile link.
* `text`: Comment body text.
* `like_count`: Likes on comment.
* `replies[]`: Nested array of child `Reply` objects.

---

## 6.4 Anti-Detection & Dynamic Obfuscation Strategies
1. **Multi-Tiered XPath/CSS Locators**: Scrapes semantic text labels (`"aria-label"`, `"data-visualcompletion"`) rather than unstable hash classnames.
2. **Scroll Pacing**: Simulates human scrolling with randomized pauses and bezier mouse curves.

---

## 6.5 Storage Output Hierarchy & Sample Schemas

```
data/facebook/nasa/
├── profile.json
├── profile_photo.jpg
├── posts.csv
└── 10159283746192837/
    ├── post_details.json
    ├── comments.json
    └── media/
        └── 10159283746192837_0.jpg
```

---

# 7. 📊 Unified Comparative Platform Matrix

| Data Entity / Capability | 📷 Instagram | 🐦 X (Twitter) | ✈️ Telegram | 🤖 Reddit | 📘 Facebook |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Profile Metadata & BioStats** | ✅ Full | ✅ Full | ✅ Full | ✅ Full | ✅ Full |
| **Full Text / Captions** | ✅ Full | ✅ Untruncated | ✅ Full | ✅ Markdown | ✅ Full |
| **High-Res Media (Photo/Video)** | ✅ HD Carousel | ✅ Highest Bitrate MP4 | ✅ Photos & Video | ✅ i.redd.it / v.redd.it | ✅ Photos & Video |
| **Nested Threaded Comments** | ✅ Recursive | ✅ Conversation Tree | ✅ Linked Discussions | ✅ Comment Forest | ✅ Threaded |
| **Emoji Reaction Breakdown** | ❌ (Likes only) | ❌ (Likes only) | ✅ Full (`👍`, `🔥`, `❤️`) | ❌ (Upvotes only) | ✅ (`Like`, `Love`, `Haha`) |
| **Interactive Polls & Quizzes** | ❌ | ✅ Structured Cards | ✅ Polls & Quizzes | ❌ | ❌ |
| **Community Fact-Check Notes** | ❌ | ✅ Birdwatch Notes | ❌ | ❌ | ❌ |
| **Attached Documents (.pdf, .apk)** | ❌ | ❌ | ✅ Native Downloads | ❌ | ❌ |
| **Author Signatures** | ❌ | ❌ | ✅ Admin Signatures | ❌ | ❌ |
| **Retweeters / Reposters Dossiers**| ❌ | ✅ Full Profile Dossiers| ❌ (Forward Name) | ❌ (Crosspost) | ❌ (Share count) |
| **Post Likers Dossiers** | ✅ List of Likers | ✅ List of Likers | ❌ | ❌ | ❌ |
| **Followers / Following Network** | ❌ (Direct) | ✅ Graph Ingestion | ❌ | ❌ | ❌ |
| **Target Liked Posts Timeline** | ❌ | ✅ Full `/likes` Ingestion| ❌ | ❌ | ❌ |
| **Age-Gate / NSFW Bypass** | ❌ | ✅ Sensitive Tag Bypass| ❌ | ✅ 18+ & Quarantine | ❌ |
