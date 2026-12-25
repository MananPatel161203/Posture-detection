"""Run this file to launch PostureAI."""
import logging
from posture_ai.ui import PostureApp

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    PostureApp().mainloop()
