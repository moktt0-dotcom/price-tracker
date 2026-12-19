# Price Tracker

Multi-store automated price tracker powered by **Crawl4AI**, local SQLite history, animated ECharts visualizations, background scheduling, **Telegram / Email** price-drop notifications, and **English / Arabic (RTL)** language support.

## Features

- **Multi-Store Template Learning (Crawl4AI):** Add any store URL or sample product link—Crawl4AI learns a reusable extraction template (CSS / JSON-LD / AI-assisted rules) per store so adding new products from that store is fast and automatic.
- **Automated Price Tracking & History:** Background scheduler tracks prices into a local SQLite database with interactive ECharts history & target-price analytics.
- **Telegram & Email Drop Alerts:** Sends real-time Telegram Bot (and optional SMTP email) alerts whenever a product drops in price or hits your target price.
- **Bilingual UI (English & Arabic):** Switch between English and Arabic directly from the UI settings.

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` to add your `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `REPLICATE_API_TOKEN` (or configure them from the **Settings** tab in the UI).
3. Run the server:
   ```bash
   python server.py
   ```
4. Open `http://127.0.0.1:8765` in your browser.
