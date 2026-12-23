# Лаба: ROS 2 Humble + WireGuard + видео + YOLO

Папку `lab/` положить в корень репозитория vpn_ros2. Команды выполнять из `lab/`.
На Windows клонировать так: `git clone -c core.autocrlf=false https://github.com/alexeyskov/vpn_ros2`

## 1. Сборка (первый раз долго)
    docker compose build wg-talker talker

## 2а. VPN: локальный сервер (всё на одном ПК)
    docker compose run --rm keygen
    docker compose --profile local up -d wg-server
    docker compose --profile local up -d

## 2б. VPN: выданные конфиги (нужны ДВА разных клиента)
Положить их в `wg/talker.conf` и `wg/listener.conf`. Если адреса не 10.10.0.3 и
10.10.0.4, создать файл `.env` со строками `TALKER_IP=...` и `LISTENER_IP=...`.

    docker compose up -d

Для двух ПК: на первом `docker compose up -d talker`, на втором `docker compose up -d listener`.

## 3. Проверка туннеля
    docker compose exec wg-talker ping -c 3 10.10.0.4
    docker compose exec wg-talker wg show

## 4. talker / listener из примеров ROS 2 (два терминала)
    docker compose exec talker bash /app/lab/entrypoint.sh ros2 run demo_nodes_cpp talker
    docker compose exec listener bash /app/lab/entrypoint.sh ros2 run demo_nodes_py listener

## 5. Видео и YOLO
    docker compose logs -f talker listener
Результат: `out/listener_view.jpg` и `out/talker_view.jpg`.
Своё видео: `media/video.mp4`, затем `docker compose restart talker listener`.

## 6. Замеры
Переменные: MODE (jpeg/raw), FPS, WIDTH, HEIGHT, JPEG_QUALITY, QOS, YOLO (0/1).

    # Linux / macOS
    MODE=raw YOLO=0 docker compose up -d talker listener
    # PowerShell
    $env:MODE="raw"; $env:YOLO="0"; docker compose up -d talker listener

Задержка listener (в одну сторону) верна только при общих часах (один ПК).
Для двух ПК использовать RTT из лога talker.

| MODE | Разрешение | FPS задан | FPS принят | Мбит/с | Потери, % | RTT, мс |
|------|------------|-----------|------------|--------|-----------|---------|
| jpeg | 640x480    | 15        |            |        |           |         |
| jpeg | 640x480    | 30        |            |        |           |         |
| raw  | 640x480    | 15        |            |        |           |         |
| raw  | 640x480    | 30        |            |        |           |         |
| raw  | 1280x720   | 30        |            |        |           |         |

## Остановка
    docker compose --profile local down
