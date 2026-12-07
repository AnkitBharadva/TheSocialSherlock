import re

with open("scrapers/facebook.py", "r", encoding="utf-8") as f:
    code = f.read()
    
m = re.search(r'(    def scrape_profile\(self, username: str\).*?)(?=\n    def scrape_hashtag)', code, flags=re.DOTALL)
if m:
    scrape_profile_code = m.group(1)
    
    # We create discover_posts
    discover_code = scrape_profile_code.replace('def scrape_profile(self, username: str) -> Dict[str, Any]:', 'def discover_posts(self, target: str, hashtag: bool = False) -> tuple[UserProfile, list[str]]:')
    discover_code = discover_code.replace('        username = username.strip()', '        username = target.strip()')
    
    old_post_loop = """                seen_post_ids = set()
                for idx, post_el in enumerate(post_containers):
                    if len(result_container["posts"]) >= self.max_posts:
                        break
                        
                    post_obj = self._parse_post_element(page, post_el, username, seen_post_ids)
                    if post_obj:
                        result_container["posts"].append(post_obj)
                        self.stats["posts_scraped"] += 1
                self._fetch_comments_for_posts(page, result_container["posts"], username)
                
                # Sort posts chronologically by posted_at timestamp descending (newest first)
                result_container["posts"].sort(key=lambda p: p.posted_at or "", reverse=True)
                bio_stats.post_count = len(result_container["posts"])
                profile.posts = result_container["posts"]"""
                
    new_post_loop = """                seen_post_ids = set()
                shortcodes = []
                for idx, post_el in enumerate(post_containers):
                    if len(shortcodes) >= self.max_posts:
                        break
                        
                    post_obj = self._parse_post_element(page, post_el, username, seen_post_ids)
                    if post_obj:
                        sc = post_obj.post_url or post_obj.post_id
                        if sc and sc not in shortcodes:
                            shortcodes.append(sc)
                
                bio_stats.post_count = len(shortcodes)
                profile.posts = []
                result_container["shortcodes"] = shortcodes"""
                
    discover_code = discover_code.replace(old_post_loop, new_post_loop)
    
    old_return = """        return {
            "profile": result_container["profile"],
            "posts": result_container["posts"]
        }"""
    
    new_return = """        return result_container["profile"], result_container.get("shortcodes", [])"""
    discover_code = discover_code.replace(old_return, new_return)
    discover_code = discover_code.replace('"posts": []', '"posts": [], "shortcodes": []')
    
    scrape_post_code = """
    def scrape_post(self, target_username: str, shortcode: str, page) -> Post:
        \"\"\"Fetch details for a single Facebook post via permalink/ID using an open browser page context.\"\"\"
        if shortcode.startswith("http"):
            post_url = shortcode
        else:
            post_url = f"https://www.facebook.com/{target_username}/posts/{shortcode}"
            
        self.logger.info(f"Scraping FB post: {post_url}")
        
        try:
            page.goto(post_url, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(3000)
        except Exception as e:
            self.logger.warning(f"Navigation to {post_url} failed: {e}")
            return None
            
        post_containers = self._find_post_containers(page)
        if not post_containers:
            self.logger.warning(f"Could not find post container on {post_url}")
            return None
            
        post_el = post_containers[0]
        seen_post_ids = set()
        post_obj = self._parse_post_element(page, post_el, target_username, seen_post_ids)
        
        if post_obj:
            self._fetch_comments_for_posts(page, [post_obj], target_username)
            self.stats["posts_scraped"] += 1
            return post_obj
        return None

"""
    
    new_code = code.replace(scrape_profile_code, discover_code + scrape_post_code + scrape_profile_code)
    
    # Fix the \d warning
    new_code = new_code.replace('const m = text.match(/^([\d,.]+[KMB]?)$/i);', r'const m = text.match(/^([\\d,.]+[KMB]?)$/i);')
    
    with open("scrapers/facebook.py", "w", encoding="utf-8") as f:
        f.write(new_code)
        
    print("Done")
