import unittest
import os
import shutil
import tempfile
from antify import generate_ant_build_xml

class TestAntify(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_generate_ant_build_xml(self):
        src_dir = "src/main/java"
        test_dir = "src/test/java"
        output_dir = "build"

        generate_ant_build_xml(self.test_dir, src_dir, test_dir, output_dir)

        build_xml_path = os.path.join(self.test_dir, "build.xml")
        self.assertTrue(os.path.exists(build_xml_path))

        with open(build_xml_path, "r") as f:
            content = f.read()
            self.assertIn('<project name="project" default="compile" basedir=".">', content)
            self.assertIn('<property name="src.dir" value="src/main/java"/>', content)
            self.assertIn('<property name="lib.dir" value="libs"/>', content)
            self.assertIn('<javac srcdir="${src.dir}"', content)

if __name__ == '__main__':
    unittest.main()
