# -*- coding: utf-8 -*-
from PIL import Image, ImageDraw, ImageFont
import os

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((8, 8, S-8, S-8), radius=52, fill="#0f172a")
d.rounded_rectangle((34, 46, S-34, S-46), radius=34, fill="#ffffff", outline="#22c55e", width=12)
d.ellipse((60, 70, 82, 92), fill="#22c55e")
d.ellipse((S-82, 70, S-60, 92), fill="#f59e0b")
font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 88)
d.text((S//2, 138), "CH", font=font, fill="#0f172a", anchor="mm")
os.makedirs(os.path.dirname(os.path.abspath(__file__)), exist_ok=True)
img.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico"),
         sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])
img.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png"))
print("icon ok")
