# 🚀 WhatsApp Lead Generation Bot

![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-async%20API-green?logo=fastapi)
![Selenium](https://img.shields.io/badge/Selenium-Automation-brightgreen?logo=selenium)
![MySQL](https://img.shields.io/badge/Database-MySQL-orange?logo=mysql)
![LangChain](https://img.shields.io/badge/AI-LangChain-yellow?logo=openai)
![License](https://img.shields.io/badge/License-MIT-lightgrey)

## 📌 Overview

A **WhatsApp Lead Generation Bot** built using **Selenium automation + FastAPI**.
It monitors incoming WhatsApp messages, replies intelligently using **Groq + LangChain embeddings**, and stores conversations in a **MySQL database**.

Leads are automatically classified into:
🔥 **Hot** | 🌡️ **Warm** | ❄️ **Cold**

## ✨ Features

* ✅ Automates **WhatsApp Web** with Selenium.
* ✅ AI-powered responses via **Groq + LangChain (Chroma + HuggingFace embeddings)**.
* ✅ Stores messages, replies, and timestamps in **MySQL**.
* ✅ Tracks chat status (`Start`, `Ongoing`, `Complete`).
* ✅ Classifies leads as **Hot, Warm, or Cold**.
* ✅ Runs in background using **FastAPI Background Tasks**.
* ✅ Works with multiple browsers (Chrome, Edge, Firefox, Safari).

## 🛠️ Tech Stack

* **Python 3.9+**
* **FastAPI** – API & background execution
* **Selenium** – WhatsApp Web automation
* **Groq LLM** – Smart replies
* **LangChain + Chroma + HuggingFace embeddings** – Knowledge base search
* **MySQL** – Lead database

## ⚙️ Setup & Installation

1. Clone the repo:

   ```bash
   git clone https://github.com/your-username/whatsapp-lead-bot.git
   cd whatsapp-lead-bot
   ```
2. Create a virtual environment & install dependencies:

   ```bash
   pip install -r requirements.txt
   ```
3. Configure environment variables in a `.env` file:

   ```env
   DB_HOST=localhost
   DB_USER=root
   DB_PASSWORD=yourpassword
   DB_NAME=whatsapp_bot
   GROQ_API_KEY=your_api_key
   ```
4. Start the FastAPI app:

   ```bash
   uvicorn 1CHROME_main:app --host 127.0.0.1 --port 8000 --reload
   ```
5. Open browser and scan the WhatsApp QR code when prompted.

## ▶️ Usage

Start the bot in Chrome:

```bash
curl -X POST http://127.0.0.1:8000/start-chrome-what-bot
```

The bot will:

* Monitor new messages.
* Generate responses.
* Store chat history & lead status in MySQL.

## 📊 Database Schema

Table: `messages`

* `id` – Auto Increment
* `phone_number` – Contact number
* `message_text` – Incoming message
* `response_text` – Bot’s reply
* `chat_status` – Start | Ongoing | Complete
* `decision` – Hot | Warm | Cold
* `timestamp` – Message time

## 📌 Example Flow

1. User sends message on WhatsApp.
2. Bot detects & replies automatically.
3. Chat stored in MySQL with lead status.
4. CRM-ready classification of leads.

## 📜 License

This project is licensed under the **MIT License**.
