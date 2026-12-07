import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

target_dir = 'data/instagram/narendramodi'
if not os.path.exists(target_dir):
    target_dir = 'output/instagram/narendramodi'
    
data = []
if os.path.exists(target_dir):
    # Read new nested format
    subdirs = [
        os.path.join(target_dir, d)
        for d in os.listdir(target_dir)
        if os.path.isdir(os.path.join(target_dir, d)) and d not in ('media', 'comment_media', 'tags')
    ]
    if subdirs:
        for subdir in subdirs:
            details_path = os.path.join(subdir, 'post_details.json')
            comments_path = os.path.join(subdir, 'comments.json')
            if os.path.exists(details_path) and os.path.exists(comments_path):
                with open(details_path, 'r', encoding='utf-8') as f:
                    post_item = json.load(f)
                with open(comments_path, 'r', encoding='utf-8') as f:
                    post_item['comments'] = json.load(f)
                data.append(post_item)
    elif os.path.exists(os.path.join(target_dir, 'posts.json')):
        with open(os.path.join(target_dir, 'posts.json'), 'r', encoding='utf-8') as f:
            data = json.load(f)

total_comments = 0
total_replies = 0
comments_with_media = 0
comments_with_gif = 0
replies_with_media = 0
replies_with_gif = 0

for p in data:
    print(f"\nPost: {p['post_url']}")
    print(f"  Comments: {len(p['comments'])}")
    for c in p['comments']:
        total_comments += 1
        if c.get('media_url'):
            comments_with_media += 1
            print(f"  [IMAGE COMMENT] @{c['username']}: {c['media_url'][:60]}...")
        if c.get('gif_url'):
            comments_with_gif += 1
            print(f"  [GIF COMMENT] @{c['username']}: {c['gif_url'][:60]}...")
        for r in c.get('replies', []):
            total_replies += 1
            if r.get('media_url'):
                replies_with_media += 1
                print(f"    [IMAGE REPLY] @{r['username']}: {r['media_url'][:60]}...")
            if r.get('gif_url'):
                replies_with_gif += 1
                print(f"    [GIF REPLY] @{r['username']}: {r['gif_url'][:60]}...")

print(f"\n{'='*50}")
print(f"TOTALS:")
print(f"  Comments: {total_comments}")
print(f"  Replies: {total_replies}")
print(f"  Comments with images: {comments_with_media}")
print(f"  Comments with GIFs: {comments_with_gif}")
print(f"  Replies with images: {replies_with_media}")
print(f"  Replies with GIFs: {replies_with_gif}")
print(f"{'='*50}")
