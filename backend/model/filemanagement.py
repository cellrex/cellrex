from pathlib import Path

from pydantic import BaseModel

from model.biofile import Filecontext


class FileMove(BaseModel):
    filename: Path
    srcpath: Path
    dstpath: Path
    filecontext: Filecontext = None

    @property
    def jsonfilename(self) -> Path:
        return self.filename.with_suffix(self.filename.suffix + ".json")
