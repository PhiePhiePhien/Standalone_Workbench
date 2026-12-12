def stats(text):
    return {"characters": len(text), "lines": len(text.splitlines()), "utf8_bytes": len(text.encode())}


def convert(text, mode):
    return {"text": text.upper() if mode == "upper" else text.lower()}
