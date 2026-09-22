import os

for root, dirs, files in os.walk('projects/540158c9'):
    for f in files:
        if f.endswith('.md'):
            print(os.path.join(root, f))