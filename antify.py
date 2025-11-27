import os
import sys
import subprocess
import shutil
import xml.etree.ElementTree as ET
import glob

def run_command(command, cwd=None):
    """Runs a shell command."""
    print(f"Running: {command}")
    try:
        result = subprocess.run(
            command,
            shell=True,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            text=True
        )
        return result.stdout
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {e}")
        print(f"Stdout: {e.stdout}")
        print(f"Stderr: {e.stderr}")
        raise

def generate_ant_build_xml(project_path, src_dir, test_dir, output_dir, project_name="project"):
    """Generates a build.xml file."""

    build_xml_content = f"""<project name="{project_name}" default="compile" basedir=".">
    <property name="src.dir" value="{src_dir}"/>
    <property name="test.dir" value="{test_dir}"/>
    <property name="build.dir" value="build"/>
    <property name="classes.dir" value="${{build.dir}}/classes"/>
    <property name="test.classes.dir" value="${{build.dir}}/test-classes"/>
    <property name="lib.dir" value="libs"/>

    <path id="classpath">
        <fileset dir="${{lib.dir}}" includes="**/*.jar"/>
    </path>

    <path id="test.classpath">
        <path refid="classpath"/>
        <pathelement location="${{classes.dir}}"/>
        <pathelement location="${{test.classes.dir}}"/>
    </path>

    <target name="clean">
        <delete dir="${{build.dir}}"/>
    </target>

    <target name="init">
        <mkdir dir="${{classes.dir}}"/>
        <mkdir dir="${{test.classes.dir}}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${{src.dir}}" destdir="${{classes.dir}}" includeantruntime="false">
            <classpath refid="classpath"/>
        </javac>
    </target>

    <target name="compile-tests" depends="compile">
        <javac srcdir="${{test.dir}}" destdir="${{test.classes.dir}}" includeantruntime="false">
            <classpath refid="test.classpath"/>
        </javac>
    </target>

    <target name="test" depends="compile-tests">
        <junit printsummary="yes" haltonfailure="yes">
            <classpath refid="test.classpath"/>
            <formatter type="plain"/>
            <batchtest fork="yes" todir="${{build.dir}}">
                <fileset dir="${{test.dir}}">
                    <include name="**/*Test.java"/>
                    <exclude name="**/Abstract*.java"/>
                </fileset>
            </batchtest>
        </junit>
    </target>
</project>
"""
    with open(os.path.join(project_path, "build.xml"), "w") as f:
        f.write(build_xml_content)
    print(f"Generated build.xml in {project_path}")

def handle_maven(project_path):
    """Handles Maven projects."""
    print("Detected Maven project.")

    # 1. Copy dependencies
    # We use mvn dependency:copy-dependencies
    # Output dir: libs (relative to project root)
    libs_dir = os.path.join(project_path, "libs")
    if not os.path.exists(libs_dir):
        os.makedirs(libs_dir)

    cmd = f"mvn dependency:copy-dependencies -DoutputDirectory={os.path.abspath(libs_dir)} -DincludeScope=test"
    run_command(cmd, cwd=project_path)

    # 2. Parse pom.xml for source directories
    pom_file = os.path.join(project_path, "pom.xml")
    tree = ET.parse(pom_file)
    root = tree.getroot()

    # Handle namespaces in pom.xml
    ns = {'mvn': 'http://maven.apache.org/POM/4.0.0'}

    # Default Maven structure
    src_dir = "src/main/java"
    test_dir = "src/test/java"

    # Try to find explicit configuration (simplified)
    # Note: parsing complex inheritance or properties is hard without effective pom.
    # For now, we assume standard layout or simple overrides.

    build = root.find('mvn:build', ns)
    if build is not None:
        source_directory = build.find('mvn:sourceDirectory', ns)
        if source_directory is not None:
            src_dir = source_directory.text

        test_source_directory = build.find('mvn:testSourceDirectory', ns)
        if test_source_directory is not None:
            test_dir = test_source_directory.text

    generate_ant_build_xml(project_path, src_dir, test_dir, "build")


def handle_gradle(project_path):
    """Handles Gradle projects."""
    print("Detected Gradle project.")

    libs_dir = os.path.join(project_path, "libs")
    if not os.path.exists(libs_dir):
        os.makedirs(libs_dir)

    # 1. Create a init script to copy dependencies
    # We use afterEvaluate to ensure plugins are applied and configurations exist
    init_script_content = f"""
allprojects {{
    afterEvaluate {{ project ->
        task copyDependencies(type: Copy) {{
            def runtimeConfig = project.configurations.findByName("testRuntimeClasspath")
                                ?: project.configurations.findByName("runtimeClasspath")
                                ?: project.configurations.findByName("compile")

            if (runtimeConfig) {{
                from runtimeConfig
                into "{os.path.abspath(libs_dir)}"
            }} else {{
                println "WARNING: No suitable configuration found to copy dependencies from."
            }}
        }}
    }}
}}
"""
    init_script_path = os.path.join(project_path, "copy_deps.gradle")
    with open(init_script_path, "w") as f:
        f.write(init_script_content)

    # 2. Run the task
    # Use ./gradlew if available, else gradle
    gradle_cmd = "gradle"
    if os.path.exists(os.path.join(project_path, "gradlew")):
        gradle_cmd = "./gradlew"

    # Using -I to inject the init script
    cmd = f"{gradle_cmd} -I copy_deps.gradle copyDependencies"
    run_command(cmd, cwd=project_path)

    # Clean up init script
    os.remove(init_script_path)

    # 3. Determine source sets
    # Simple query to check if we can get source sets
    # We will assume standard structure for this MVP as querying gradle model is slow/complex via CLI parsing
    src_dir = "src/main/java"
    test_dir = "src/test/java"

    generate_ant_build_xml(project_path, src_dir, test_dir, "build")

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 antify.py <project_path>")
        sys.exit(1)

    project_path = sys.argv[1]
    if not os.path.isdir(project_path):
        print(f"Error: {project_path} is not a directory")
        sys.exit(1)

    if os.path.exists(os.path.join(project_path, "pom.xml")):
        handle_maven(project_path)
    elif os.path.exists(os.path.join(project_path, "build.gradle")) or os.path.exists(os.path.join(project_path, "build.gradle.kts")):
        handle_gradle(project_path)
    else:
        print("Error: Unknown project type (no pom.xml or build.gradle found)")
        sys.exit(1)

if __name__ == "__main__":
    main()
