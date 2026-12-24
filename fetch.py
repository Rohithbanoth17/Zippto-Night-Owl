"""Download the original published dataset and verify it before extraction."""

from urllib.request import urlopen
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from io import BytesIO
import sys

source = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
raw = (
    Path(sys.argv[1]).read_bytes()
    if len(sys.argv) > 1
    else urlopen(source, timeout=90).read()
)
if (
    sha256(raw).hexdigest()
    != "51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e"
):
    raise ValueError("Archive differs from the audited v1.1 file")
with ZipFile(BytesIO(raw)) as z:
    z.extractall("data")
