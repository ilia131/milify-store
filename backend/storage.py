from django.core.files.storage import FileSystemStorage


class PrivateFileSystemStorage(FileSystemStorage):
    """
    Local filesystem storage for protected files.
    Files must only be served through authorized X-Accel-Redirect views.
    """

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("location", None)
        kwargs["base_url"] = None
        super().__init__(*args, **kwargs)

    def url(self, name):
        raise NotImplementedError(
            "Private files cannot be accessed through public URLs. "
            "Use an authorized streaming endpoint."
        )
