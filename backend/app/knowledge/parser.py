from pathlib import Path
from typing import Any
import frontmatter

class DocumentParseError(Exception):
    pass

def parse_markdown(file_path: str | Path) -> dict[str, Any]:
    """Parse a Markdown document and extract YAML frontmatter and document content."""
    path = Path(file_path)
    if not path.exists():
        raise DocumentParseError(
            f"Document does not exist: {path}"
        )
    if path.suffix.lower() != ".md":
        raise DocumentParseError(
            "Only Markdown documents are supported."
        )
    try:
        post = frontmatter.load(path)
    except Exception as exc:
        raise DocumentParseError(
            f"Unable to parse document: {exc}"
        ) from exc

    result: dict[str, Any] = {}
    
    # Extract metadata from frontmatter
    if post.metadata:
        for key in ["policy_id", "title", "department", "priority", "version"]:
            if key in post.metadata:
                result[key] = post.metadata[key]
    
    # Extract content (everything after the frontmatter)
    result["content"] = post.content if post.content else ""
    
    # Ensure we have at least a policy_id or title
    if "policy_id" not in result and "title" not in result:
        raise DocumentParseError(
            "Document must have a policy_id or title in frontmatter."
        )
    
    return result