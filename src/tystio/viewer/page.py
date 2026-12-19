from importlib.resources import files


def viewer_html() -> str:
    return files("tystio.viewer").joinpath("index.html").read_text(encoding="utf-8")
