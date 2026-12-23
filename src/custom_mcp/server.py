import re
import subprocess
from pathlib import Path

import pymupdf
from mcp.server import MCPServer

mcp = MCPServer("custom-mcp-server")


def parse_courses(lines: list[str]) -> list[dict[str, str]]:
    """ 
    lines: list[str] -> course_names:list[dict[str, str]]
    parse_courses takes a list of raw stderr lines and returns a list of dict, which consist of course_id and course_name 
    """
    ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
    COURSE_RE = re.compile(r"Loaded course core (\d+)\s+\"([^\"]+)\"")
    courses = []
    for line in lines:
        clean = ANSI_RE.sub("", line)
        match = COURSE_RE.search(clean)
        if match:
            course_id, name = match.groups()
            courses.append({
                "course_id": course_id,
                "course_name": name,
            })
    return courses

def recursive_child_search(path: Path) -> dict:
    """ 
    PATH-object -> dict
    This recursive function digs into directories and returns a dictionary of parent-path and child filenames.
    """
    content: dict = {path.name: []}

    for child in sorted(path.iterdir()):
        if child.is_dir():
            content[path.name].append(recursive_child_search(child))
        elif child.is_file():
            content[path.name].append(child.name)

    return content

#TODO: Maybe moodle-dl --init directory-path (The directory where the fetched course material sit) should be passed as an argument or set as an environment variable?
@mcp.tool(
    name="fetch_courses",
    description="Fetches all courses from a base directory. "
)
def fetch_courses()->list[dict[str, str]]:
    target_dir = Path.cwd()/"course_data"
    raw = subprocess.run(
        ["moodle-dl"],
        cwd=target_dir,
        capture_output=True,
        text=True,
        check=False
    )
    data = raw.stderr.splitlines()
    courses = parse_courses(data)
    return courses

#TODO: Maybe base_dir(The directory where the fetched course material sit) should be set as a environment variable?
@mcp.tool(
    name="fetch_course_material",
    description="Fetches all documents from a given course_name. It returns a dictionary, which key's consist of the parent and values are lists of the documents/subdirectories."
)
def fetch_course_material(course_name: str, base_dir: Path = Path("course_data")) -> dict:
    course_path = base_dir / course_name
    return recursive_child_search(course_path)

#TODO: Maybe base_dir(The directory where the fetched course material sit) should be set as a environment variable?
@mcp.tool(
    name="read_document",
    description="Extracts PDF's content and returns as Markdown"
)
def read_document(file_path:str, base_dir:Path=Path("course_data")):
    if file_path.split('.')[-1] !="pdf":
        return "" 
    doc = pymupdf.open(base_dir/file_path)
    content = doc.to_markdown()
    return content

if __name__ == "__main__":
    mcp.run(transport="stdio")