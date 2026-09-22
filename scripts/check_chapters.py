import sqlite3
import os

projects_dir = 'projects'
for project_id in ['12f967f6', '3952f432', '50ffc636']:
    db_path = os.path.join(projects_dir, project_id, 'project.db')
    if os.path.exists(db_path):
        print(f'Project: {project_id}')
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT volume, chapter, title FROM chapters LIMIT 5')
            for row in cursor.fetchall():
                print(f'  Volume {row[0]}, Chapter {row[1]}: title=[{row[2]}]')
        except Exception as e:
            print(f'  Error: {e}')
        conn.close()
        print()
