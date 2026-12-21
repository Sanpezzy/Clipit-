"""Build a portable Blender 4.3 sequence with independently trimmable shots."""
import json
from pathlib import Path
import sys

import bpy

movie, timeline = map(Path, sys.argv[sys.argv.index("--")+1:])
scene = bpy.context.scene
scene.render.fps = 18
scene.render.resolution_percentage = 100
scene.render.resolution_x = 540
scene.render.resolution_y = 960
scene.frame_start = 1
scene.frame_end = 1080
scene.view_settings.view_transform = "Standard"
editor = scene.sequence_editor_create()
shots = json.loads(timeline.read_text())
for i, shot in enumerate(shots, 1):
    name = f'{i:02} {shot["text"][:48]}'
    strip = editor.sequences.new_movie(name, str(movie), 1, 1)
    strip.frame_offset_start = shot["start"]
    strip.frame_offset_end = 1080 - shot["end"]
    strip.filepath = "//" + movie.name
    scene.timeline_markers.new(name, frame=shot["start"]+1)
editor.sequences.new_sound("Narration and score", str(movie), 2, 1)
bpy.ops.wm.save_as_mainfile(filepath=str(movie.with_suffix(".blend")), relative_remap=False)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_mainfile()
