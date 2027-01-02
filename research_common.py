STATUS_FILE = "celebrity-status.json"
STATUS_VERSION = 1


def wikipedia_title(pick):
    title = pick.get("wikipedia_title")
    if title is None:
        title = pick.get("selection", pick.get("character"))
    if not isinstance(title, str) or not title.strip():
        raise ValueError("A pick must have a non-empty Wikipedia title or selection")
    return title.strip()
