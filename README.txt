RL SYSTEM + BINANCE EXECUTION MODULE + RENDER (ENV VERSION)

Что изменено:
- ключи Binance больше не читаются из config.yaml
- ключи читаются из environment variables:
  - BINANCE_API_KEY
  - BINANCE_API_SECRET
- cron job уже описан внутри render.yaml
- web service и cron job можно поднять через Render Blueprint

Основные сервисы в render.yaml:
1. Web Service
   - startCommand: gunicorn app:app
   - healthCheckPath: /health
2. Cron Job
   - startCommand: python run_pipeline.py
   - schedule: 5 * * * *
   Запуск раз в час на 5-й минуте

Порядок локальной установки:
1. python -m venv .venv
2. Windows: .venv\Scripts\activate
3. pip install -r requirements.txt

Локальный запуск:
1. python train.py
2. python evaluate.py
3. python run_pipeline.py

Локально для live/testnet тоже нужны переменные окружения.
Пример PowerShell:
$env:BINANCE_API_KEY="your_key"
$env:BINANCE_API_SECRET="your_secret"

Как деплоить в Render:
1. Загрузи проект в GitHub
2. В Render выбери New + -> Blueprint
3. Укажи репозиторий
4. Render прочитает render.yaml и создаст:
   - web service
   - cron job
5. В Render укажи значения env vars:
   - BINANCE_API_KEY
   - BINANCE_API_SECRET

Важно:
- Для безопасного старта держи:
  exchange.testnet: true
  risk.paper_mode: true
- Затем:
  exchange.testnet: true
  risk.paper_mode: false
- И только потом:
  exchange.testnet: false
  risk.paper_mode: false

Что делает pipeline:
- live_signal.py формирует signal.json
- execute_signal.py читает signal.json
- проверяет риск
- исполняет paper/live сделку
- пишет логи в logs/

Ограничения:
- stop loss / take profit сейчас считаются и логируются, но не выставляются отдельными exit-ордерами на биржу
- для прод-режима стоит добавить отдельный position monitor / exit manager
