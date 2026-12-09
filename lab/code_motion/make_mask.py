"""Cut the figure out of a keyframe with a segmentation model (rembg, isnet-general-use; the 179 MB model downloads
from GitHub releases on first use). Writes a greyscale mask for cutout_anim.py.

  make_mask.py keyframe.jpg mask.png
"""
import sys

from PIL import Image
from rembg import new_session, remove

src, out = sys.argv[1:3]
remove(Image.open(src).convert("RGB"), session=new_session("isnet-general-use"), only_mask=True).save(out)
print("wrote", out)
