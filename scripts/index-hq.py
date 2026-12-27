"""Index repository and skill locations only. Never execute code from a collection."""
from pathlib import Path
import json
import os
import re
import subprocess

root=Path(__file__).resolve().parents[1]
base=root.parent
sources=json.loads((base/"Research-Library/manifest.json").read_text())
nano=base/"research-repos/HKUDS--nanobot/nanobot_ai-0.5.1"
sources.append(dict(name="HKUDS/nanobot",group="research-repos",
                    path=str(nano.relative_to(base)),commit=(nano/"nanobot/_build_commit.txt").read_text().strip()))
catalog=[]
for source in sources:
    folder=base/source["path"]
    if not folder.is_dir() or not folder.resolve().is_relative_to(base):
        raise ValueError(source["name"])
    if folder!=nano:
        version=subprocess.check_output(["git","-C",str(folder),"rev-parse","HEAD"],text=True).strip()
        if version!=source["commit"]:
            raise ValueError("Update research manifest before indexing "+source["name"])
    if not re.fullmatch(r'[\w.-]+/[\w.-]+',source["name"]) or not re.fullmatch('[a-f0-9]{40}',source['commit']):
        raise ValueError(source["name"])
    skills=[]
    for parent,dirs,files in os.walk(folder):
        dirs[:]=[d for d in dirs if d not in (".git","node_modules",".venv")]
        for f in files:
            if f.lower()=="skill.md":
                path=Path(parent)/f
                skills.append(path.relative_to(folder).as_posix())
    catalog.append([source["name"],source["commit"],source["group"],sorted(skills)])
(root/"hq_catalog.json").write_text(json.dumps(catalog,indent=1)+"\n")
print(len(catalog),"projects,",sum(len(row[3]) for row in catalog),"skill files")
