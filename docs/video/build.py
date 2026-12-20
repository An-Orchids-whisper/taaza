from PIL import Image, ImageDraw, ImageFont
import subprocess, textwrap, os

W, H = 1280, 720
BAR = 150
BG = (16, 18, 22)
INK = (245, 245, 242)
MUTED = (170, 175, 182)
ACCENT = (120, 190, 240)

FONT = "/usr/share/fonts/truetype/crosextra/Carlito-Regular.ttf"
FONT_B = "/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
if not os.path.exists(FONT):
    FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def wrap(draw, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width:
            cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def slide_shot(png, caption, out):
    img = Image.new("RGB", (W, H), BG)
    shot = Image.open(png).convert("RGB")
    area_h = H - BAR
    scale = min((W - 40) / shot.width, (area_h - 30) / shot.height)
    shot = shot.resize((int(shot.width * scale), int(shot.height * scale)), Image.LANCZOS)
    img.paste(shot, ((W - shot.width) // 2, (area_h - shot.height) // 2))
    d = ImageDraw.Draw(img)
    d.rectangle([0, area_h, W, H], fill=(10, 11, 14))
    f = ImageFont.truetype(FONT, 27)
    y = area_h + 26
    for line in wrap(d, caption, f, W - 80)[:3]:
        d.text((40, y), line, font=f, fill=INK)
        y += 34
    img.save(out)

def slide_text(title, lines, out, mono=False, caption=None):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    if caption is None:
        ft = ImageFont.truetype(FONT_B, 54)
        d.text((80, 120), title, font=ft, fill=INK)
        f = ImageFont.truetype(FONT, 30)
        y = 220
        for line in lines:
            d.text((80, y), line, font=f, fill=MUTED)
            y += 44
    else:
        ft = ImageFont.truetype(MONO, 21)
        y = 60
        for line in lines:
            colour = ACCENT if line.startswith("$") else INK
            d.text((60, y), line, font=ft, fill=colour)
            y += 30
        d.rectangle([0, H - BAR, W, H], fill=(10, 11, 14))
        f = ImageFont.truetype(FONT, 27)
        yy = H - BAR + 26
        for line in wrap(d, caption, f, W - 80)[:3]:
            d.text((40, yy), line, font=f, fill=INK)
            yy += 34
    img.save(out)

slide_text("Taaza", ["a notice that knows when it is old",
                     "",
                     "Upload a circular. It works out what it supersedes,",
                     "and answers: is this still valid, and what replaced it?",
                     "",
                     "Built for AWS Winter Hacks 2026"], "s00.png")

slide_shot("home.png", "Six real college notices on file. Four verdicts: still valid, valid as amended, no longer valid, expired. 114 was amended by 121, so it is still in force.", "s01.png")
slide_shot("ask.png", "The question a student actually asks. Taaza answers from the documents: 097 is dead, replaced by 114, which was itself amended.", "s02.png")
slide_shot("cancelled.png", "The bus suspension was cancelled nine days ago. The old notice still exists and still says suspended. Taaza knows better.", "s03.png")
slide_shot("expired.png", "Last winter's library notice. Nobody replaced it. It simply ran out, on the date written into it.", "s04.png")

ddb = open("ddb.txt").read().splitlines()
slide_text("", ddb, "s05.png", mono=True,
           caption="The AWS part: every notice, its fields and its supersession edges live in DynamoDB Local, AWS's local build of DynamoDB, written through boto3.")

slide_text("Where AWS fits", [
    "Running here, no AWS account:",
    "   AWS SAM CLI          validates the template, builds the Lambda artifact",
    "   Amazon Corretto 21   AWS's OpenJDK, running DynamoDB Local",
    "   DynamoDB Local       the notice file, through boto3",
    "",
    "In the template, for a real account:",
    "   Lambda, API Gateway, DynamoDB, S3, Textract, Bedrock, CloudWatch",
    "",
    "The verdict never comes from a model. It comes from the graph and the dates,",
    "so the same document always gets the same answer."],
    "s06.png")

slide_text("Taaza", ["github.com/kartikpal/taaza",
                     "",
                     "18 tests, no network, no AWS account",
                     "",
                     "Read the notice. Check the date. Share the link."], "s07.png")

durations = [8, 17, 20, 16, 14, 22, 22, 9]
with open("list.txt", "w") as fh:
    for i, dur in enumerate(durations):
        fh.write(f"file 's{i:02d}.png'\nduration {dur}\n")
    fh.write("file 's07.png'\n")

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt",
                "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "22",
                "-movflags", "+faststart", "/downloads/taaza-demo.mp4"], check=True)
print("total seconds:", sum(durations))
