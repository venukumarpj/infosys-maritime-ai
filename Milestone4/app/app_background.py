"""Authenticated, per-account workspace background images; normalized and stored with SQLite data."""
import io, sqlite3, warnings
from contextlib import contextmanager
from PIL import Image, ImageOps, UnidentifiedImageError
from config import DB_PATH
MAX_BYTES=5*1024*1024
MAX_PIXELS=20_000_000
TARGET=(1920,1080)
@contextmanager
def db():
    c=sqlite3.connect(DB_PATH,timeout=30)
    try:
        c.execute('CREATE TABLE IF NOT EXISTS app_backgrounds(email TEXT PRIMARY KEY, photo BLOB NOT NULL)')
        yield c;c.commit()
    finally:c.close()
def normalize(raw):
    if not raw or len(raw)>MAX_BYTES:raise ValueError('Image must be nonempty and no larger than 5 MB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as im:
                if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>MAX_PIXELS or getattr(im,'is_animated',False):raise ValueError('Choose a still JPEG, PNG or WebP image under 20 megapixels.')
                im.verify()
            with Image.open(io.BytesIO(raw)) as im:
                im=ImageOps.exif_transpose(im).convert('RGBA')
                im.thumbnail(TARGET, Image.Resampling.LANCZOS)
                bg=Image.new('RGB',im.size,'white'); bg.paste(im,mask=im.getchannel('A'))
                buf=io.BytesIO(); bg.save(buf,'JPEG',quality=88,optimize=True,progressive=True); return buf.getvalue()
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning,SyntaxError) as exc:
        raise ValueError('The selected image is invalid or too large.') from exc
def save(email,raw):
    value=normalize(raw)
    with db() as c:c.execute('INSERT INTO app_backgrounds VALUES(?,?) ON CONFLICT(email) DO UPDATE SET photo=excluded.photo',(email.lower(),value))
def get(email):
    with db() as c:r=c.execute('SELECT photo FROM app_backgrounds WHERE email=?',(email.lower(),)).fetchone(); return r[0] if r else None
def exists(email):
    with db() as c:return c.execute('SELECT 1 FROM app_backgrounds WHERE email=?',(email.lower(),)).fetchone() is not None
def delete(email):
    with db() as c:c.execute('DELETE FROM app_backgrounds WHERE email=?',(email.lower(),))
