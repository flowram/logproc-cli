#!/usr/bin/env bash
# Примеры запуска logproc-cli (выполнять из корня проекта).
set -u

echo "--- справка ---"
python main.py --help

echo "--- process: только ошибки ---"
python main.py -i data/input.log --mode process --level ERROR

echo "--- analyze: статус 500 за 7 декабря ---"
python main.py -i data/input.log --mode analyze --status 500 \
    --start 2026-12-07 --end 2026-12-07

echo "--- stats: пути /api/users, подробный вывод ---"
python main.py -i data/input.log --mode stats --path "/api/users" -v

echo "--- process: маска пути и уровень ---"
python main.py -i data/input.log -m process --path "/api/o*" --level WARNING

echo "--- ошибка: нет файла (код 1) ---"
python main.py -i data/missing.log; echo "exit=$?"

echo "--- ошибка: нет файла (код 0) ---"
python main.py -i /tmp/empty.log -o /tmp/out.json; echo "exit=$?"

echo "--- ошибка: нет файла (код 2) ---"
python main.py -i data/input.log -o /proc/nope/out.json; echo "exit=$?"

echo "--- ошибка: нет файла (код 3) ---"
echo "{ битый" > //tmp/broken.log
python main.py -i /tmp/broken.log; echo "exit=$?"