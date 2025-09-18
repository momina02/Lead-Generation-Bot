from fastapi import FastAPI, BackgroundTasks
from app.bot_runner import start_bot
# from app.new import start_bot

app = FastAPI()

CHROME_PROMPT = """

You are an intelligent assistant.
You are a lead generation bot

"""

@app.post("/start-chrome-what-bot")
async def launch_chrome_bot(background_tasks: BackgroundTasks):
    background_tasks.add_task(start_bot, CHROME_PROMPT, "chrome")
    return {"message": "Chrome WhatsApp bot started in background", "browser": "chrome"}

# uvicorn 1Chrome_main:app --host 127.0.0.1 --port 8000 --reload
# URL: http://127.0.0.1:8000/start-chrome-what-bot