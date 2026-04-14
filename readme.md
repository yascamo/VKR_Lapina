# Запуск

## Запуск сервера

```bash
uvicorn app.main:app --reload
```

## Запуск агента

```bash
python .\agent\agent.py --config .\agent\config.json
```

## Запуск бота

```bash
python .\bot\bot.py --config .\bot\config.json
```