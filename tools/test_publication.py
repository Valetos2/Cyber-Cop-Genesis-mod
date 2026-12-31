"""No game files or network needed: regression tests for the publication guard."""
import unittest
from check_publication import problem

class PublicationTests(unittest.TestCase):
    def test_32x_source_paths(self):
        for name in ['mars32x/corridor/Probe.cs', 'mars32x/corridor/layout.ld',
                     'mars32x/game/project.h', 'mars32x/game/paint.c', 'mars32x/game/pwm.s']:
            self.assertIsNone(problem(name, b'/* source */'))
            self.assertIsNotNone(problem(name, b'\x00\x01'))
            self.assertIsNotNone(problem(name, b'0' * 2048))
        for name in ['mars32x/corridor/scene.h', 'mars32x/game/tables.h',
                     'mars32x/game/dump.s', 'mars32x/game/tiles.c',
                     'other/Probe.cs', 'other/game.ld']:
            self.assertIsNotNone(problem(name, b'text'))

    def test_sources(self):
        for name,data in [('v36/build.py',b'print("hi")'),('AGENTS.md',b'# Rules'),('atlas38/template.html',b'<script>const data=__DATA__</script>'),('atlas38/test_ui.js',b'const x=1;'),('atlas39/template.html',b'__DATA__'),('atlas39/test_ui.js',b'const x=1;'),('v36/symbols.json',b'{"CAMP":4294903808}')]:
            self.assertIsNone(problem(name,data))
    def test_private_files(self):
        for name in ['game.bin','game.gs0','disk.adf','disk.st','state.srm','archive.zip','frame.png','sound.wav','dump.asm','atlas38/Cyber-Cop_Atlas.html','atlas38/data.json','atlas39/Cyber-Cop_Atlas.html','atlas39/data.json','v36/st_items_pixels.json','amiga_research/maps.json']:
            self.assertIsNotNone(problem(name,b'innocent text'))
    def test_disguised_data(self):
        for name,data in [('x.py',b'\0'),('x.py',b'F'*4096),('v36/symbols.json',b'{"pixels":[1,2]}'),('x.md',b'data:image/png;base64,' + b'A'*256),('atlas38/template.html',b'data:image/png;base64,' + b'A'*256)]:
            self.assertIsNotNone(problem(name,data))
    def test_unsafe_paths(self):
        for name in ['../x.py','/x.py',r'..\x.py','C:x.py','C:/x.py','upload/x.py','transfer_helpers/x.py']:
            self.assertIsNotNone(problem(name,b'pass'))

if __name__=='__main__':
    unittest.main()
