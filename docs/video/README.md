# How the demo video was made

`taaza-demo.mp4` (2:17, 1280x720) is assembled from screenshots of the app
running on the local AWS stack, with the narration burned in as captions.

1. Start the stack and load the samples: `./demo-local.sh`, then
   `curl -s -X POST http://127.0.0.1:4173/api/samples`
2. Capture the states with headless Chrome:
   `google-chrome --headless=new --window-size=1280,720 --screenshot=home.png 'http://127.0.0.1:4173/'`
3. Read the table with boto3 and save the output as `ddb.txt` - the scan shown
   in the video is that real output, not typed by hand.
4. `python3 build.py` composes the slides with Pillow and calls ffmpeg.

There is no display server on the machine, so this is frame-by-frame rather
than a live screen recording. Every frame is the real app.
