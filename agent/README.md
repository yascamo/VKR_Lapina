# Monitoring Agent (Linux)

Минимальный Python-агент, который периодически собирает метрики (CPU, RAM, Disk) и отправляет на сервер.

## Установка (Linux)

1) Установите Python 3.11+ и зависимости:

```bash
python3 -m venv /opt/monitoring-agent/.venv
/opt/monitoring-agent/.venv/bin/pip install psutil requests
```

2) Скопируйте файлы агента (пример):

```bash
sudo mkdir -p /opt/monitoring-agent
sudo cp agent/agent.py /opt/monitoring-agent/
sudo cp agent/config.example.json /opt/monitoring-agent/config.json
```

3) Отредактируйте `/opt/monitoring-agent/config.json` (вставьте API Key и URL сервера).

4) Создайте unit-файл systemd `/etc/systemd/system/monitoring-agent.service`:

```ini
[Unit]
Description=Monitoring Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
Group=root
ExecStart=/opt/monitoring-agent/.venv/bin/python /opt/monitoring-agent/agent.py --config /opt/monitoring-agent/config.json
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

5) Запустите сервис:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now monitoring-agent.service
sudo systemctl status monitoring-agent.service
```

Логи по умолчанию в системном журнале или в файл, указанный в конфиге.


