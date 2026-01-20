# 🌐 Как открыть пользовательскую веб-морду (Frontend)

## 📍 Адрес веб-интерфейса

Веб-интерфейс системы доступен по адресу:

### 🎯 Основной адрес
**http://localhost:5173**

(или другой порт, если 5173 занят - Vite покажет порт в терминале)

---

## 🚀 Запуск Frontend вручную

Если frontend не запущен автоматически, выполните:

```bash
cd "/Users/rakhat/Documents/webhosting/Zenon Attendance/frontend"
npm install
npm run dev
```

После запуска вы увидите в терминале сообщение:
```
  VITE v5.x.x  ready in xxx ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: use --host to expose
```

**Откройте в браузере указанный адрес!**

---

## 🔐 Вход в систему

### Первый вход

1. Откройте http://localhost:5173
2. Вы увидите страницу входа (Login)
3. Используйте дефолтные данные:
   - **Username**: `admin`
   - **Password**: `admin123`

### ⚠️ Важно

Если вы не инициализировали базу данных, сначала выполните:

```bash
cd "/Users/rakhat/Documents/webhosting/Zenon Attendance/backend"
alembic upgrade head
python scripts/init_roles.py
```

Это создаст роли и администратора.

---

## 📱 Доступные страницы

После входа вы увидите меню слева:

1. **Dashboard** - Обзор системы и статистика
2. **Employees** - Управление сотрудниками
3. **Devices** - Управление устройствами ZKTeco
4. **Attendance** - Просмотр транзакций посещаемости
5. **Documents** - Управление документами (отпуска, больничные)
6. **Timesheets** - Просмотр таймшитов и экспорт зарплаты

---

## 🔧 Если не открывается

### Проверка портов

Проверьте, не занят ли порт:
```bash
lsof -i :5173
```

Если занят, Vite автоматически выберет следующий свободный порт (5174, 5175, и т.д.)

### Проверка Backend

Убедитесь, что Backend API работает:
```bash
curl http://localhost:8000/health
```

Должен вернуть: `{"status":"healthy"}`

### Проверка .env файла

Убедитесь, что в `frontend/.env` указан правильный API URL:
```
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

---

## 🌐 Доступ с других устройств

Чтобы открыть интерфейс с другого устройства в локальной сети:

1. Узнайте IP вашего компьютера:
   ```bash
   ifconfig | grep "inet " | grep -v 127.0.0.1
   ```

2. Запустите frontend с флагом `--host`:
   ```bash
   cd frontend
   npm run dev -- --host
   ```

3. Откройте в браузере: `http://YOUR_IP:5173`

---

**Готово! Откройте http://localhost:5173 в браузере!** 🎉
