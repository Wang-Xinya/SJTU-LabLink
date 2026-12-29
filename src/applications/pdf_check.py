"""Read a bounded PDF on stdin. No rendering, file extraction or output of user data."""
import io
import sys


def validate(data):
    from pypdf import PdfReader
    from pypdf.generic import IndirectObject

    reader = PdfReader(io.BytesIO(data), strict=True, xref_stream_maximum_entries=50000)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 10:
        return False

    # Limit traversal and reject known active actions, embedded files and XFA forms.
    pending = [reader.root_object]
    visited = set()
    for _ in range(100000):
        if not pending:
            return True
        obj = pending.pop()
        if isinstance(obj, IndirectObject):
            if obj.idnum in visited:
                continue
            visited.add(obj.idnum)
            obj = obj.get_object()
        if isinstance(obj, dict):
            if obj.keys() & {"/JS", "/JavaScript", "/AA", "/EmbeddedFiles", "/EF", "/XFA", "/RichMediaContent"}:
                return False
            if obj.get("/Type") == "/EmbeddedFile" or obj.get("/Subtype") in {
                "/RichMedia", "/FileAttachment", "/Movie", "/Sound", "/Screen", "/3D",
            }:
                return False
            if obj.get("/S") in {
                "/JavaScript", "/Launch", "/GoToR", "/GoToE", "/SubmitForm", "/ImportData",
                "/Rendition", "/Movie", "/Sound", "/RichMediaExecute",
            }:
                return False
            pending.extend(obj.values())
        elif isinstance(obj, list):
            pending.extend(obj)
    return False


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    try:
        valid = validate(sys.stdin.buffer.read())
    except Exception:
        valid = False
    sys.exit(0 if valid else 1)
