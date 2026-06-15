import ast
import os
import sys
from pathlib import Path

# Helper to check if a top-level module is part of the Python Standard Library
def is_stdlib(module_name: str) -> bool:
    top_level = module_name.split(".")[0]
    # sys.stdlib_module_names is available in Python 3.10+
    if hasattr(sys, "stdlib_module_names"):
        return top_level in sys.stdlib_module_names
    # Fallback list of common standard library modules
    common_stdlib = {
        "abc", "ast", "asyncio", "collections", "contextlib", "dataclasses", 
        "datetime", "enum", "functools", "inspect", "json", "logging", "math", 
        "os", "pathlib", "re", "sys", "time", "typing", "unittest", "uuid", "warnings"
    }
    return top_level in common_stdlib

def test_domain_no_external_imports():
    # Locate crawler/domain directory relative to this test file
    domain_dir = Path(__file__).resolve().parent.parent.parent / "crawler" / "domain"
    assert domain_dir.exists() and domain_dir.is_dir(), f"Domain directory not found at {domain_dir}"

    python_files = list(domain_dir.rglob("*.py"))
    assert len(python_files) > 0, "No Python files found in domain directory"

    for file_path in python_files:
        with open(file_path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=str(file_path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for name in node.names:
                    module_name = name.name
                    top_level = module_name.split(".")[0]
                    # Absolute import: must be stdlib or start with crawler.domain
                    is_local = module_name == "crawler" or module_name.startswith("crawler.domain")
                    assert is_stdlib(module_name) or is_local, (
                        f"Forbidden absolute import '{module_name}' found in {file_path.name}"
                    )
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    # Relative import (e.g. from .enums import ...) is allowed within domain
                    continue
                if node.module:
                    module_name = node.module
                    is_local = module_name.startswith("crawler.domain")
                    assert is_stdlib(module_name) or is_local, (
                        f"Forbidden import-from '{module_name}' found in {file_path.name}"
                    )

def test_entities_no_bson():
    # Specifically verify that 'bson' is never imported or referenced in domain
    domain_dir = Path(__file__).resolve().parent.parent.parent / "crawler" / "domain"
    
    for file_path in domain_dir.rglob("*.py"):
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            # Basic AST or text scan to assert bson is not imported
            tree = ast.parse(content, filename=str(file_path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for name in node.names:
                        assert "bson" not in name.name, f"Bson import found in {file_path.name}"
                elif isinstance(node, ast.ImportFrom) and node.module:
                    assert "bson" not in node.module, f"Bson import found in {file_path.name}"
                    
            # Text check for bson keywords to prevent sneak-ins
            assert "bson" not in content.lower(), f"Potential bson reference in {file_path.name}"
            assert "objectid" not in content.lower(), f"Potential ObjectId reference in {file_path.name}"
