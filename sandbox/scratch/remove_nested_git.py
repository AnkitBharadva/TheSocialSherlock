import os
import shutil
import stat

def remove_readonly(func, path, excinfo):
    os.chmod(path, stat.S_IWRITE)
    func(path)

root = os.path.abspath(".")
nested_gits = [
    os.path.join(root, "sandbox", ".git"),
    os.path.join(root, "SocialSherlock", ".git"),
    os.path.join(root, "scrapper", "Osam", ".git"),
]

for p in nested_gits:
    if os.path.exists(p):
        print(f"Removing nested git directory: {p}")
        shutil.rmtree(p, onerror=remove_readonly)
    else:
        print(f"Not found or already removed: {p}")

print("Nested .git removal complete.")
