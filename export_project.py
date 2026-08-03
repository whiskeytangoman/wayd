import os

OUTPUT = "project_export.txt"

# Files/folders to ignore
IGNORE_DIRS = {
    ".venv",
    "venv",
    "__pycache__",
    ".git",
    ".idea",
    ".vscode",
    "node_modules",
}

IGNORE_FILES = {
    OUTPUT,
}

# Extensions worth exporting
INCLUDE_EXTENSIONS = {
    ".py",
    ".html",
    ".css",
    ".js",
    ".json",
    ".yaml",
    ".yml",
    ".md",
    ".txt",
    ".toml",
}

with open(OUTPUT, "w", encoding="utf-8") as out:
    for root, dirs, files in os.walk("."):
        # Remove ignored directories from traversal
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]

        for file in files:
            if file in IGNORE_FILES:
                continue

            ext = os.path.splitext(file)[1].lower()

            if ext in INCLUDE_EXTENSIONS:
                path = os.path.join(root, file)

                out.write("\n" + "=" * 80 + "\n")
                out.write(f"FILE: {path}\n")
                out.write("=" * 80 + "\n\n")

                try:
                    with open(path, "r", encoding="utf-8") as f:
                        out.write(f.read())
                except Exception:
                    out.write("[Could not read file]\n")

print(f"Created {OUTPUT}")