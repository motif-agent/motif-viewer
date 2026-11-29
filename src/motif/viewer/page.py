from importlib.resources import files


def viewer_html() -> str:
    return files("motif.viewer").joinpath("index.html").read_text(encoding="utf-8")
